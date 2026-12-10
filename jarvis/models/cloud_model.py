"""Cloud Model adapter with Privacy Gateway enforcement.

This is a plug-in interface. Users can implement adapters for OpenAI,
Anthropic, Google, or other providers.
"""
from typing import Any, Dict, List, Optional
from jarvis.core.config import config
from jarvis.security.privacy_gateway import gateway, DataClass

class CloudModel:
    """Base cloud model interface."""

    def generate(self, prompt: str, context: Optional[Dict[str, Any]] = None) -> str:
        raise NotImplementedError

    def chat(self, messages: List[Dict[str, str]], context: Optional[Dict[str, Any]] = None) -> str:
        raise NotImplementedError

class PrivacyEnforcedCloudModel(CloudModel):
    """Wraps any cloud adapter and enforces Privacy Gateway."""

    def __init__(self, adapter: CloudModel):
        self.adapter = adapter

    def _check(self, text: str) -> str:
        classification, findings = gateway.scan(text)
        if classification == DataClass.PRIVATE:
            raise PermissionError(
                f"Cloud request blocked: content classified as PRIVATE. Findings: {findings}"
            )
        if classification == DataClass.INTERNAL:
            return gateway.redact(text)
        return text

    def generate(self, prompt: str, context: Optional[Dict[str, Any]] = None) -> str:
        safe_prompt = self._check(prompt)
        return self.adapter.generate(safe_prompt, context)

    def chat(self, messages: List[Dict[str, str]], context: Optional[Dict[str, Any]] = None) -> str:
        safe_messages = []
        for m in messages:
            safe_content = self._check(m.get("content", ""))
            safe_messages.append({"role": m.get("role", "user"), "content": safe_content})
        return self.adapter.chat(safe_messages, context)

class MockCloudAdapter(CloudModel):
    """Mock adapter for testing without API keys."""

    def generate(self, prompt: str, context: Optional[Dict[str, Any]] = None) -> str:
        return f"[MOCK CLOUD] Received prompt ({len(prompt)} chars). No real API call made."

    def chat(self, messages: List[Dict[str, str]], context: Optional[Dict[str, Any]] = None) -> str:
        return "[MOCK CLOUD] Chat mode. No real API call made."

def get_cloud_model() -> Optional[CloudModel]:
    """Factory: returns privacy-wrapped cloud model if enabled."""
    enabled = config.get("models.cloud.enabled", False)
    if not enabled:
        return None
    # In real usage, user would inject their adapter here
    adapter = MockCloudAdapter()
    return PrivacyEnforcedCloudModel(adapter)
