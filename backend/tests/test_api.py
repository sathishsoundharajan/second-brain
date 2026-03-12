import pytest

def test_health_endpoint(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

def test_create_article_api(client):
    response = client.post("/api/articles", json={
        "url": "https://test.com/api-test",
        "title": "API Test",
        "source": "api_test"
    })
    assert response.status_code == 200
    assert response.json()["saved"] is True

def test_list_articles_api(client):
    # Ensure at least one article exists
    client.post("/api/articles", json={"url": "https://a.com", "source": "t"})
    
    response = client.get("/api/articles")
    assert response.status_code == 200
    assert "articles" in response.json()
    assert len(response.json()["articles"]) >= 1

def test_article_full_lifecycle(client):
    # 1. Create
    resp = client.post("/api/articles", json={"url": "https://lifecycle.com", "title": "Life"})
    art_id = resp.json()["article_id"]
    
    # 2. Update (Star)
    client.patch(f"/api/articles/{art_id}/star")
    
    # 3. Verify
    resp = client.get(f"/api/articles/{art_id}")
    assert resp.json()["is_starred"] == 1
    
    # 4. Delete
    client.delete(f"/api/articles/{art_id}")
    
    # 5. Verify gone
    resp = client.get(f"/api/articles/{art_id}")
    assert resp.status_code == 404

def test_feeds_api(client):
    # List
    resp = client.get("/api/feeds")
    assert resp.status_code == 200
    
    # Add (mocked add_feed dependency might be tricky if not careful, but let's test the endpoint)
    # Since we use in-memory/temp db, it's fine.
    resp = client.post("/api/feeds", json={"url": "https://rss.com/feed", "name": "Test RSS"})
    assert resp.status_code == 200
