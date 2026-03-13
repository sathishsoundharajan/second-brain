import logging
import json
import httpx
from datetime import datetime
from typing import List, Dict, Any

try:
    from backend.database import get_db
    from backend.config import settings
except ImportError:
    from database import get_db
    from config import settings

logger = logging.getLogger(__name__)

async def run_synthesis():
    """
    Analyzes top clusters and generates synthesis notes that cross-link them.
    """
    logger.info("Starting knowledge synthesis process...")
    
    # 1. Fetch top clusters by size
    with get_db() as conn:
        clusters = conn.execute(
            """SELECT cluster_id, thematic_label, COUNT(*) as count 
               FROM articles 
               WHERE cluster_id IS NOT NULL 
               GROUP BY cluster_id 
               ORDER BY count DESC 
               LIMIT 5"""
        ).fetchall()
    
    if not clusters:
        logger.warning("No clusters found for synthesis.")
        return

    # 2. For each cluster, fetch a summary of its content
    cluster_contexts = []
    for cluster in clusters:
        cid = cluster['cluster_id']
        label = cluster['thematic_label']
        
        with get_db() as conn:
            # Fetch headlines and summaries for this cluster
            rows = conn.execute(
                "SELECT title, summary FROM articles WHERE cluster_id = ? LIMIT 15",
                (cid,)
            ).fetchall()
            
            content_summary = "\n".join([
                f"- {r['title']}: { (r['summary'] or '')[:200] }..." 
                for r in rows if r['title']
            ])
            
            cluster_contexts.append({
                "id": cid,
                "label": label,
                "context": content_summary
            })

    # 3. Generate Synthesis for each cluster (Internal Deep Dive)
    for ctx in cluster_contexts:
        await synthesize_cluster(ctx)

    # 4. Generate Cross-Cluster Synthesis (The "Grand Connector")
    if len(cluster_contexts) >= 2:
        await synthesize_cross_cluster(cluster_contexts)

async def synthesize_cluster(ctx: Dict[str, Any]):
    """Generates a deep-dive synthesis note for a single cluster."""
    prompt = f"""
    You are the "Knowledge Synthesizer" for a Second Brain.
    You are analyzing a thematic cluster labeled: "{ctx['label']}".
    
    Here is a summary of the articles in this cluster:
    {ctx['context']}
    
    TASK:
    Write a cohesive "Synthesis Note" (200-300 words) that:
    1. Summarizes the core knowledge in this cluster.
    2. Identifies 3 key "Actionable Insights" or "Core Truths".
    3. Suggests what a user should learn next based on this.
    
    Format as Markdown. Use a formal yet encouraging tone.
    """
    
    try:
        content = await call_llm(prompt)
        if content:
            save_synthesis_article(
                title=f"Synthesis: {ctx['label']}",
                summary=f"Automated deep-dive into the '{ctx['label']}' cluster.",
                content=content,
                cluster_id=ctx['id'],
                thematic_label=ctx['label']
            )
    except Exception as e:
        logger.error(f"Failed cluster synthesis for {ctx['label']}: {e}")

async def synthesize_cross_cluster(contexts: List[Dict[str, Any]]):
    """Generates a synthesis that connects multiple different clusters."""
    cluster_desc = "\n\n".join([f"CLUSTER: {c['label']}\n{c['context'][:500]}" for c in contexts])
    
    prompt = f"""
    You are the "Grand Architect" of a Knowledge Graph.
    You are looking at several distinct thematic clusters in a user's Second Brain:
    
    {cluster_desc}
    
    TASK:
    Discover the "Hidden Thread". 
    1. How do these seemingly different topics relate to each other?
    2. What is the "Higher Level" insight that emerges when you look at all of them at once?
    3. Generate a "Trans-Thematic Thesis" (300-400 words).
    
    Format as Markdown with a catchy title.
    """
    
    try:
        content = await call_llm(prompt)
        if content:
            save_synthesis_article(
                title=f"Executive Research Synthesis: {datetime.now().strftime('%Y-%m-%d')}",
                summary="A cross-cluster analysis identifying hidden connections between major themes.",
                content=content,
                cluster_id=-1, # -1 for global synthesis
                thematic_label="Grand Synthesis"
            )
    except Exception as e:
        logger.error(f"Failed cross-cluster synthesis: {e}")

async def call_llm(prompt: str) -> str:
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                f"{settings.OLLAMA_BASE_URL}/api/generate",
                json={
                    "model": settings.OLLAMA_MODEL,
                    "prompt": prompt,
                    "stream": False
                }
            )
            if resp.status_code == 200:
                return resp.json().get('response', '').strip()
    except Exception as e:
        logger.error(f"LLM Call failed: {e}")
    return ""

def save_synthesis_article(title: str, summary: str, content: str, cluster_id: int, thematic_label: str):
    url = f"synthesis://{cluster_id}/{datetime.now().timestamp()}"
    with get_db() as conn:
        conn.execute(
            """INSERT INTO articles (
                url, title, summary, clean_text, source, content_type, 
                cluster_id, thematic_label, ai_status, extraction_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (url, title, summary, content, "system", "synthesis", 
             cluster_id, thematic_label, "done", "done")
        )
    logger.info(f"Saved synthesis: {title}")

if __name__ == "__main__":
    import asyncio
    asyncio.run(run_synthesis())
