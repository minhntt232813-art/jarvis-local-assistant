"""Privacy Gateway - mandatory layer before any cloud request.

Scans input for secrets, PII, and confidential markers.
Implements fail-safe: UNKNOWN -> PRIVATE.
"""
import re
from typing import List, Tuple, Optional
from enum import Enum

class DataClass(Enum):
    PUBLIC = "public"
    INTERNAL = "internal"
    PRIVATE = "private"
    UNKNOWN = "unknown"

class PrivacyGateway:
    """Scans text and classifies data sensitivity."""

    # Patterns for quick heuristic scan (Presidio is preferred if installed)
    SECRET_PATTERNS = [
        (r"sk-[a-zA-Z0-9]{20,}", "api_key"),
        (r"ghp_[a-zA-Z0-9]{36}", "github_token"),
        (r"AKIA[0-9A-Z]{16}", "aws_key"),
        (r"\b\d{4}[ -]?\d{4}[ -]?\d{4}[ -]?\d{4}\b", "credit_card"),  # basic
        (r"\b\d{9}\b", "ssn_like"),  # simplistic
        (r"password\s*[:=]\s*\S+", "password"),
        (r"api[_-]?key\s*[:=]\s*\S+", "api_key"),
    ]

    CONFIDENTIAL_MARKERS = [
        "confidential", "internal only", "do not share",
        "proprietary", "trade secret", "mật", "nội bộ"
    ]

    def __init__(self):
        self._presidio_available = False
        try:
            from presidio_analyzer import AnalyzerEngine
            self.analyzer = AnalyzerEngine()
            self._presidio_available = True
        except Exception:
            self.analyzer = None

    def scan(self, text: str) -> Tuple[DataClass, List[dict]]:
        """Scan text and return (classification, findings).

        Fail-safe: if uncertain, returns PRIVATE.
        """
        findings = []
        text_lower = text.lower()

        # Heuristic regex scan
        for pattern, entity_type in self.SECRET_PATTERNS:
            for match in re.finditer(pattern, text, re.IGNORECASE):
                findings.append({
                    "type": entity_type,
                    "start": match.start(),
                    "end": match.end(),
                    "confidence": 0.9,
                    "method": "regex"
                })

        # Confidential markers
        for marker in self.CONFIDENTIAL_MARKERS:
            if marker in text_lower:
                findings.append({
                    "type": "confidential_marker",
                    "marker": marker,
                    "confidence": 0.85,
                    "method": "keyword"
                })

        # Presidio deep scan
        if self._presidio_available and self.analyzer:
            try:
                results = self.analyzer.analyze(text=text, language="en")
                for r in results:
                    findings.append({
                        "type": r.entity_type,
                        "start": r.start,
                        "end": r.end,
                        "confidence": r.score,
                        "method": "presidio"
                    })
            except Exception:
                pass

        # Classification logic
        if findings:
            # If any secret-like finding -> PRIVATE
            secret_types = {"api_key", "github_token", "aws_key", "password", "credit_card", "ssn_like"}
            if any(f["type"] in secret_types for f in findings):
                return DataClass.PRIVATE, findings
            # If confidential markers or PII -> INTERNAL (needs redaction) or PRIVATE
            if any(f["type"] == "confidential_marker" for f in findings):
                return DataClass.PRIVATE, findings
            # General PII -> INTERNAL (could be redacted)
            return DataClass.INTERNAL, findings

        # No findings but text is very short or lacks context -> UNKNOWN -> PRIVATE (fail-safe)
        if len(text.strip()) < 20:
            return DataClass.UNKNOWN, findings

        return DataClass.PUBLIC, findings

    def redact(self, text: str) -> str:
        """Simple redaction for INTERNAL data before cloud send.
        Returns redacted text."""
        redacted = text
        # Redact emails
        redacted = re.sub(r"\S+@\S+", "[EMAIL_REDACTED]", redacted)
        # Redact phone numbers (simple)
        redacted = re.sub(r"\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b", "[PHONE_REDACTED]", redacted)
        # Redact API keys
        redacted = re.sub(r"sk-[a-zA-Z0-9]{20,}", "[API_KEY_REDACTED]", redacted)
        return redacted

gateway = PrivacyGateway()
