import logging
import numpy as np
import httpx
from typing import List, Dict, Any
from backend.database import get_db, get_connection
from backend.config import settings

logger = logging.getLogger(__name__)

async def get_tag_embedding(tag: str) -> List[float]:
    """Helper to get embedding for a single tag string."""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"{settings.OLLAMA_BASE_URL}/api/embeddings",
                json={
                    "model": settings.OLLAMA_EMBED_MODEL,
                    "prompt": tag
                }
            )
            if resp.status_code == 200:
                return resp.json().get('embedding', [])
    except Exception as e:
        logger.error(f"Failed to embed tag '{tag}': {e}")
    return []

async def optimize_tags():
    """
    Finds semantically similar tags and suggests merges.
    """
    logger.info("Starting tag optimization (semantic deduplication)...")
    
    with get_db() as conn:
        rows = conn.execute(
            "SELECT name FROM entities WHERE type IN ('concept', 'topic') ORDER BY count DESC"
        ).fetchall()
        tags = [r['name'] for r in rows]

    if len(tags) < 2:
        return []

    logger.info(f"Processing {len(tags)} unique tags for similarity...")
    
    tag_embeddings = {}
    for tag in tags:
        emb = await get_tag_embedding(tag)
        if emb:
            tag_embeddings[tag] = np.array(emb)

    potential_merges = []
    processed_tags = list(tag_embeddings.keys())
    
    # Calculate cosine similarity matrix
    for i in range(len(processed_tags)):
        for j in range(i + 1, len(processed_tags)):
            t1 = processed_tags[i]
            t2 = processed_tags[j]
            
            # Skip if they are already identical strings (lowercased)
            if t1.lower() == t2.lower():
                continue
                
            v1 = tag_embeddings[t1]
            v2 = tag_embeddings[t2]
            
            similarity = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2))
            
            if similarity > 0.88: # High threshold for tags
                logger.info(f"Found similar tags: '{t1}' and '{t2}' (sim: {similarity:.2f})")
                potential_merges.append({
                    "tag_a": t1,
                    "tag_b": t2,
                    "similarity": float(similarity)
                })

    # In a real system, we'd store these in a 'suggestions' table.
    # For now, we'll log them and return the list.
    return potential_merges

if __name__ == "__main__":
    import asyncio
    results = asyncio.run(optimize_tags())
    print(f"Discovered {len(results)} potential tag merges")
