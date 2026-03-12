"""
agents/intake_agent.py — Agent 1: Intake Agent

Extracts full text content from any URL.
Platform-aware: different strategy per source.
Fully graceful — never crashes the pipeline on extraction failure.

REFACTORED: Uses modular extractors in backend/extractors/
"""

import asyncio
import logging
from typing import Optional

from database import (
    pop_queue_item, complete_queue_item, fail_queue_item,
    get_article, update_article, db_log
)
from extractors.registry import registry

logger = logging.getLogger("agent.intake")

# ─────────────────────────────────────────────────────────────
#  Master dispatcher
# ─────────────────────────────────────────────────────────────

async def extract_article(article: dict) -> dict:
    """Route to the right extraction strategy using modular extractors."""
    url = article["url"]
    platform = article.get("platform")
    
    extractor = registry.get_extractor_for_url(url, platform=platform)
    if not extractor:
        # Should not happen as 'web' is default in registry
        return {"extraction_status": "failed", "_extractor": "none"}

    logger.debug("Routing %s to %s", url, extractor.__class__.__name__)
    result = await extractor.extract(url)
    
    # Vision Fallback Logic
    # If extraction is partial/failed for hard platforms, try Vision
    if result.get("extraction_status") != "done" and platform in ("twitter", "x", "linkedin"):
        logger.info("Direct extraction failed/partial for %s, trying Vision fallback", url)
        vision_extractor = registry.get_extractor_for_url(url, platform="vision")
        if vision_extractor:
            vision_result = await vision_extractor.extract(url)
            if vision_result.get("extraction_status") == "done":
                # Vision successfully captured the content
                return vision_result

    return result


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
    logger.info("Intake Agent loop started (Modular Version)")
    while True:
        try:
            await run_once()
        except Exception as e:
            logger.error("Intake loop error: %s", e, exc_info=True)
        await asyncio.sleep(interval_seconds)
