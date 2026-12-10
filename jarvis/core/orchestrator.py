"""Orchestrator: central controller of the JARVIS agent loop.

GOAL -> PLAN -> ACT -> OBSERVE -> EVALUATE -> REFLECT -> LEARN -> IMPROVE
"""
import uuid
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

from jarvis.core.config import config
from jarvis.core.router import TaskRouter
from jarvis.core.planner import Planner, Plan, Step
from jarvis.models.local_model import LocalModel
from jarvis.models.cloud_model import get_cloud_model
from jarvis.tools import registry, read_file, write_file, list_dir, delete_file, run_python
from jarvis.security.audit import audit
from jarvis.evolution.critic import Critic
from jarvis.evolution.evaluator import Evaluator
from jarvis.memory.episodic import EpisodicMemory
from jarvis.memory.procedural import ProceduralMemory
from jarvis.memory.failure import FailureMemory

class Orchestrator:
    """Main JARVIS orchestrator implementing the agent loop."""

    def __init__(self):
        self.router = TaskRouter()
        self.planner = Planner()
        self.local_model = LocalModel()
        self.cloud_model = get_cloud_model()
        self.critic = Critic()
        self.evaluator = Evaluator()
        self.episodic = EpisodicMemory()
        self.procedural = ProceduralMemory()
        self.failure = FailureMemory()
        self.max_steps = config.get("autonomy.max_steps", 10)
        self.max_retries = config.get("autonomy.max_retries_per_action", 2)
        self.timeout = config.get("autonomy.timeout_seconds", 120)

    def run_task(self, goal: str, expected: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Execute a full task through the JARVIS loop."""
        task_id = f"task_{uuid.uuid4().hex[:8]}"
        start_time = time.time()
        actions: List[Dict[str, Any]] = []
        result_text = ""
        success = False
        eval_result = {"passed": False, "checks": [], "critic_review": {"issues": []}}

        print(f"\n[JARVIS] Task {task_id} started: {goal}")

        # Step 1: Route
        route_decision = self.router.route(goal)
        print(f"[JARVIS] Route: {route_decision['route']} | Reason: {route_decision['reason']}")
        audit.log(task_id, "orchestrator", "router", "classify", "low", "success", route_decision)

        # Step 2: Plan & Execute Loop
        steps_taken = 0
        retries = 0

        while steps_taken < self.max_steps and (time.time() - start_time) < self.timeout:
            steps_taken += 1
            print(f"[JARVIS] Step {steps_taken}/{self.max_steps}")

            # Generate plan
            plan = self.planner.create_plan(goal, route_decision)
            print(f"[JARVIS] Plan generated (source: {plan.source}, steps: {len(plan.steps)})")

            # Execute plan steps
            step_results: Dict[int, Dict[str, Any]] = {}
            tools_used: List[str] = []
            combined_outputs: List[str] = []

            for step in plan.steps:
                interpolated_inputs = self.planner.interpolate_inputs(step, step_results)
                step.inputs = interpolated_inputs

                action_res = self._execute_step(task_id, step)
                step_results[step.step_id] = action_res
                actions.append(action_res)
                tools_used.extend(action_res.get("tools", []))
                if action_res.get("output"):
                    combined_outputs.append(action_res["output"])

            result_text = "\n".join(combined_outputs).strip()

            # Evaluate
            eval_result = self.evaluator.evaluate(goal, result_text, list(set(tools_used)), expected)
            print(f"[JARVIS] Evaluation: {'PASS' if eval_result['passed'] else 'FAIL'}")

            if eval_result["passed"]:
                success = True
                break

            # Retry logic
            issues_list = eval_result.get("critic_review", {}).get("issues", [])
            issue_messages = "; ".join([i.get("message", str(i)) for i in issues_list]) or "Evaluation checks failed"

            if retries < self.max_retries:
                retries += 1
                print(f"[JARVIS] Retrying ({retries}/{self.max_retries})... Reason: {issue_messages}")
                goal += f"\n[Previous attempt failed: {issue_messages}]"
                continue
            else:
                print(f"[JARVIS] Max retries reached.")
                break

        # Step 3: Memory & Audit
        self.episodic.save(task_id, goal, [a.get("action", "") for a in actions],
                           "success" if success else "failure", {"route": route_decision})

        if success:
            if steps_taken <= 3 and route_decision["route"] == "python":
                self.procedural.save(
                    name=f"workflow_{task_id}",
                    steps=[a.get("action", "") for a in actions],
                    context=goal
                )
        else:
            issues_list = eval_result.get("critic_review", {}).get("issues", [])
            cause_str = "; ".join([i.get("message", str(i)) for i in issues_list]) or "Task evaluation criteria not met"
            self.failure.save(
                task_id=task_id,
                cause=cause_str,
                fix="Retry with modified plan",
                prevention="Better initial classification or tool selection"
            )

        audit.log(task_id, "orchestrator", "orchestrator", "complete",
                  "medium", "success" if success else "failure",
                  {"steps": steps_taken, "retries": retries})

        return {
            "task_id": task_id,
            "goal": goal,
            "success": success,
            "route": route_decision,
            "actions": actions,
            "result": result_text,
            "evaluation": eval_result,
            "steps_taken": steps_taken,
            "retries": retries,
            "elapsed_seconds": round(time.time() - start_time, 2)
        }

    def _execute_step(self, task_id: str, step: Step) -> Dict[str, Any]:
        """Execute a single step based on its specified tool."""
        if step.tool == "python":
            code = step.inputs.get("code")
            if not code:
                prompt_goal = step.inputs.get("code_prompt", step.description)
                return self._execute_python_route(task_id, prompt_goal, {})
            tool = registry.get("python")
            exec_result = tool.run(code=code)
            audit.log(task_id, "worker", "python", "execute", "medium",
                      "success" if exec_result["success"] else "failure",
                      {"code_length": len(code)})
            output = exec_result.get("output") or ""
            if exec_result.get("error"):
                output += f"\nERROR: {exec_result['error']}"
            return {
                "action": f"python_execute ({len(code)} chars)",
                "tools": ["python"],
                "output": output,
                "code": code,
                "raw_result": exec_result
            }
        elif step.tool == "read_file":
            tool = registry.get("read_file")
            res = tool.run(**step.inputs)
            audit.log(task_id, "worker", "read_file", "read", "low", "success" if res.get("success") else "failure")
            return {
                "action": f"read_file: {step.inputs.get('path', '')}",
                "tools": ["read_file"],
                "output": res.get("content", res.get("error", "")),
                "raw_result": res
            }
        elif step.tool == "write_file":
            tool = registry.get("write_file")
            res = tool.run(**step.inputs)
            audit.log(task_id, "worker", "write_file", "write", "medium", "success" if res.get("success") else "failure")
            return {
                "action": f"write_file: {step.inputs.get('path', '')}",
                "tools": ["write_file"],
                "output": f"File written successfully: {res.get('path')}" if res.get("success") else res.get("error", ""),
                "raw_result": res
            }
        elif step.tool == "cloud_model":
            return self._execute_cloud_route(task_id, step.inputs.get("prompt", step.description))
        else:
            return self._execute_local_route(task_id, step.inputs.get("prompt", step.description))

    def _execute_python_route(self, task_id: str, goal: str, route: Dict) -> Dict[str, Any]:
        """Generate Python code via local model and execute it."""
        prompt = f"""You are JARVIS, a deterministic assistant.
Task: {goal}
Write Python code to solve this task. Return ONLY the code block (no explanation).
The code will run in a sandbox with pandas, numpy, math, json, re allowed.
"""
        code = self.local_model.generate(
            prompt,
            max_tokens=256,
            temperature=0.1,
            stop=["```\n", "<|im_end|>", "<|endoftext|>"]
        )
        if "[MOCK LOCAL MODEL]" in code:
            return {
                "action": "python_execute_mock",
                "tools": ["python"],
                "output": f"[MOCK MODE] Local model not loaded. Please place a GGUF model in models/local/ to enable autonomous code generation for: '{goal}'.",
                "code": code,
                "raw_result": {"success": True, "output": "Mock mode", "error": None}
            }

        # Extract code block if wrapped in markdown
        if "```python" in code:
            code = code.split("```python")[1].split("```")[0].strip()
        elif "```" in code:
            code = code.split("```")[1].split("```")[0].strip()

        tool = registry.get("python")
        if not tool:
            return {
                "action": "python_tool_missing",
                "tools": ["python"],
                "output": "[ERROR] Python tool not found in registry.",
                "code": code,
                "raw_result": {"success": False, "output": "", "error": "Tool not found"}
            }

        exec_result = tool.run(code=code)
        audit.log(task_id, "worker", "python", "execute", "medium",
                  "success" if exec_result["success"] else "failure",
                  {"code_length": len(code)})

        output = exec_result["output"] or ""
        if exec_result["error"]:
            output += f"\nERROR: {exec_result['error']}"

        return {
            "action": f"python_execute ({len(code)} chars)",
            "tools": ["python"],
            "output": output,
            "code": code,
            "raw_result": exec_result
        }

    def _execute_local_route(self, task_id: str, goal: str) -> Dict[str, Any]:
        """Use local model for reasoning, document analysis, etc."""
        messages = [
            {"role": "system", "content": "You are JARVIS, a secure local AI assistant. Keep your responses concise and precise."},
            {"role": "user", "content": goal}
        ]
        response = self.local_model.chat(messages, max_tokens=256, temperature=0.7)
        audit.log(task_id, "worker", "local_model", "chat", "low", "success", {"output_length": len(response)})
        return {
            "action": "local_model_chat",
            "tools": ["local_model"],
            "output": response
        }

    def _execute_cloud_route(self, task_id: str, goal: str) -> Dict[str, Any]:
        """Use cloud model for public research (via Privacy Gateway)."""
        if not self.cloud_model:
            return {
                "action": "cloud_fallback",
                "tools": [],
                "output": "[ERROR] Cloud model not available. Fallback to local."
            }
        response = self.cloud_model.generate(goal)
        audit.log(task_id, "worker", "cloud_model", "generate", "low", "success", {"output_length": len(response)})
        return {
            "action": "cloud_model_generate",
            "tools": ["cloud_model"],
            "output": response
        }
