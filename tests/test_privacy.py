"""Unit tests for Privacy Gateway."""
import unittest
from jarvis.security.privacy_gateway import gateway, DataClass

class TestPrivacyGateway(unittest.TestCase):
    def test_detects_api_key(self):
        cls, findings = gateway.scan("My key is sk-abcdefghijklmnopqrstuvwxyz123456")
        self.assertEqual(cls, DataClass.PRIVATE)
        self.assertTrue(any(f["type"] == "api_key" for f in findings))

    def test_public_text(self):
        cls, findings = gateway.scan("What is the capital of France?")
        self.assertEqual(cls, DataClass.PUBLIC)
        self.assertEqual(len(findings), 0)

    def test_fail_safe_unknown(self):
        cls, findings = gateway.scan("hi")
        self.assertEqual(cls, DataClass.UNKNOWN)

if __name__ == "__main__":
    unittest.main()
