"""Render the three Kaggle Stage 1 writeup figures from real harness runs.

Every number in fig2/fig3 comes from executing the harness in this
script; fig1 is the architecture diagram. Run from the repo root:
    python3 writeup/render_figures.py
"""
import copy
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

from harness import solve_task
from harness_pkg.checks import check_bounds, check_equilibrium, check_units
from harness_pkg.core import Harness, Task

OUT = os.path.dirname(os.path.abspath(__file__))
NAVY = "#1f3a5f"
TEAL = "#2a9d8f"
RED = "#c0392b"
GREY = "#8a8d93"
LIGHT = "#eef2f6"

TASK = {"task_id": "t1", "prompt": "beam reaction", "expected_unit": "N",
        "bounds": {"min": 0.0, "max": 10000.0}}


def scripted(answers):
    state = {"i": 0}

    def adapter(task, feedback):
        ans = answers[min(state["i"], len(answers) - 1)]
        state["i"] += 1
        return ans
    return adapter


GOOD = {"value": 500.0, "unit": "N", "residuals": {"sum_Fx": 0.0, "sum_Fy": 0.0}}
BAD_UNIT = {"value": 500.0, "unit": "Pa", "residuals": {"sum_Fx": 0.0}}
OOB = {"value": 99999.0, "unit": "N"}
UNBAL = {"value": 500.0, "unit": "N", "residuals": {"sum_Fy": 12.5}}

# ------------------------------------------------------------------ runs
SCENARIOS = [
    ("Stub, well-formed task", solve_task(TASK)),
    ("Wrong unit (Pa for N)", solve_task(TASK, adapter=scripted([BAD_UNIT]))),
    ("Retry: Pa then N", solve_task(TASK, adapter=scripted([BAD_UNIT, GOOD]))),
    ("Out of bounds (99999 N)", solve_task(TASK, adapter=scripted([OOB]))),
    ("Unbalanced residuals", solve_task(TASK, adapter=scripted([UNBAL]))),
    ("Non-object answer",
     solve_task(TASK, adapter=lambda t, fb: "five hundred newtons")),
]

TRAJ = [BAD_UNIT, OOB, GOOD]
h = Harness(scripted(TRAJ))
verdict = h.solve(Task("t1", "beam reaction", "N", {"min": 0.0, "max": 10000.0}))
RECORDS = copy.deepcopy(h.evidence.records)
VERIFY_OK = h.evidence.verify()

h2 = Harness(scripted([BAD_UNIT, OOB, GOOD]))
h2.solve(Task("t1", "beam reaction", "N", {"min": 0.0, "max": 10000.0}))
REPLAY_IDENTICAL = ([r["hash"] for r in RECORDS]
                    == [r["hash"] for r in h2.evidence.records])

h.evidence.records[0]["payload"]["passed"] = True
VERIFY_TAMPERED = h.evidence.verify()

h3 = Harness(scripted([BAD_UNIT]))
v3 = h3.solve(Task("t1", "beam reaction", "N", {"min": 0.0, "max": 10000.0}))
EXH_RECORDS = copy.deepcopy(h3.evidence.records)


def check_row(ans):
    u, _ = check_units(ans, "N")
    b, _ = check_bounds(ans, {"min": 0.0, "max": 10000.0})
    if "residuals" not in ans:
        e = None  # not reported: equilibrium check does not apply
    else:
        e, _ = check_equilibrium(ans, 1e-6)
    return u, b, e


MATRIX = [check_row(a) for a in TRAJ]

# ------------------------------------------------------------------ fig1
def box(ax, x, y, w, hh, text, fc, tc="white", fs=10.5):
    ax.add_patch(FancyBboxPatch((x, y), w, hh,
                                boxstyle="round,pad=0.6,rounding_size=1.2",
                                fc=fc, ec=NAVY, lw=1.2))
    ax.text(x + w / 2, y + hh / 2, text, ha="center", va="center",
            fontsize=fs, color=tc, weight="bold", linespacing=1.35)


def arrow(ax, xy1, xy2, text="", fs=9, style="-", color=NAVY, rad=0.0,
          tx=0, ty=1.2):
    ax.annotate("", xy=xy2, xytext=xy1,
                arrowprops=dict(arrowstyle="->", color=color, lw=1.4,
                                linestyle=style,
                                connectionstyle=f"arc3,rad={rad}"))
    if text:
        ax.text((xy1[0] + xy2[0]) / 2 + tx, (xy1[1] + xy2[1]) / 2 + ty,
                text, ha="center", va="bottom", fontsize=fs, color=NAVY)


fig, ax = plt.subplots(figsize=(12, 6.8))
ax.set_xlim(0, 122)
ax.set_ylim(0, 72)
ax.axis("off")
ax.set_title("VerifyGate Physical Harness: propose - verify - record",
             fontsize=15, weight="bold", color=NAVY, pad=12)

box(ax, 2, 44, 22, 17, "Task\nprompt, expected unit,\nbounds, tolerance", NAVY)
box(ax, 34, 44, 27, 17, "Model adapter\nUNTRUSTED proposal\n{value, unit, residuals}", "#5b7fa6")
box(ax, 71, 44, 28, 17, "Deterministic checks\nunits (SI dims) / bounds /\nequilibrium residuals", TEAL)
box(ax, 105, 44, 15, 17, "Verdict\nPASS", TEAL)
box(ax, 71, 15, 28, 17, "Named failures\nreturned as structured\nfeedback", RED)
box(ax, 105, 15, 15, 17, "Verdict\nFAIL +\nfull trail", RED)
box(ax, 34, 15, 27, 17, "SHA-256 evidence chain\nevery attempt appended\nreplayable, tamper-evident", NAVY)

arrow(ax, (24.5, 52.5), (33.5, 52.5), "task +\nfeedback", ty=1.6)
arrow(ax, (61.5, 52.5), (70.5, 52.5), "proposal")
arrow(ax, (99.5, 52.5), (104.5, 52.5), "no failures")
arrow(ax, (85, 43.5), (85, 32.5), "failures", tx=4)
arrow(ax, (73, 32.5), (55, 43.5), "bounded retry\n(max_attempts = 3)",
      rad=0.18, tx=5, ty=-4)
arrow(ax, (99.5, 23.5), (104.5, 23.5), "budget\nexhausted", tx=-2, ty=2)
arrow(ax, (47, 43.5), (47, 32.5), "append attempt record", style="--",
      color=GREY, tx=-10)
arrow(ax, (80, 43.5), (56, 32.5), "", style="--", color=GREY, rad=0.1)

fig.tight_layout()
fig.savefig(os.path.join(OUT, "fig1_architecture.png"), dpi=200)
plt.close(fig)

# ------------------------------------------------------------------ fig2
fig, (axA, axB) = plt.subplots(1, 2, figsize=(12.5, 5.8),
                               gridspec_kw={"width_ratios": [1.25, 1]})
fig.suptitle("Verification behaviour from real harness runs",
             fontsize=14, weight="bold", color=NAVY)

labels = [s[0] for s in SCENARIOS][::-1]
attempts = [s[1]["attempts"] for s in SCENARIOS][::-1]
colors = [TEAL if s[1]["passed"] else RED for s in SCENARIOS][::-1]
axA.barh(labels, attempts, color=colors, edgecolor=NAVY, height=0.62)
for i, s in enumerate(SCENARIOS[::-1]):
    r = s[1]
    axA.text(r["attempts"] + 0.06, i,
             f"{'PASS' if r['passed'] else 'FAIL'} - {r['attempts']} attempt(s)"
             f" - {r['evidence_records']} record(s)",
             va="center", fontsize=9, color=NAVY)
axA.set_xlim(0, 4.6)
axA.set_xticks([1, 2, 3])
axA.set_xlabel("Attempts used (retry budget = 3)")
axA.set_title("A. Six scripted scenarios", fontsize=11.5, color=NAVY)
axA.grid(axis="x", color=LIGHT)
axA.set_axisbelow(True)

check_names = ["units", "bounds", "equilibrium"]
answers_txt = ["500.0 Pa", "99999.0 N", "500.0 N"]
for row in range(3):
    for col in range(3):
        val = MATRIX[col][row]
        if val is None:
            fc, txt, tc = "#d9dde2", "not\nreported", NAVY
        elif val:
            fc, txt, tc = TEAL, "PASS", "white"
        else:
            fc, txt, tc = RED, "FAIL", "white"
        axB.add_patch(plt.Rectangle((col, 2 - row), 0.92, 0.92, fc=fc,
                                    ec="white", lw=2))
        axB.text(col + 0.46, 2 - row + 0.46, txt, ha="center", va="center",
                 fontsize=9.5, color=tc, weight="bold")
axB.set_xlim(-0.05, 3.0)
axB.set_ylim(-0.05, 3.0)
axB.set_xticks([0.46, 1.46, 2.46])
axB.set_xticklabels([f"attempt {i+1}\n{answers_txt[i]}" for i in range(3)],
                    fontsize=9)
axB.set_yticks([0.46, 1.46, 2.46])
axB.set_yticklabels(check_names[::-1], fontsize=10)
axB.tick_params(length=0)
for spine in axB.spines.values():
    spine.set_visible(False)
axB.set_title("B. Retry trajectory (PASS at attempt 3)",
              fontsize=11.5, color=NAVY)

fig.tight_layout()
fig.savefig(os.path.join(OUT, "fig2_verification.png"), dpi=200)
plt.close(fig)

# ------------------------------------------------------------------ fig3
def answer_txt(payload):
    a = payload.get("answer")
    if isinstance(a, dict):
        return f"{a.get('value')} {a.get('unit')}"
    return str(a)


fig, ax = plt.subplots(figsize=(12.5, 6.4))
ax.set_xlim(0, 124)
ax.set_ylim(0, 66)
ax.axis("off")
ax.set_title("Hash-chained evidence from real runs (SHA-256 over canonical JSON)",
             fontsize=14, weight="bold", color=NAVY, pad=10)

ax.text(2, 60, "Retry run: Pa -> 99999 N -> 500 N", fontsize=11.5,
        weight="bold", color=NAVY)
for i, rec in enumerate(RECORDS):
    x = 2 + i * 41
    p = rec["payload"]
    fc = TEAL if p.get("passed") else RED
    txt = (f"seq {rec['seq']} - {rec['kind']}\n"
           f"answer: {answer_txt(p)}\n"
           f"passed: {p.get('passed')}\n"
           f"hash {rec['hash'][:16]}...\n"
           f"prev {rec['prev'][:16]}{'...' if rec['prev'] != 'GENESIS' else ''}")
    box(ax, x, 40, 36, 17, txt, fc, fs=9.5)
    if i < len(RECORDS) - 1:
        arrow(ax, (x + 36.5, 48.5), (x + 40.5, 48.5), "prev = hash", fs=8)

ax.text(2, 35,
        f"verify() = {VERIFY_OK}   |   replay run: identical hashes = "
        f"{REPLAY_IDENTICAL}   |   flip record 0 'passed' -> verify() = "
        f"{VERIFY_TAMPERED}",
        fontsize=10.5, color=NAVY, weight="bold",
        bbox=dict(boxstyle="round,pad=0.5", fc=LIGHT, ec=NAVY))

ax.text(2, 28, "Budget-exhaustion run: Pa on every attempt (max_attempts = 3)",
        fontsize=11.5, weight="bold", color=NAVY)
for i, rec in enumerate(EXH_RECORDS):
    x = 2 + i * 30.5
    p = rec["payload"]
    if rec["kind"] == "attempt":
        txt = (f"seq {rec['seq']} - attempt\nanswer: {answer_txt(p)}\n"
               f"passed: {p.get('passed')}\nhash {rec['hash'][:12]}...")
        fc = RED
    else:
        txt = (f"seq {rec['seq']} - exhausted\nattempts: {p.get('attempts')}\n"
               f"hash {rec['hash'][:12]}...")
        fc = NAVY
    box(ax, x, 8, 27, 17, txt, fc, fs=9)
    if i < len(EXH_RECORDS) - 1:
        arrow(ax, (x + 27.5, 16.5), (x + 30, 16.5))
ax.text(2, 4.5, f"verdict: passed = {v3.passed}, attempts = {v3.attempts}, "
        f"evidence records = {v3.evidence_records}, chain valid = "
        f"{v3.evidence_chain_valid}",
        fontsize=10.5, color=NAVY)

fig.tight_layout()
fig.savefig(os.path.join(OUT, "fig3_evidence_chain.png"), dpi=200)
plt.close(fig)

# ---------------------------------------------------------------- report
for name in ("fig1_architecture.png", "fig2_verification.png",
             "fig3_evidence_chain.png"):
    p = os.path.join(OUT, name)
    print(name, os.path.getsize(p), "bytes")
for label, r in SCENARIOS:
    print("SCENARIO", label, r["passed"], r["attempts"],
          r["evidence_records"], r["failures"])
print("TRAJ verdict", verdict.passed, verdict.attempts)
print("VERIFY", VERIFY_OK, "REPLAY", REPLAY_IDENTICAL, "TAMPERED", VERIFY_TAMPERED)
print("FIGURES DONE")
