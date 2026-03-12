"""
bot.py — Telegram bot handler.

Handles:
  - Direct URL messages
  - Forwarded posts (from LinkedIn, X, etc.)
  - Text messages containing URLs
  - Commands: /start, /stats, /search, /unread
  - Runs as an async background task inside FastAPI
"""

import asyncio
import logging
import re
from typing import Optional

from telegram import Update, Message
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)
from telegram.constants import ParseMode
from telegram.error import RetryAfter, NetworkError

from config import settings
from database import (
    article_exists, create_article, get_stats,
    list_articles, db_log
)
from utils.platform_detector import detect_platform, extract_urls_from_text, clean_url, extract_youtube_video_id

logger = logging.getLogger("bot")


# ─────────────────────────────────────────────────────────────
#  Auth guard
# ─────────────────────────────────────────────────────────────

def is_allowed(update: Update) -> bool:
    """Only process messages from whitelisted chat IDs."""
    if not settings.TELEGRAM_ALLOWED_CHAT_IDS:
        return False
    return update.effective_chat.id in settings.TELEGRAM_ALLOWED_CHAT_IDS


# ─────────────────────────────────────────────────────────────
#  URL extraction from Telegram message
# ─────────────────────────────────────────────────────────────

def extract_urls_from_message(message: Message) -> list[str]:
    """
    Extract URLs from a Telegram message in priority order:
    1. message.entities (inline URL links, type=url or text_link)
    2. message.caption_entities (for photos/videos with captions)
    3. Regex scan of raw text
    4. Forwarded message content
    """
    urls = []

    def _from_entities(text: str, entities) -> list[str]:
        found = []
        if not entities:
            return found
        for entity in entities:
            if entity.type == "url":
                url = text[entity.offset: entity.offset + entity.length]
                found.append(url)
            elif entity.type == "text_link" and entity.url:
                found.append(entity.url)
        return found

    # From message text entities
    if message.text and message.entities:
        urls.extend(_from_entities(message.text, message.entities))
    elif message.text:
        urls.extend(extract_urls_from_text(message.text))

    # From caption (photos/videos forwarded with caption)
    if message.caption:
        if message.caption_entities:
            urls.extend(_from_entities(message.caption, message.caption_entities))
        else:
            urls.extend(extract_urls_from_text(message.caption))

    # Deduplicate preserving order
    seen = set()
    deduped = []
    for url in urls:
        if url not in seen and url.startswith("http"):
            seen.add(url)
            deduped.append(url)

    return deduped


# ─────────────────────────────────────────────────────────────
#  Core save logic
# ─────────────────────────────────────────────────────────────

async def save_url(url: str, chat_id: int, source_message: str = "") -> dict:
    """
    Clean URL, detect platform, save to DB.
    Returns {'saved': bool, 'duplicate': bool, 'article_id': int | None}
    """
    url = clean_url(url)
    platform, content_type = detect_platform(url)
    
    # If it's an RSS feed, add to feeds instead of articles
    if platform == "rss":
        from collectors.rss_collector import add_feed
        add_feed(url, url, "general")
        return {"saved": True, "duplicate": False, "article_id": None, "type": "feed"}

    if article_exists(url):
        return {"saved": False, "duplicate": True, "article_id": None}

    video_id = extract_youtube_video_id(url) if platform == "youtube" else None

    article_data = {
        "url": url,
        "source": "telegram",
        "platform": platform,
        "content_type": content_type,
        "telegram_chat_id": str(chat_id),
        "extraction_status": "pending",
        "ai_status": "pending",
    }
    if video_id:
        article_data["youtube_video_id"] = video_id

    article_id = create_article(article_data)

    db_log("INFO", "bot", f"Saved URL via Telegram", {
        "url": url, "platform": platform, "article_id": article_id
    })

    return {"saved": True, "duplicate": False, "article_id": article_id}


# ─────────────────────────────────────────────────────────────
#  Response formatting
# ─────────────────────────────────────────────────────────────

PLATFORM_ICONS = {
    "youtube": "📺",
    "linkedin": "💼",
    "twitter": "🐦",
    "medium": "✍️",
    "github": "💻",
    "arxiv": "📄",
    "devto": "👩‍💻",
    "newsletter": "📧",
    "blog": "📝",
    "reddit": "🔴",
    "hackernews": "🟠",
    "unknown": "🔗",
}

def platform_icon(platform: str) -> str:
    return PLATFORM_ICONS.get(platform, "🔗")


def saved_message(url: str, platform: str, article_id: int) -> str:
    icon = platform_icon(platform)
    return (
        f"{icon} *Saved to Second Brain*\n"
        f"Platform: `{platform}`\n"
        f"ID: `#{article_id}`\n"
        f"Processing in background — summary coming soon\\."
    )


def duplicate_message(url: str) -> str:
    return "⚠️ Already in your Second Brain\\. No duplicate added\\."


async def send_notification(chat_id: str | int, text: str, parse_mode: str = ParseMode.MARKDOWN):
    """
    Central helper to send Telegram messages with rate-limit (RetryAfter) handling.
    Used by both the bot handlers and the external agents.
    """
    global _bot_app
    if not settings.TELEGRAM_BOT_TOKEN:
        return False

    # Try to use the active app's bot instance, or create a temporary one
    bot = _bot_app.bot if _bot_app else None
    if not bot:
        from telegram import Bot
        bot = Bot(token=settings.TELEGRAM_BOT_TOKEN)

    try:
        await bot.send_message(
            chat_id=chat_id,
            text=text,
            parse_mode=parse_mode,
            disable_web_page_preview=True
        )
        return True
    except RetryAfter as e:
        logger.warning(f"Telegram flood control: waiting {e.retry_after}s")
        await asyncio.sleep(e.retry_after)
        # One-time retry after wait
        try:
            await bot.send_message(chat_id=chat_id, text=text, parse_mode=parse_mode)
            return True
        except Exception as e2:
            logger.error(f"Telegram retry failed: {e2}")
            return False
    except Exception as e:
        logger.error(f"Telegram send failed: {e}")
        return False


# ─────────────────────────────────────────────────────────────
#  Command Handlers
# ─────────────────────────────────────────────────────────────

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update):
        return
    await update.message.reply_text(
        "🧠 *Second Brain is active\\!*\n\n"
        "Share any URL here and I'll save it\\.\n\n"
        "*Commands:*\n"
        "/stats — see your knowledge stats\n"
        "/unread — latest unread saves\n"
        "/search \\<query\\> — search your saves\n"
        "/help — show this message",
        parse_mode=ParseMode.MARKDOWN_V2
    )


async def cmd_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update):
        return
    stats = get_stats()
    platform_lines = "\n".join(
        f"  {platform_icon(r['platform'])} {r['platform']}: {r['cnt']}"
        for r in stats["by_platform"]
    )
    text = (
        f"🧠 *Your Second Brain*\n\n"
        f"📚 Total saved: `{stats['total']}`\n"
        f"📬 Unread: `{stats['unread']}`\n"
        f"⭐ Starred: `{stats['starred']}`\n"
        f"⏳ Queue pending: `{stats['pending_queue']}`\n\n"
        f"*By platform:*\n{platform_lines}"
    )
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN_V2)


async def cmd_unread(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update):
        return
    articles = list_articles(limit=5, is_read=0)
    if not articles:
        await update.message.reply_text("📭 No unread articles\\. You're all caught up\\!", parse_mode=ParseMode.MARKDOWN_V2)
        return

    lines = ["📬 *Latest unread saves:*\n"]
    for a in articles:
        icon = platform_icon(a.get("platform", "unknown"))
        title = a.get("title") or a.get("url", "")[:60]
        # Escape special markdown chars
        title = re.sub(r"([_*\[\]()~`>#+=|{}.!\\-])", r"\\\1", title)
        lines.append(f"{icon} {title}")

    await update.message.reply_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN_V2)


async def cmd_search(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update):
        return
    query = " ".join(context.args) if context.args else ""
    if not query:
        await update.message.reply_text("Usage: /search \\<your query\\>", parse_mode=ParseMode.MARKDOWN_V2)
        return

    articles = list_articles(limit=5, search=query)
    if not articles:
        safe_q = re.sub(r"([_*\[\]()~`>#+=|{}.!\\-])", r"\\\1", query)
        await update.message.reply_text(f"🔍 No results for: `{safe_q}`", parse_mode=ParseMode.MARKDOWN_V2)
        return

    lines = [f"🔍 *Results for:* `{re.sub(r'([_*[.!])', r'.', query)}`\n"]
    for a in articles:
        icon = platform_icon(a.get("platform", "unknown"))
        title = a.get("title") or a.get("url", "")[:60]
        title = re.sub(r"([_*\[\]()~`>#+=|{}.!\\-])", r"\\\1", title)
        lines.append(f"{icon} {title}")

    await update.message.reply_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN_V2)


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await cmd_start(update, context)


# ─────────────────────────────────────────────────────────────
#  Message Handler — URLs
# ─────────────────────────────────────────────────────────────

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle any non-command message — extract and save all URLs."""
    if not is_allowed(update):
        await update.message.reply_text("⛔ Not authorised.")
        return

    message = update.message or update.channel_post
    if not message:
        return

    urls = extract_urls_from_message(message)

    if not urls:
        # Message with no URL — gentle acknowledgement
        await message.reply_text(
            "🤔 No URL found in that message\\. "
            "Share a link and I'll save it to your Second Brain\\.",
            parse_mode=ParseMode.MARKDOWN_V2
        )
        return

    results = []
    for url in urls:
        result = await save_url(url, update.effective_chat.id)
        results.append((url, result))

    # Build response
    if len(results) == 1:
        url, r = results[0]
        platform, _ = detect_platform(url)
        if r["duplicate"]:
            await message.reply_text(duplicate_message(url), parse_mode=ParseMode.MARKDOWN_V2)
        else:
            await message.reply_text(
                saved_message(url, platform, r["article_id"]),
                parse_mode=ParseMode.MARKDOWN_V2
            )
    else:
        saved   = [(u, r) for u, r in results if r["saved"]]
        dupes   = [(u, r) for u, r in results if r["duplicate"]]
        lines   = [f"📦 *{len(results)} URLs processed*\n"]
        lines  += [f"✅ Saved: {len(saved)}", f"⚠️ Duplicates skipped: {len(dupes)}"]
        await message.reply_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN_V2)


# ─────────────────────────────────────────────────────────────
#  Bot lifecycle
# ─────────────────────────────────────────────────────────────

_bot_app: Optional[Application] = None


def build_bot_app() -> Application:
    """Construct the Telegram Application with all handlers registered."""
    app = (
        Application.builder()
        .token(settings.TELEGRAM_BOT_TOKEN)
        .build()
    )
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("stats", cmd_stats))
    app.add_handler(CommandHandler("unread", cmd_unread))
    app.add_handler(CommandHandler("search", cmd_search))
    app.add_handler(MessageHandler(filters.ALL & ~filters.COMMAND, handle_message))
    return app


async def start_bot():
    """Start the bot in polling mode as a background async task with exponential backoff."""
    global _bot_app
    if not settings.TELEGRAM_BOT_TOKEN:
        logger.warning("Telegram bot token not configured — bot not started")
        return

    backoff = 1.0
    while True:
        try:
            logger.info("Starting Telegram bot (polling)...")
            _bot_app = build_bot_app()
            await _bot_app.initialize()
            await _bot_app.start()
            
            # Use long-polling (timeout=30) and handle network hiccups
            await _bot_app.updater.start_polling(
                allowed_updates=["message", "channel_post"],
                drop_pending_updates=True,
                read_timeout=30,
                write_timeout=30,
                connect_timeout=30,
                pool_timeout=30,
            )
            logger.info("Telegram bot polling active (standard long-polling)")
            return  # Success
            
        except NetworkError as e:
            logger.warning("Telegram network error during startup: %s. Retrying in %.1fs...", e, backoff)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 60.0)  # Cap at 60s
        except Exception as e:
            logger.error("Telegram bot failed to start: %s. Retrying in %.1fs...", e, backoff)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 60.0)


async def stop_bot():
    """Gracefully stop the bot."""
    global _bot_app
    if _bot_app:
        await _bot_app.updater.stop()
        await _bot_app.stop()
        await _bot_app.shutdown()
        logger.info("Telegram bot stopped")
