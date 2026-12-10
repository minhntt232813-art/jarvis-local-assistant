"""Planner: breaks a goal into multi-step executable plans.

Supports:
  1. Procedural memory recall - reuse known workflows
  2. LLM-based planning - generate plan via local model
  3. Context interpolation - steps can reference outputs of previous steps
"""
import json
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from jarvis.core.config import config
from jarvis.models.local_model import LocalModel
from jarvis.memory.procedural import ProceduralMemory
from jarvis.memory.failure import FailureMemory


@dataclass
class Step:
    """A single executable step in a plan."""
    step_id: int
    tool: str  # e.g. "python", "read_file", "write_file", "local_model"
    description: str
    inputs: Dict[str, Any] = field(default_factory=dict)
    expected_output: str = ""
    depends_on: List[int] = field(default_factory=list)


@dataclass
class Plan:
    """A sequence of steps to achieve a goal."""
    goal: str
    steps: List[Step]
    source: str  # "procedural_memory", "llm", "fallback"


class Planner:
    """Generates execution plans for tasks."""

    def __init__(self):
        self.local_model = LocalModel()
        self.procedural = ProceduralMemory()
        self.failure = FailureMemory()

    def create_plan(self, goal: str, route: Dict[str, Any]) -> Plan:
        """Create a plan for the given goal."""
        # 1. Try procedural memory
        procedural_plan = self._try_procedural_memory(goal)
        if procedural_plan:
            procedural_plan.goal = goal
            return procedural_plan

        # 2. Try LLM planning for multi-step tasks
        llm_plan = self._llm_plan(goal, route)
        if llm_plan and len(llm_plan.steps) > 1:
            return llm_plan

        # 3. Fallback: single-step plan based on router decision
        return self._fallback_plan(goal, route)

    def _try_procedural_memory(self, goal: str) -> Optional[Plan]:
        """Search procedural memory for a matching workflow."""
        # Simple keyword match against all stored workflows
        goal_lower = goal.lower()
        workflows = self.procedural.list_all()
        best_match = None
        best_score = 0

        for wf in workflows:
            context = (wf.get("context") or "").lower()
            name = (wf.get("name") or "").lower()
            score = 0
            # Simple overlap scoring
            goal_words = set(goal_lower.split())
            context_words = set(context.split())
            overlap = len(goal_words & context_words)
            score += overlap
            if name in goal_lower or goal_lower in context:
                score += 5
            if score > best_score and score >= 2:
                best_score = score
                best_match = wf

        if best_match:
            steps_data = best_match.get("steps", [])
            steps = []
            for i, step_data in enumerate(steps_data):
                if isinstance(step_data, str):
                    # Legacy format: just description strings
                    steps.append(Step(
                        step_id=i,
                        tool="local_model",
                        description=step_data,
                        inputs={"prompt": step_data}
                    ))
                elif isinstance(step_data, dict):
                    steps.append(Step(
                        step_id=i,
                        tool=step_data.get("tool", "local_model"),
                        description=step_data.get("description", ""),
                        inputs=step_data.get("inputs", {}),
                        expected_output=step_data.get("expected_output", "")
                    ))
            return Plan(goal=goal, steps=steps, source="procedural_memory")
        return None

    def _llm_plan(self, goal: str, route: Dict[str, Any]) -> Optional[Plan]:
        """Use local LLM to generate a multi-step plan."""
        # Check if planning is enabled and model is available
        if not getattr(self.local_model, "is_loaded", False):
            return None

        # Check if task seems complex enough to need planning
        simple_indicators = [
            "calculate", "tính", "sum", "mean", "cagr", "2+2",
            "hello", "hi", "xin chào"
        ]
        goal_lower = goal.lower()
        if any(ind in goal_lower for ind in simple_indicators) and len(goal) < 100:
            return None  # Simple tasks don't need multi-step planning

        # Query failure memory for relevant past failures
        failure_hints = self.failure.recall(keyword=goal_lower[:20], limit=3)
        failure_text = ""
        if failure_hints:
            failure_text = "\n".join(
                f"- Past failure: {f.get('cause','')} | Fix: {f.get('fix','')}"
                for f in failure_hints[:2]
            )

        prompt = f"""You are JARVIS Planner. Break the following task into clear executable steps.
Each step must use ONE tool from: python, read_file, write_file, local_model, cloud_model.

Task: {goal}
Route: {route.get('route', 'local')}
{failure_text}

Return a JSON array like this (no markdown, just JSON):
[
  {{
    "tool": "python",
    "description": "Calculate the CAGR",
    "inputs": {{"code": "import math; ..."}},
    "expected_output": "A numeric result"
  }},
  {{
    "tool": "local_model",
    "description": "Explain the result",
    "inputs": {{"prompt": "Explain CAGR of X%"}},
    "expected_output": "Clear explanation in user's language"
  }}
]

Rules:
- Max 5 steps
- Each step must be atomic
- Use "python" for calculations, data analysis
- Use "read_file" to read documents
- Use "write_file" to save results
- Use "local_model" for reasoning, summarization, translation
- If the task is simple (1 step), return only 1 step
"""
        try:
            raw = self.local_model.generate(prompt, max_tokens=2048, temperature=0.3)
            steps_data = self._parse_json_steps(raw)
            if not steps_data:
                return None

            steps = []
            for i, sd in enumerate(steps_data):
                steps.append(Step(
                    step_id=i,
                    tool=sd.get("tool", "local_model"),
                    description=sd.get("description", ""),
                    inputs=sd.get("inputs", {}),
                    expected_output=sd.get("expected_output", "")
                ))
            return Plan(goal=goal, steps=steps, source="llm")
        except Exception as e:
            # If LLM planning fails, return None to trigger fallback
            return None

    def _fallback_plan(self, goal: str, route: Dict[str, Any]) -> Plan:
        """Create a single-step plan based on router decision."""
        route_name = route.get("route", "local")
        if route_name == "python":
            step = Step(
                step_id=0,
                tool="python",
                description=f"Execute Python to solve: {goal}",
                inputs={"code_prompt": goal},
                expected_output="Computation result"
            )
        elif route_name == "cloud" and route.get("model") == "cloud":
            step = Step(
                step_id=0,
                tool="cloud_model",
                description=f"Use cloud model for: {goal}",
                inputs={"prompt": goal},
                expected_output="Research result"
            )
        else:
            step = Step(
                step_id=0,
                tool="local_model",
                description=f"Use local model for: {goal}",
                inputs={"prompt": goal},
                expected_output="Reasoning result"
            )
        return Plan(goal=goal, steps=[step], source="fallback")

    def _parse_json_steps(self, text: str) -> List[Dict[str, Any]]:
        """Extract JSON array from LLM output."""
        # Try to find JSON array in the text
        text = text.strip()
        # Remove markdown code blocks if present
        if "```json" in text:
            text = text.split("```json")[1].split("```")[0].strip()
        elif "```" in text:
            text = text.split("```")[1].split("```")[0].strip()

        try:
            data = json.loads(text)
            if isinstance(data, list):
                return data
            if isinstance(data, dict) and "steps" in data:
                return data["steps"]
        except json.JSONDecodeError:
            pass

        # Fallback: try regex to extract JSON array
        match = re.search(r'\[.*\]', text, re.DOTALL)
        if match:
            try:
                data = json.loads(match.group())
                if isinstance(data, list):
                    return data
            except json.JSONDecodeError:
                pass

        return []

    def interpolate_inputs(self, step: Step, step_results: Dict[int, Dict[str, Any]]) -> Dict[str, Any]:
        """Replace {{step_N.output}} or {{step_N.code}} in inputs with actual values."""
        def interpolate_value(value):
            if isinstance(value, str):
                # Find patterns like {{step_0.output}}
                pattern = r'\{\{step_(\d+)\.(\w+)\}\}'
                def replacer(m):
                    ref_step_id = int(m.group(1))
                    field_name = m.group(2)
                    if ref_step_id in step_results:
                        result = step_results[ref_step_id]
                        if field_name in result:
                            return str(result[field_name])
                        if "output" in result:
                            return str(result["output"])
                    return m.group(0)  # keep original if not found
                return re.sub(pattern, replacer, value)
            elif isinstance(value, dict):
                return {k: interpolate_value(v) for k, v in value.items()}
            elif isinstance(value, list):
                return [interpolate_value(v) for v in value]
            return value

        return {k: interpolate_value(v) for k, v in step.inputs.items()}
