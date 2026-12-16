# verifygate-physical-harness

A deterministic agent harness for physical-engineering tasks, built for
Google's **Agent Harness on Physical-Engineering's Last Exam** (Kaggle
Stage 1). The design transfers our VerifyGate/TwinGuard pattern —
*propose, verify deterministically, record replayable evidence* — from
robot-policy safety to engineering-answer verification.

## Problem

A language model can produce a plausible engineering answer with the
wrong unit, an impossible magnitude, or unbalanced force residuals.
Asking the same model "is this right?" does not fix that. The harness
treats every model output as an untrusted proposal and lets
deterministic rules decide.

## Approach

1. **Propose.** A model adapter returns a structured answer
   (`value`, `unit`, optional `residuals`).
2. **Verify (deterministic, named failures).**
   - *Dimensional analysis:* the answer unit's SI dimension vector must
     equal the expected unit's (N·m ≡ J passes; Pa for a force fails).
   - *Physical bounds:* value inside the task's declared min/max and
     sign constraints.
   - *Equilibrium:* reported force/moment residuals must balance to
     the task tolerance.
3. **Bounded retry with feedback.** Failures are returned to the
   adapter as structured feedback; after `max_attempts` the harness
   returns FAIL with the full trail instead of looping or guessing.
4. **Replayable evidence.** Every attempt is appended to a SHA-256
   hash-chained log. Identical runs produce identical hashes;
   mutating any record breaks verification.

## Run it

```bash
python3 tests/test_harness.py     # 13 checks, expect HARNESS TESTS PASSED
python3 harness.py                # demo task through the stub adapter
python3 serve.py 8765             # POST /solve with a task JSON
```

Standard library only; no API key needed for local tests.

## Honest scope (Stage 1 skeleton)

- The bundled adapter is a deterministic stub (mid-bounds value,
  correct unit). It exists so the harness is fully testable offline;
  it claims no task competence. Stage 2 replaces it with the
  sponsored-model adapter behind the same interface — verification
  and evidence behaviour do not change.
- Checks cover units, bounds, and equilibrium residuals. They do not
  verify derivations, constitutive models, or numeric accuracy
  against a hidden reference; those need task-specific oracles.
- The unit table covers common mechanics units; extending it is data,
  not architecture.

## Layout

- `harness_pkg/checks.py` — deterministic checks (pure functions)
- `harness_pkg/core.py` — propose/verify/retry loop + evidence chain
- `harness.py` / `serve.py` — competition entry points
- `submission.yaml` — Stage 1 packaging descriptor
- `tests/test_harness.py` — 13 checks (retry, exhaustion, tamper, replay)
