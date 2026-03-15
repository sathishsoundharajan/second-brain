"""
worker.py — Background worker process for Second Brain.
Handles collectors, agents, bot lifecycle, and periodic jobs.
Run this alongside main.py for a responsive architecture.
"""

import asyncio
import logging
import signal
import sys
from pathlib import Path

import config
import database
import scheduler
from collectors.telegram_collector import start_bot, stop_bot

# --- Logging ---
log_dir = Path(config.settings.DATABASE_PATH).parent
log_dir.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=getattr(logging, config.settings.LOG_LEVEL, logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(log_dir / "worker.log"),
    ],
)
logger = logging.getLogger("worker")

async def main_async():
    logger.info("=== Second Brain Worker Starting ===")

    # Verify config
    config.settings.validate()

    # Init DB (ensure tables exist)
    database.init_db()

    # Setup Scheduler
    scheduler.setup_scheduler()
    # AsyncIOScheduler picks up the running loop automatically when started inside a coroutine
    scheduler.scheduler.start()
    logger.info("Scheduler started")

    # Start Telegram Bot in background
    await start_bot()
    logger.info("Telegram bot processing active")

    # Signal handling for graceful shutdown
    loop = asyncio.get_running_loop()
    stop_event = asyncio.Event()

    def handle_signal(sig):
        logger.info(f"Received exit signal {sig.name}...")
        stop_event.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, lambda s=sig: handle_signal(s))

    # Keep alive until signal received
    try:
        await stop_event.wait()
    except asyncio.CancelledError:
        logger.info("Worker loop cancelled")

    # Graceful shutdown logic
    logger.info("=== Second Brain Worker Shutting Down ===")
    scheduler.scheduler.shutdown(wait=False)
    await stop_bot()

def main():
    try:
        asyncio.run(main_async())
    except KeyboardInterrupt:
        pass
    except Exception as e:
        logger.error(f"Worker fatal error: {e}", exc_info=True)
        sys.exit(1)
    finally:
        logger.info("Worker process terminated")

if __name__ == "__main__":
    main()
