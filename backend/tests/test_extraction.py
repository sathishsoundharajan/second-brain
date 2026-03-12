
import asyncio
import os
import sys
from pathlib import Path

# Add backend to sys.path
backend_path = Path("/Users/swathish/Workspaces/personal-apps/second-brain/backend")
sys.path.append(str(backend_path))

from extractors.registry import registry
from collectors.rss_collector import fetch_feed
import feedparser

TEST_URLS = {
    "linkedin": "https://www.linkedin.com/posts/addyosmani_ai-programming-softwareengineering-activity-7437021935294844928-y20v?utm_source=social_share_send&utm_medium=member_desktop_web&rcm=ACoAAA6W0P8Bkxs6dQZLR5p8ph2LAHWU9zsCqmg",
    "twitter": "https://x.com/hooeem/status/2030720614752039185?s=20",
    "twitter_junk": "https://x.com/UnslothAI/status/2031371292495196400?s=20",
    "twitter_regression": "https://x.com/arpit_bhayani/status/2031938135740072404?s=20",
    "youtube": "https://youtu.be/T5LHXiTncp0?si=hPuJqwtlbgL5IYGu",
    "medium": "https://medium.com/@ilgyrd/ordinary-least-squares-closed-form-solution-the-dart-way-d7c0ee0e0d02",
    "rss": "https://feeds.feedburner.com/Archdaily",
    "substack_note": "https://substack.com/@richholmes/note/c-213505667?r=6am0s&utm_source=notes-share-action&utm_medium=web"
}

async def test_extractor(name, url, platform=None):
    print(f"\n[{name}] Testing {url}...")
    extractor = registry.get_extractor_for_url(url, platform=platform)
    print(f"   Using Extractor: {extractor.__class__.__name__}")
    data = await extractor.extract(url)
    print(f"   Status: {data.get('extraction_status', 'failed')}")
    print(f"   Extractor ID: {data.get('_extractor')}")
    text = data.get('clean_text', '')
    print(f"   Snippet: {text[:150]}...")
    return data

async def run_tests():
    print("🚀 Starting Modular Extraction Verification...")
    
    # Platform specific extractors
    await test_extractor("LinkedIn", TEST_URLS["linkedin"], "linkedin")
    await test_extractor("Twitter", TEST_URLS["twitter"], "twitter")
    await test_extractor("Twitter Junk", TEST_URLS["twitter_junk"], "twitter")
    await test_extractor("Twitter Regression", TEST_URLS["twitter_regression"], "twitter")
    await test_extractor("YouTube", TEST_URLS["youtube"], "youtube")
    await test_extractor("Medium", TEST_URLS["medium"], "web")
    await test_extractor("Substack Note", TEST_URLS["substack_note"], "web")

    # RSS Feed (Special case, uses collector)
    print("\n[RSS] Testing Archdaily...")
    xml_content, _, _ = await fetch_feed({"url": TEST_URLS["rss"]})
    if xml_content:
        parsed = feedparser.parse(xml_content)
        print(f"   Found {len(parsed.entries)} entries.")
        if parsed.entries:
            print(f"   Sample: {parsed.entries[0]['title']}")

    # Vision Fallback (Explicitly calling it)
    print("\n[Vision] Testing explicit fallback...")
    vision = registry.get_extractor_for_url(TEST_URLS["twitter"], platform="vision")
    v_data = await vision.extract(TEST_URLS["twitter"])
    print(f"   Vision Status: {v_data.get('extraction_status')}")
    print(f"   Vision Text: {v_data.get('clean_text', '')[:150]}...")

if __name__ == "__main__":
    asyncio.run(run_tests())
