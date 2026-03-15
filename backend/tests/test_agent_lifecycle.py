import pytest
import sqlite3
import time
from database import get_db, recover_stale_queue_items

def test_queue_lifecycle_success(test_db):
    """Verifies that a pending item moves through processing to done."""
    with get_db() as conn:
        conn.execute("INSERT INTO articles (id, url, title, source) VALUES (1, 'http://test.com', 'Test', 'test')")
        conn.execute(
            "INSERT INTO queue (id, article_id, stage, status) VALUES (?, ?, ?, ?)",
            (999, 1, "extract", "pending")
        )
        conn.commit()

    # Process queue (manual simulation)
    with get_db() as conn:
        conn.execute("UPDATE queue SET status='processing', started_at=datetime('now') WHERE id=999")
        conn.commit()
        
    with get_db() as conn:
        row = conn.execute("SELECT status FROM queue WHERE id=999").fetchone()
        assert row["status"] == "processing"

    with get_db() as conn:
        conn.execute("UPDATE queue SET status='done', updated_at=CURRENT_TIMESTAMP WHERE id=999")
        conn.commit()

    with get_db() as conn:
        row = conn.execute("SELECT status FROM queue WHERE id=999").fetchone()
        assert row["status"] == "done"

def test_stale_item_recovery(test_db):
    """Verifies that a 'processing' item stale for > 10 mins is recovered."""
    with get_db() as conn:
        conn.execute("INSERT INTO articles (id, url, title, source) VALUES (2, 'http://test2.com', 'Test 2', 'test')")
        conn.execute(
            """INSERT INTO queue (id, article_id, stage, status, started_at) 
               VALUES (?, ?, ?, ?, datetime('now', '-15 minutes'))""",
            (888, 2, "extract", "processing")
        )
        conn.commit()

    # Run recovery
    count = recover_stale_queue_items(timeout_minutes=10)
    assert count == 1

    with get_db() as conn:
        row = conn.execute("SELECT status, started_at FROM queue WHERE id=888").fetchone()
        assert row["status"] == "pending"
        assert row["started_at"] is None

def test_manual_failure_marking(test_db):
    """Verifies that an item can be marked as failed."""
    with get_db() as conn:
        conn.execute("INSERT INTO articles (id, url, title, source) VALUES (3, 'http://test3.com', 'Test 3', 'test')")
        conn.execute(
            "INSERT INTO queue (id, article_id, stage, status) VALUES (?, ?, ?, ?)",
            (777, 3, "extract", "pending")
        )
        conn.commit()

    with get_db() as conn:
        conn.execute("UPDATE queue SET status='failed', error='Mock error' WHERE id=777")
        conn.commit()

    with get_db() as conn:
        row = conn.execute("SELECT status, error FROM queue WHERE id=777").fetchone()
        assert row["status"] == "failed"
        assert row["error"] == "Mock error"
