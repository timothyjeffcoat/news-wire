import os
import sqlite3
import threading
from contextlib import contextmanager
from config import DATABASE_PATH

_lock = threading.Lock()


def _connect():
    conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    """Initialize the database, dropping and recreating if schema is outdated."""
    with _lock:
        conn = _connect()

        # Check if site_id column exists; if not, drop and recreate
        cursor = conn.execute("PRAGMA table_info(articles)")
        columns = {row["name"] for row in cursor.fetchall()}

        if columns and "site_id" not in columns:
            # Schema outdated -- recreate
            conn.execute("DROP TABLE IF EXISTS articles")
            conn.commit()

        conn.executescript("""
            CREATE TABLE IF NOT EXISTS articles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT UNIQUE NOT NULL,
                title TEXT,
                category TEXT DEFAULT 'article',
                domain TEXT,
                site_id TEXT NOT NULL DEFAULT '',
                content_text TEXT,
                summary TEXT,
                summary_strategy TEXT,
                fetch_status TEXT DEFAULT 'pending',
                first_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS idx_articles_category ON articles(category);
            CREATE INDEX IF NOT EXISTS idx_articles_fetch_status ON articles(fetch_status);
            CREATE INDEX IF NOT EXISTS idx_articles_last_seen ON articles(last_seen);
            CREATE INDEX IF NOT EXISTS idx_articles_site_id ON articles(site_id);
        """)
        conn.commit()
        conn.close()


def upsert_article(url, title, category, domain, site_id):
    with _lock:
        conn = _connect()
        conn.execute("""
            INSERT INTO articles (url, title, category, domain, site_id)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(url) DO UPDATE SET
                title = excluded.title,
                last_seen = CURRENT_TIMESTAMP
        """, (url, title, category, domain, site_id))
        conn.commit()
        conn.close()


def get_pending_articles(limit=10):
    with _lock:
        conn = _connect()
        rows = conn.execute("""
            SELECT id, url, domain FROM articles
            WHERE fetch_status = 'pending' AND category = 'article'
            ORDER BY first_seen DESC
            LIMIT ?
        """, (limit,)).fetchall()
        conn.close()
        return rows


def update_article(article_id, content_text, summary, strategy, status):
    with _lock:
        conn = _connect()
        conn.execute("""
            UPDATE articles
            SET content_text = ?, summary = ?, summary_strategy = ?,
                fetch_status = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (content_text, summary, strategy, status, article_id))
        conn.commit()
        conn.close()


def get_articles_for_display(site_id=None, limit=None):
    with _lock:
        conn = _connect()
        limit_clause = f" LIMIT {int(limit)}" if limit else ""

        if site_id:
            articles = conn.execute("""
                SELECT url, title, domain, summary, summary_strategy,
                       fetch_status, first_seen, last_seen, category, site_id
                FROM articles
                WHERE category = 'article' AND site_id = ?
                ORDER BY (CASE WHEN summary IS NOT NULL THEN 0 ELSE 1 END), first_seen DESC
            """ + limit_clause, (site_id,)).fetchall()
            social = conn.execute("""
                SELECT url, title, domain, first_seen, last_seen, site_id
                FROM articles
                WHERE category = 'social' AND site_id = ?
                ORDER BY first_seen DESC
            """ + limit_clause, (site_id,)).fetchall()
        else:
            articles = conn.execute("""
                SELECT url, title, domain, summary, summary_strategy,
                       fetch_status, first_seen, last_seen, category, site_id
                FROM articles
                WHERE category = 'article'
                ORDER BY (CASE WHEN summary IS NOT NULL THEN 0 ELSE 1 END), first_seen DESC
            """ + limit_clause).fetchall()
            social = conn.execute("""
                SELECT url, title, domain, first_seen, last_seen, site_id
                FROM articles
                WHERE category = 'social'
                ORDER BY first_seen DESC
            """ + limit_clause).fetchall()

        conn.close()
        return articles, social


def get_stats(site_id=None):
    with _lock:
        conn = _connect()

        if site_id:
            row = conn.execute("""
                SELECT
                    COUNT(*) as total,
                    SUM(CASE WHEN category='article' THEN 1 ELSE 0 END) as articles,
                    SUM(CASE WHEN category='social' THEN 1 ELSE 0 END) as social,
                    SUM(CASE WHEN fetch_status='success' THEN 1 ELSE 0 END) as summarized,
                    SUM(CASE WHEN fetch_status='pending' THEN 1 ELSE 0 END) as pending,
                    SUM(CASE WHEN fetch_status='failed' THEN 1 ELSE 0 END) as failed,
                    SUM(CASE WHEN fetch_status='skipped' THEN 1 ELSE 0 END) as skipped
                FROM articles
                WHERE site_id = ?
            """, (site_id,)).fetchone()
        else:
            row = conn.execute("""
                SELECT
                    COUNT(*) as total,
                    SUM(CASE WHEN category='article' THEN 1 ELSE 0 END) as articles,
                    SUM(CASE WHEN category='social' THEN 1 ELSE 0 END) as social,
                    SUM(CASE WHEN fetch_status='success' THEN 1 ELSE 0 END) as summarized,
                    SUM(CASE WHEN fetch_status='pending' THEN 1 ELSE 0 END) as pending,
                    SUM(CASE WHEN fetch_status='failed' THEN 1 ELSE 0 END) as failed,
                    SUM(CASE WHEN fetch_status='skipped' THEN 1 ELSE 0 END) as skipped
                FROM articles
            """).fetchone()

        conn.close()
        return dict(row)
