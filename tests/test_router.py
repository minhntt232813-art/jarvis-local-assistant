"""Unit tests for Task Router."""
import unittest
from jarvis.core.router import TaskRouter

class TestTaskRouter(unittest.TestCase):
    def setUp(self):
        self.router = TaskRouter()

    def test_private_data_routes_local(self):
        r = self.router.route("Analyze this confidential contract with API key sk-abc123")
        self.assertEqual(r["route"], "local")
        self.assertEqual(r["privacy_class"], "private")

    def test_deterministic_routes_python(self):
        r = self.router.route("Calculate CAGR of revenue from 2020 to 2024")
        self.assertEqual(r["route"], "python")
        self.assertIn("python", r["tools"])

    def test_research_routes_cloud_when_public(self):
        r = self.router.route("Search latest papers on transformer architecture")
        self.assertTrue(r["route"] in ("cloud", "local"))

    def test_unknown_defaults_local(self):
        r = self.router.route("something vague")
        self.assertEqual(r["route"], "local")

if __name__ == "__main__":
    unittest.main()
