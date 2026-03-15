import asyncio
import logging
from datetime import datetime
from typing import Any

import httpx

import config
from database import get_db
from utils.ollama_utils import ensure_model_pulled, is_ollama_online

settings = config.settings

logger = logging.getLogger(__name__)

async def run_synthesis():
    """
    Analyzes top clusters and generates synthesis notes that cross-link them.
    """
    # Guard: Ensure Ollama is online
    if not await is_ollama_online():
        logger.warning("Synthesis skipped: Ollama service is offline.")
        return

    await ensure_model_pulled(settings.OLLAMA_MODEL)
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

async def synthesize_cluster(ctx: dict[str, Any]):
    """Generates a deep-dive synthesis note for a single cluster."""
    prompt = f"""
    You are a Research Assistant for a user's Second Brain.
    Your goal is to summarize a group of articles categorized under the theme: "{ctx['label']}".
    
    SOURCE MATERIALS:
    {ctx['context']}
    
    INSTRUCTIONS:
    1. Write a grounded "Topic Review" (200-300 words).
    2. Do NOT use flowery or hyperbolic language (no "synapses", "neural fields", "intellectual frontiers").
    3. Identify 3 specific, actionable points mentioned in the sources.
    4. List the key source articles you used.
    
    Format as clean Markdown.
    """

    try:
        content = await call_llm(prompt)
        if content:
            save_synthesis_article(
                title=f"Review: {ctx['label']}",
                summary=f"Automated deep-dive into the '{ctx['label']}' cluster.",
                content=content,
                cluster_id=ctx['id'],
                thematic_label=ctx['label']
            )
    except Exception as e:
        logger.error(f"Failed cluster synthesis for {ctx['label']}: {e}")

async def synthesize_cross_cluster(contexts: list[dict[str, Any]]):
    """Generates a synthesis that connects multiple different clusters."""
    cluster_desc = "\n\n".join([f"CLUSTER: {c['label']}\n{c['context'][:500]}" for c in contexts])

    prompt = f"""
    You are a Knowledge Librarian. You are analyzing several distinct themes in a user's research database:
    
    {cluster_desc}
    
    TASK:
    1. Identify any practical overlap between these themes.
    2. Summarize the user's recent research focus areas.
    3. Write an "Overview" (300-400 words) that is strictly grounded in the content above.
    
    Avoid AI jargon. Be concise and functional.
    """

    try:
        content = await call_llm(prompt)
        if content:
            save_synthesis_article(
                title=f"Knowledge Overview: {datetime.now().strftime('%Y-%m-%d')}",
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
    asyncio.run(run_synthesis())
