"""
config.py — All configuration loaded from .env
No Google/Gemini keys. ADK uses Ollama exclusively.
"""

import logging
import os
import socket
from pathlib import Path

from dotenv import load_dotenv

_root = Path(__file__).parent
load_dotenv(_root / ".env")


def get_local_ip():
    """Returns the primary local IP address of the host."""
    try:
        # Connect to a public address (doesn't send a packet) to find the local interface IP
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


class Settings:
    # ── Telegram ──────────────────────────────────────────────
    TELEGRAM_BOT_TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    TELEGRAM_ALLOWED_CHAT_IDS: list[int] = [
        int(x.strip())
        for x in os.getenv("TELEGRAM_ALLOWED_CHAT_IDS", "").split(",")
        if x.strip().lstrip("-").isdigit()
    ]

    # ── Ollama — used by ADK agents AND understanding agent ───
    # ADK routes all LLM calls here. 100% local. Zero cost.
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "phi3:mini")
    OLLAMA_VISION_MODEL: str = os.getenv("OLLAMA_VISION_MODEL", "llava")
    OLLAMA_EMBED_MODEL: str = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")

    # ── YouTube (optional) ────────────────────────────────────
    YOUTUBE_API_KEY: str = os.getenv("YOUTUBE_API_KEY", "")
    YOUTUBE_CLIENT_SECRETS_FILE: str = os.getenv(
        "YOUTUBE_CLIENT_SECRETS_FILE", "./youtube_credentials.json"
    )

    # ── App ───────────────────────────────────────────────────
    DATABASE_PATH: str = os.getenv(
        "DATABASE_PATH", str(_root / "data" / "secondbrain.db")
    )
    API_SECRET: str = os.getenv("API_SECRET", "")
    APP_PORT: int = int(os.getenv("APP_PORT", "8000"))
    APP_HOST: str = os.getenv("APP_HOST", "0.0.0.0")
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    
    # Internal detection
    LOCAL_IP: str = get_local_ip()

    # ── Scheduler ─────────────────────────────────────────────
    COLLECT_INTERVAL_HOURS: int = int(os.getenv("COLLECT_INTERVAL_HOURS", "4"))
    MORNING_DIGEST_HOUR: int = int(os.getenv("MORNING_DIGEST_HOUR", "7"))

    def validate(self):
        log = logging.getLogger("config")
        if not self.TELEGRAM_BOT_TOKEN:
            log.warning("TELEGRAM_BOT_TOKEN not set — run get_chat_id.py after adding it")
        if not self.TELEGRAM_ALLOWED_CHAT_IDS:
            log.warning("TELEGRAM_ALLOWED_CHAT_IDS not set — run: python backend/get_chat_id.py")
        if not self.YOUTUBE_API_KEY:
            log.info("YOUTUBE_API_KEY not set — YouTube collector disabled (optional)")
        log.info(
            "LLM backend: Ollama @ %s | model: %s",
            self.OLLAMA_BASE_URL, self.OLLAMA_MODEL
        )


settings = Settings()
