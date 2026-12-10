"""Evaluator: verifies solutions with deterministic checks.

Prioritizes tool-based verification over subjective judgment.
"""
from typing import Any, Dict, List, Optional

class Evaluator:
    """Evaluates task completion against objective criteria."""

    def evaluate(self, task: str, solution: str, tools_used: List[str],
                 expected: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        checks = []
        passed = True

        # 1. Output exists and is non-empty
        has_output = solution is not None and len(str(solution).strip()) > 0
        checks.append({"name": "has_output", "passed": has_output})
        passed = passed and has_output

        # 2. Python execution check
        if "python" in tools_used:
            # If python tool was used, verify output is present and does not contain uncaught traceback/error
            has_no_uncaught_error = not solution.startswith("ERROR:") and "Traceback (most recent call last)" not in solution
            has_python_result = has_output and has_no_uncaught_error
            checks.append({"name": "python_result_present", "passed": has_python_result})
            passed = passed and has_python_result

        # 3. Privacy check
        from jarvis.security.privacy_gateway import gateway, DataClass
        classification, _ = gateway.scan(str(solution))
        privacy_pass = classification != DataClass.PRIVATE
        checks.append({"name": "no_privacy_leak", "passed": privacy_pass})
        passed = passed and privacy_pass

        # 4. Critic issues check
        from jarvis.evolution.critic import Critic
        critic = Critic()
        review = critic.review(task, solution, tools_used)
        no_critical_issues = not any(i["severity"] == "critical" for i in review["issues"])
        checks.append({"name": "no_critical_critic_issues", "passed": no_critical_issues})
        passed = passed and no_critical_issues

        # 5. Expected criteria (if provided)
        if expected:
            for key, val in expected.items():
                match = str(val).lower() in solution.lower()
                checks.append({"name": f"expected_{key}", "passed": match})
                passed = passed and match

        return {
            "passed": passed,
            "checks": checks,
            "critic_review": review,
            "evaluated_at": __import__("datetime").datetime.utcnow().isoformat()
        }
