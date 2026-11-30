# 2026-11-30 — First Post-Deployment Trading Session Verification

Verified 2026-11-30 ET. Verdict: **NOT VERIFIED — MISSING OPERATIONAL EVIDENCE**.
No order was submitted. This is not a trading authorization.

## A. Deployment verification

Baseline `f10044d` (PR #88). The operational checkout contains the reviewed
launchers and manifest modules; `auto_trade_weekday.bat`, `wf_adapter.py`,
`workflow_runner.py` and `workflow_manifest.py` hashes match the worktree
(normalized line endings for `workflow_manifest.py`). Python paths in the
launcher exist (TradingAgents venv for `desk_orchestrator.py`, desk venv for
`run_summary.py`). No scheduler definition, permission, VIX threshold, RISK_OFF
rule or enforcement flag was changed.

## B. Actual Task Scheduler execution

At verification time it was **2026-11-30 07:47–07:54 ET**; the market was closed
(next open 09:30 ET). `AI-CIO-AutoTrade-0945` is `Ready`, triggers Mon–Fri
09:45, and its **last run was 2026-11-27 09:45 with result 0**. `NextRunTime`
is 2026-11-30 09:45 and `NumberOfMissedRuns` is 0. Therefore the first
post-deployment 09:45 run **has not occurred yet**. No task was triggered,
edited or disabled. Task Scheduler Operational log remains unavailable.

## C. HMAC manifest evidence

`outputs/runs/` does not exist in the operational checkout. No
`outputs/runs/2026-11-30/*.json` manifest exists, no file contains a
`signing_key_id`, and `inspect_manifest` for `research` returns
`signature_status=MISSING`, `warnings=[MISSING_MANIFEST]`. The HMAC key file
exists on the host (`~/.cio/snapshot_hmac.key`) and the env key is unset, but
there is nothing to verify — **not a key failure**. No rehearsal manifest was
created and no historical execution record was fabricated.

## D. Research results

No 2026-11-30 research or signal artifact exists anywhere in `outputs`
(daytrade, signals, orchestrator, tradingagents, market_snapshots): zero files
with today's date or today's mtime. All research artifacts are from 2026-11-27
or earlier. The most recent decision is `outputs/orchestrator/20261127-094500/decision.json`
with `verdict: halt` and reason `BarReader: non-ok status 'fail'`; its
Certifier stage reported PASS 70 / FAIL 0, but that is a stale prior session.
No 09:45 research completion status exists for today.

## E. Technical long/short signals

**No current-day long or short setup exists.** The 2026-11-27 daytrade file
lists historical `long_reclaim` and `short_breakdown` candidates, all with
`odds.available: false` (Time Machine refused or long-side only); some also had
zone blocks. The 2026-11-24 signal-factory artifact rejected all candidates as
`bars are stale for this decision`. Historical `Sell`/`Underweight` research
notes from `outputs/paper/tradingagents/status.json` are exit-only opinions
with no position held; they are **not validated short setups** and were not
relabelled as such.

## F. Signal freshness

No signal ID, source-bar timestamp, bar-as-of, feed, signal timestamp or
expiration exists for 2026-11-30. Freshness cannot be evaluated. The standing
rules remain 300 s live freshness, 20 min bar-staleness for 5 m bars, 15:15 ET
entry cutoff and 15:45 ET flatten; none was applied to a fabricated signal.

## G. Risk and authorization decisions

Current rules (unchanged): RISK_OFF from SPY vs prior 50-day mean
(`market_prices.py:32-53`); VIX cap 25 applies to **option entries only**
(`desk_policy.py:19`, `option_entry_risk.py:60-67`); 0.25% risk per trade,
2R target, R:R ≥ 1.5, no new entries after 15:15 (`daytrade_engine.py:48-53,192-193,241-248,304-305,647-651`);
spread ≤ 0.5% and ADV ≤ 0.1% (`config/approval_routes.json:39-40`); short
entry requires fresh broker `shortable=True` and `easy_to_borrow` within 120 s
(`short_eligibility.py:16,43-90`). No current quote, spread, ADV, borrow proof
or same-day baseline exists, so every gate is unevaluated, not passed.

Authorization: `outputs/paper/execution_authorizations.sqlite` has only a
`revocations` table (no `authorizations` table), no `authorization_index.json`,
and no `EXECUTION_AUTH_HMAC_KEY`. `EXECUTION_AUTHORIZATION_ENABLED` is absent,
so enforcement is **OFF** and no parent/child authorization exists. No
bypass or simulated authorization was used.

## H. Paper-order ticket

**Not prepared.** There is no authentic current signal, no source quote, no
stop/target plan, no risk verdict and no parent authorization ID. Every
required ticket field would have to be invented.

## I. No-trade explanation

The scheduled 09:45 run has not happened; the market is not open; broker state
is flat; all research is stale; the last deterministic verdict was `halt`; and
no authorization chain exists. The owner's earlier willingness to place a
paper order cannot substitute for a signal or an authorization. No order was
submitted.

## J. Broker snapshot and timestamp

Read-only Alpaca paper GET at **2026-11-30T12:54:08Z (07:54 ET)**:
positions **0**, open orders **0**, equity **$84,247.28**, cash **$84,247.28**,
buying power **$336,989.12**, `shorting_enabled: true`, `trading_blocked:
false`, account status `ACTIVE`. Clock: `is_open: false`, next open 09:30 ET,
next close 16:00 ET. This is a pre-open snapshot, not current market state.

## K. Dashboard verification

A loopback-only read-only viewer on `127.0.0.1:8769` reported
`status: unavailable`, `missing_manifests: 6`, `invalid_signatures: 0`, all six
workflow rows `NOT TESTED`, and `authorization_mode: enforcement OFF
operationally`. `/api/data-sources` correctly flagged stale copied artifacts
(reconciliation, signal intelligence, expiration) and showed manifest rows as
`unavailable`. No shadow result was displayed as a submitted order. Tailnet
bind protections remain: default loopback, explicit `--allow-remote`, literal
IP, wildcard refused, GET-only.

## L. Tests and remaining blockers

| Check | Result |
|---|---|
| Full tests | **1,546 OK, 2 skipped** (baseline 1,535 / 2) |
| Ruff | All checks passed |
| Mypy | Success: 96 source files |
| Secret scan | clean |
| Execution bypass guard | PASS (31 allowlisted modules) |
| Certification harness | 67 PASS, 0 FAIL, 0 WARN, 2 SKIP |

New tests cover current-day artifact selection, manifest missing/tamper state,
signal expiration, missing authorization, stale broker timestamps, position
effect binding, invalid borrow evidence and no order paths.

Remaining blockers: the genuine 09:45 scheduled run and its manifest; current
market data; a `proceed` deterministic verdict; risk checks; and an existing
authorization chain. Owner decisions remain required for enforcement or any
paper pilot; none is granted by this report.

## M. Final readiness verdict

**NOT VERIFIED — MISSING OPERATIONAL EVIDENCE.**

The desk is deployed and the verification tooling is green, but there is no
genuine post-deployment scheduled execution or same-day signal to evaluate.
No trade should occur until those artifacts exist and all gates pass. No order
was submitted and no permission was changed.
