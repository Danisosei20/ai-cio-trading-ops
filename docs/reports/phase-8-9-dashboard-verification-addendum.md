# Phase 8.9b — Dashboard Verification Addendum

Verified 2026-11-29 ET. This addendum records the follow-up to Phase 8.9's
"data unavailable" dashboard state. Verdict: **PHASE 8.9 VERIFIED WITH
RESTRICTIONS** (unchanged); no operational deployment was applied.

## 1. Panel independence

All panels render independently when Operational Reliability manifests are
absent. The early return was removed from
`scripts/operational_reliability.py`; the payload always contains `workflows`,
`scheduler`, `research`, `deployment_readiness`, `latency`,
`strategy_validation` and `session_readiness`. The UI gates each panel on its
own data object rather than overall status, and shows `evidence: unavailable`
explicitly.

## 2. Verified data

- Positions/orders are a **live Alpaca paper query**, not a copied snapshot.
- Reconciliation, research diagnostics, signal intelligence, champion research,
  expiration analysis, deployment plan and parity data are copied operational
  artifacts with repo-relative `source` and `as_of` stamps. Old stamps are
  flagged `STALE` and the matrix states they are not current broker evidence.
- Expiration counts verified from the artifact: **0 ACTIONABLE_AT_DECISION,
  0 EXPIRED_BEFORE_DECISION, 1 SESSION_CUTOFF_EXCEEDED, 31
  INSUFFICIENT_EVIDENCE**.
- `GET /api/data-sources` exposes a read-only provenance matrix; it is now
  rendered inside Session Readiness and HMAC-verifies manifest rows.

## 3. Missing workflow manifests — root cause

See `docs/certification/phase-8-9-workflow-manifest-root-cause.md`. In short:
the manifest writer is not deployed or wired into any scheduled launcher. A
MagicMock test-leak manifest was removed; `intraday_loop._research_manifest`
now refuses non-integer exit codes and the affected tests patch `ROOT` to a
temp directory. No fake historical manifests were created.

## 4. Real-code rehearsal

`scripts/manifest_rehearsal.py` runs the actual `workflow_runner.run_stage`
and `workflow_manifest` code in a temporary root: success child -> VERIFIED,
failing child -> FAILED/exit 7, HMAC independently matches, tampering and
missing-key replay are rejected. No real HMAC key is read or modified.

## 5. Network binding

Default bind remains `127.0.0.1`. Non-loopback binds require explicit
`--allow-remote`, must be a literal IP, and wildcard forms (`0.0.0.0`, `::`,
`::0`, expanded IPv6) are refused. The running viewer is bound only to the
Tailscale interface `100.126.29.118:8768`, not `0.0.0.0`. Only `do_GET`
exists; there are no order routes and no secrets or key material in payloads.
Residual owner-accepted risk: unauthenticated read-only telemetry is visible
to devices on the tailnet.

## 6. Testing

Full suite **1,504 OK, 2 skipped**; Ruff, Mypy (95 files), secret scan,
execution-bypass guard and 67-check certification harness all green. Two
independent adversarial rounds found no remaining CRITICAL/HIGH
execution-safety or evidence-integrity issue; remaining items are a
documentation nit and the accepted tailnet exposure above.

## 7. Blockers and owner actions

1. Deploy the 24 reviewed files after authorizing a new certification commit
   (current helper pins `1c5dc8c`; worktree HEAD is later).
2. Only then can real scheduled runs produce terminal HMAC manifests.
3. Optional: enable Task Scheduler Operational logging.
4. Keep enforcement OFF, overnight dry-run and no unattended trading.
