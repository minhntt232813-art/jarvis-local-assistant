"""Task Router: decides where to send each task.

Logic:
  - private data? -> Local Model
  - deterministic? -> Python/Tool
  - public research? -> Web/Cloud
  - mixed? -> Split task
"""
from typing import Any, Dict, List, Optional
from jarvis.core.config import config
from jarvis.security.privacy_gateway import gateway, DataClass
from jarvis.tools.registry import registry

class TaskRouter:
    """Routes incoming tasks to the appropriate backend."""

    DETERMINISTIC_KEYWORDS = [
        "calculate", "compute", "cagr", "sum", "average", "mean", "median",
        "standard deviation", "correlation", "regression", "t-test", "python",
        "code", "script", "dataframe", "pandas", "numpy", "excel analysis",
        "thống kê", "tính toán"
    ]

    RESEARCH_KEYWORDS = [
        "search", "find", "lookup", "research", "paper", "article",
        "news", "latest", "web", "internet", "google", "tìm kiếm"
    ]

    PRIVATE_KEYWORDS = [
        "password", "api key", "token", "secret", "confidential",
        "private", "internal document", "hợp đồng mật", "tài liệu nội bộ",
        "cccd", "cmnd", "bảo mật"
    ]

    def __init__(self):
        pass

    def classify(self, task_description: str) -> Dict[str, Any]:
        """Classify task and return routing decision."""
        desc_lower = task_description.lower()

        # Step 1: Privacy scan
        classification, findings = gateway.scan(task_description)

        # Step 2: Check deterministic (deterministic runs locally & safely in sandbox)
        if any(k in desc_lower for k in self.DETERMINISTIC_KEYWORDS):
            return {
                "route": "python",
                "reason": "Deterministic task detected (executes locally)",
                "privacy_class": classification.value,
                "tools": ["python", "read_file", "write_file"],
                "model": "local"
            }

        # Step 3: Private or Unknown non-deterministic tasks stay local
        if classification in (DataClass.PRIVATE, DataClass.UNKNOWN):
            return {
                "route": "local",
                "reason": f"Privacy scan: {classification.value}. Findings: {len(findings)}",
                "privacy_class": classification.value,
                "tools": [],
                "model": "local"
            }

        # Step 3: Check research/public
        if any(k in desc_lower for k in self.RESEARCH_KEYWORDS):
            if classification == DataClass.PUBLIC:
                return {
                    "route": "cloud",
                    "reason": "Public research task",
                    "privacy_class": classification.value,
                    "tools": ["browser"],  # placeholder
                    "model": "cloud"
                }
            else:
                return {
                    "route": "local",
                    "reason": "Research task but data is internal; keeping local",
                    "privacy_class": classification.value,
                    "tools": [],
                    "model": "local"
                }

        # Default: route to local for safety
        return {
            "route": "local",
            "reason": "Default route (safety first)",
            "privacy_class": classification.value,
            "tools": [],
            "model": "local"
        }

    def route(self, task_description: str) -> Dict[str, Any]:
        decision = self.classify(task_description)
        # If cloud route but cloud disabled, fallback to local
        if decision["route"] == "cloud":
            from jarvis.core.config import config
            if not config.get("models.cloud.enabled", False):
                decision["route"] = "local"
                decision["reason"] += " (cloud disabled, fallback to local)"
                decision["model"] = "local"
        return decision
