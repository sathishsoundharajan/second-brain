import logging
import numpy as np
from sklearn.cluster import KMeans
from typing import List, Dict, Any
import httpx
import json

from backend.database import get_db, get_all_embeddings
from backend.config import settings

logger = logging.getLogger(__name__)

async def run_clustering(n_clusters: int = 5):
    """
    Groups articles into thematic clusters based on their embeddings.
    """
    logger.info("Starting thematic clustering process...")
    
    # 1. Fetch all embeddings
    embeddings_data = get_all_embeddings(model=settings.OLLAMA_EMBED_MODEL)
    if len(embeddings_data) < n_clusters:
        logger.warning(f"Not enough articles to form {n_clusters} clusters (Total: {len(embeddings_data)})")
        return
    
    article_ids = [d['article_id'] for d in embeddings_data]
    matrix = np.array([d['vector'] for d in embeddings_data])
    
    # 2. Perform K-Means clustering
    kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init='auto')
    cluster_labels = kmeans.fit_predict(matrix)
    
    # 3. Save cluster assignments
    with get_db() as conn:
        for article_id, label in zip(article_ids, cluster_labels):
            conn.execute(
                "UPDATE articles SET cluster_id = ? WHERE id = ?",
                (int(label), article_id)
            )
    
    logger.info(f"Successfully clustered {len(article_ids)} articles into {n_clusters} groups.")
    
    # 4. Generate Thematic Labels using LLM
    await generate_thematic_labels(n_clusters)

async def generate_thematic_labels(n_clusters: int):
    """
    Asks the LLM to provide a human-readable name for each cluster.
    """
    for cluster_id in range(n_clusters):
        # Fetch top article titles in this cluster
        with get_db() as conn:
            rows = conn.execute(
                "SELECT title FROM articles WHERE cluster_id = ? LIMIT 10",
                (cluster_id,)
            ).fetchall()
            titles = [r['title'] for r in rows if r['title']]
            
        if not titles:
            continue
            
        # Construct prompt for LLM
        prompt = f"""
        I have a cluster of articles with the following titles:
        {json.dumps(titles, indent=2)}
        
        Provide a concise, catchy, 2-3 word thematic label for this group of articles. 
        Example: "Quantum Physics Research" or "Daily Productivity Hacks".
        Return ONLY the label, no extra text.
        """
        
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    f"{settings.OLLAMA_BASE_URL}/api/generate",
                    json={
                        "model": settings.OLLAMA_MODEL,
                        "prompt": prompt,
                        "stream": False
                    }
                )
                if resp.status_code == 200:
                    label = resp.json().get('response', '').strip().replace('"', '')
                    logger.info(f"Generated label for Cluster {cluster_id}: {label}")
                    
                    with get_db() as conn:
                        conn.execute(
                            "UPDATE articles SET thematic_label = ? WHERE cluster_id = ?",
                            (label, cluster_id)
                        )
        except Exception as e:
            logger.error(f"Failed to generate label for cluster {cluster_id}: {e}")

if __name__ == "__main__":
    # For testing
    import asyncio
    asyncio.run(run_clustering())
