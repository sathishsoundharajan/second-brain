import asyncio
import logging
import random
from typing import Optional
import httpx
from playwright.async_api import async_playwright

logger = logging.getLogger("extractors.utils")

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
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            
            # Additional wait for content to hydrate
            await asyncio.sleep(3) 

            if wait_selector:
                try:
                    await page.wait_for_selector(wait_selector, timeout=10000)
                except Exception:
                    logger.warning("Timeout waiting for selector %s on %s", wait_selector, url)
            
            content = await page.content()
            
            # Check for common login/blocking indicators
            is_twitter_blocked = "Sign in to X" in content or "Sign in to Twitter" in content or "twitter.com/login" in page.url
            is_linkedin_blocked = "Sign Up | LinkedIn" in content or "linkedin.com/login" in page.url or "linkedin.com/signup" in page.url
            
            if is_twitter_blocked or is_linkedin_blocked:
                logger.info("Login wall detected for %s", url)
                await browser.close()
                return "BLOCKED"

            await browser.close()
            return content
    except Exception as e:
        logger.error("Playwright fetch failed for %s: %s", url, e)
        return None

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
