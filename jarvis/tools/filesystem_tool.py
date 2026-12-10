"""Filesystem tool with permission checks and sandbox enforcement."""
import os
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional
from .registry import Tool, Permission, RiskLevel, registry

# Base directories mapped by classification
BASE_DIRS = {
    "public": Path(__file__).parent.parent.parent / "data" / "public",
    "internal": Path(__file__).parent.parent.parent / "data" / "internal",
    "private": Path(__file__).parent.parent.parent / "data" / "private",
    "sandbox": Path(__file__).parent.parent.parent / "sandbox",
}

def _resolve_path(path_str: str, classification: str = "sandbox") -> Path:
    base = BASE_DIRS.get(classification, BASE_DIRS["sandbox"])
    target = base / path_str
    # Prevent directory traversal
    target = target.resolve()
    base_resolved = base.resolve()
    if not str(target).startswith(str(base_resolved)):
        raise PermissionError(f"Path traversal blocked: {path_str}")
    return target

def read_file(path: str, classification: str = "sandbox") -> Dict[str, Any]:
    target = _resolve_path(path, classification)
    if not target.exists():
        return {"success": False, "error": f"File not found: {path}"}
    try:
        with open(target, "r", encoding="utf-8") as f:
            content = f.read()
        return {"success": True, "content": content, "path": str(target)}
    except Exception as e:
        return {"success": False, "error": str(e)}

def write_file(path: str, content: str, classification: str = "sandbox") -> Dict[str, Any]:
    target = _resolve_path(path, classification)
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(target, "w", encoding="utf-8") as f:
            f.write(content)
        return {"success": True, "path": str(target)}
    except Exception as e:
        return {"success": False, "error": str(e)}

def list_dir(path: str = "", classification: str = "sandbox") -> Dict[str, Any]:
    target = _resolve_path(path, classification)
    try:
        items = []
        for p in target.iterdir():
            items.append({"name": p.name, "is_dir": p.is_dir(), "size": p.stat().st_size if p.is_file() else 0})
        return {"success": True, "items": items, "path": str(target)}
    except Exception as e:
        return {"success": False, "error": str(e)}

def delete_file(path: str, classification: str = "sandbox") -> Dict[str, Any]:
    target = _resolve_path(path, classification)
    try:
        if target.is_file():
            target.unlink()
        elif target.is_dir():
            shutil.rmtree(target)
        return {"success": True, "path": str(target)}
    except Exception as e:
        return {"success": False, "error": str(e)}

# Register tools
registry.register(Tool(
    name="read_file", description="Read a file from allowed directories.",
    handler=read_file, permissions=[Permission.READ], risk=RiskLevel.LOW
))
registry.register(Tool(
    name="write_file", description="Write a file to allowed directories.",
    handler=write_file, permissions=[Permission.READ, Permission.WRITE], risk=RiskLevel.MEDIUM, sandbox_required=True
))
registry.register(Tool(
    name="list_dir", description="List directory contents.",
    handler=list_dir, permissions=[Permission.READ], risk=RiskLevel.LOW
))
registry.register(Tool(
    name="delete_file", description="Delete a file or directory.",
    handler=delete_file, permissions=[Permission.READ, Permission.DELETE], risk=RiskLevel.HIGH, sandbox_required=True
))
