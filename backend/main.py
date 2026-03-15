"""
main.py — FastAPI application entry point.
Refactored to use modular routers for improved maintainability.
"""

import asyncio
import logging
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import config
import database
from collectors.rss_collector import run_collector as rss_collect
from routers import articles, chat, feeds, graph, share, system

settings = config.settings
init_db = database.init_db

# --- Logging ---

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
    """Startup and shutdown logic for API."""
    logger.info("=== Second Brain starting up (API Mode) ===")
    settings.validate()

    # Initialise DB
    init_db()
    logger.info("Database ready")
    
    # Show network access URL
    access_url = f"http://{settings.LOCAL_IP}:{settings.APP_PORT}"
    logger.info("📡 Network Access: %s", access_url)

    yield  # Server is live

    # Graceful shutdown
    logger.info("=== Second Brain shutting down ===")
    logger.info("Shutdown complete")


async def _startup_collect():
    """Run collectors once at startup to catch up on any missed items."""
    await asyncio.sleep(5)
    try:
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
        f"http://{settings.LOCAL_IP}:3000", # Network frontend
        "chrome-extension://*",    # Browser extension
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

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
    uvicorn.run(
        "main:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        reload=False,
        log_level=settings.LOG_LEVEL.lower(),
    )
