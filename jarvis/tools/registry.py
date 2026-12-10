"""Tool Registry and permission system."""
from typing import Any, Callable, Dict, List, Optional
from enum import Enum

class RiskLevel(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

class Permission(Enum):
    READ = "read"
    WRITE = "write"
    EXECUTE = "execute"
    NETWORK = "network"
    DELETE = "delete"
    ADMIN = "admin"

class Tool:
    def __init__(self, name: str, description: str, handler: Callable,
                 permissions: List[Permission], risk: RiskLevel,
                 timeout: int = 60, sandbox_required: bool = False):
        self.name = name
        self.description = description
        self.handler = handler
        self.permissions = permissions
        self.risk = risk
        self.timeout = timeout
        self.sandbox_required = sandbox_required

    def run(self, **kwargs) -> Dict[str, Any]:
        return self.handler(**kwargs)

class ToolRegistry:
    def __init__(self):
        self._tools: Dict[str, Tool] = {}

    def register(self, tool: Tool):
        self._tools[tool.name] = tool

    def get(self, name: str) -> Optional[Tool]:
        return self._tools.get(name)

    def list_tools(self) -> List[Dict[str, Any]]:
        return [{
            "name": t.name,
            "description": t.description,
            "permissions": [p.value for p in t.permissions],
            "risk": t.risk.value,
            "sandbox_required": t.sandbox_required
        } for t in self._tools.values()]

    def check_permission(self, tool_name: str, required: Permission) -> bool:
        tool = self.get(tool_name)
        if not tool:
            return False
        return required in tool.permissions

registry = ToolRegistry()
