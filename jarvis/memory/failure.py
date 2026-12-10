"""Failure Memory: mistakes and how to avoid them."""
import uuid
from datetime import datetime
from typing import Dict, List, Optional
from .base import SQLiteMemory

class FailureMemory:
    def __init__(self, db: Optional[SQLiteMemory] = None):
        self.db = db or SQLiteMemory()

    def save(self, task_id: str, cause: str, fix: str, prevention: str = ""):
        self.db.insert("failure", {
            "id": str(uuid.uuid4()),
            "task_id": task_id,
            "cause": cause,
            "fix": fix,
            "prevention": prevention,
            "timestamp": datetime.utcnow().isoformat()
        })

    def recall(self, keyword: Optional[str] = None, limit: int = 10) -> List[Dict]:
        if keyword:
            like = f"%{keyword}%"
            return self.db.query(
                "failure",
                "cause LIKE ? OR fix LIKE ? OR prevention LIKE ? ORDER BY timestamp DESC LIMIT ?",
                (like, like, like, limit)
            )
        return self.db.query("failure", "1=1 ORDER BY timestamp DESC LIMIT ?", (limit,))
