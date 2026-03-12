import pytest
from database import create_article, article_exists, get_article, update_article, list_articles

def test_create_and_exists():
    url = "https://example.com/test-article"
    data = {
        "url": url,
        "title": "Test Title",
        "source": "unittest"
    }
    
    # Article shouldn't exist yet
    assert not article_exists(url)
    
    # Create it
    article_id = create_article(data)
    assert article_id > 0
    
    # Now it should exist
    assert article_exists(url)

def test_get_article():
    data = {"url": "https://test.com/get", "title": "Get Me", "source": "test"}
    article_id = create_article(data)
    
    fetched = get_article(article_id)
    assert fetched is not None
    assert fetched["title"] == "Get Me"
    assert fetched["url"] == "https://test.com/get"

def test_update_article():
    article_id = create_article({"url": "https://test.com/up", "title": "Old", "source": "test"})
    
    update_article(article_id, {"title": "New Title", "is_starred": 1})
    
    updated = get_article(article_id)
    assert updated["title"] == "New Title"
    assert updated["is_starred"] == 1

def test_list_articles():
    create_article({"url": "https://a.com", "source": "t"})
    create_article({"url": "https://b.com", "source": "t"})
    
    articles = list_articles(limit=10)
    assert len(articles) >= 2
