"""
agents/graph_agent.py — Agent 3: Knowledge Graph Agent

Responsibilities:
  - Watches queue for stage='graph'
  - Builds entity co-occurrence weights from article_entities
  - Nightly NetworkX analysis: centrality, clusters, bridge nodes
  - Exposes graph data for D3 visualisation
"""

import asyncio
import json
import logging
from datetime import datetime
from typing import Optional

from database import (
    pop_queue_item, complete_queue_item, fail_queue_item,
    get_article, db_log, get_db
)

logger = logging.getLogger("agent.graph")


# ─────────────────────────────────────────────────────────────
#  Co-occurrence update
# ─────────────────────────────────────────────────────────────

def update_cooccurrence(article_id: int):
    """
    For all entity pairs in this article, increment their co-occurrence weight.
    Uses canonical ordering (entity_a < entity_b) to avoid duplicates.
    """
    with get_db() as conn:
        entity_ids = [
            row["entity_id"]
            for row in conn.execute(
                "SELECT entity_id FROM article_entities WHERE article_id=?",
                (article_id,)
            ).fetchall()
        ]

        # All unique pairs
        pairs = [
            (min(a, b), max(a, b))
            for i, a in enumerate(entity_ids)
            for b in entity_ids[i+1:]
            if a != b
        ]

        for entity_a, entity_b in pairs:
            conn.execute(
                """INSERT INTO entity_cooccurrence (entity_a, entity_b, weight)
                   VALUES (?, ?, 1)
                   ON CONFLICT(entity_a, entity_b) DO UPDATE SET
                     weight = weight + 1,
                     updated_at = CURRENT_TIMESTAMP""",
                (entity_a, entity_b)
            )


# ─────────────────────────────────────────────────────────────
#  Graph export for D3
# ─────────────────────────────────────────────────────────────

def build_graph_json(min_weight: int = 1, limit_nodes: int = 300, tag: Optional[str] = None, platform: Optional[str] = None, include_articles: bool = False) -> dict:
    """
    Build D3-compatible graph JSON from the database.
    Filters to top nodes, optionally scoped by tag or platform.
    If include_articles=True, it also returns article nodes linked to their entities.
    """
    with get_db() as conn:
        # 1. Fetch Entities
        query = """
            SELECT DISTINCT e.id, e.name, e.type, e.count 
            FROM entities e
        """
        params = []
        
        if tag or platform:
            query += """
                JOIN article_entities ae ON ae.entity_id = e.id
                JOIN articles a ON a.id = ae.article_id
            """
            conditions = []
            if tag:
                conditions.append("a.tags LIKE ?")
                params.append(f'%"{tag}"%')
            if platform:
                conditions.append("a.platform = ?")
                params.append(platform)
            query += " WHERE " + " AND ".join(conditions)

        query += " ORDER BY e.count DESC LIMIT ?"
        params.append(limit_nodes)
        
        entities_rows = conn.execute(query, params).fetchall()
        if not entities_rows and not include_articles:
            return {"nodes": [], "links": []}

        entity_ids = {row["id"] for row in entities_rows} if entities_rows else set()

        # 2. Fetch Entity-Entity links
        links = []
        if entity_ids:
            edges_rows = conn.execute(
                """SELECT entity_a, entity_b, weight FROM entity_cooccurrence
                WHERE weight >= ? AND entity_a IN ({ids}) AND entity_b IN ({ids})
                ORDER BY weight DESC""".format(ids=",".join("?" * len(entity_ids))),
                [min_weight] + list(entity_ids) + list(entity_ids)
            ).fetchall()
            
            for row in edges_rows:
                links.append({
                    "source": f"e_{row['entity_a']}",
                    "target": f"e_{row['entity_b']}",
                    "weight": row["weight"],
                    "value": row["weight"],
                    "type": "entity_link"
                })

        # 3. Fetch Articles (if requested)
        article_nodes = []
        article_links = []
        if include_articles:
            # Fetch recent articles or articles matching criteria
            a_query = "SELECT id, title, cluster_id, thematic_label FROM articles"
            a_params = []
            if tag or platform:
                # Reuse logic if needed, but for now just fetch recent ones for the graph
                pass
            a_query += " ORDER BY created_at DESC LIMIT 50"
            
            a_rows = conn.execute(a_query, a_params).fetchall()
            for r in a_rows:
                article_nodes.append({
                    "id": f"a_{r['id']}",
                    "name": r["title"] or "Untitled",
                    "type": "article",
                    "cluster_id": r["cluster_id"],
                    "thematic_label": r["thematic_label"],
                    "count": 5 # fixed size for articles
                })
                
                # Link article to its entities (top 5 entities only to avoid clutter)
                ae_rows = conn.execute(
                    "SELECT entity_id FROM article_entities WHERE article_id = ? LIMIT 5",
                    (r["id"],)
                ).fetchall()
                for ae in ae_rows:
                    if ae["entity_id"] in entity_ids:
                        article_links.append({
                            "source": f"a_{r['id']}",
                            "target": f"e_{ae['entity_id']}",
                            "weight": 2,
                            "value": 2,
                            "type": "article_entity_link"
                        })

        # 4. Format Nodes
        nodes = []
        for r in entities_rows:
            nodes.append({
                "id": f"e_{r['id']}",
                "name": r["name"],
                "type": r["type"],
                "count": r["count"],
                "group": 1
            })
        nodes.extend(article_nodes)
        links.extend(article_links)

    return {"nodes": nodes, "links": links}


# ─────────────────────────────────────────────────────────────
#  Nightly NetworkX analysis
# ─────────────────────────────────────────────────────────────

def run_nightly_analysis() -> dict:
    """
    Full graph analysis using NetworkX.
    Returns insights dict stored in DB for morning digest.
    """
    try:
        import networkx as nx
    except ImportError:
        logger.warning("NetworkX not installed — skipping graph analysis")
        return {}

    graph_data = build_graph_json(min_weight=1)
    if not graph_data["nodes"]:
        return {}

    G = nx.Graph()
    for node in graph_data["nodes"]:
        G.add_node(node["id"], name=node["name"], type=node["type"], count=node["count"])
    for link in graph_data["links"]:
        G.add_edge(link["source"], link["target"], weight=link["weight"])

    if len(G.nodes) < 3:
        return {}

    insights = {}

    # Most central concept (betweenness)
    try:
        bc = nx.betweenness_centrality(G, weight="weight", normalized=True)
        top_id = max(bc, key=bc.get)
        top_node = G.nodes[top_id]
        insights["most_central"] = {
            "name": top_node["name"],
            "type": top_node["type"],
            "score": round(bc[top_id], 3),
            "description": f"This {top_node['type']} is the most connected element in your database."
        }
    except Exception:
        pass

    # Fastest growing entities (by count this week)
    # Stored for digest — compare against last week's snapshot
    try:
        with get_db() as conn:
            recent = conn.execute(
                """SELECT e.name, e.type, COUNT(*) as recent_count
                   FROM article_entities ae
                   JOIN entities e ON e.id = ae.entity_id
                   JOIN articles a ON a.id = ae.article_id
                   WHERE a.created_at > datetime('now', '-7 days')
                   GROUP BY e.id ORDER BY recent_count DESC LIMIT 5"""
            ).fetchall()
            insights["trending_this_week"] = [
                {"name": r["name"], "type": r["type"], "count": r["recent_count"]}
                for r in recent
            ]
    except Exception:
        pass

    # Isolated nodes (potential knowledge gaps)
    try:
        isolated = [
            {"name": G.nodes[n]["name"], "type": G.nodes[n]["type"]}
            for n in nx.isolates(G)
        ][:10]
        insights["isolated_nodes"] = isolated
    except Exception:
        pass

    # Store insights
    db_log("INFO", "agent.graph", "Nightly analysis complete", insights)
    logger.info("Graph analysis complete: %s", json.dumps(insights, indent=2)[:500])
    return insights


# ─────────────────────────────────────────────────────────────
#  Agent loop
# ─────────────────────────────────────────────────────────────

async def run_once():
    """Process one graph queue item."""
    item = pop_queue_item("graph")
    if not item:
        return

    queue_id = item["id"]
    article_id = item["article_id"]

    try:
        update_cooccurrence(article_id)
        complete_queue_item(queue_id)
        logger.info("✓ Graph updated for article #%d", article_id)
    except Exception as e:
        logger.error("Graph agent error for #%d: %s", article_id, e, exc_info=True)
        fail_queue_item(queue_id, str(e))


async def run_loop(interval_seconds: int = 30):
    """Continuously process the graph queue."""
    logger.info("Graph Agent started (interval=%ds)", interval_seconds)
    while True:
        try:
            await run_once()
        except Exception as e:
            logger.error("Graph agent loop error: %s", e, exc_info=True)
        await asyncio.sleep(interval_seconds)
if __name__ == "__main__":
    import asyncio
    run_nightly_analysis()
