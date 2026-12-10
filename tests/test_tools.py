"""Unit tests for Tools."""
import unittest
from jarvis.tools.registry import registry
from jarvis.tools.python_tool import run_python
from jarvis.tools.filesystem_tool import write_file, read_file, delete_file

class TestTools(unittest.TestCase):
    def test_python_tool(self):
        r = run_python("print(2+2)")
        self.assertTrue(r["success"])
        self.assertIn("4", r["output"])

    def test_filesystem_tool(self):
        w = write_file("test.txt", "hello jarvis", classification="sandbox")
        self.assertTrue(w["success"])
        r = read_file("test.txt", classification="sandbox")
        self.assertTrue(r["success"])
        self.assertEqual(r["content"], "hello jarvis")
        d = delete_file("test.txt", classification="sandbox")
        self.assertTrue(d["success"])

if __name__ == "__main__":
    unittest.main()
