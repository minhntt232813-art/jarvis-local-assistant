"""Critic: reviews worker output and finds flaws.

The critic does NOT decide success alone - it proposes issues for the Evaluator to verify.
"""
from typing import Any, Dict, List

class Critic:
    """Reviews solutions for logical errors, security issues, and policy violations."""

    def review(self, task: str, solution: str, tools_used: List[str]) -> Dict[str, Any]:
        issues = []

        # Check for secrets in output
        from jarvis.security.privacy_gateway import gateway, DataClass
        classification, findings = gateway.scan(solution)
        if classification == DataClass.PRIVATE and findings:
            issues.append({
                "severity": "critical",
                "category": "privacy_leak",
                "message": f"Output may contain private data: {[f['type'] for f in findings]}"
            })

        # Check for dangerous code patterns if python was used
        if "python" in tools_used:
            dangerous = ["os.system", "subprocess", "eval(", "exec(", "__import__", "open('/", "import socket"]
            for d in dangerous:
                if d in solution:
                    issues.append({
                        "severity": "high",
                        "category": "dangerous_code",
                        "message": f"Suspicious pattern found in output: {d}"
                    })

        # Check for contradictions (basic)
        if "error" in solution.lower() and "success" in solution.lower():
            issues.append({
                "severity": "medium",
                "category": "contradiction",
                "message": "Output contains both 'error' and 'success' - ambiguous result."
            })

        # Check length / emptiness
        if len(solution.strip()) < 10:
            issues.append({
                "severity": "medium",
                "category": "empty_output",
                "message": "Output is suspiciously short."
            })

        return {
            "passed": len(issues) == 0,
            "issues": issues,
            "reviewed_at": __import__("datetime").datetime.utcnow().isoformat()
        }
