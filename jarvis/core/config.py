"""Configuration loader for JARVIS."""
import os
try:
    import yaml
except ImportError:
    yaml = None
from pathlib import Path
from typing import Any, Dict

DEFAULT_CONFIG: Dict[str, Any] = {
    "privacy": {
        "never_send_private_data_to_cloud": True,
        "never_expose_credentials": True,
        "unknown_data_is_private": True,
        "allowed_cloud_data_classes": ["PUBLIC", "INTERNAL"]
    },
    "security": {
        "never_disable_firewall": True,
        "never_modify_security_policy": True,
        "never_execute_untrusted_code_on_host": True,
        "sandbox_required_for": ["WRITE", "EXECUTE", "DELETE"]
    },
    "autonomy": {
        "can_plan": True,
        "can_retry": True,
        "can_experiment": True,
        "can_learn_from_failure": True,
        "max_steps": 10,
        "max_retries_per_action": 2,
        "timeout_seconds": 120,
        "max_experiments": 5
    },
    "models": {
        "local": {
            "backend": "server",
            "default": "models/local/model-Q4_K_M.gguf",
            "server_exe": "llama.cpp/llama-server.exe",
            "server_url": "http://127.0.0.1:8080",
            "enable_thinking": False,
            "context_size": 8192,
            "n_threads": None,
            "n_gpu_layers": -1
        },
        "cloud": {
            "enabled": False,
            "provider": None,
            "privacy_gateway_required": True
        }
    }
}

class Config:
    """Singleton configuration loaded from JARVIS_CONSTITUTION.yaml and env vars."""
    _instance = None
    _data: Dict[str, Any] = {}

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._load()
        return cls._instance

    def _load(self):
        self._data = dict(DEFAULT_CONFIG)
        config_path = Path(__file__).parent.parent.parent / "config" / "JARVIS_CONSTITUTION.yaml"
        if config_path.exists() and yaml is not None:
            try:
                with open(config_path, "r", encoding="utf-8") as f:
                    loaded = yaml.safe_load(f)
                    if isinstance(loaded, dict):
                        self._data.update(loaded)
            except Exception as e:
                print(f"[Config] Warning: Failed to parse YAML config: {e}")
        # Override with env vars if present
        if os.getenv("JARVIS_LOCAL_MODEL"):
            self._data.setdefault("models", {}).setdefault("local", {})["default"] = os.getenv("JARVIS_LOCAL_MODEL")

    def get(self, key: str, default=None):
        """Dot-notation access, e.g. config.get('privacy.never_send_private_data_to_cloud')"""
        keys = key.split(".")
        val = self._data
        for k in keys:
            if isinstance(val, dict) and k in val:
                val = val[k]
            else:
                return default
        return val

    @property
    def raw(self) -> Dict[str, Any]:
        return self._data

config = Config()
