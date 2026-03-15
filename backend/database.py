import array
import json
import logging
import re
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import config

_local = threading.local()
logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────
#  Schema DDL
# ─────────────────────────────────────────────────────────────

SCHEMA_SQL = """
-- ── Core articles table ──────────────────────────────────────
CREATE TABLE IF NOT EXISTS articles (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    url              TEXT    NOT NULL UNIQUE,
    title            TEXT,
    author           TEXT,
    raw_html         TEXT,
    clean_text       TEXT,
    summary          TEXT,
    language         TEXT    DEFAULT 'en',
    reading_time_min INTEGER,
    word_count       INTEGER,
    thumbnail_url    TEXT,

    -- Classification
    source           TEXT    NOT NULL DEFAULT 'telegram',
    -- source: 'telegram' | 'youtube' | 'rss' | 'extension' | 'manual'

    platform         TEXT,
    -- platform: 'linkedin' | 'twitter' | 'youtube' | 'medium' | 'github'
    --           | 'arxiv' | 'blog' | 'newsletter' | 'unknown'

    content_type     TEXT    DEFAULT 'article',
    -- content_type: 'article' | 'video' | 'post' | 'thread' | 'paper' | 'repo'

    difficulty       TEXT,
    -- difficulty: 'beginner' | 'intermediate' | 'advanced'

    tags             TEXT    DEFAULT '[]',    -- JSON array

    -- YouTube-specific
    youtube_video_id TEXT,
    youtube_channel  TEXT,
    youtube_duration INTEGER,                 -- seconds

    -- Status
    is_read          INTEGER DEFAULT 0,
    is_starred       INTEGER DEFAULT 0,
    is_archived      INTEGER DEFAULT 0,

    -- Extraction state
    extraction_status TEXT   DEFAULT 'pending',
    -- 'pending' | 'done' | 'failed' | 'partial' | 'paywall'

    extraction_error TEXT,
    extraction_attempts INTEGER DEFAULT 0,

    -- AI processing state
    ai_status        TEXT    DEFAULT 'pending',
    -- 'pending' | 'done' | 'failed' | 'skipped'

    -- Cluster / Thematic grouping
    cluster_id       INTEGER,
    thematic_label   TEXT,

    -- Telegram origin
    telegram_chat_id TEXT,

    -- Timestamps
    notes            TEXT,
    published_at     DATETIME,
    read_at          DATETIME,
    created_at       DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at       DATETIME DEFAULT CURRENT_TIMESTAMP,
    processed_at     DATETIME
);

-- ── Public Sharing table ──────────────────────────────────────
CREATE TABLE IF NOT EXISTS shares (
    token            TEXT    PRIMARY KEY,
    article_id       INTEGER,
    cluster_id       INTEGER,
    created_at       DATETIME DEFAULT CURRENT_TIMESTAMP,
    expires_at       DATETIME,
    FOREIGN KEY(article_id) REFERENCES articles(id)
);

-- ── Full-text search (FTS5) ───────────────────────────────────
CREATE VIRTUAL TABLE IF NOT EXISTS articles_fts USING fts5(
    title,
    clean_text,
    summary,
    tags,
    author,
    tokenize='porter unicode61'
);

-- Triggers to keep FTS in sync
CREATE TRIGGER IF NOT EXISTS articles_ai AFTER INSERT ON articles BEGIN
    INSERT INTO articles_fts(rowid, title, clean_text, summary, tags, author)
    VALUES (new.id, ifnull(new.title, ''), ifnull(new.clean_text, ''), ifnull(new.summary, ''), ifnull(new.tags, ''), ifnull(new.author, ''));
END;

CREATE TRIGGER IF NOT EXISTS articles_ad AFTER DELETE ON articles BEGIN
    DELETE FROM articles_fts WHERE rowid = old.id;
END;

CREATE TRIGGER IF NOT EXISTS articles_au AFTER UPDATE ON articles BEGIN
    DELETE FROM articles_fts WHERE rowid = old.id;
    INSERT INTO articles_fts(rowid, title, clean_text, summary, tags, author)
    VALUES (new.id, ifnull(new.title, ''), ifnull(new.clean_text, ''), ifnull(new.summary, ''), ifnull(new.tags, ''), ifnull(new.author, ''));
END;

-- Auto-update updated_at
CREATE TRIGGER IF NOT EXISTS articles_updated AFTER UPDATE ON articles BEGIN
    UPDATE articles SET updated_at = CURRENT_TIMESTAMP WHERE id = new.id;
END;

-- ── Processing queue ─────────────────────────────────────────
CREATE TABLE IF NOT EXISTS queue (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    article_id  INTEGER NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
    stage       TEXT    NOT NULL,
    -- 'extract' | 'understand' | 'graph'
    status      TEXT    NOT NULL DEFAULT 'pending',
    -- 'pending' | 'processing' | 'done' | 'failed' | 'skipped'
    priority    INTEGER DEFAULT 5,     -- 1=highest, 10=lowest
    attempts    INTEGER DEFAULT 0,
    error       TEXT,
    started_at  DATETIME,
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_queue_status_stage
    ON queue(status, stage, priority);

-- ── RSS feeds config ─────────────────────────────────────────
CREATE TABLE IF NOT EXISTS rss_feeds (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    url           TEXT    NOT NULL UNIQUE,
    name          TEXT,
    category      TEXT    DEFAULT 'general',
    last_fetched  DATETIME,
    last_etag     TEXT,
    last_modified TEXT,
    error_count   INTEGER DEFAULT 0,
    is_active     INTEGER DEFAULT 1,
    created_at    DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- ── System settings ──────────────────────────────────────────
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- ── Knowledge graph — entities ────────────────────────────────
CREATE TABLE IF NOT EXISTS entities (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT    NOT NULL,
    type       TEXT    NOT NULL DEFAULT 'concept',
    -- 'person' | 'tool' | 'concept' | 'company' | 'topic'
    count      INTEGER DEFAULT 1,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(name, type)
);

-- ── Knowledge graph — article↔entity links ───────────────────
CREATE TABLE IF NOT EXISTS article_entities (
    article_id INTEGER NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
    entity_id  INTEGER NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
    PRIMARY KEY (article_id, entity_id)
);

CREATE INDEX IF NOT EXISTS idx_article_entities_entity
    ON article_entities(entity_id);

-- ── Knowledge graph — entity co-occurrence weights ────────────
CREATE TABLE IF NOT EXISTS entity_cooccurrence (
    entity_a   INTEGER NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
    entity_b   INTEGER NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
    weight     INTEGER DEFAULT 1,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (entity_a, entity_b),
    CHECK (entity_a < entity_b)   -- enforce canonical ordering
);

-- ── Daily digests (for history) ───────────────────────────────
CREATE TABLE IF NOT EXISTS digests (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    date       TEXT    NOT NULL UNIQUE,   -- YYYY-MM-DD
    content    TEXT    NOT NULL,          -- markdown or plain text
    sent_at    DATETIME,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- ── App logs (for observability) ─────────────────────────────
CREATE TABLE IF NOT EXISTS logs (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    level      TEXT    NOT NULL,   -- INFO | WARNING | ERROR
    component  TEXT,               -- 'bot' | 'agent1' | 'collector' | ...
    message    TEXT    NOT NULL,
    detail     TEXT,               -- JSON blob for extra context
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- ── Vector Embeddings ─────────────────────────────────────────
CREATE TABLE IF NOT EXISTS embeddings (
    article_id INTEGER PRIMARY KEY REFERENCES articles(id) ON DELETE CASCADE,
    vector     BLOB NOT NULL,      -- Stored as binary/json
    model      TEXT NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
"""


# ─────────────────────────────────────────────────────────────
#  Connection management
# ─────────────────────────────────────────────────────────────

def get_connection(db_path: str | None = None) -> sqlite3.Connection:
    """
    Returns a thread-local SQLite connection with WAL mode and busy timeout.
    Supports dependency injection via db_path.
    """
    target_path = db_path or config.settings.DATABASE_PATH

    if not hasattr(_local, "connection") or _local.connection is None:
        path = Path(target_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        conn = sqlite3.connect(str(path), check_same_thread=False)
        conn.row_factory = sqlite3.Row

        # Critical pragmas for concurrency and reliability
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA synchronous=NORMAL")  # Optimized for WAL

        _local.connection = conn
        _local.path = str(path)
        logger.debug(f"DB connection initialized for thread {threading.get_ident()}")

    return _local.connection


@contextmanager
def get_db():
    """
    Context manager — yields thread-local connection.
    Automatic commit/rollback.
    """
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def init_db():
    """Create all tables. Safe to call on every startup."""
    with get_db() as conn:
        conn.executescript(SCHEMA_SQL)

        # Migration: Add cluster_id and thematic_label if they don't exist
        try:
            conn.execute("ALTER TABLE articles ADD COLUMN cluster_id INTEGER")
        except sqlite3.OperationalError:
            pass # Already exists

        try:
            conn.execute("ALTER TABLE articles ADD COLUMN thematic_label TEXT")
        except sqlite3.OperationalError:
            pass # Already exists

        # Migration: Create shares table if it doesn't exist
        conn.execute("""
            CREATE TABLE IF NOT EXISTS shares (
                token            TEXT    PRIMARY KEY,
                article_id       INTEGER,
                cluster_id       INTEGER,
                created_at       DATETIME DEFAULT CURRENT_TIMESTAMP,
                expires_at       DATETIME,
                FOREIGN KEY(article_id) REFERENCES articles(id)
            )
        """)

    logger.info("Database initialised at %s", config.settings.DATABASE_PATH)


def reset_connection():
    """Closes and resets the thread-local connection."""
    if hasattr(_local, "connection") and _local.connection is not None:
        try:
            _local.connection.close()
        except:
            pass
        _local.connection = None


# ─────────────────────────────────────────────────────────────
#  Article helpers
# ─────────────────────────────────────────────────────────────

def article_exists(url: str) -> bool:
    with get_db() as conn:
        row = conn.execute("SELECT id FROM articles WHERE url = ?", (url,)).fetchone()
        return row is not None


def create_article(data: Any) -> int:
    """Insert a new article. Returns the new article id."""
    # Convert Pydantic model to dict if needed
    if hasattr(data, "model_dump"):
        data_dict = data.model_dump(exclude_unset=True)
    else:
        data_dict = data

    cols = ", ".join(data_dict.keys())
    placeholders = ", ".join(["?"] * len(data_dict))
    sql = f"INSERT INTO articles ({cols}) VALUES ({placeholders})"
    try:
        with get_db() as conn:
            cur = conn.execute(sql, list(data_dict.values()))
            article_id = cur.lastrowid
            # Enqueue for extraction
            conn.execute(
                "INSERT INTO queue (article_id, stage, status, priority) VALUES (?, 'extract', 'pending', 3)",
                (article_id,)
            )
        return int(article_id) if article_id is not None else 0
    except Exception as e:
        logger.error("Failed to create article: %s", e)
        raise


def get_article(article_id: int) -> dict | None:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM articles WHERE id = ?", (article_id,)).fetchone()
        return dict(row) if row else None


def list_articles(
    limit: int = 50,
    offset: int = 0,
    platform: str | None = None,
    source: str | None = None,
    is_read: int | None = None,
    is_starred: int | None = None,
    search: str | None = None,
) -> list[dict]:
    """Paginated article list with optional filters and FTS search."""
    if search:
        # Sanitize FTS5 query: remove special chars that might break MATCH,
        # but allow multiple terms for "natural language" feel.
        clean_q = re.sub(r'[^\w\s]', ' ', search).strip()
        if not clean_q:
            return []

        sql = """
            SELECT a.* FROM articles a
            JOIN articles_fts f ON f.rowid = a.id
            WHERE articles_fts MATCH ?
        """
        # Using asterisk for prefix matching on each term for "instant search" feel
        fts_query = " AND ".join([f"{term}*" for term in clean_q.split()])
        params: list[Any] = [fts_query]
        if platform:
            sql += " AND a.platform = ?"
            params.append(platform)
        if source:
            sql += " AND a.source = ?"
            params.append(source)
        if is_read is not None:
            sql += " AND a.is_read = ?"
            params.append(is_read)
        sql += " ORDER BY rank LIMIT ? OFFSET ?"
        params += [limit, offset]
    else:
        conditions: list[str] = []
        params_else: list[Any] = []
        if platform:
            conditions.append("platform = ?")
            params_else.append(platform)
        if source:
            if source.startswith("!"):
                conditions.append("source != ?")
                params_else.append(source[1:])
            else:
                conditions.append("source = ?")
                params_else.append(source)
        if is_read is not None:
            conditions.append("is_read = ?")
            params_else.append(is_read)
        if is_starred is not None:
            conditions.append("is_starred = ?")
            params_else.append(is_starred)

        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        sql = f"SELECT * FROM articles {where} ORDER BY created_at DESC LIMIT ? OFFSET ?"
        params_else += [limit, offset]

    with get_db() as conn:
        rows = conn.execute(sql, params if search else params_else).fetchall()
        return [dict(r) for r in rows]


def update_article(article_id: int, data: Any) -> bool:
    """Partial update — only sets provided fields."""
    if hasattr(data, "model_dump"):
        data_dict = data.model_dump(exclude_unset=True)
    else:
        data_dict = data

    if not data_dict:
        return False

    sets = ", ".join(f"{k} = ?" for k in data_dict.keys())
    sql = f"UPDATE articles SET {sets} WHERE id = ?"
    with get_db() as conn:
        cur = conn.execute(sql, list(data_dict.values()) + [article_id])
        return cur.rowcount > 0


def bulk_update_articles(article_ids: list[int], data: dict) -> int:
    """Updates multiple articles at once. Returns count of modified rows."""
    if not article_ids or not data:
        return 0
    sets = ", ".join(f"{k} = ?" for k in data.keys())
    placeholders = ",".join(["?"] * len(article_ids))
    sql = f"UPDATE articles SET {sets} WHERE id IN ({placeholders})"
    with get_db() as conn:
        cur = conn.execute(sql, list(data.values()) + article_ids)
        return cur.rowcount


def bulk_delete_articles(article_ids: list[int]) -> int:
    """Deletes multiple articles at once."""
    if not article_ids:
        return 0
    placeholders = ",".join(["?"] * len(article_ids))
    with get_db() as conn:
        cur = conn.execute(f"DELETE FROM articles WHERE id IN ({placeholders})", article_ids)
        return cur.rowcount
    return 0


def get_stats() -> dict[str, Any]:
    with get_db() as conn:
        total      = conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0]
        unread     = conn.execute("SELECT COUNT(*) FROM articles WHERE is_read=0").fetchone()[0]
        starred    = conn.execute("SELECT COUNT(*) FROM articles WHERE is_starred=1").fetchone()[0]
        by_platform = conn.execute(
            "SELECT platform, COUNT(*) as cnt FROM articles GROUP BY platform ORDER BY cnt DESC"
        ).fetchall()
        pending_q  = conn.execute(
            "SELECT COUNT(*) FROM queue WHERE status='pending'"
        ).fetchone()[0]
        return {
            "total": total,
            "unread": unread,
            "starred": starred,
            "pending_queue": pending_q,
            "by_platform": [dict(r) for r in by_platform],
        }


# ─────────────────────────────────────────────────────────────
#  Queue helpers
# ─────────────────────────────────────────────────────────────

def pop_queue_item(stage: str) -> dict | None:
    """Atomically claim one pending queue item using a subquery/update pattern."""
    with get_db() as conn:
        # Find one item and update it in the same transaction
        row = conn.execute(
            """
            UPDATE queue 
            SET status = 'processing', started_at = CURRENT_TIMESTAMP
            WHERE id = (
                SELECT id FROM queue
                WHERE stage = ? AND status = 'pending'
                ORDER BY priority ASC, created_at ASC
                LIMIT 1
            )
            RETURNING id, article_id, stage, attempts
            """,
            (stage,)
        ).fetchone()

        return dict(row) if row else None


def get_queue_metrics() -> list[dict[str, Any]]:
    """Returns a breakdown of queue items by stage and status."""
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT stage, status, COUNT(*) as count
            FROM queue
            GROUP BY stage, status
            """
        ).fetchall()
        return [dict(r) for r in rows]
    return []


def recover_stale_queue_items(timeout_minutes: int = 10) -> int:
    """Resets items stuck in 'processing' for too long back to 'pending'."""
    with get_db() as conn:
        cursor = conn.execute(
            """UPDATE queue 
               SET status = 'pending', started_at = NULL 
               WHERE status = 'processing' 
               AND started_at < datetime('now', ?)""",
            (f"-{timeout_minutes} minutes",)
        )
        return cursor.rowcount


def complete_queue_item(queue_id: int, next_stage: str | None = None, article_id: int | None = None) -> None:
    """Mark queue item done, optionally enqueue the next stage."""
    with get_db() as conn:
        conn.execute("UPDATE queue SET status='done', updated_at=CURRENT_TIMESTAMP WHERE id=?", (queue_id,))
        if next_stage and article_id:
            conn.execute(
                "INSERT OR IGNORE INTO queue (article_id, stage, status, priority) VALUES (?, ?, 'pending', 5)",
                (article_id, next_stage)
            )


def fail_queue_item(queue_id: int, error: str, max_attempts: int = 3) -> None:
    """Increment attempt count; mark failed if max exceeded, else reset to pending."""
    with get_db() as conn:
        row: Any = conn.execute("SELECT attempts FROM queue WHERE id=?", (queue_id,)).fetchone()
        if not row:
            return
        attempts = (row["attempts"] or 0) + 1
        new_status = "failed" if attempts >= max_attempts else "pending"
        conn.execute(
            "UPDATE queue SET status=?, attempts=?, error=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (new_status, attempts, error[:2000], queue_id)
        )


# ─────────────────────────────────────────────────────────────
#  DB Logging helper
# ─────────────────────────────────────────────────────────────

def db_log(level: str, component: str, message: str, detail: dict | None = None):
    try:
        with get_db() as conn:
            conn.execute(
                "INSERT INTO logs (level, component, message, detail) VALUES (?,?,?,?)",
                (level, component, message, json.dumps(detail) if detail else None)
            )
    except Exception:
        pass  # Never let logging break the app


def get_related_articles(article_id: int, limit: int = 5) -> list[dict]:
    """Articles sharing entities with the given article."""
    with get_db() as conn:
        entity_ids = [
            r["entity_id"] for r in conn.execute(
                "SELECT entity_id FROM article_entities WHERE article_id=?",
                (article_id,)
            ).fetchall()
        ]
        if not entity_ids:
            return []

        placeholders = ",".join("?" * len(entity_ids))
        rows = conn.execute(
            f"""SELECT a.id, a.title, a.url, a.platform, a.reading_time_min,
                       a.is_read, COUNT(ae.entity_id) as shared_entities
                FROM articles a
                JOIN article_entities ae ON ae.article_id = a.id
                WHERE ae.entity_id IN ({placeholders})
                  AND a.id != ?
                GROUP BY a.id
                ORDER BY shared_entities DESC, a.created_at DESC
                LIMIT ?""",
            entity_ids + [article_id, limit]
        ).fetchall()
    return [dict(r) for r in rows]


# ─────────────────────────────────────────────────────────────
#  Embedding / Semantic Helpers
# ─────────────────────────────────────────────────────────────

def save_embedding(article_id: int, vector: list[float], model: str):
    """Store vector embedding for an article."""
    # Store as float array blob for performance
    vector_blob = array.array('d', vector).tobytes()
    with get_db() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO embeddings (article_id, vector, model) VALUES (?, ?, ?)",
            (article_id, vector_blob, model)
        )
        # Mark AI status as fully done once embedded
        conn.execute("UPDATE articles SET ai_status='done' WHERE id=?", (article_id,))

def get_all_embeddings(model: str | None = None) -> list[dict[str, Any]]:
    """Retrieve all embeddings for semantic search calculation."""
    sql = "SELECT article_id, vector FROM embeddings"
    params = []
    if model:
        sql += " WHERE model = ?"
        params.append(model)

    with get_db() as conn:
        rows = conn.execute(sql, params).fetchall()
        results = []
        for r in rows:
            vec = list(array.array('d', r['vector']))
            results.append({"article_id": r['article_id'], "vector": vec})
        return results

def get_embedding(article_id: int) -> list[float] | None:
    with get_db() as conn:
        row = conn.execute("SELECT vector FROM embeddings WHERE article_id=?", (article_id,)).fetchone()
        if row:
            return list(array.array('d', row['vector']))
    return None

def get_settings() -> dict:
    """Returns all system settings as a dictionary."""
    with get_db() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
        return {row["key"]: json.loads(row["value"]) for row in rows}

def update_setting(key: str, value: Any) -> None:
    """Updates or inserts a system setting."""
    with get_db() as conn:
        conn.execute(
            "INSERT INTO settings (key, value, updated_at) VALUES (?, ?, CURRENT_TIMESTAMP) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
            (key, json.dumps(value))
        )
