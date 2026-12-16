# VerifyGate Physical Harness: deterministic verification and replayable evidence for engineering answers

## The problem: model self-report is not verification

A language model asked for a beam reaction can return 500 Pa where newtons were expected, a reaction of 99,999 N for a beam that cannot carry it, or force residuals that do not balance, and still sound confident. Asking the same model "is this right?" does not fix the problem, because the checker shares the failure modes of the solver. On an exam like Physical-Engineering's Last Exam, a dimensionally wrong answer is simply wrong, however plausible the number looks.

Our harness therefore never asks a model whether an answer is right. The model proposes; deterministic rules decide; every decision is recorded in evidence that replays bit-for-bit. The design transfers a pattern we built for robot-policy safety (VerifyGate/TwinGuard: propose, verify deterministically, record replayable evidence) to engineering-answer verification.

## Approach: propose, verify, record

**Propose.** A model adapter receives the task and any feedback from earlier attempts, and returns a structured answer: a numeric `value`, a `unit` string, and optionally a `residuals` mapping of force/moment balance terms. The harness treats this output as untrusted. It is not even required to be well-formed: a non-object answer is recorded as a named failure, not a crash.

**Verify.** Three deterministic checks, each a pure function returning PASS/FAIL plus named failure strings:

1. *Dimensional analysis.* Every unit maps to a seven-component SI base-dimension vector (M, L, T, I, Theta, N, J). The answer's vector must equal the expected unit's vector. Because N*m and J share the vector (1, 2, -2, 0, 0, 0, 0), an answer in N*m passes a task expecting J; Pa, with vector (1, -1, -2, 0, 0, 0, 0), fails a task expecting N, and the failure string names both vectors. Unknown units fail closed.
2. *Physical bounds.* The value must lie inside the task's declared minimum/maximum and sign constraints. A value of 99,999 N against a declared maximum of 10,000 N is refused with the bound named.
3. *Equilibrium.* When the answer reports residuals, each must satisfy |r| <= tolerance (default 1e-6). A residual `sum_Fy = 12.5` is refused and named.

**Bounded retry with feedback.** On failure, the named failure strings are handed back to the adapter as structured feedback for the next attempt. The retry budget is explicit (`max_attempts`, default 3). Exhausting it returns a FAIL verdict with the full evidence trail; the harness never loops indefinitely and never guesses.

**Replayable evidence.** Every attempt (answer, failures, verdict) is appended to a SHA-256 hash chain over canonical JSON. The chain has no wall-clock and no randomness, so identical runs produce identical hashes, and mutating any record breaks verification. An auditor can replay a run and check that the verdict follows from the recorded proposals.

Figure 1 shows the loop.

![Figure 1](fig1_architecture.png)

*Figure 1. Propose-verify-record loop. The model adapter is untrusted; deterministic checks decide PASS/FAIL and name failures; retries are bounded; every attempt enters the hash-chained evidence log.*

## Implementation

The harness is standard-library-only Python, so it runs anywhere with no dependency installation and no API key for local tests. `harness_pkg/checks.py` holds the three checks as pure functions. `harness_pkg/core.py` holds the propose/verify/retry loop and the evidence chain. `harness.py` exposes `solve_task(task_dict, adapter)` and ships a deterministic stub adapter for offline testing; `serve.py` exposes the same entry point as `POST /solve` on a stdlib HTTP server, returning a structured 400 for malformed tasks. `submission.yaml` declares the package (MIT license, no runtime dependencies).

The adapter interface is a single callable, `adapter(task, feedback) -> answer`. Stage 2 replaces the stub with the sponsored-model adapter behind this same interface; verification and evidence behaviour do not change when the proposer changes.

## Results

The test suite (`tests/test_harness.py`) passes 13/13 checks: the stub passes a well-formed task on attempt 1 with a valid evidence chain; a wrong-dimension unit (Pa for N) fails deterministically and the failure names the dimension mismatch; a fail-then-correct adapter passes on attempt 2 after feedback; budget exhaustion returns FAIL cleanly at 3 attempts; an out-of-bounds value and unbalanced residuals are each refused with the offending quantity named; N*m is dimensionally equal to J; identical runs produce identical hashes; an untampered chain verifies and a tampered chain fails; a non-object adapter answer fails cleanly instead of crashing.

The bundled demo (`python3 harness.py`, task `demo-beam-reaction`) returns:

```
{'task_id': 'demo-beam-reaction', 'passed': True, 'attempts': 1, 'answer': {'value': 5000.0, 'unit': 'N', 'residuals': {'sum_Fx': 0.0, 'sum_Fy': 0.0}}, 'failures': [], 'evidence_records': 1, 'evidence_chain_valid': True}
```

The demo value 5000.0 is the stub's mid-bounds echo, not a computed reaction; it demonstrates the plumbing, not solving ability.

The six scripted scenarios in Figure 2A exercise each refusal path separately. The stub passes a well-formed task in 1 attempt with 1 evidence record. A persistently wrong unit (Pa for N) fails after 3 attempts and 4 records, with the final failure naming the dimension vectors: `unit 'Pa' dims (1, -1, -2, 0, 0, 0, 0) != expected 'N' dims (1, 1, -2, 0, 0, 0, 0)`. An adapter that corrects itself after feedback passes on attempt 2 with 2 records. Out-of-bounds (`value 99999.0 above physical maximum 10000.0`), unbalanced residuals (`residual 'sum_Fy' = 12.5 exceeds tolerance 1e-06`), and a non-object answer (`adapter did not return an answer object`) each fail after 3 attempts with 4 records and a valid chain. No scenario crashes, loops, or returns an unnamed failure.

Figure 2 shows verification behaviour across six scripted scenarios run through the real harness, plus the per-check breakdown of a three-attempt trajectory (500 Pa, then 99,999 N, then 500 N) that passes on attempt 3. Figure 3 shows the evidence chain from that same run: three attempt records linked by hash prefixes, `verify()` returning True, an identical replay producing identical hashes, and verification returning False after a single field of record 0 is flipped. A budget-exhaustion run appends a fourth `exhausted` record instead of looping.

![Figure 2](fig2_verification.png)

*Figure 2. Left: six scripted scenarios through the real harness (attempts used, verdict, evidence records). Right: per-check results across the retry trajectory; the equilibrium check does not apply on attempt 2 because no residuals were reported.*

![Figure 3](fig3_evidence_chain.png)

*Figure 3. Evidence chains from real runs. Top: the three-attempt retry run with hash linkage, replay determinism, and tamper detection. Bottom: a budget-exhaustion run ending in an `exhausted` record with a FAIL verdict.*

## Limitations, stated plainly

- The Stage 1 adapter is a stub. It echoes a mid-bounds value in the expected unit so the harness is fully testable offline. It claims no task competence, and no benchmark score is reported here because none has been measured. The sponsored-model adapter is wired in at Stage 2.
- The checks verify units, bounds, and equilibrium residuals. They do not verify derivations, constitutive models, or numeric accuracy against a hidden reference. A dimensionally correct, in-bounds, balanced answer can still be numerically wrong; catching that needs task-specific oracles, which are future work.
- The equilibrium check applies when residuals are reported. An answer that omits residuals is not penalized by it at Stage 1; requiring residuals for statics tasks is a Stage 2 policy choice.
- The unit table covers twelve common mechanics units. Extending coverage is data entry, not architecture, but an unlisted unit currently fails closed.

## Repository

https://github.com/ToniAdreal/verifygate-physical-harness

Run `python3 tests/test_harness.py` (expect `HARNESS TESTS PASSED`), `python3 harness.py` for the demo, `python3 serve.py 8765` for the HTTP entry point.
