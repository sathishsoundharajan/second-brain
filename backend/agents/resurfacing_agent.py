"""
agents/resurfacing_agent.py — Agent 4: Resurfacing Agent

Runs every morning at configured hour.
Sends a personalised digest to Telegram covering:
  - New saves from yesterday
  - Articles worth revisiting (entity overlap with recent reading)
  - Trending topics in your graph this week
  - Long-tail: forgotten saves
"""

import json
import logging
from datetime import datetime, date

from database import get_db, db_log, list_articles
from config import settings

logger = logging.getLogger("agent.resurfacing")


def get_new_saves(days: int = 1) -> list[dict]:
    """Articles saved in the last N days."""
    with get_db() as conn:
        rows = conn.execute(
            """SELECT id, title, url, platform, reading_time_min, tags, summary
               FROM articles
               WHERE created_at > datetime('now', ?)
               ORDER BY created_at DESC""",
            (f"-{days} days",)
        ).fetchall()
    return [dict(r) for r in rows]


def get_worth_revisiting(limit: int = 3) -> list[dict]:
    """
    Articles that share entities with content you read recently,
    but that you haven't read yet.
    """
    with get_db() as conn:
        # Find entities in recently read articles (last 7 days)
        recent_entity_ids = [
            row["entity_id"]
            for row in conn.execute(
                """SELECT DISTINCT ae.entity_id
                   FROM article_entities ae
                   JOIN articles a ON a.id = ae.article_id
                   WHERE a.is_read = 1
                     AND a.read_at > datetime('now', '-7 days')"""
            ).fetchall()
        ]
        if not recent_entity_ids:
            return []

        placeholders = ",".join("?" * len(recent_entity_ids))
        # Unread articles sharing those entities, ordered by overlap count
        rows = conn.execute(
            f"""SELECT a.id, a.title, a.url, a.platform, a.reading_time_min,
                       a.summary, a.created_at, COUNT(ae.entity_id) as overlap
                FROM articles a
                JOIN article_entities ae ON ae.article_id = a.id
                WHERE ae.entity_id IN ({placeholders})
                  AND a.is_read = 0
                  AND a.created_at < datetime('now', '-7 days')
                GROUP BY a.id
                ORDER BY overlap DESC, a.created_at ASC
                LIMIT ?""",
            recent_entity_ids + [limit]
        ).fetchall()
    return [dict(r) for r in rows]


def get_long_tail(limit: int = 1) -> list[dict]:
    """Articles saved 30+ days ago and never read — the forgotten ones."""
    with get_db() as conn:
        rows = conn.execute(
            """SELECT id, title, url, platform, reading_time_min, summary
               FROM articles
               WHERE is_read = 0
                 AND created_at < datetime('now', '-30 days')
               ORDER BY RANDOM()
               LIMIT ?""",
            (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


def get_trending_topics() -> list[dict]:
    """Entities with most saves this week."""
    with get_db() as conn:
        rows = conn.execute(
            """SELECT e.name, e.type, COUNT(*) as week_count
               FROM article_entities ae
               JOIN entities e ON e.id = ae.entity_id
               JOIN articles a ON a.id = ae.article_id
               WHERE a.created_at > datetime('now', '-7 days')
               GROUP BY e.id
               ORDER BY week_count DESC
               LIMIT 5"""
        ).fetchall()
    return [dict(r) for r in rows]


def get_unread_count() -> int:
    with get_db() as conn:
        return conn.execute("SELECT COUNT(*) FROM articles WHERE is_read=0").fetchone()[0]


# ─────────────────────────────────────────────────────────────
#  Telegram message formatter
# ─────────────────────────────────────────────────────────────

PLATFORM_ICONS = {
    "youtube": "📺", "linkedin": "💼", "twitter": "🐦",
    "medium": "✍️", "github": "💻", "arxiv": "📄",
    "devto": "👩‍💻", "newsletter": "📧", "blog": "📝",
    "reddit": "🔴", "unknown": "🔗",
}

def _icon(platform: str) -> str:
    return PLATFORM_ICONS.get(platform or "unknown", "🔗")


def format_digest(
    new_saves: list,
    revisit: list,
    long_tail: list,
    trending: list,
    unread_count: int,
) -> str:
    """Build the Telegram digest message."""
    today = date.today().strftime("%B %d, %Y")
    lines = [f"🧠 *Second Brain — {today}*\n"]

    # New saves
    if new_saves:
        lines.append(f"📥 *NEW SAVES* \\({len(new_saves)} yesterday\\)")
        for a in new_saves[:5]:
            title = (a.get("title") or a.get("url", ""))[:55]
            title = title.replace("_", "\\_").replace("*", "\\*").replace("[", "\\[").replace("]", "\\]")
            mins = a.get("reading_time_min")
            time_str = f" · {mins} min" if mins else ""
            tags_raw = a.get("tags", "[]")
            try:
                tag_list = json.loads(tags_raw) if isinstance(tags_raw, str) else tags_raw
                tag_str = " " + " ".join(f"\\#{t}" for t in tag_list[:3]) if tag_list else ""
            except Exception:
                tag_str = ""
            lines.append(f"{_icon(a.get('platform'))} {title}{time_str}{tag_str}")
    else:
        lines.append("📥 *NEW SAVES* — none yesterday")

    # Worth revisiting
    if revisit:
        lines.append(f"\n🔁 *WORTH REVISITING*")
        for a in revisit:
            title = (a.get("title") or a.get("url", ""))[:55]
            title = title.replace("_", "\\_").replace("*", "\\*").replace("[", "\\[")
            lines.append(f"{_icon(a.get('platform'))} {title}")
            if a.get("summary"):
                snippet = a["summary"][:80].replace("_", "\\_").replace("*", "\\*")
                lines.append(f"   _{snippet}…_")

    # Long tail
    if long_tail:
        lines.append(f"\n⏳ *FORGOTTEN GEM*")
        a = long_tail[0]
        title = (a.get("title") or a.get("url", ""))[:60]
        title = title.replace("_", "\\_").replace("*", "\\*").replace("[", "\\[")
        saved_date = (a.get("created_at") or "")[:10]
        lines.append(f"{_icon(a.get('platform'))} {title}")
        if saved_date:
            lines.append(f"   _Saved {saved_date} — never read_")

    # Trending topics
    if trending:
        lines.append(f"\n📈 *TRENDING THIS WEEK*")
        for t in trending[:4]:
            lines.append(f"• `{t['name']}` \\({t['week_count']} saves\\)")

    # Unread count
    lines.append(f"\n📬 *{unread_count} unread* in your queue")
    lines.append("Open: http://localhost:3000")

    return "\n".join(lines)


# ─────────────────────────────────────────────────────────────
#  Main digest sender
# ─────────────────────────────────────────────────────────────

async def send_morning_digest():
    """Generate and send the daily digest to Telegram."""
    if not settings.TELEGRAM_BOT_TOKEN or not settings.TELEGRAM_ALLOWED_CHAT_IDS:
        logger.warning("Telegram not configured — skipping digest")
        return

    logger.info("Generating morning digest...")

    new_saves = get_new_saves(days=1)
    revisit = get_worth_revisiting(limit=3)
    long_tail = get_long_tail(limit=1)
    trending = get_trending_topics()
    unread_count = get_unread_count()

    message = format_digest(new_saves, revisit, long_tail, trending, unread_count)

    # Send via Telegram bot API directly
    try:
        import httpx
        for chat_id in settings.TELEGRAM_ALLOWED_CHAT_IDS:
            async with httpx.AsyncClient(timeout=30) as client:
                await client.post(
                    f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage",
                    json={
                        "chat_id": chat_id,
                        "text": message,
                        "parse_mode": "MarkdownV2",
                        "disable_web_page_preview": True,
                    },
                )
        logger.info("Morning digest sent")
        db_log("INFO", "agent.resurfacing", "Morning digest sent", {
            "new_saves": len(new_saves),
            "revisit": len(revisit),
        })
    except Exception as e:
        logger.error("Failed to send morning digest: %s", e, exc_info=True)
