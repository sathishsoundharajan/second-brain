
import asyncio
import os
import sys
from pathlib import Path

# Add backend to sys.path
backend_path = Path("/Users/swathish/Workspaces/personal-apps/second-brain/backend")
sys.path.append(str(backend_path))

from agents.intake_agent import extract_web_article, extract_twitter, extract_youtube_content, extract_linkedin
from collectors.rss_collector import fetch_feed
import feedparser

TEST_URLS = {
    "linkedin": "https://www.linkedin.com/posts/addyosmani_ai-programming-softwareengineering-activity-7437021935294844928-y20v?utm_source=social_share_send&utm_medium=member_desktop_web&rcm=ACoAAA6W0P8Bkxs6dQZLR5p8ph2LAHWU9zsCqmg",
    "twitter": "https://x.com/hooeem/status/2030720614752039185?s=20",
    "youtube": "https://youtu.be/T5LHXiTncp0?si=hPuJqwtlbgL5IYGu",
    "medium": "https://medium.com/@ilgyrd/ordinary-least-squares-closed-form-solution-the-dart-way-d7c0ee0e0d02",
    "rss": "https://feeds.feedburner.com/Archdaily",
    "substack_note": "https://substack.com/@richholmes/note/c-213505667?r=6am0s&utm_source=notes-share-action&utm_medium=web"
}

async def run_tests():
    print("🚀 Starting Extraction Verification...")
    
    # 1. LinkedIn (JS-heavy, should use Playwright)
    print("\n[1/6] Testing LinkedIn...")
    li_data = await extract_linkedin(TEST_URLS["linkedin"])
    print(f"   Status: {li_data.get('extraction_status', 'failed')}")
    print(f"   Extractor: {li_data.get('_extractor')}")
    print(f"   Word Count: {li_data.get('word_count', 0)}")
    
    # 2. Twitter (JS-heavy, should use Playwright)
    print("\n[2/6] Testing Twitter...")
    tw_data = await extract_twitter(TEST_URLS["twitter"])
    print(f"   Status: {tw_data.get('extraction_status', 'failed')}")
    print(f"   Extractor: {tw_data.get('_extractor')}")
    print(f"   Content Snippet: {tw_data.get('clean_text', '')[:100]}...")
    
    # 3. YouTube (Should use Transcript API)
    print("\n[3/6] Testing YouTube...")
    # extract_youtube_content expects an article dict
    yt_data = await extract_youtube_content({"url": TEST_URLS["youtube"]})
    print(f"   Status: {yt_data.get('extraction_status', 'failed')}")
    print(f"   Extractor: {yt_data.get('_extractor')}")
    print(f"   Transcript Snippet: {yt_data.get('clean_text', '')[:100]}...")
    
    # 4. Medium (Trafilatura/Newspaper3k)
    print("\n[4/6] Testing Medium...")
    md_data = await extract_web_article(TEST_URLS["medium"])
    print(f"   Status: {md_data.get('extraction_status', 'failed')}")
    print(f"   Title: {md_data.get('title', 'Unknown')}")
    print(f"   Extractor: {md_data.get('_extractor')}")
    
    # 5. RSS Feed (Feedparser)
    print("\n[5/6] Testing RSS Feed...")
    xml_content, _, _ = await fetch_feed({"url": TEST_URLS["rss"]})
    if xml_content:
        parsed = feedparser.parse(xml_content)
        print(f"   Found {len(parsed.entries)} entries in feed.")
        if parsed.entries:
            print(f"   Sample Title: {parsed.entries[0]['title']}")
    else:
        print("   Failed to fetch RSS feed.")
        
    # 6. Substack Note (Should use Playwright as fallback if Trafilatura fails)
    print("\n[6/6] Testing Substack Note...")
    ss_data = await extract_web_article(TEST_URLS["substack_note"])
    print(f"   Status: {ss_data.get('extraction_status', 'failed')}")
    print(f"   Word Count: {len(ss_data.get('clean_text', '').split())}")
    print(f"   Text Snippet: {ss_data.get('clean_text', '')[:100]}...")

if __name__ == "__main__":
    asyncio.run(run_tests())
