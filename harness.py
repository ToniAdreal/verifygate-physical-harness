"""Entry point expected by the competition packaging (harness.py).

Exposes solve_task(task_dict, adapter) -> verdict dict. The default
adapter is a deterministic stub used for local tests; Stage 2 wiring
replaces it with the sponsored-model adapter behind the same
interface, so verification and evidence behaviour do not change.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from harness_pkg.core import Harness, Task  # noqa: E402


def stub_adapter(task, feedback):
    """Deterministic placeholder: echoes a mid-bounds, correctly-united
    answer. Exists so the harness is testable offline with no API key;
    it is not a solver and claims no task competence."""
    lo = task.bounds.get("min", 0.0)
    hi = task.bounds.get("max", lo + 1.0)
    return {"value": (lo + hi) / 2.0, "unit": task.expected_unit,
            "residuals": {"sum_Fx": 0.0, "sum_Fy": 0.0}}


def solve_task(task_dict: dict, adapter=stub_adapter) -> dict:
    task = Task(
        task_id=task_dict["task_id"],
        prompt=task_dict.get("prompt", ""),
        expected_unit=task_dict["expected_unit"],
        bounds=task_dict.get("bounds", {}),
        equilibrium_tol=task_dict.get("equilibrium_tol", 1e-6),
        max_attempts=task_dict.get("max_attempts", 3),
    )
    verdict = Harness(adapter).solve(task)
    return {
        "task_id": verdict.task_id,
        "passed": verdict.passed,
        "attempts": verdict.attempts,
        "answer": verdict.answer,
        "failures": verdict.failures,
        "evidence_records": verdict.evidence_records,
        "evidence_chain_valid": verdict.evidence_chain_valid,
    }


if __name__ == "__main__":
    demo = {"task_id": "demo-beam-reaction",
            "prompt": "Support reaction of a simply supported beam (N)",
            "expected_unit": "N", "bounds": {"min": 0.0, "max": 10000.0}}
    print(solve_task(demo))
