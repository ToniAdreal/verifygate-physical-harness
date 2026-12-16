"""Harness tests. Run: python3 tests/test_harness.py (exit 0 = pass)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from harness import solve_task, stub_adapter  # noqa: E402
from harness_pkg.core import Harness, Task  # noqa: E402
from harness_pkg.checks import check_units  # noqa: E402


def check(name, cond):
    print(f"{'PASS' if cond else 'FAIL'}: {name}")
    if not cond:
        raise SystemExit(1)


TASK = {"task_id": "t1", "prompt": "beam reaction", "expected_unit": "N",
        "bounds": {"min": 0.0, "max": 10000.0}}


def scripted_adapter(answers):
    state = {"i": 0}

    def adapter(task, feedback):
        ans = answers[min(state["i"], len(answers) - 1)]
        state["i"] += 1
        return ans
    return adapter


# 1. Stub adapter passes a well-formed task on attempt 1
r = solve_task(TASK)
check("stub passes well-formed task", r["passed"] is True and r["attempts"] == 1)
check("evidence chain valid", r["evidence_chain_valid"] is True)

# 2. Wrong-dimension unit fails deterministically and names the failure
bad = {"value": 500.0, "unit": "Pa", "residuals": {"sum_Fx": 0.0}}
r = solve_task(TASK, adapter=scripted_adapter([bad]))
check("wrong-dimension unit fails", r["passed"] is False)
check("failure names unit mismatch", any("dims" in f for f in r["failures"]))

# 3. Retry with feedback: fail once, then pass
good = {"value": 500.0, "unit": "N", "residuals": {"sum_Fx": 0.0}}
r = solve_task(TASK, adapter=scripted_adapter([bad, good]))
check("retry after feedback passes", r["passed"] is True and r["attempts"] == 2)

# 4. Budget exhaustion returns FAIL, never loops
r = solve_task({**TASK, "max_attempts": 3}, adapter=scripted_adapter([bad]))
check("budget exhaustion fails cleanly",
      r["passed"] is False and r["attempts"] == 3)

# 5. Out-of-bounds value refused
oob = {"value": 99999.0, "unit": "N"}
r = solve_task(TASK, adapter=scripted_adapter([oob]))
check("out-of-bounds refused",
      r["passed"] is False and any("maximum" in f for f in r["failures"]))

# 6. Non-balanced residuals refused
unbal = {"value": 500.0, "unit": "N", "residuals": {"sum_Fy": 12.5}}
r = solve_task(TASK, adapter=scripted_adapter([unbal]))
check("unbalanced residuals refused",
      r["passed"] is False and any("sum_Fy" in f for f in r["failures"]))

# 7. Dimensional equivalence: N*m and J share dims
ok, _ = check_units({"unit": "N*m"}, "J")
check("N*m dimensionally equals J", ok is True)

# 8. Deterministic replay: identical hashes across identical runs
def hashes():
    h = Harness(scripted_adapter([bad, good]))
    h.solve(Task("t1", "p", "N", {"min": 0.0, "max": 10000.0}))
    return [rec["hash"] for rec in h.evidence.records]
check("identical runs identical hashes", hashes() == hashes())

# 9. Tamper breaks verification
h = Harness(stub_adapter)
h.solve(Task("t1", "p", "N", {"min": 0.0, "max": 10000.0}))
check("untampered chain verifies", h.evidence.verify() is True)
h.evidence.records[0]["payload"]["passed"] = False
check("tampered chain fails", h.evidence.verify() is False)

# 10. Non-object adapter output handled as failure, not crash
r = solve_task(TASK, adapter=lambda task, fb: "five hundred newtons")
check("non-object answer fails cleanly", r["passed"] is False)

print("HARNESS TESTS PASSED")
