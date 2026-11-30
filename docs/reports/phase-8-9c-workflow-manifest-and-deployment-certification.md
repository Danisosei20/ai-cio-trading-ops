# Phase 8.9c — Workflow Manifest Integration and Deployment Certification

Verified 2026-11-30 ET. Verdict: **PHASE 8.9c VERIFIED WITH RESTRICTIONS**.
No operational deployment was applied and no genuine scheduled runs were
performed. This is not unattended-trading certification.

## A. Executive summary

Phase 8.9c closes the root gap identified in Phase 8.9b: scheduled launchers
now invoke a common adapter that observes the **existing child command** and
writes an HMAC-signed terminal manifest without changing trading behavior,
ordering or exit codes. Task-specific success contracts prevent a zero child
rc from being reported as VERIFIED without evidence. The deployment package
was recertified against `75cddda`, its allowlist expanded from 26 to 31 paths
(29 deployable + 2 ADRs), and its dry run completed with `applied: false`.
The Operational Reliability panel now exposes signed manifest fields and fails
closed on stale, invalid or wrong-identity evidence. All quality gates are
green and two adversarial rounds ended with approval.

## B. Baseline and source revision

Development worktree `phase8-9c-manifests`, base `75cddda` (PR #86). Live
checkout remains `a991398`; all 10 registered `AI-*` tasks execute `.bat`
files there. Owner staged and untracked files were preserved. ADR 0001 and
ADR 0002 are byte-identical in both checkouts. No enforcement flag, dry-run
setting, VIX threshold or strategy permission was changed.

## C. Launcher integration findings

All registered launchers were inventoried with exact child commands,
interpreters, rc variables, logs and broker side effects. The previous gap was
that no launcher called `scripts/workflow_runner.py`. A single common adapter
(`scripts/wf_adapter.py`) now wraps each existing child invocation:

Task Scheduler → hardened `.bat` → adapter → original child command →
terminal HMAC manifest → preserved process exit code → read-only dashboard.

Child argv, interpreter, environment (except the HMAC key), cwd and launch
order are unchanged. Protective flatten remains before the read-only verifier.

## D. Workflow-runner architecture

`workflow_runner.run_stage` records UTC start/finish, monotonic run id, child
rc, redacted stdout/stderr, artifact postconditions, timeout cleanup and an
HMAC-signed manifest. The adapter maps each registered task to a contract and
returns the child's actual exit code (0 only when VERIFIED). Multi-stage
launchers preserve first-failure-wins rc precedence. The intraday loop was
given a 21,600 s deadline so the 10:00–15:30 order loop is not terminated by
the wrapper.

## E. Manifest security and schema

Manifest fields: `schema_version`, task, trading date, unique run id, source
revision, launcher identity, start/finish/written timestamps, execution mode,
child rc, parent result, broker involvement, authorization mode, contract,
evidence completeness, output refs, artifact freshness, error class, signing
key id, hash mode and HMAC signature. HMAC-SHA256 uses the on-host key from
`market_snapshot.snapshot_key()`; only a fingerprint is stored. Constant-time
comparison, task/date identity binding, symlink guards, atomic fsync writes,
duplicate-run rejection and non-integer exit-code rejection are enforced.
The HMAC key is stripped from the child environment and redacted from logs.
A process-local fallback key can never produce a VERIFIED manifest.

## F. Task-specific success contracts

`robinhood_tools/workflow_contracts.py` registers research, scanner, judge,
intraday-loop, flatten-close, options reconcile/watch, overnight entry/exit,
news, shadow scoring, watchdog, weekly review and authorization handoff.
Research requires genuine completion evidence; zero opportunities can still be
a successful scan. Overnight entry requires `paper_dry_run`. Authorization
handoff is validate-only and can only produce `NO_ACTION_REQUIRED` with zero
orders. Contracts only classify execution; they never alter trading decisions.

## G. Failure-injection results

Isolated tests covered child rc 0/1/255, timeout, missing and wrong
interpreter, stale and future artifacts, manifest tampering, corrupt JSON,
duplicate run id, missing ephemeral key, parent interruption, execution-mode
identity and broker-side-effect labels. No false success was observed. No
broker order was submitted and no historical manifest was fabricated.

## H. Deployment recertification

The prior pin `1c5dc8c` was replaced with `75cddda`. The allowlist was rebuilt
at 31 paths: the original 26 plus `wf_adapter.py`, `data_sources.py` and
`phase-8-9-signal-expiration.json`, and the two runtime modules
`workflow_contracts.py` and `market_snapshot.py` required by the adapter.
Destination ownership and local-modification checks were run read-only; the
dry run produced 29 COPY / 2 SKIP / 0 CONFLICT with `applied: false`.

## I. Updated allowlist and hashes

Exact source hashes are in `docs/certification/phase-8-9c-parity.json` and
`phase-8-9c-deployment-plan.json`. Deployment remains **awaiting owner
authorization**; no file was copied to the operational checkout.

## J. Rollback verification

The helper writes its backup manifest incrementally before each replacement,
records created files for deletion, verifies backup hashes, applies atomic
temp+replace and supports hash-verified rollback. Isolated tests cover success,
partial failure, conflict, missing sources, active window, running tasks and
created-file rollback. No production rollback was needed.

## K. Actual Windows scheduler evidence

Not obtained. No task was registered, triggered or edited. Task Scheduler
Operational logging remains disabled. The 10 tasks still point at the old
live checkout. All evidence here is unit, rehearsal or direct isolated
launcher execution — not actual scheduled-run verification.

## L. Dashboard integration

Operational Reliability rows now show signature status, schema version, child
and parent rc, source revision, execution mode, broker involvement, run id,
timestamps and warnings. Stale, invalid, corrupt or wrong-identity manifests
become `NOT TESTED` and the overall status becomes `degraded`/`unavailable`.
A missing manifest does not hide research or signal panels; `/api/data-sources`
remains read-only with provenance and stale flags.

## M. Tailnet security review

Default bind remains `127.0.0.1`. Non-loopback bind requires `--allow-remote`,
a literal IP, and wildcard forms are refused. The viewer is bound only to the
Tailscale interface. Endpoints are GET-only with no order routes and no secret
material. Residual: Tailnet reachability is not application authentication;
any tailnet device can read operational telemetry. If that is unacceptable,
disable `--allow-remote` or add token/identity-based access control — do not
broaden the listener.

## N. Test and CI results

| Check | Result |
|---|---|
| Full tests | **1,535 OK, 2 skipped** (baseline 1,504 / 2) |
| Ruff | All checks passed |
| Mypy | Success: 96 source files |
| Secret scan | clean |
| Execution bypass guard | PASS (31 allowlisted modules) |
| Certification harness | 67 PASS, 0 FAIL, 0 WARN, 2 SKIP |

## O. Adversarial review

Round 1 found CRITICAL: adapter returned rc 1 for successful children;
deployment allowlist omitted required runtime modules. HIGH: 30-minute
wrapper timeout killed the intraday loop; HMAC key inherited by child and
unredacted; dashboard accepted stale/invalid manifests. All were fixed and
re-verified by probe; final verdict **Approved**. Remaining items are MEDIUM
documentation staleness and partial-missing-manifest reporting.

## P. Git changes and PR

Branch `feat/phase8-9c-manifests` from `75cddda`; includes the adapter,
contracts, manifest schema hardening, launcher integration, deployment
recertification, dashboard fields, fault-injection tests and this report.
PR and CI status are recorded at submission; no merge without green CI.

## Q. Owner authorization requirements

1. Authorize the 31-path deployment against commit `75cddda`.
2. Authorize a maintenance window outside 09:45–16:05 ET.
3. Confirm rollback backup location and retention.
4. Optionally authorize Task Scheduler Operational logging.
5. Keep enforcement OFF, overnight dry-run and no unattended trading.

## R. Remaining limitations

- No real scheduled-run manifests until deployment is authorized.
- No Task Scheduler event-log evidence while Operational logging is disabled.
- Tailnet telemetry is unauthenticated read-only.
- No broker-verified fill outcome is produced by this phase.

## S. Final verdict

**PHASE 8.9c VERIFIED WITH RESTRICTIONS.**

The integration is ready for a controlled, owner-authorized deployment.
Operational deployment, genuine scheduler evidence and unattended execution
remain explicitly out of scope and unauthorized.
