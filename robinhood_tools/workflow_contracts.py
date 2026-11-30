#!/usr/bin/env python3
"""Task-specific success contracts for scheduled workflow manifests.

Contracts only classify observed execution. They never change trading
decisions, submit orders or alter child commands.
"""
from __future__ import annotations

VERIFIED = "VERIFIED"
FAILED = "FAILED"
NO_ACTION_REQUIRED = "NO_ACTION_REQUIRED"

# broker: none | read_only | places_orders
CONTRACTS = {
    "generic": {"broker": "none", "auth": "off", "require_artifact": True},
    "research": {"broker": "none", "auth": "off", "require_artifact": False},
    "scanner": {"broker": "none", "auth": "off", "require_artifact": False},
    "judge": {"broker": "places_orders", "auth": "off",
              "require_artifact": False},
    "intraday-loop": {"broker": "places_orders", "auth": "off",
                      "require_artifact": False},
    "flatten-close": {"broker": "places_orders", "auth": "off",
                      "require_artifact": False},
    "options-reconcile": {"broker": "read_only", "auth": "off",
                          "require_artifact": False},
    "options-watch": {"broker": "places_orders", "auth": "off",
                      "require_artifact": False},
    "overnight": {"broker": "none", "auth": "off",
                  "require_artifact": False, "require_dry_run": True},
    "overnight-exit": {"broker": "places_orders", "auth": "off",
                       "require_artifact": False},
    "news": {"broker": "none", "auth": "off", "require_artifact": False},
    "shadow-scoring": {"broker": "none", "auth": "off",
                       "require_artifact": False},
    "watchdog": {"broker": "none", "auth": "off", "require_artifact": False},
    "weekly-review": {"broker": "none", "auth": "off",
                      "require_artifact": False},
    "authorization-handoff": {"broker": "none", "auth": "enforcement_off",
                              "require_artifact": False,
                              "validate_only": True},
}


def get(contract: str) -> dict:
    return CONTRACTS.get(contract, CONTRACTS["generic"])


def evaluate(contract: str, *, status: str, rc: int | None,
             artifact_ok: bool, mode: str, error: str) -> tuple[str, str, dict]:
    """Return (status, error, classification fields)."""
    spec = get(contract)
    fields = {"broker_involvement": spec["broker"],
              "authorization_mode": spec["auth"],
              "contract": contract}
    if spec.get("require_artifact") and not artifact_ok:
        return FAILED, (error + "; " if error else "") + \
            "task contract requires a fresh output artifact", fields
    if spec.get("require_dry_run") and "dry_run" not in str(mode).lower():
        return FAILED, (error + "; " if error else "") + \
            "task contract requires paper_dry_run execution mode", fields
    if spec.get("validate_only") and status == VERIFIED:
        # Validation-only success is NO_ACTION_REQUIRED, never an order permit.
        return NO_ACTION_REQUIRED, error, {**fields,
                                           "orders_submitted": 0,
                                           "validation_only": True}
    if rc not in (0, None) and status == VERIFIED:
        return FAILED, "nonzero child rc cannot be VERIFIED", fields
    return status, error, fields
