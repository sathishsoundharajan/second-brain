"""
ollama_utils.py — Health checks and connection management for local Ollama.
"""

import logging

import httpx

import config

logger = logging.getLogger(__name__)

async def is_ollama_online() -> bool:
    """Checks if the Ollama service is reachable and responding."""
    base_url = config.settings.OLLAMA_BASE_URL.rstrip('/')
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            response = await client.get(f"{base_url}/api/tags")
            return response.status_code == 200
    except Exception as e:
        logger.warning(f"Ollama is offline or unreachable: {e}")
        return False

async def ensure_model_pulled(model_name: str) -> bool:
    """Checks if model exists, attempts to pull if missing."""
    base_url = config.settings.OLLAMA_BASE_URL.rstrip('/')
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{base_url}/api/tags")
            if resp.status_code == 200:
                models = [m['name'] for m in resp.json().get('models', [])]
                if any(model_name in m for m in models):
                    return True

                logger.info(f"Model {model_name} missing, attempting background pull...")
                # Fire and forget pull
                await client.post(f"{base_url}/api/pull", json={"name": model_name})
                return True
    except Exception:
        pass
    return False
