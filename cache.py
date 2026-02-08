"""
Caching Module for Backlink Opportunity Finder
SQLite-based caching with 7-day expiry.
"""

import json
import sqlite3
import hashlib
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from pathlib import Path

logger = logging.getLogger(__name__)

CACHE_EXPIRY_DAYS = 7
DATA_DIR = Path(__file__).parent / "data"
CACHE_DB_PATH = DATA_DIR / "cache.db"


def _ensure_dir():
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def _get_hash(query: str) -> str:
    return hashlib.md5(query.lower().strip().encode()).hexdigest()


def _get_connection() -> sqlite3.Connection:
    _ensure_dir()
    return sqlite3.connect(CACHE_DB_PATH)


def init_database():
    """Initialize cache database."""
    try:
        conn = _get_connection()
        conn.execute("""
            CREATE TABLE IF NOT EXISTS search_cache (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                query_hash TEXT NOT NULL,
                engine TEXT NOT NULL,
                results TEXT NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                UNIQUE(query_hash, engine)
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_hash_engine ON search_cache(query_hash, engine)")
        conn.commit()
        conn.close()
    except Exception as e:
        logger.error(f"Cache init error: {e}")


def get_cached_results(query: str, engine: str) -> Optional[List[Dict[str, Any]]]:
    """Get cached results if not expired."""
    try:
        conn = _get_connection()
        cursor = conn.execute(
            "SELECT results FROM search_cache WHERE query_hash = ? AND engine = ? AND expires_at > ?",
            (_get_hash(query), engine.lower(), datetime.now().isoformat())
        )
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return json.loads(row[0])
        return None
    except Exception as e:
        logger.debug(f"Cache get error: {e}")
        return None


def cache_results(query: str, engine: str, results: List[Dict[str, Any]]) -> bool:
    """Store results in cache."""
    if not results:
        return False
    try:
        conn = _get_connection()
        now = datetime.now()
        expires = now + timedelta(days=CACHE_EXPIRY_DAYS)
        
        conn.execute("""
            INSERT OR REPLACE INTO search_cache (query_hash, engine, results, created_at, expires_at)
            VALUES (?, ?, ?, ?, ?)
        """, (_get_hash(query), engine.lower(), json.dumps(results), now.isoformat(), expires.isoformat()))
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        logger.debug(f"Cache set error: {e}")
        return False


def clear_expired_cache() -> int:
    """Remove expired entries."""
    try:
        conn = _get_connection()
        cursor = conn.execute("DELETE FROM search_cache WHERE expires_at < ?", (datetime.now().isoformat(),))
        count = cursor.rowcount
        conn.commit()
        conn.close()
        return count
    except:
        return 0


def clear_all_cache() -> bool:
    """Clear all cache."""
    try:
        conn = _get_connection()
        conn.execute("DELETE FROM search_cache")
        conn.commit()
        conn.close()
        return True
    except:
        return False
