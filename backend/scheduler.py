"""
scheduler.py — APScheduler configuration.

Agent pipeline now driven by Google ADK OrchestratorAgent.
Collectors and digest remain as direct scheduled coroutines.
"""

import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger

from config import settings

logger = logging.getLogger("scheduler")
scheduler = AsyncIOScheduler()


def setup_scheduler():
    """Register all jobs. Call once at startup."""

    # ── ADK Pipeline (replaces raw agent loops) ───────────────
    from agents.adk_orchestrator import pipeline_runner

    scheduler.add_job(
        pipeline_runner.run_pipeline,
        trigger=IntervalTrigger(seconds=60),
        id="adk_pipeline",
        name="ADK Orchestrator Pipeline (intake → understand → graph)",
        max_instances=1,
        coalesce=True,
    )

    # ── Collectors (run every N hours) ───────────────────────
    from collectors.youtube_collector import run_collector as youtube_collect
    from collectors.rss_collector import run_collector as rss_collect

    scheduler.add_job(
        youtube_collect,
        trigger=IntervalTrigger(hours=settings.COLLECT_INTERVAL_HOURS),
        id="youtube_collector",
        name="YouTube collector",
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(
        rss_collect,
        trigger=IntervalTrigger(
            hours=settings.COLLECT_INTERVAL_HOURS,
            start_date="2024-01-01 02:00:00",
        ),
        id="rss_collector",
        name="RSS/blog collector",
        max_instances=1,
        coalesce=True,
    )

    # ── Morning digest (Agent 4 — daily) ─────────────────────
    from agents.resurfacing_agent import send_morning_digest

    scheduler.add_job(
        send_morning_digest,
        trigger=CronTrigger(hour=settings.MORNING_DIGEST_HOUR, minute=0),
        id="morning_digest",
        name="Morning digest",
        max_instances=1,
        coalesce=True,
    )

    # ── Nightly graph analysis (NetworkX) ────────────────────
    from agents.graph_agent import run_nightly_analysis
    from agents.synthesis_agent import run_synthesis

    scheduler.add_job(
        run_nightly_analysis,
        trigger=CronTrigger(hour=2, minute=0),
        id="graph_analysis",
        name="Nightly NetworkX graph analysis",
        max_instances=1,
        coalesce=True,
    )

    scheduler.add_job(
        run_synthesis,
        trigger=CronTrigger(hour=3, minute=0),
        id="knowledge_synthesis",
        name="Nightly knowledge synthesis (clusters)",
        max_instances=1,
        coalesce=True,
    )

    logger.info("Scheduler ready — %d jobs registered", len(scheduler.get_jobs()))
    return scheduler
