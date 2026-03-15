from database import (
    complete_queue_item,
    create_article,
    fail_queue_item,
    get_connection,
    pop_queue_item,
    recover_stale_queue_items,
)


def test_queue_full_lifecycle():
    """
    Tests the complete lifecycle of a queue item:
    pending -> processing -> done
    """
    # 1. Add item by creating an article (auto-enqueues 'extract' stage)
    article_id = create_article({
        "url": "https://test.com/queue-test",
        "title": "Queue Test",
        "source": "manual"
    })
    assert article_id > 0

    # Check initial state in queue
    with get_connection() as conn:
        row = conn.execute("SELECT id, status FROM queue WHERE article_id = ?", (article_id,)).fetchone()
        assert row["status"] == "pending"
        queue_id = row["id"]

    # 2. Pop item (Processing)
    item = pop_queue_item(stage="extract")
    assert item is not None
    assert item["id"] == queue_id

    with get_connection() as conn:
        row = conn.execute("SELECT status FROM queue WHERE id = ?", (queue_id,)).fetchone()
        assert row["status"] == "processing"

    # 3. Complete item
    complete_queue_item(queue_id)

    # Check final state
    with get_connection() as conn:
        row = conn.execute("SELECT status FROM queue WHERE id = ?", (queue_id,)).fetchone()
        assert row["status"] == "done"

def test_queue_failure_and_retry():
    """
    Tests failure state: pending -> processing -> failed -> pending (retry)
    """
    article_id = create_article({
        "url": "https://test.com/fail-test",
        "title": "Fail Test",
        "source": "manual"
    })

    item = pop_queue_item(stage="extract")
    queue_id = item["id"]

    # Fail once (status remains pending if attempts < max)
    fail_queue_item(queue_id, "Temporary error", max_attempts=3)

    with get_connection() as conn:
        row = conn.execute("SELECT status, attempts FROM queue WHERE id = ?", (queue_id,)).fetchone()
        assert row["status"] == "pending"
        assert row["attempts"] == 1

    # Pop again
    pop_queue_item(stage="extract")

    # Fail until it's 'failed'
    fail_queue_item(queue_id, "Permanent error", max_attempts=2)

    with get_connection() as conn:
        row = conn.execute("SELECT status FROM queue WHERE id = ?", (queue_id,)).fetchone()
        assert row["status"] == "failed"

def test_stale_item_recovery():
    """
    Tests the crash recovery logic:
    pending -> processing (stale) -> pending
    """
    article_id = create_article({
        "url": "https://test.com/stale-test",
        "title": "Stale Test",
        "source": "manual"
    })

    # Pop it so it's 'processing'
    item = pop_queue_item(stage="extract")
    queue_id = item["id"]

    # Manually make it 'stale' (older than 10 mins)
    # started_at uses CURRENT_TIMESTAMP in SQLite
    with get_connection() as conn:
        conn.execute(
            "UPDATE queue SET started_at = datetime('now', '-15 minutes') WHERE id = ?",
            (queue_id,)
        )
        conn.commit()

    # Run recovery
    count = recover_stale_queue_items(timeout_minutes=10)
    assert count == 1

    # Verify status is back to 'pending'
    with get_connection() as conn:
        row = conn.execute("SELECT status FROM queue WHERE id = ?", (queue_id,)).fetchone()
        assert row["status"] == "pending"
