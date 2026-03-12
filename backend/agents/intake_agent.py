"""
agents/intake_agent.py — Agent 1: Intake Agent

Extracts full text content from any URL.
Platform-aware: different strategy per source.
Fully graceful — never crashes the pipeline on extraction failure.
"""

import asyncio
import logging
import random
import re
from typing import Optional

import httpx
from playwright.async_api import async_playwright

from database import (
    pop_queue_item, complete_queue_item, fail_queue_item,
    get_article, update_article, db_log
)
from utils.platform_detector import detect_platform, extract_youtube_video_id

logger = logging.getLogger("agent.intake")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
    "DNT": "1",
}


# ─────────────────────────────────────────────────────────────
#  Platform-specific extractors
# ─────────────────────────────────────────────────────────────

async def fetch_with_browser(url: str, wait_selector: Optional[str] = None) -> Optional[str]:
    """Fetch page content using a headless browser (Chromium)."""
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                viewport={'width': 1280, 'height': 800},
                user_agent=HEADERS["User-Agent"]
            )
            page = await context.new_page()
            # "domcontentloaded" is much faster and more reliable than "networkidle" for social media
            await page.goto(url, wait_until="domcontentloaded", timeout=45000)
            await asyncio.sleep(2)  # Short pause for hydration
            if wait_selector:
                try:
                    await page.wait_for_selector(wait_selector, timeout=5000)
                except Exception:
                    pass
            content = await page.content()
            await browser.close()
            return content
    except Exception as e:
        logger.error("Playwright fetch failed for %s: %s", url, e)
        return None

async def extract_twitter(url: str) -> dict:
    """
    X/Twitter extraction using Playwright.
    Falls back to nitter if Playwright fails.
    """
    html = await fetch_with_browser(url, wait_selector="article")
    if html:
        import trafilatura
        text = trafilatura.extract(html, url=url, include_comments=False)
        if text and len(text) > 20:
            return {
                "clean_text": text,
                "word_count": len(text.split()),
                "reading_time_min": 1,
                "extraction_status": "done",
                "_extractor": "playwright/twitter",
            }

    # Fallback to nitter logic
    nitter_instances = [
        "nitter.poast.org",
        "nitter.privacydev.net",
        "nitter.1d4.us",
    ]
    tweet_id = re.search(r"/status/(\d+)", url)
    if not tweet_id:
        return _twitter_url_only(url)

    tid = tweet_id.group(1)
    for instance in nitter_instances:
        nitter_url = f"https://{instance}/i/status/{tid}"
        try:
            async with httpx.AsyncClient(headers=HEADERS, timeout=10, follow_redirects=True) as client:
                resp = await client.get(nitter_url)
                if resp.status_code == 200:
                    import trafilatura
                    text = trafilatura.extract(resp.text, url=nitter_url, include_comments=False)
                    if text and len(text) > 20:
                        return {
                            "clean_text": text,
                            "word_count": len(text.split()),
                            "reading_time_min": 1,
                            "extraction_status": "done",
                            "_extractor": f"nitter/{instance}",
                        }
        except Exception:
            continue

    return _twitter_url_only(url)


def _twitter_url_only(url: str) -> dict:
    """Fallback when tweet text cannot be extracted."""
    return {
        "clean_text": f"Tweet saved: {url}\n\n"
                      f"Note: X/Twitter does not allow free text extraction. "
                      f"The tweet URL is preserved as your bookmark.",
        "word_count": 20,
        "reading_time_min": 1,
        "extraction_status": "partial",
        "_extractor": "url_only",
    }


async def extract_linkedin(url: str) -> dict:
    """
    LinkedIn: heavily gated. Use Playwright for public posts.
    """
    html = await fetch_with_browser(url, wait_selector="p.update-components-update-v2__commentary")
    if html:
        import trafilatura
        result = trafilatura.bare_extraction(html, url=url)
        
        def get_val(obj, key, default=None):
            if isinstance(obj, dict): return obj.get(key, default)
            return getattr(obj, key, default)

        text = get_val(result, "text")
        if text and len(text) > 30:
            title = get_val(result, "title")
            if not title:
                match = re.search(r"<title>(.*?)</title>", html, re.IGNORECASE)
                if match:
                    title = match.group(1)
            
            # Clean LinkedIn titles (remove " | Name | comments")
            if title:
                title = re.sub(r"\s*\|\s*.*\|\s*\d+\s*comments.*", "", title, flags=re.IGNORECASE).strip()

            return {
                "clean_text": text,
                "title": title,
                "word_count": len(text.split()),
                "reading_time_min": max(1, len(text.split()) // 200),
                "extraction_status": "done",
                "_extractor": "playwright/linkedin",
            }

    # Fallback to simple fetch
    html = await fetch_html(url)
    if html:
        result = await extract_with_trafilatura(url, html)
        if result:
            return result

    # LinkedIn blocked — store as URL-only bookmark
    return {
        "clean_text": f"LinkedIn post saved: {url}\n\n"
                      f"Note: LinkedIn limits automated extraction. "
                      f"URL is preserved as your bookmark.",
        "word_count": 15,
        "reading_time_min": 1,
        "extraction_status": "partial",
        "_extractor": "url_only",
    }


async def extract_youtube_content(article: dict) -> dict:
    """YouTube: transcript via youtube_transcript_api (free, no quota)."""
    video_id = article.get("youtube_video_id") or extract_youtube_video_id(article["url"])
    if not video_id:
        return {}

    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        api = YouTubeTranscriptApi()
        transcript_list = api.list(video_id)

        transcript = None
        for getter in [
            lambda: transcript_list.find_manually_created_transcript(["en"]),
            lambda: transcript_list.find_generated_transcript(["en"]),
            lambda: next(iter(transcript_list)),
        ]:
            try:
                transcript = getter()
                break
            except Exception:
                continue

        if transcript:
            raw = transcript.fetch()
            # Handle both dict-like and object-like transcript items (v1.2.4 changes)
            def get_text(item):
                if isinstance(item, dict): return item.get("text", "")
                return getattr(item, "text", "")

            clean_text = " ".join(get_text(item) for item in raw).replace("\n", " ")
            return {
                "clean_text": clean_text,
                "word_count": len(clean_text.split()),
                "reading_time_min": max(1, len(clean_text.split()) // 150),
                "extraction_status": "done",
                "_extractor": "youtube_transcript",
            }
    except Exception as e:
        logger.debug("YouTube transcript failed for %s: %s", video_id, e)

    # No transcript — use Playwright to get title and description as fallback
    logger.info("YouTube transcript unavailable for %s — attempting metadata extraction", video_id)
    html = await fetch_with_browser(article["url"])
    if html:
        import trafilatura
        result = trafilatura.bare_extraction(html)
        
        # In Trafilatura 2.0.0+, bare_extraction returns a Document object, not a dict
        def get_val(obj, key, default=None):
            if isinstance(obj, dict): return obj.get(key, default)
            return getattr(obj, key, default)

        title = get_val(result, "title")
        if not title:
            match = re.search(r"<title>(.*?)</title>", html, re.IGNORECASE)
            if match:
                title = match.group(1).replace(" - YouTube", "")

        if title:
            text = f"YouTube video: {title}\n\nDescription:\n{get_val(result, 'text', 'No description found.')}"
            return {
                "title": title,
                "clean_text": text,
                "word_count": len(text.split()),
                "reading_time_min": 1,
                "extraction_status": "done",
                "_extractor": "playwright/youtube_meta",
            }

    return {
        "clean_text": f"YouTube video saved: {article['url']}\n\nNo transcript or metadata available.",
        "word_count": 10,
        "reading_time_min": 1,
        "extraction_status": "partial",
        "_extractor": "url_only",
    }


async def extract_github(url: str) -> dict:
    """GitHub: README via raw content API — free, no auth."""
    match = re.match(r"https?://github\.com/([^/]+)/([^/#?]+)", url)
    if not match:
        return {}
    owner, repo = match.group(1), match.group(2)
    for branch in ["main", "master"]:
        raw_url = f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/README.md"
        try:
            async with httpx.AsyncClient(headers=HEADERS, timeout=15) as client:
                resp = await client.get(raw_url)
                if resp.status_code == 200 and len(resp.text) > 100:
                    text = resp.text
                    return {
                        "clean_text": text,
                        "title": f"{owner}/{repo}",
                        "word_count": len(text.split()),
                        "reading_time_min": max(1, len(text.split()) // 200),
                        "extraction_status": "done",
                        "_extractor": "github_raw",
                    }
        except Exception:
            continue
    return {}


async def extract_web_article(url: str) -> dict:
    """General web article: trafilatura primary, newspaper3k fallback."""
    # Check if PDF
    if url.lower().endswith(".pdf"):
        return await extract_pdf(url)

    html = await fetch_html(url)
    if html:
        result = await extract_with_trafilatura(url, html)
        if result:
            return result
        
        # If trafilatura fails and page looks like it needs JS
        if "<div id=\"root\"" in html or "<div id=\"__next\"" in html:
            logger.info("Page seems to need JS — trying playwright for %s", url)
            js_html = await fetch_with_browser(url)
            if js_html:
                result = await extract_with_trafilatura(url, js_html)
                if result:
                    result["_extractor"] = "playwright/trafilatura"
                    return result

        if result:
            return result

    # Last resort: Try Playwright for anything else that failed
    logger.info("Universal cleanup: trying playwright for %s", url)
    js_html = await fetch_with_browser(url)
    if js_html:
        result = await extract_with_trafilatura(url, js_html)
        if result:
            result["_extractor"] = "playwright/trafilatura"
            return result

    return {
        "clean_text": f"Article saved: {url}\n\nNote: Extraction failed or site is gated.",
        "word_count": 10,
        "extraction_status": "partial",
        "_extractor": "none",
    }

async def extract_pdf(url: str) -> dict:
    """Extract text from PDF using pypdf."""
    try:
        from pypdf import PdfReader
        from io import BytesIO
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(url)
            if resp.status_code == 200:
                pdf = PdfReader(BytesIO(resp.content))
                text = ""
                for page in pdf.pages:
                    text += page.extract_text() + "\n"
                
                if len(text.strip()) > 100:
                    return {
                        "clean_text": text.strip(),
                        "word_count": len(text.split()),
                        "reading_time_min": max(1, len(text.split()) // 200),
                        "extraction_status": "done",
                        "_extractor": "pypdf",
                    }
    except Exception as e:
        logger.error("PDF extraction failed for %s: %s", url, e)
    return {}


# ─────────────────────────────────────────────────────────────
#  Core extraction helpers
# ─────────────────────────────────────────────────────────────

async def extract_with_trafilatura(url: str, html: str) -> dict:
    try:
        import trafilatura
        result = trafilatura.bare_extraction(
            html, url=url,
            include_comments=False,
            include_tables=True,
            favor_precision=True,
        )

        def get_val(obj, key, default=None):
            if isinstance(obj, dict): return obj.get(key, default)
            return getattr(obj, key, default)

        text = get_val(result, "text")
        if text and len(text) > 150:
            title = get_val(result, "title")
            if not title:
                # Try regex fallback for title as trafilatura sometimes misses it
                match = re.search(r"<title>(.*?)</title>", html, re.IGNORECASE)
                if match:
                    title = match.group(1).strip()

            return {
                "clean_text": text,
                "title": title,
                "author": get_val(result, "author"),
                "published_at": get_val(result, "date"),
                "word_count": len(text.split()),
                "reading_time_min": max(1, len(text.split()) // 200),
                "extraction_status": "done",
                "_extractor": "trafilatura",
            }
    except Exception as e:
        logger.debug("trafilatura error: %s", e)
    return {}


async def extract_with_newspaper(url: str) -> dict:
    try:
        from newspaper import Article
        art = Article(url)
        art.download()
        art.parse()
        text = art.text or ""
        if len(text) > 150:
            return {
                "clean_text": text,
                "title": art.title,
                "author": ", ".join(art.authors) if art.authors else None,
                "published_at": str(art.publish_date) if art.publish_date else None,
                "thumbnail_url": art.top_image or None,
                "word_count": len(text.split()),
                "reading_time_min": max(1, len(text.split()) // 200),
                "extraction_status": "done",
                "_extractor": "newspaper3k",
            }
    except Exception as e:
        logger.debug("newspaper3k error: %s", e)
    return {}


async def fetch_html(url: str) -> Optional[str]:
    """Fetch page HTML with retry and archive.ph fallback."""
    for attempt in range(3):
        try:
            await asyncio.sleep(random.uniform(0.5, 1.5) * (attempt + 1))
            async with httpx.AsyncClient(
                headers=HEADERS, follow_redirects=True, timeout=20
            ) as client:
                resp = await client.get(url)
                if resp.status_code == 200:
                    return resp.text
                if resp.status_code in (403, 429):
                    # Try archive.ph
                    try:
                        ar = await client.get(f"https://archive.ph/newest/{url}", timeout=15)
                        if ar.status_code == 200:
                            return ar.text
                    except Exception:
                        pass
        except Exception as e:
            logger.debug("Fetch attempt %d failed for %s: %s", attempt + 1, url, e)
    return None


# ─────────────────────────────────────────────────────────────
#  Master dispatcher
# ─────────────────────────────────────────────────────────────

async def extract_article(article: dict) -> dict:
    """Route to the right extraction strategy based on platform."""
    url = article["url"]
    platform = article.get("platform", "blog")

    if platform == "youtube":
        return await extract_youtube_content(article)
    elif platform in ("twitter", "x"):
        return await extract_twitter(url)
    elif platform == "linkedin":
        return await extract_linkedin(url)
    elif platform == "github":
        result = await extract_github(url)
        if result:
            return result
        return await extract_web_article(url)  # fallback for github.io etc.
    else:
        return await extract_web_article(url)


# ─────────────────────────────────────────────────────────────
#  Agent loop — called by ADK orchestrator / scheduler
# ─────────────────────────────────────────────────────────────

async def run_once():
    """Process one item from the extraction queue."""
    item = pop_queue_item("extract")
    if not item:
        return

    queue_id  = item["id"]
    article_id = item["article_id"]
    article   = get_article(article_id)

    if not article:
        fail_queue_item(queue_id, "Article not found in DB")
        return

    logger.info("Extracting article #%d [%s]: %s",
                article_id, article.get("platform", "?"), article["url"])

    try:
        extracted = await extract_article(article)

        if not extracted:
            # Complete URL-only fallback — keep the bookmark, mark partial
            extracted = {
                "clean_text": f"Saved: {article['url']}",
                "word_count": 5,
                "reading_time_min": 1,
                "extraction_status": "partial",
                "_extractor": "url_only_final",
            }

        update_data = {
            k: v for k, v in extracted.items()
            if not k.startswith("_") and v is not None
        }
        update_data.setdefault("extraction_status", "done")
        update_data["extraction_attempts"] = (article.get("extraction_attempts") or 0) + 1

        update_article(article_id, update_data)
        complete_queue_item(queue_id, next_stage="understand", article_id=article_id)

        db_log("INFO", "agent.intake", f"Extracted #{article_id}", {
            "extractor": extracted.get("_extractor"),
            "words": extracted.get("word_count", 0),
            "status": update_data.get("extraction_status"),
        })
        logger.info("✓ #%d extracted via %s (%d words, status=%s)",
                    article_id, extracted.get("_extractor", "?"),
                    extracted.get("word_count", 0),
                    update_data.get("extraction_status"))

    except Exception as e:
        logger.error("Extraction error for #%d: %s", article_id, e, exc_info=True)
        db_log("ERROR", "agent.intake", f"Extraction failed #{article_id}", {"error": str(e)})
        fail_queue_item(queue_id, str(e)[:500])


async def run_loop(interval_seconds: int = 15):
    logger.info("Intake Agent loop started")
    while True:
        try:
            await run_once()
        except Exception as e:
            logger.error("Intake loop error: %s", e, exc_info=True)
        await asyncio.sleep(interval_seconds)
