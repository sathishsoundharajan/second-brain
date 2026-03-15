"""
collectors/rss_collector.py — RSS / Atom feed collector.

Fetches all active feeds from the rss_feeds table.
Uses ETag and Last-Modified headers for efficiency (304 = no work).
"""

import logging
from datetime import datetime
from time import mktime

import feedparser
import httpx

from database import article_exists, create_article, db_log, get_db
from utils.platform_detector import clean_url, detect_platform

logger = logging.getLogger("collector.rss")

HEADERS = {
    "User-Agent": "SecondBrain RSS Collector/1.0 (personal knowledge aggregator)",
    "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*",
}


def get_active_feeds() -> list[dict]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM rss_feeds WHERE is_active=1 ORDER BY last_fetched ASC NULLS FIRST"
        ).fetchall()
    return [dict(r) for r in rows]


def update_feed_meta(feed_id: int, etag: str | None, last_modified: str | None, error_count: int = 0):
    with get_db() as conn:
        conn.execute(
            """UPDATE rss_feeds
               SET last_fetched=CURRENT_TIMESTAMP, last_etag=?, last_modified=?, error_count=?
               WHERE id=?""",
            (etag, last_modified, error_count, feed_id)
        )


def add_feed(url: str, name: str, category: str = "general"):
    """Add a new RSS feed. Called from the API."""
    with get_db() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO rss_feeds (url, name, category) VALUES (?,?,?)",
            (url, name, category)
        )


async def fetch_feed(feed: dict) -> tuple[str | None, str | None, str | None]:
    """
    Fetch feed XML. Uses conditional HTTP to avoid re-processing.
    Returns (xml_content, new_etag, new_last_modified).
    Returns (None, None, None) if 304 or error.
    """
    headers = dict(HEADERS)
    if feed.get("last_etag"):
        headers["If-None-Match"] = feed["last_etag"]
    if feed.get("last_modified"):
        headers["If-Modified-Since"] = feed["last_modified"]

    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
            resp = await client.get(feed["url"], headers=headers)

            if resp.status_code == 304:
                logger.debug("Feed %s: 304 Not Modified", feed["url"])
                return None, feed.get("last_etag"), feed.get("last_modified")

            if resp.status_code == 200:
                new_etag = resp.headers.get("ETag")
                new_lm = resp.headers.get("Last-Modified")
                return resp.text, new_etag, new_lm

            logger.warning("Feed %s returned HTTP %d", feed["url"], resp.status_code)

    except Exception as e:
        logger.warning("Feed fetch error for %s: %s", feed["url"], e)

    return None, None, None


def parse_and_save_entries(xml_content: str, feed: dict) -> int:
    """Parse feed XML and save new entries. Returns count of new saves."""
    saved = 0
    try:
        parsed = feedparser.parse(xml_content)
    except Exception as e:
        logger.warning("Feed parse error for %s: %s", feed["url"], e)
        return 0

    for entry in parsed.entries[:50]:  # Don't process more than 50 per fetch
        url = entry.get("link", "")
        if not url or not url.startswith("http"):
            continue

        url = clean_url(url)
        if article_exists(url):
            continue

        platform, content_type = detect_platform(url)

        # Extract metadata from feed entry
        title = entry.get("title", "")
        author = (
            entry.get("author")
            or (entry.get("authors") or [{}])[0].get("name", "")
        )
        published = None
        if hasattr(entry, "published_parsed") and entry.published_parsed:
            try:
                published = datetime.fromtimestamp(mktime(entry.published_parsed)).isoformat()
            except Exception:
                pass

        # Try to get description/summary from feed
        summary_text = (
            entry.get("summary", "")
            or entry.get("description", "")
        )[:500]

        article_data = {
            "url": url,
            "title": title[:500] if title else None,
            "author": author[:200] if author else None,
            "published_at": published,
            "source": "rss",
            "platform": platform,
            "content_type": content_type,
            "extraction_status": "pending",
            "ai_status": "pending",
        }
        create_article(article_data)
        saved += 1

    return saved


async def run_collector():
    """Main entry point — called by APScheduler."""
    feeds = get_active_feeds()
    if not feeds:
        logger.info("No RSS feeds configured. Add feeds via POST /api/feeds")
        return

    total_new = 0
    total_feeds = len(feeds)

    for feed in feeds:
        xml_content, new_etag, new_lm = await fetch_feed(feed)
        if xml_content:
            new_saves = parse_and_save_entries(xml_content, feed)
            total_new += new_saves
            update_feed_meta(feed["id"], new_etag, new_lm, 0) # Reset error count on success
            logger.info("Feed %s: %d new articles", feed.get("name", feed["url"]), new_saves)
        else:
            # Error or timeout (None, None, None)
            if new_etag is None and new_lm is None:
                error_val = feed.get("error_count", 0) + 1
                update_feed_meta(feed["id"], feed.get("last_etag"), feed.get("last_modified"), error_val)
            else:
                # 304 - keep existing meta
                update_feed_meta(feed["id"], feed.get("last_etag"), feed.get("last_modified"), feed.get("error_count", 0))

    db_log("INFO", "collector.rss", "RSS collection complete", {
        "feeds_processed": total_feeds,
        "total_new": total_new,
    })
    logger.info("RSS collected: %d new from %d feeds", total_new, total_feeds)
