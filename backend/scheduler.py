"""
scheduler.py — APScheduler configuration.

Agent pipeline now driven by Google ADK OrchestratorAgent.
Collectors and digest remain as direct scheduled coroutines.
"""

import logging
import os
import shutil
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

import config
import database
from agents.adk_orchestrator import pipeline_runner
from agents.clustering_agent import run_clustering
from agents.graph_agent import run_nightly_analysis
from agents.resurfacing_agent import send_morning_digest
from agents.synthesis_agent import run_synthesis
from collectors.rss_collector import run_collector as rss_collect
from collectors.youtube_collector import run_collector as youtube_collect

logger = logging.getLogger("scheduler")
scheduler = AsyncIOScheduler()


def setup_scheduler():
    """Register all jobs. Call once at startup."""

    # ── ADK Pipeline (replaces raw agent loops) ───────────────

    scheduler.add_job(
        pipeline_runner.run_pipeline,
        trigger=IntervalTrigger(seconds=20),
        id="adk_pipeline",
        name="Sequential Pipeline (intake → understand → embed → graph)",
        max_instances=1,
        coalesce=True,
    )

    # ── Collectors (run every N hours) ───────────────────────

    scheduler.add_job(
        youtube_collect,
        trigger=IntervalTrigger(hours=config.settings.COLLECT_INTERVAL_HOURS),
        id="youtube_collector",
        name="YouTube collector",
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(
        rss_collect,
        trigger=IntervalTrigger(
            hours=config.settings.COLLECT_INTERVAL_HOURS,
            start_date="2024-01-01 02:00:00",
        ),
        id="rss_collector",
        name="RSS/blog collector",
        max_instances=1,
        coalesce=True,
    )

    # ── Morning digest (Agent 4 — daily) ─────────────────────

    scheduler.add_job(
        send_morning_digest,
        trigger=CronTrigger(hour=config.settings.MORNING_DIGEST_HOUR, minute=0),
        id="morning_digest",
        name="Morning digest",
        max_instances=1,
        coalesce=True,
    )

    # ── Nightly & Recurring Intelligence ────────────────────

    # Analysis every 4 hours to keep Insights fresh
    scheduler.add_job(
        run_nightly_analysis,
        trigger=IntervalTrigger(hours=4),
        id="graph_analysis_recurring",
        name="Recurring graph analysis",
        max_instances=1,
        coalesce=True,
    )

    # Clustering every 4 hours
    scheduler.add_job(
        run_clustering,
        trigger=IntervalTrigger(hours=4),
        id="clustering_recurring",
        name="Recurring thematic clustering",
        max_instances=1,
        coalesce=True,
    )

    scheduler.add_job(
        run_synthesis,
        trigger=CronTrigger(hour=3, minute=0),
        id="knowledge_synthesis_nightly",
        name="Nightly knowledge synthesis",
        max_instances=1,
        coalesce=True,
    )

    # ── Routine Maintenance ──────────────────────────────────

    # Recovery for stalled queue items
    scheduler.add_job(
        database.recover_stale_queue_items,
        trigger=IntervalTrigger(minutes=2),
        id="queue_recovery",
        name="Recover stale queue items",
        max_instances=1,
        coalesce=True,
    )

    # Daily DB Backup
    scheduler.add_job(
        backup_database,
        trigger=CronTrigger(hour=4, minute=0),
        id="db_backup",
        name="Daily database backup",
        max_instances=1,
        coalesce=True,
    )

    logger.info("Scheduler ready — %d jobs registered", len(scheduler.get_jobs()))
    return scheduler

async def backup_database():
    """Create a timestamped backup of the SQLite database and keep last 7."""
    db_path = config.settings.DATABASE_PATH
    backup_dir = os.path.join(os.path.dirname(db_path), "backups")
    os.makedirs(backup_dir, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = os.path.join(backup_dir, f"brain_{timestamp}.db")

    try:
        shutil.copy2(db_path, backup_path)
        logger.info(f"Database backup created: {backup_path}")

        # Cleanup old backups (keep last 7)
        backups = sorted([
            os.path.join(backup_dir, f)
            for f in os.listdir(backup_dir)
            if f.endswith(".db") and f.startswith("brain_")
        ])
        if len(backups) > 7:
            for old_backup in backups[:-7]:
                os.remove(old_backup)
                logger.debug(f"Removed old backup: {old_backup}")

    except Exception as e:
        logger.error(f"Database backup failed: {e}")
