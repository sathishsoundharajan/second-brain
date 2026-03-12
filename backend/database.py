"""
database.py — SQLite schema, connection management, and all DB helpers.
All tables defined here. Migrations are additive (ALTER TABLE IF NOT EXISTS pattern).
"""

import sqlite3
import json
import logging
import re
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

from config import settings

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
"""


# ─────────────────────────────────────────────────────────────
#  Connection management
# ─────────────────────────────────────────────────────────────

def get_connection() -> sqlite3.Connection:
    """Return a WAL-mode SQLite connection with row_factory."""
    db_path = Path(settings.DATABASE_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA synchronous=NORMAL")
    return conn


@contextmanager
def get_db():
    """Context manager — yields connection, commits on success, rolls back on error."""
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """Create all tables. Safe to call on every startup."""
    with get_db() as conn:
        conn.executescript(SCHEMA_SQL)
        
        # Additive migration: check if 'notes' exists in 'articles'
        try:
            cursor = conn.execute("PRAGMA table_info(articles)")
            cols = [row["name"] for row in cursor.fetchall()]
            if "notes" not in cols:
                logger.info("Adding 'notes' column to 'articles' table...")
                conn.execute("ALTER TABLE articles ADD COLUMN notes TEXT")
        except Exception as e:
            logger.warning("Migration failed (non-critical): %s", e)

    logger.info("Database initialised at %s", settings.DATABASE_PATH)


# ─────────────────────────────────────────────────────────────
#  Article helpers
# ─────────────────────────────────────────────────────────────

def article_exists(url: str) -> bool:
    with get_db() as conn:
        row = conn.execute("SELECT id FROM articles WHERE url = ?", (url,)).fetchone()
        return row is not None


def create_article(data: dict) -> int:
    """Insert a new article. Returns the new article id."""
    cols = ", ".join(data.keys())
    placeholders = ", ".join(["?"] * len(data))
    sql = f"INSERT INTO articles ({cols}) VALUES ({placeholders})"
    with get_db() as conn:
        cur = conn.execute(sql, list(data.values()))
        article_id = cur.lastrowid
        # Enqueue for extraction
        conn.execute(
            "INSERT INTO queue (article_id, stage, status, priority) VALUES (?, 'extract', 'pending', 3)",
            (article_id,)
        )
        return article_id


def get_article(article_id: int) -> Optional[dict]:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM articles WHERE id = ?", (article_id,)).fetchone()
        return dict(row) if row else None


def list_articles(
    limit: int = 50,
    offset: int = 0,
    platform: Optional[str] = None,
    source: Optional[str] = None,
    is_read: Optional[int] = None,
    is_starred: Optional[int] = None,
    search: Optional[str] = None,
) -> List[dict]:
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
        params: list = [fts_query]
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
        conditions = []
        params = []
        if platform:
            conditions.append("platform = ?")
            params.append(platform)
        if source:
            conditions.append("source = ?")
            params.append(source)
        if is_read is not None:
            conditions.append("is_read = ?")
            params.append(is_read)
        if is_starred is not None:
            conditions.append("is_starred = ?")
            params.append(is_starred)

        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        sql = f"SELECT * FROM articles {where} ORDER BY created_at DESC LIMIT ? OFFSET ?"
        params += [limit, offset]

    with get_db() as conn:
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]


def update_article(article_id: int, data: dict):
    """Partial update — only sets provided fields."""
    sets = ", ".join(f"{k} = ?" for k in data.keys())
    sql = f"UPDATE articles SET {sets} WHERE id = ?"
    with get_db() as conn:
        conn.execute(sql, list(data.values()) + [article_id])


def get_stats() -> dict:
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

def pop_queue_item(stage: str) -> Optional[dict]:
    """Atomically claim one pending queue item. Returns None if queue empty."""
    with get_db() as conn:
        row = conn.execute(
            """SELECT q.id, q.article_id, q.attempts
               FROM queue q
               WHERE q.stage = ? AND q.status = 'pending'
               ORDER BY q.priority ASC, q.created_at ASC
               LIMIT 1""",
            (stage,)
        ).fetchone()
        if not row:
            return None
        conn.execute(
            "UPDATE queue SET status='processing', started_at=CURRENT_TIMESTAMP WHERE id=?",
            (row["id"],)
        )
        return dict(row)


def complete_queue_item(queue_id: int, next_stage: Optional[str] = None, article_id: Optional[int] = None):
    """Mark queue item done, optionally enqueue the next stage."""
    with get_db() as conn:
        conn.execute("UPDATE queue SET status='done', updated_at=CURRENT_TIMESTAMP WHERE id=?", (queue_id,))
        if next_stage and article_id:
            conn.execute(
                "INSERT OR IGNORE INTO queue (article_id, stage, status, priority) VALUES (?, ?, 'pending', 5)",
                (article_id, next_stage)
            )


def fail_queue_item(queue_id: int, error: str, max_attempts: int = 3):
    """Increment attempt count; mark failed if max exceeded, else reset to pending."""
    with get_db() as conn:
        row = conn.execute("SELECT attempts FROM queue WHERE id=?", (queue_id,)).fetchone()
        attempts = (row["attempts"] or 0) + 1
        new_status = "failed" if attempts >= max_attempts else "pending"
        conn.execute(
            "UPDATE queue SET status=?, attempts=?, error=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (new_status, attempts, error[:2000], queue_id)
        )


# ─────────────────────────────────────────────────────────────
#  DB Logging helper
# ─────────────────────────────────────────────────────────────

def db_log(level: str, component: str, message: str, detail: Optional[dict] = None):
    try:
        with get_db() as conn:
            conn.execute(
                "INSERT INTO logs (level, component, message, detail) VALUES (?,?,?,?)",
                (level, component, message, json.dumps(detail) if detail else None)
            )
    except Exception:
        pass  # Never let logging break the app
