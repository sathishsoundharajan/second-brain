
import asyncio
import json
import os
import sys
from pathlib import Path

# Add backend to sys.path
backend_path = Path("/Users/swathish/Workspaces/personal-apps/second-brain/backend")
sys.path.append(str(backend_path))

from agents.understanding_agent import understand_article

async def test_title_enrichment():
    print("🚀 Verifying Title Enrichment...")
    
    # Mock article with generic title
    mock_article = {
        "id": 999,
        "url": "https://x.com/example/status/123",
        "title": "Twitter Post",
        "clean_text": "This is a great thread about how to build a modular extraction system using Python and Playwright. It covers BaseExtractor, Registry patterns and Vision fallbacks.",
        "platform": "twitter"
    }
    
    # We need to mock call_ollama to avoid actual LLM calls if Ollama isn't running
    # but for verification, we can try to run it if the model is available.
    print(f"   Input Title: {mock_article['title']}")
    print(f"   Input Text: {mock_article['clean_text'][:50]}...")
    
    try:
        result = await understand_article(mock_article)
        print(f"   AI Status: {result.get('ai_status')}")
        print(f"   Output Title: {result.get('title')}")
        print(f"   Summary: {result.get('summary')[:100]}...")
    except Exception as e:
        print(f"   Verification failed (likely Ollama connection): {e}")

if __name__ == "__main__":
    asyncio.run(test_title_enrichment())
