"""Semantic Memory: long-term knowledge and facts."""
import uuid
from datetime import datetime
from typing import Dict, List, Optional
from .base import SQLiteMemory

class SemanticMemory:
    def __init__(self, db: Optional[SQLiteMemory] = None):
        self.db = db or SQLiteMemory()

    def store(self, content: str, category: str = "general",
              source: str = "user", verified: bool = False):
        self.db.insert("semantic", {
            "id": str(uuid.uuid4()),
            "category": category,
            "content": content,
            "source": source,
            "timestamp": datetime.utcnow().isoformat(),
            "verified": 1 if verified else 0
        })

    def search(self, category: Optional[str] = None, limit: int = 20) -> List[Dict]:
        if category:
            return self.db.query("semantic", "category = ? ORDER BY timestamp DESC LIMIT ?", (category, limit))
        return self.db.query("semantic", "1=1 ORDER BY timestamp DESC LIMIT ?", (limit,))
