# Phase 8.9b — Dashboard Data-Source Matrix

Verified 2026-11-29 ET from the read-only `GET /api/data-sources` endpoint.
No credentials, keys, databases or absolute paths are emitted. This endpoint
does not query the broker.

| Panel | Kind | Source | As-of | Status | Note |
|---|---|---|---|---|---|
| positions_orders | live_broker_query | `` | `` | not_queried_by_matrix | Current Alpaca paper read; not a copied snapshot |
| reconciliation | artifact_snapshot | `outputs\paper\fill_reconciliation.json` | `2026-11-25T15:10:04.857133-05:00` | ok | Copied operational artifact |
| research_diagnostics | artifact_snapshot | `outputs\reports\diagnostics\2026-11-24-capability.json` | `` | ok | Copied operational artifact |
| signal_intelligence | artifact_snapshot | `outputs\reports\signals\2026-11-24-signal-factory.json` | `2026-11-24T21:36:01.923073+00:00` | ok | Copied operational artifact; shadow only |
| champion_research | artifact_snapshot | `outputs\shadow\research\telemetry-20261125-v3\measurement.json` | `2026-11-25T08:11:01.502634-05:00` | ok | Isolated shadow measurement; not a broker result |
| signal_expiration | artifact_snapshot | `docs\certification\phase-8-9-signal-expiration.json` | `2026-11-25T07:50:23.738636-05:00` | ok | Copied certification artifact; 0 actionable of 32 |
| deployment_status | artifact_snapshot | `docs\certification\phase-8-8-deployment-plan.json` | `2026-11-24T22:05:21.289153-05:00` | ok | Dry-run plan; applied=false |
| checkout_parity | artifact_snapshot | `docs\certification\phase-8-8-parity-data.json` | `2026-11-24T22:05:19.939198` | ok | Copied parity artifact |
| workflow_manifests | manifest | `` | `` | unavailable | Terminal HMAC manifests; absent means NOT VERIFIED |

## Expiration evidence

Source: `docs\certification\phase-8-9-signal-expiration.json`, as of `2026-11-25T07:50:23.738636-05:00`. Counts: **{"ACTIONABLE_AT_DECISION": 0, "EXPIRED_BEFORE_DECISION": 0, "SESSION_CUTOFF_EXCEEDED": 1, "INSUFFICIENT_EVIDENCE": 31, "TECHNICALLY_INELIGIBLE": 0}**. A decision before
15:15 is not counted as actionable unless setup timing and freshness evidence
are present.

## Panel independence

Operational Reliability reports `status: unavailable` because terminal HMAC
manifests are absent. All other panels render independently:
`workflows`, `scheduler`, `research`, `deployment_readiness`,
`latency`, `strategy_validation` and `session_readiness` are always present.

## Copied snapshots vs live broker data

`positions_orders` is a live Alpaca paper query (`live_broker_query`);
all other populated rows are copied operational artifacts or certification
snapshots with explicit `source` and `as_of`. Shadow research and historical
replay are never presented as broker fills or realized P/L.
