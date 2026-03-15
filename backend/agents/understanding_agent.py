"""
agents/understanding_agent.py — Agent 2: Understanding Agent

Responsibilities:
  - Watches queue for items with stage='understand'
  - Sends article text to Ollama (Phi-3 Mini / Mistral)
  - Extracts: summary, tags, entities (people/tools/concepts/companies),
    difficulty, content_type
  - Updates article record
  - Enqueues 'graph' stage
  - Falls back to rule-based tagging if Ollama unavailable
"""

import asyncio
import json
import logging
import re

import httpx

from config import settings
from database import (
    complete_queue_item,
    db_log,
    fail_queue_item,
    get_article,
    get_db,
    pop_queue_item,
    update_article,
)
from utils.ollama_utils import ensure_model_pulled, is_ollama_online

logger = logging.getLogger("agent.understanding")

# Max chars to send to LLM (keeps cost/time reasonable)
MAX_TEXT_CHARS = 6000

OLLAMA_PROMPT_TEMPLATE = """You are a knowledge extraction assistant for a personal second brain system.
Given the article below, extract structured information and respond with ONLY a valid JSON object.

Article title: {title}
Article text:
{text}

Respond with ONLY this JSON (no markdown, no explanation, no preamble):
{{
  "title": "A punchy, descriptive title for this content (keep existing if good)",
  "summary": "2-3 sentences explaining what this is about and why it matters",
  "tags": ["tag1", "tag2", "tag3"],
  "entities": {{
    "people": ["Name1", "Name2"],
    "tools": ["Tool1", "Tool2"],
    "concepts": ["Concept1", "Concept2"],
    "companies": ["Company1", "Company2"]
  }},
  "difficulty": "beginner",
  "content_type": "article"
}}

Rules:
- title: Generate a descriptive title if the current one is "(no title)", generic, or missing context (e.g. "YouTube Video" -> "How to build a Second Brain").
- tags: 3-7 lowercase hyphenated tags
- entities: only real, specific names — not generic words
- summary: IF the article text says "No transcript available" or "Extraction failed" and the title is generic, your summary MUST be "Content could not be fully extracted. Preserving URL for manual review."
- content_type: one of article / tutorial / opinion / research / news / video / thread / paper
- IMPORTANT: DO NOT hallucinate. If the text is very sparse, be honest in the summary.
"""


# ─────────────────────────────────────────────────────────────
#  Ollama call
# ─────────────────────────────────────────────────────────────

async def call_ollama(prompt: str) -> str | None:
    """Call Ollama generate API. Returns raw text response."""
    try:
        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(
                f"{settings.OLLAMA_BASE_URL}/api/generate",
                json={
                    "model": settings.OLLAMA_MODEL,
                    "prompt": prompt,
                    "format": "json",
                    "stream": False,
                    "options": {
                        "temperature": 0.1,  # Low temp for consistent JSON
                        "num_predict": 800,
                    },
                },
            )
            if resp.status_code == 200:
                data = resp.json()
                return data.get("response", "")
    except httpx.ConnectError:
        logger.warning("Ollama not available at %s", settings.OLLAMA_BASE_URL)
    except Exception as e:
        logger.error("Ollama call failed: %s", e)
    return None


def parse_llm_response(raw: str) -> dict | None:
    """Parse JSON from LLM response, handling common formatting issues."""
    if not raw:
        return None
    # Strip markdown code fences if present
    raw = re.sub(r"```(?:json)?", "", raw).strip()
    # Find the first { ... } block
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        return None
    try:
        return json.loads(match.group())
    except json.JSONDecodeError as e:
        logger.debug("JSON parse failed: %s | raw: %s", e, raw[:200])
        return None


# ─────────────────────────────────────────────────────────────
#  Normalisation helpers
# ─────────────────────────────────────────────────────────────

def normalise_tags(tags: list) -> list[str]:
    """Lowercase, hyphenate, deduplicate, limit to 10."""
    seen = set()
    result = []
    for tag in tags:
        if not isinstance(tag, str):
            continue
        tag = re.sub(r"\s+", "-", tag.lower().strip())
        tag = re.sub(r"[^a-z0-9\-]", "", tag)
        if tag and tag not in seen:
            seen.add(tag)
            result.append(tag)
    return result[:10]


def normalise_entities(entities: dict) -> dict:
    """Clean entity lists — remove empties, deduplicate, title-case names."""
    result = {}
    for etype in ("people", "tools", "concepts", "companies"):
        raw = entities.get(etype, [])
        if not isinstance(raw, list):
            raw = []
        cleaned = list(dict.fromkeys(  # preserve order, deduplicate
            item.strip()
            for item in raw
            if isinstance(item, str) and len(item.strip()) > 1
        ))
        result[etype] = cleaned[:15]  # cap per type
    return result


# ─────────────────────────────────────────────────────────────
#  Rule-based fallback tagger (no Ollama needed)
# ─────────────────────────────────────────────────────────────

KEYWORD_TAGS = {
    "machine-learning": ["machine learning", "ml model", "neural network", "deep learning"],
    "llm": ["large language model", "llm", "gpt", "claude", "gemini", "llama"],
    "rag": ["retrieval augmented", "rag pipeline", "vector search", "embedding"],
    "python": ["python", "django", "fastapi", "flask", "pandas", "numpy"],
    "javascript": ["javascript", "typescript", "react", "vue", "node.js", "nextjs"],
    "startup": ["startup", "founder", "fundraising", "venture capital", "seed round"],
    "productivity": ["productivity", "time management", "habits", "workflow", "notion"],
    "design": ["ui design", "ux design", "figma", "user interface", "design system"],
    "cloud": ["aws", "gcp", "azure", "kubernetes", "docker", "devops"],
    "data": ["data engineering", "data pipeline", "spark", "dbt", "analytics"],
}


def rule_based_tags(text: str) -> list[str]:
    """Simple keyword-based tagging as Ollama fallback."""
    text_lower = text.lower()
    tags = []
    for tag, keywords in KEYWORD_TAGS.items():
        if any(kw in text_lower for kw in keywords):
            tags.append(tag)
    return tags[:7]


# ─────────────────────────────────────────────────────────────
#  Main understanding logic
# ─────────────────────────────────────────────────────────────

async def understand_article(article: dict) -> dict:
    """
    Run LLM understanding on an article.
    Returns dict of fields to update.
    """
    # Guard: Ensure Ollama is online
    if not await is_ollama_online():
        logger.info("Ollama offline, falling back to keywords for #%d", article["id"])
        # Same fallback logic as below
        text = article.get("clean_text", "")
        tags = rule_based_tags(text)
        return {
            "tags": json.dumps(tags),
            "ai_status": "fallback",
            "_entities": {},
        }

    await ensure_model_pulled(settings.OLLAMA_MODEL)
    text = article.get("clean_text", "")
    title = article.get("title", "")

    if not text:
        return {"ai_status": "skipped"}

    # Truncate to keep LLM fast and focused
    truncated = text[:MAX_TEXT_CHARS]

    prompt = OLLAMA_PROMPT_TEMPLATE.format(
        title=title or "(no title)",
        text=truncated,
    )

    raw_response = await call_ollama(prompt)

    if raw_response:
        parsed = parse_llm_response(raw_response)

        # Retry once if parse failed
        if not parsed:
            logger.info("First parse failed, retrying with explicit JSON instruction")
            retry_prompt = prompt + "\n\nIMPORTANT: Output ONLY the JSON object, nothing else."
            raw_response = await call_ollama(retry_prompt)
            parsed = parse_llm_response(raw_response) if raw_response else None

        if parsed:
            tags = normalise_tags(parsed.get("tags", []))
            entities = normalise_entities(parsed.get("entities", {}))

            # Title Enrichment Logic
            ai_title = parsed.get("title", "").strip()
            final_title = title

            # If current title is empty, "(no title)", or look like a generic placeholder
            generic_titles = (
                "(no title)", "twitter post", "linkedin post", "untethered node",
                "sign up | linkedin", "login | linkedin", "linkedin", "x.com", "youtube"
            )
            is_generic = not title or title.lower().strip() in generic_titles
            if is_generic and ai_title and ai_title.lower() not in generic_titles and ai_title not in ("Unknown", ""):
                logger.info("Enriching generic title '%s' -> '%s'", title, ai_title)
                final_title = ai_title

            return {
                "title": final_title,
                "summary": parsed.get("summary", "")[:1000],
                "tags": json.dumps(tags),
                "difficulty": parsed.get("difficulty", "intermediate"),
                "content_type": parsed.get("content_type", article.get("content_type", "article")),
                "ai_status": "done",
                "_entities": entities,   # handled separately by graph agent
            }

    # Ollama unavailable or failed — use rule-based fallback
    logger.info("Falling back to rule-based tagging for #%d", article["id"])
    tags = rule_based_tags(text)
    return {
        "tags": json.dumps(tags),
        "ai_status": "fallback",
        "_entities": {},
    }


# ─────────────────────────────────────────────────────────────
#  Agent loop
# ─────────────────────────────────────────────────────────────

async def run_once():
    """Process one item from the understanding queue."""
    item = pop_queue_item("understand")
    if not item:
        return

    queue_id = item["id"]
    article_id = item["article_id"]

    article = get_article(article_id)
    if not article:
        fail_queue_item(queue_id, "Article not found")
        return

    logger.info("Understanding article #%d", article_id)

    try:
        result = await understand_article(article)

        # Separate entities from article fields
        entities = result.pop("_entities", {})

        # Update article
        update_article(article_id, result)

        # Pass entities via DB log for graph agent to pick up
        # (The graph agent reads article_entities table, populated here)
        if entities:
            _store_entities_for_graph(article_id, entities)

        complete_queue_item(queue_id, next_stage="embed", article_id=article_id)

        db_log("INFO", "agent.understanding", f"Understood article #{article_id}", {
            "ai_status": result.get("ai_status"),
            "tags": result.get("tags"),
        })
        logger.info("✓ Understood #%d (status=%s)", article_id, result.get("ai_status"))

    except Exception as e:
        logger.error("Understanding error for #%d: %s", article_id, e, exc_info=True)
        fail_queue_item(queue_id, str(e))


def _store_entities_for_graph(article_id: int, entities: dict):
    """Upsert entities into DB and create article_entity links."""
    with get_db() as conn:
        for etype, names in entities.items():
            for name in names:
                if not name:
                    continue
                # Upsert entity
                conn.execute(
                    """INSERT INTO entities (name, type, count)
                       VALUES (?, ?, 1)
                       ON CONFLICT(name, type) DO UPDATE SET
                         count = count + 1,
                         updated_at = CURRENT_TIMESTAMP""",
                    (name, etype)
                )
                entity_row = conn.execute(
                    "SELECT id FROM entities WHERE name=? AND type=?", (name, etype)
                ).fetchone()
                if entity_row:
                    conn.execute(
                        "INSERT OR IGNORE INTO article_entities (article_id, entity_id) VALUES (?,?)",
                        (article_id, entity_row["id"])
                    )


async def run_loop(interval_seconds: int = 30):
    """Continuously process the understanding queue."""
    logger.info("Understanding Agent started (interval=%ds)", interval_seconds)
    while True:
        try:
            await run_once()
        except Exception as e:
            logger.error("Understanding agent loop error: %s", e, exc_info=True)
        await asyncio.sleep(interval_seconds)
