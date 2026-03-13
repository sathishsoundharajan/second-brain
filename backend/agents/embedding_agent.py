import asyncio
import logging
import httpx
from typing import Optional, List
try:
    from backend.config import settings
    from backend.database import (
        pop_queue_item, complete_queue_item, fail_queue_item,
        get_article, save_embedding, db_log
    )
except ImportError:
    from config import settings
    from database import (
        pop_queue_item, complete_queue_item, fail_queue_item,
        get_article, save_embedding, db_log
    )

logger = logging.getLogger("agent.embedding")

async def embed_article(article: dict) -> Optional[List[float]]:
    """Generate embedding for article text using Ollama."""
    article_id = article["id"]
    text = article.get("clean_text") or article.get("title") or ""
    
    if not text:
        logger.warning("No text to embed for article #%d", article_id)
        return None

    # Limit text length to avoid context window issues (Ollama typically handles this but good to be safe)
    truncated_text = text[:8000]

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{settings.OLLAMA_BASE_URL}/api/embeddings",
                json={
                    "model": settings.OLLAMA_EMBED_MODEL,
                    "prompt": truncated_text
                }
            )
            response.raise_for_status()
            result = response.json()
            vector = result.get("embedding")
            
            if vector:
                save_embedding(article_id, vector, settings.OLLAMA_EMBED_MODEL)
                logger.info("✓ Embedded #%d using %s", article_id, settings.OLLAMA_EMBED_MODEL)
                return vector
            else:
                logger.error("No embedding returned from Ollama for #%d", article_id)
                return None
                
    except Exception as e:
        logger.error("Embedding error for #%d: %s", article_id, e)
        raise

async def run_once():
    """Process one embedding queue item."""
    item = pop_queue_item("embed")
    if not item:
        return

    queue_id = item["id"]
    article_id = item["article_id"]

    try:
        article = get_article(article_id)
        if not article:
            fail_queue_item(queue_id, "Article not found")
            return

        await embed_article(article)
        complete_queue_item(queue_id, next_stage="graph", article_id=article_id)
        
    except Exception as e:
        logger.error("Embedding agent error for #%d: %s", article_id, e)
        fail_queue_item(queue_id, str(e))

async def run_loop(interval_seconds: int = 30):
    """Continuously process the embedding queue."""
    logger.info("Embedding Agent started (interval=%ds)", interval_seconds)
    while True:
        try:
            await run_once()
        except Exception as e:
            logger.error("Embedding agent loop error: %s", e)
        await asyncio.sleep(interval_seconds)
