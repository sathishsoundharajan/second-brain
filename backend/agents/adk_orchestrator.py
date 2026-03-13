"""
agents/adk_orchestrator.py — Google ADK Agent Orchestration (100% Local)

Uses Google ADK for agent structure + tool definitions.
LLM backend = Ollama (phi3:mini running locally) — zero cloud, zero cost.

ADK is used here purely as an orchestration framework:
  - Defines agents with typed tools
  - Manages sequential pipeline between agents
  - Handles tool call routing and error recovery

NO Gemini, NO OpenAI, NO external API calls for inference.
Ollama at localhost:11434 is the ONLY LLM used.

Agent Pipeline:
  OrchestratorAgent (SequentialAgent)
    ├── IntakeAgent       — extract article text
    ├── UnderstandingAgent — Ollama enrichment (summary, tags, entities)
    ├── GraphAgent         — update knowledge graph edges
    └── (ResurfacingAgent runs on cron schedule separately)
"""

import asyncio
import json
import logging
from typing import Optional

from config import settings

logger = logging.getLogger("adk.orchestrator")

# ── ADK availability check ────────────────────────────────────
try:
    from google.adk.agents import Agent, SequentialAgent
    from google.adk.tools import FunctionTool
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService
    from google.adk.models.lite_llm import LiteLlm
    ADK_AVAILABLE = True
except ImportError:
    ADK_AVAILABLE = False
    logger.warning(
        "google-adk not installed — falling back to direct agent calls. "
        "Install with: pip install google-adk"
    )


# ─────────────────────────────────────────────────────────────
#  LOCAL OLLAMA MODEL WRAPPER for ADK
#
#  ADK supports LiteLLM as a model backend.
#  LiteLLM speaks to Ollama via OpenAI-compatible endpoint.
#  This means ADK agent reasoning runs on phi3:mini locally —
#  no Gemini, no internet required.
# ─────────────────────────────────────────────────────────────

def get_local_model():
    """
    Returns an ADK-compatible model pointing at local Ollama.
    LiteLLM bridges ADK ↔ Ollama's OpenAI-compatible API.
    """
    if not ADK_AVAILABLE:
        return None
    # LiteLLM format: "ollama/model_name"
    # Points to Ollama's OpenAI-compatible endpoint at localhost:11434
    return LiteLlm(
        model=f"ollama/{settings.OLLAMA_MODEL}",
        api_base=f"{settings.OLLAMA_BASE_URL}/v1",
    )


# ─────────────────────────────────────────────────────────────
#  AGENT TOOLS — plain async functions, ADK wraps them
# ─────────────────────────────────────────────────────────────

async def tool_fetch_queue_item(stage: str) -> dict:
    """
    Fetch the next pending queue item for a given pipeline stage.
    Returns article dict, or {"empty": true} when queue is clear.
    stage: one of 'extract' | 'understand' | 'graph'
    """
    from database import pop_queue_item, fail_queue_item, get_article
    item = pop_queue_item(stage)
    if not item:
        return {"empty": True}
    article = get_article(item["article_id"])
    if not article:
        fail_queue_item(item["id"], "Article record missing from DB")
        return {"empty": True}
    return {
        "queue_id": item["id"],
        "article_id": item["article_id"],
        "url": article.get("url", ""),
        "platform": article.get("platform", "blog"),
        "source": article.get("source", "telegram"),
        "has_text": bool(article.get("clean_text")),
        "attempts": item.get("attempts", 0),
    }


async def tool_extract_content(article_id: int) -> dict:
    """
    Extract full text content from the article URL.
    Uses trafilatura (web), youtube_transcript_api (video),
    or GitHub raw API (repos). Returns extracted fields.
    """
    from database import get_article
    from agents.intake_agent import extract_article
    article = get_article(article_id)
    if not article:
        return {"error": "Article not found"}
    try:
        result = await extract_article(article)
        if result and result.get("clean_text"):
            return {
                "success": True,
                "word_count": result.get("word_count", 0),
                "extractor": result.get("_extractor", "unknown"),
                "has_title": bool(result.get("title")),
                "fields": {k: v for k, v in result.items() if not k.startswith("_") and v is not None},
            }
        return {"success": False, "error": "No content extracted after all strategies"}
    except Exception as e:
        return {"success": False, "error": str(e)}


async def tool_run_ollama_understanding(article_id: int) -> dict:
    """
    Run Ollama (phi3:mini) on article text to produce:
    summary, tags (3-7), entities (people/tools/concepts/companies),
    difficulty, content_type.
    Falls back to rule-based tagging if Ollama is offline.
    Returns enrichment dict.
    """
    from database import get_article
    from agents.understanding_agent import understand_article
    article = get_article(article_id)
    if not article:
        return {"error": "Article not found"}
    try:
        result = await understand_article(article)
        entities = result.pop("_entities", {})
        return {
            "success": True,
            "ai_status": result.get("ai_status", "done"),
            "has_summary": bool(result.get("summary")),
            "tag_count": len(json.loads(result.get("tags", "[]"))),
            "entity_count": sum(len(v) for v in entities.values()),
            "fields": result,
            "entities": entities,
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


async def tool_run_ollama_embedding(article_id: int) -> dict:
    """
    Generate vector embeddings for the article text using Ollama.
    This enables semantic search and RAG capabilities.
    """
    from agents.embedding_agent import embed_article
    from database import get_article
    article = get_article(article_id)
    if not article:
        return {"error": "Article not found"}
    try:
        vector = await embed_article(article)
        return {
            "success": True,
            "embedded": bool(vector),
            "model": settings.OLLAMA_EMBED_MODEL,
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


async def tool_save_extracted_fields(article_id: int, fields: dict) -> dict:
    """
    Persist extracted or enriched fields to the article DB record.
    Automatically strips internal _ prefixed keys.
    """
    from database import update_article
    try:
        clean = {k: v for k, v in fields.items() if not k.startswith("_") and v is not None}
        update_article(article_id, clean)
        return {"saved": True, "field_count": len(clean)}
    except Exception as e:
        return {"saved": False, "error": str(e)}


async def tool_save_entities_to_graph(article_id: int, entities: dict) -> dict:
    """
    Upsert entities (people, tools, concepts, companies) into the
    knowledge graph DB and link them to this article.
    entity dict format: {"people": [...], "tools": [...], "concepts": [...], "companies": [...]}
    """
    from agents.understanding_agent import _store_entities_for_graph
    try:
        _store_entities_for_graph(article_id, entities)
        total = sum(len(v) for v in entities.values() if isinstance(v, list))
        return {"saved": True, "total_entities": total}
    except Exception as e:
        return {"saved": False, "error": str(e)}


async def tool_update_cooccurrence(article_id: int) -> dict:
    """
    Update entity co-occurrence weights for this article.
    When two entities appear in the same article, their edge weight increases.
    This is how the knowledge graph builds strength over time.
    """
    from agents.graph_agent import update_cooccurrence
    try:
        update_cooccurrence(article_id)
        return {"updated": True}
    except Exception as e:
        return {"updated": False, "error": str(e)}


async def tool_advance_pipeline(queue_id: int, article_id: int,
                                 next_stage: Optional[str] = None) -> dict:
    """
    Mark current queue item as done. If next_stage provided,
    enqueue article for the next processing stage.
    Stages: 'extract' → 'understand' → 'embed' → 'graph' → (done)
    """
    from database import complete_queue_item
    try:
        complete_queue_item(queue_id, next_stage=next_stage, article_id=article_id)
        return {"advanced": True, "next_stage": next_stage or "complete"}
    except Exception as e:
        return {"advanced": False, "error": str(e)}


async def tool_fail_item(queue_id: int, error_message: str) -> dict:
    """Mark a queue item as failed with an error message for observability."""
    from database import fail_queue_item
    fail_queue_item(queue_id, error_message)
    return {"failed": True, "error": error_message}


async def tool_notify_telegram(article_id: int) -> dict:
    """
    Send processed article summary back to user's Telegram chat.
    Only fires if article was captured via Telegram (has chat_id).
    """
    from database import get_article
    article = get_article(article_id)
    if not article or not article.get("telegram_chat_id"):
        return {"sent": False, "reason": "not_telegram_source"}
    if not article.get("summary"):
        return {"sent": False, "reason": "no_summary_yet"}

    title = (article.get("title") or article.get("url", ""))[:80]
    summary = article.get("summary", "")
    tags_raw = article.get("tags", "[]")
    try:
        tags = json.loads(tags_raw) if isinstance(tags_raw, str) else tags_raw
        tag_str = "  ".join(f"#{t}" for t in tags[:4])
    except Exception:
        tag_str = ""

    text = f"✅ *Processed*\n*{title}*\n\n{summary}\n\n{tag_str}"

    from collectors.telegram_collector import send_notification
    sent = await send_notification(
        chat_id=article["telegram_chat_id"],
        text=text,
        parse_mode="Markdown"
    )
    return {"sent": sent}


# ─────────────────────────────────────────────────────────────
#  ADK AGENT DEFINITIONS  (all using local Ollama via LiteLLM)
# ─────────────────────────────────────────────────────────────

def build_intake_agent() -> "Agent":
    return Agent(
        name="IntakeAgent",
        model=get_local_model(),   # ← phi3:mini on Ollama, 100% local
        description="Extracts full article text from URLs using trafilatura, youtube_transcript_api, or GitHub raw API.",
        instruction="""
You are the Intake Agent in Second Brain, a local personal knowledge aggregator.

Each time you run, process exactly ONE item from the extraction queue:

1. Call tool_fetch_queue_item(stage='extract')
2. If result has empty=True → stop, nothing to do.
3. Call tool_extract_content(article_id=<id>)
4. If extraction succeeded (success=True):
   - Call tool_save_extracted_fields(article_id, fields=result['fields'])
     Include extraction_status='done' in the fields.
   - Call tool_advance_pipeline(queue_id, article_id, next_stage='understand')
5. If extraction failed (success=False):
   - Call tool_fail_item(queue_id, error_message=result['error'])

Process one item. Be precise with arguments. Do not invent data.
""",
        tools=[
            FunctionTool(tool_fetch_queue_item),
            FunctionTool(tool_extract_content),
            FunctionTool(tool_save_extracted_fields),
            FunctionTool(tool_advance_pipeline),
            FunctionTool(tool_fail_item),
        ],
    )


def build_understanding_agent() -> "Agent":
    return Agent(
        name="UnderstandingAgent",
        model=get_local_model(),   # ← phi3:mini on Ollama, 100% local
        description="Enriches articles with Ollama (phi3:mini): summary, tags, entities, difficulty.",
        instruction="""
You are the Understanding Agent in Second Brain.

Each run, enrich ONE article from the understanding queue:

1. Call tool_fetch_queue_item(stage='understand')
2. If empty=True → stop.
3. Call tool_run_ollama_understanding(article_id=<id>)
4. From the result:
   a. Call tool_save_extracted_fields(article_id, fields=result['fields'])
   b. If result['entities'] is non-empty:
      Call tool_save_entities_to_graph(article_id, entities=result['entities'])
5. Call tool_advance_pipeline(queue_id, article_id, next_stage='embed')
6. If article source is 'telegram':
   Call tool_notify_telegram(article_id) to send summary back to user.
7. If LLM failed (success=False): still advance pipeline, set ai_status='failed'.

One item per run. Never skip the pipeline advance step.
""",
        tools=[
            FunctionTool(tool_fetch_queue_item),
            FunctionTool(tool_run_ollama_understanding),
            FunctionTool(tool_save_extracted_fields),
            FunctionTool(tool_save_entities_to_graph),
            FunctionTool(tool_advance_pipeline),
            FunctionTool(tool_fail_item),
            FunctionTool(tool_notify_telegram),
        ],
    )


def build_embedding_agent() -> "Agent":
    return Agent(
        name="EmbeddingAgent",
        model=get_local_model(),
        description="Generates vector embeddings for articles to enable semantic search.",
        instruction="""
You are the Embedding Agent in Second Brain.

Each run, vectorize ONE article:

1. Call tool_fetch_queue_item(stage='embed')
2. If empty=True → stop.
3. Call tool_run_ollama_embedding(article_id=<id>)
4. Call tool_advance_pipeline(queue_id, article_id, next_stage='graph')

One item per run. Important for semantic brain capabilities.
""",
        tools=[
            FunctionTool(tool_fetch_queue_item),
            FunctionTool(tool_run_ollama_embedding),
            FunctionTool(tool_advance_pipeline),
            FunctionTool(tool_fail_item),
        ],
    )


def build_graph_agent() -> "Agent":
    return Agent(
        name="GraphAgent",
        model=get_local_model(),   # ← phi3:mini on Ollama, 100% local
        description="Updates knowledge graph co-occurrence edges for newly processed articles.",
        instruction="""
You are the Graph Agent in Second Brain.

Each run, update the knowledge graph for ONE article:

1. Call tool_fetch_queue_item(stage='graph')
2. If empty=True → stop.
3. Call tool_update_cooccurrence(article_id=<id>)
4. Call tool_advance_pipeline(queue_id, article_id) — no next_stage, pipeline complete.

This is a fast DB-only operation. One item per run.
""",
        tools=[
            FunctionTool(tool_fetch_queue_item),
            FunctionTool(tool_update_cooccurrence),
            FunctionTool(tool_advance_pipeline),
            FunctionTool(tool_fail_item),
        ],
    )


def build_orchestrator() -> "SequentialAgent":
    """Root orchestrator — runs all three agents in sequence per pipeline tick."""
    return SequentialAgent(
        name="SecondBrainOrchestrator",
        description=(
            "Orchestrates the Second Brain processing pipeline: "
            "intake (extract) → understanding (Ollama) → graph (co-occurrence)."
        ),
        sub_agents=[
            build_intake_agent(),
            build_understanding_agent(),
            build_embedding_agent(),
            build_graph_agent(),
        ],
    )


# ─────────────────────────────────────────────────────────────
#  PIPELINE RUNNER — called by APScheduler every 20 seconds
# ─────────────────────────────────────────────────────────────

class ADKPipelineRunner:
    """
    Wraps the ADK SequentialAgent orchestrator.
    Falls back to direct agent calls if ADK or Ollama is unavailable.
    """

    def __init__(self):
        self._runner: Optional["Runner"] = None
        self._session_service = None
        self.app_name = "second_brain"
        self.user_id = "local"

    def _build_runner(self) -> bool:
        if not ADK_AVAILABLE:
            return False
        try:
            self._session_service = InMemorySessionService()
            self._runner = Runner(
                agent=build_orchestrator(),
                app_name=self.app_name,
                session_service=self._session_service,
            )
            logger.info(
                "ADK runner ready — model: ollama/%s @ %s",
                settings.OLLAMA_MODEL, settings.OLLAMA_BASE_URL
            )
            return True
        except Exception as e:
            logger.warning("ADK runner build failed: %s — using fallback", e)
            return False

    async def run_pipeline(self):
        """One full pipeline tick. Called by scheduler every 20s."""

        # Build runner lazily on first call
        if self._runner is None:
            if not self._build_runner():
                await self._direct_fallback()
                return

        try:
            from google.adk.sessions import InMemorySessionService
            from google.genai import types as genai_types

            session = await self._session_service.create_session(
                app_name=self.app_name,
                user_id=self.user_id,
            )
            message = genai_types.Content(
                role="user",
                parts=[genai_types.Part(text="Process next items in the queue.")],
            )
            async for event in self._runner.run_async(
                user_id=self.user_id,
                session_id=session.id,
                new_message=message,
            ):
                if event.is_final_response():
                    logger.debug("ADK tick complete")

        except Exception as e:
            logger.warning("ADK pipeline error: %s — using direct fallback", e)
            await self._direct_fallback()

    async def _direct_fallback(self):
        """
        Direct agent execution — bypasses ADK framework entirely.
        Identical logic to ADK path but called directly.
        Works even if google-adk is not installed.
        """
        from agents.intake_agent import run_once as intake_once
        from agents.understanding_agent import run_once as understanding_once
        from agents.embedding_agent import run_once as embedding_once
        from agents.graph_agent import run_once as graph_once
        await intake_once()
        await understanding_once()
        await embedding_once()
        await graph_once()


# Singleton — imported by scheduler.py
pipeline_runner = ADKPipelineRunner()
