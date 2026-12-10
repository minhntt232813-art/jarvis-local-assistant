"""Base memory interface and SQLite manager."""
import sqlite3
import json
import uuid
from pathlib import Path
from datetime import datetime
from typing import Any, Dict, List, Optional

class SQLiteMemory:
    """Central SQLite backend for all memory types."""

    def __init__(self, db_path: Optional[Path] = None):
        if db_path is None:
            db_path = Path(__file__).parent.parent.parent / "memory" / "jarvis_memory.db"
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.db_path = db_path
        self._init_tables()

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def _init_tables(self):
        with self._connect() as conn:
            # Episodic: tasks/events
            conn.execute("""
                CREATE TABLE IF NOT EXISTS episodic (
                    id TEXT PRIMARY KEY,
                    task_id TEXT,
                    goal TEXT,
                    actions TEXT,  -- JSON list
                    result TEXT,
                    timestamp TEXT,
                    metadata TEXT
                )
            """)
            # Semantic: facts/knowledge
            conn.execute("""
                CREATE TABLE IF NOT EXISTS semantic (
                    id TEXT PRIMARY KEY,
                    category TEXT,
                    content TEXT,
                    source TEXT,
                    timestamp TEXT,
                    verified INTEGER DEFAULT 0
                )
            """)
            # Procedural: workflows/how-to
            conn.execute("""
                CREATE TABLE IF NOT EXISTS procedural (
                    id TEXT PRIMARY KEY,
                    name TEXT UNIQUE,
                    version INTEGER DEFAULT 1,
                    steps TEXT,  -- JSON list
                    context TEXT,
                    success_count INTEGER DEFAULT 0,
                    created_at TEXT
                )
            """)
            # Failure: mistakes & fixes
            conn.execute("""
                CREATE TABLE IF NOT EXISTS failure (
                    id TEXT PRIMARY KEY,
                    task_id TEXT,
                    cause TEXT,
                    fix TEXT,
                    prevention TEXT,
                    timestamp TEXT
                )
            """)
            conn.commit()

    def insert(self, table: str, data: Dict[str, Any]):
        with self._connect() as conn:
            keys = ", ".join(data.keys())
            placeholders = ", ".join(["?"] * len(data))
            conn.execute(f"INSERT INTO {table} ({keys}) VALUES ({placeholders})", list(data.values()))
            conn.commit()

    def query(self, table: str, where: str = "1=1", params: tuple = ()) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            conn.row_factory = sqlite3.Row
            cur = conn.execute(f"SELECT * FROM {table} WHERE {where}", params)
            rows = cur.fetchall()
            return [dict(row) for row in rows]

    def update(self, table: str, set_clause: str, where: str, params: tuple):
        with self._connect() as conn:
            conn.execute(f"UPDATE {table} SET {set_clause} WHERE {where}", params)
            conn.commit()
