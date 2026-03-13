
import asyncio
import logging
from backend.database import get_db, get_connection
from backend.agents.embedding_agent import embed_article
from backend.config import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("backfill")

async def backfill():
    # 1. Get all articles not in embeddings table for the current model
    with get_db() as conn:
        rows = conn.execute("""
            SELECT a.id, a.title, a.clean_text 
            FROM articles a
            LEFT JOIN embeddings e ON a.id = e.article_id AND e.model = ?
            WHERE e.article_id IS NULL
        """, (settings.OLLAMA_EMBED_MODEL,)).fetchall()
        
    articles = [dict(r) for r in rows]
    logger.info(f"Found {len(articles)} articles needing embeddings for model {settings.OLLAMA_EMBED_MODEL}")
    
    for i, article in enumerate(articles):
        logger.info(f"[{i+1}/{len(articles)}] Embedding article #{article['id']}: {article['title']}")
        try:
            await embed_article(article)
        except Exception as e:
            logger.error(f"Failed to embed article #{article['id']}: {e}")
            
    logger.info("Backfill complete.")

if __name__ == "__main__":
    asyncio.run(backfill())
