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

def build_graph_json(min_weight: int = 1, limit_nodes: int = 300, tag: Optional[str] = None, platform: Optional[str] = None) -> dict:
    """
    Build D3-compatible graph JSON from the database.
    Filters to top nodes, optionally scoped by tag or platform.
    """
    with get_db() as conn:
        # Base query for entities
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
        
        nodes_rows = conn.execute(query, params).fetchall()

        if not nodes_rows:
            return {"nodes": [], "links": []}

        node_ids = {row["id"] for row in nodes_rows}

        # Edges between those nodes above min_weight
        edges_rows = conn.execute(
            """SELECT entity_a, entity_b, weight FROM entity_cooccurrence
               WHERE weight >= ? AND entity_a IN ({ids}) AND entity_b IN ({ids})
               ORDER BY weight DESC""".format(ids=",".join("?" * len(node_ids))),
            [min_weight] + list(node_ids) + list(node_ids)
        ).fetchall()

    # Assign group by type
    TYPE_GROUP = {"concept": 1, "tool": 2, "person": 3, "company": 4, "topic": 5}
    nodes = [
        {
            "id": row["id"],
            "name": row["name"],
            "type": row["type"],
            "count": row["count"],
            "group": TYPE_GROUP.get(row["type"], 1),
        }
        for row in nodes_rows
    ]
    links = [
        {
            "source": row["entity_a"],
            "target": row["entity_b"],
            "weight": row["weight"],
            "value": row["weight"],  # D3 uses 'value' for link strength
        }
        for row in edges_rows
    ]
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

    graph_data = build_graph_json(min_weight=2)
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
