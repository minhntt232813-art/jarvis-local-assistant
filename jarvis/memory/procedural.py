"""Procedural Memory: how-to workflows and SOPs."""
import json
import uuid
from datetime import datetime
from typing import Dict, List, Optional
from .base import SQLiteMemory

class ProceduralMemory:
    def __init__(self, db: Optional[SQLiteMemory] = None):
        self.db = db or SQLiteMemory()

    def save(self, name: str, steps: List[str], context: str = "", version: int = 1):
        self.db.insert("procedural", {
            "id": str(uuid.uuid4()),
            "name": name,
            "version": version,
            "steps": json.dumps(steps, ensure_ascii=False),
            "context": context,
            "success_count": 0,
            "created_at": datetime.utcnow().isoformat()
        })

    def get(self, name: str) -> Optional[Dict]:
        rows = self.db.query("procedural", "name = ? ORDER BY version DESC LIMIT 1", (name,))
        if rows:
            rows[0]["steps"] = json.loads(rows[0]["steps"])
            return rows[0]
        return None

    def increment_success(self, name: str):
        self.db.update("procedural", "success_count = success_count + 1", "name = ?", (name,))

    def list_all(self) -> List[Dict]:
        rows = self.db.query("procedural", "1=1")
        for r in rows:
            r["steps"] = json.loads(r["steps"])
        return rows
