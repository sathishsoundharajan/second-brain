"""
main.py — FastAPI application entry point.
Refactored to use modular routers for improved maintainability.
"""

import asyncio
import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Ensure backend and root are in sys.path
_path = Path(__file__).parent
if str(_path) not in sys.path:
    sys.path.append(str(_path))
if str(_path.parent) not in sys.path:
    sys.path.append(str(_path.parent))

try:
    from backend import config, database, scheduler, routers
    from backend.routers import articles, feeds, graph, system, chat, share
    settings = config.settings
    init_db = database.init_db
    setup_scheduler = scheduler.setup_scheduler
    scheduler = scheduler.scheduler
except ImportError:
    import config, database, scheduler, routers
    from routers import articles, feeds, graph, system, chat, share
    settings = config.settings
    init_db = database.init_db
    setup_scheduler = scheduler.setup_scheduler
    scheduler = scheduler.scheduler

# --- Logging ---
log_dir = Path(settings.DATABASE_PATH).parent
log_dir.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL, logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(log_dir / "secondbrain.log"),
    ],
)
logger = logging.getLogger("main")

# --- Lifespan ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown logic."""
    logger.info("=== Second Brain starting up ===")
    settings.validate()

    # Initialise DB
    init_db()
    logger.info("Database ready")

    # Start scheduler
    setup_scheduler()
    scheduler.start()
    logger.info("Scheduler started")

    # Start Telegram bot
    bot_task = None
    if settings.TELEGRAM_BOT_TOKEN:
        try:
            from collectors.telegram_collector import start_bot
            bot_task = asyncio.create_task(start_bot())
            logger.info("Telegram bot task created")
        except Exception as e:
            logger.error("Failed to start Telegram bot: %s", e)

    # Run collectors once on startup
    asyncio.create_task(_startup_collect())

    yield  # Server is live

    # Graceful shutdown
    logger.info("=== Second Brain shutting down ===")
    if bot_task:
        try:
            from collectors.telegram_collector import stop_bot
            await stop_bot()
        except Exception as e:
            logger.error("Error stopping bot: %s", e)
    scheduler.shutdown(wait=False)
    logger.info("Shutdown complete")


async def _startup_collect():
    """Run collectors once at startup to catch up on any missed items."""
    await asyncio.sleep(5)
    try:
        from collectors.rss_collector import run_collector as rss_collect
        await rss_collect()
    except Exception as e:
        logger.warning("Startup RSS collect failed: %s", e)


# --- App ---
app = FastAPI(
    title="Second Brain API",
    description="Personal Knowledge Aggregator",
    version="1.1.0",
    lifespan=lifespan,
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",   # Next.js frontend
        "http://localhost:3001",
        "chrome-extension://*",    # Browser extension
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

import time
from fastapi import Request

@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    duration = time.time() - start_time
    logger.info(
        "Req: %s %s | Status: %s | Time: %.3fs",
        request.method, request.url.path, response.status_code, duration
    )
    return response

# Include Routers
app.include_router(articles.router)
app.include_router(feeds.router)
app.include_router(graph.router)
app.include_router(system.router)
app.include_router(chat.router)
app.include_router(share.router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="127.0.0.1",
        port=settings.APP_PORT,
        reload=False,
        log_level=settings.LOG_LEVEL.lower(),
    )
