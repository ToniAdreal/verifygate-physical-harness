"""Deterministic verification checks for physical-engineering answers.

Each check is a pure function returning (ok, failures). The harness
never asks a model whether an answer is right: PASS/FAIL is decided
by these rules, so verdicts replay bit-for-bit.
"""
from __future__ import annotations

# SI base-dimension vectors (M, L, T, I, Theta, N, J) for common units.
UNIT_DIMS = {
    "m": (0, 1, 0, 0, 0, 0, 0),
    "kg": (1, 0, 0, 0, 0, 0, 0),
    "s": (0, 0, 1, 0, 0, 0, 0),
    "N": (1, 1, -2, 0, 0, 0, 0),
    "Pa": (1, -1, -2, 0, 0, 0, 0),
    "J": (1, 2, -2, 0, 0, 0, 0),
    "W": (1, 2, -3, 0, 0, 0, 0),
    "m/s": (0, 1, -1, 0, 0, 0, 0),
    "m/s^2": (0, 1, -2, 0, 0, 0, 0),
    "N*m": (1, 2, -2, 0, 0, 0, 0),
    "kg/m^3": (1, -3, 0, 0, 0, 0, 0),
    "dimensionless": (0, 0, 0, 0, 0, 0, 0),
}


def check_units(answer: dict, expected_unit: str) -> tuple:
    """Answer unit must be dimensionally identical to the expected unit."""
    failures = []
    unit = answer.get("unit")
    if unit not in UNIT_DIMS:
        failures.append(f"unknown unit '{unit}'")
        return False, failures
    if expected_unit not in UNIT_DIMS:
        failures.append(f"task declares unknown expected unit '{expected_unit}'")
        return False, failures
    if UNIT_DIMS[unit] != UNIT_DIMS[expected_unit]:
        failures.append(
            f"unit '{unit}' dims {UNIT_DIMS[unit]} != expected "
            f"'{expected_unit}' dims {UNIT_DIMS[expected_unit]}")
    return not failures, failures


def check_bounds(answer: dict, bounds: dict) -> tuple:
    """Numeric answer must lie inside the task's physical bounds."""
    failures = []
    value = answer.get("value")
    if not isinstance(value, (int, float)):
        return False, ["answer value is not numeric"]
    lo, hi = bounds.get("min"), bounds.get("max")
    if lo is not None and value < lo:
        failures.append(f"value {value} below physical minimum {lo}")
    if hi is not None and value > hi:
        failures.append(f"value {value} above physical maximum {hi}")
    if bounds.get("positive") and value <= 0:
        failures.append(f"value {value} must be positive")
    return not failures, failures


def check_equilibrium(answer: dict, tol: float = 1e-6) -> tuple:
    """Force/moment residuals in the answer must balance to tolerance."""
    failures = []
    residuals = answer.get("residuals")
    if residuals is None:
        return True, []  # check applies only when residuals are reported
    if not isinstance(residuals, dict) or not residuals:
        return False, ["residuals must be a non-empty mapping"]
    for name, r in sorted(residuals.items()):
        if not isinstance(r, (int, float)):
            failures.append(f"residual '{name}' is not numeric")
        elif abs(r) > tol:
            failures.append(f"residual '{name}' = {r} exceeds tolerance {tol}")
    return not failures, failures
