"""Harness core: propose -> verify deterministically -> record evidence.

Design (transferred from our VerifyGate / TwinGuard work):
- A model adapter proposes an answer; the harness never trusts it.
- Deterministic checks (units, bounds, equilibrium residuals) decide
  PASS/FAIL and name every failure.
- Failed proposals get structured feedback and a bounded retry budget;
  exhausting the budget returns FAIL with the full evidence trail
  instead of looping or guessing.
- Every proposal, verdict, and retry is appended to a SHA-256
  hash-chained evidence log: identical runs produce identical hashes,
  and mutating any record breaks verification.
Pure standard library; no wall-clock, no randomness.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

from .checks import check_bounds, check_equilibrium, check_units


def _canon(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


class EvidenceChain:
    def __init__(self):
        self.records = []
        self._prev = "GENESIS"

    def append(self, kind: str, payload: dict) -> dict:
        rec = {"seq": len(self.records), "kind": kind,
               "payload": payload, "prev": self._prev}
        rec["hash"] = hashlib.sha256(_canon(rec).encode()).hexdigest()
        self._prev = rec["hash"]
        self.records.append(rec)
        return rec

    def verify(self) -> bool:
        prev = "GENESIS"
        for rec in self.records:
            body = {k: v for k, v in rec.items() if k != "hash"}
            if body["prev"] != prev:
                return False
            if hashlib.sha256(_canon(body).encode()).hexdigest() != rec["hash"]:
                return False
            prev = rec["hash"]
        return True


@dataclass
class Task:
    task_id: str
    prompt: str
    expected_unit: str
    bounds: dict = field(default_factory=dict)
    equilibrium_tol: float = 1e-6
    max_attempts: int = 3


@dataclass
class Verdict:
    task_id: str
    passed: bool
    attempts: int
    answer: dict | None
    failures: list
    evidence_records: int
    evidence_chain_valid: bool


class Harness:
    """adapter: callable(task, feedback: list[str]) -> answer dict."""

    def __init__(self, adapter):
        self.adapter = adapter
        self.evidence = EvidenceChain()

    def _verify(self, task: Task, answer) -> list:
        if not isinstance(answer, dict):
            return ["adapter did not return an answer object"]
        failures = []
        for ok, f in (check_units(answer, task.expected_unit),
                      check_bounds(answer, task.bounds),
                      check_equilibrium(answer, task.equilibrium_tol)):
            if not ok:
                failures.extend(f)
        return failures

    def solve(self, task: Task) -> Verdict:
        feedback: list = []
        answer = None
        failures: list = []
        for attempt in range(1, task.max_attempts + 1):
            answer = self.adapter(task, feedback)
            failures = self._verify(task, answer)
            self.evidence.append("attempt", {
                "task_id": task.task_id, "attempt": attempt,
                "answer": answer, "failures": failures,
                "passed": not failures,
            })
            if not failures:
                return Verdict(task.task_id, True, attempt, answer, [],
                               len(self.evidence.records),
                               self.evidence.verify())
            feedback = failures
        self.evidence.append("exhausted", {
            "task_id": task.task_id, "attempts": task.max_attempts,
            "final_failures": failures,
        })
        return Verdict(task.task_id, False, task.max_attempts, answer,
                       failures, len(self.evidence.records),
                       self.evidence.verify())
