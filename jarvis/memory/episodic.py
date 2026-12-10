"""Episodic Memory: stores tasks that have occurred."""
import json
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from .base import SQLiteMemory

class EpisodicMemory:
    def __init__(self, db: Optional[SQLiteMemory] = None):
        self.db = db or SQLiteMemory()

    def save(self, task_id: str, goal: str, actions: List[str],
             result: str, metadata: Optional[Dict[str, Any]] = None):
        self.db.insert("episodic", {
            "id": str(uuid.uuid4()),
            "task_id": task_id,
            "goal": goal,
            "actions": json.dumps(actions, ensure_ascii=False),
            "result": result,
            "timestamp": datetime.utcnow().isoformat(),
            "metadata": json.dumps(metadata or {})
        })

    def recall(self, task_id: Optional[str] = None, limit: int = 10) -> List[Dict[str, Any]]:
        if task_id:
            rows = self.db.query("episodic", "task_id = ?", (task_id,))
        else:
            rows = self.db.query("episodic", "1=1 ORDER BY timestamp DESC LIMIT ?", (limit,))
        for r in rows:
            r["actions"] = json.loads(r["actions"])
            r["metadata"] = json.loads(r["metadata"])
        return rows
