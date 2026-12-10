"""Audit logging for JARVIS.

Every significant action is logged to a JSONL file that the agent cannot modify.
"""
import json
import os
import time
from pathlib import Path
from typing import Any, Dict, Optional
from datetime import datetime

class AuditLogger:
    """Append-only audit logger."""

    def __init__(self, log_dir: Optional[Path] = None):
        if log_dir is None:
            log_dir = Path(__file__).parent.parent.parent / "logs"
        self.log_dir = log_dir
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.log_file = self.log_dir / "audit.jsonl"

    def log(self, task_id: str, agent: str, tool: str, action: str,
            risk: str, result: str, details: Optional[Dict[str, Any]] = None):
        entry = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "task_id": task_id,
            "agent": agent,
            "tool": tool,
            "action": action,
            "risk": risk,
            "result": result,
            "details": details or {}
        }
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def read_logs(self, n: int = 100):
        """Read last n log lines (for human inspection, not agent)."""
        if not self.log_file.exists():
            return []
        with open(self.log_file, "r", encoding="utf-8") as f:
            lines = f.readlines()
        return [json.loads(line) for line in lines[-n:]]

audit = AuditLogger()
