# Phase 8.9b — Workflow Manifest Root Cause

## Finding

No terminal HMAC manifests exist under `outputs/runs/<date>/` because the
manifest writer is not on any scheduled execution path:

- The live checkout (`a991398`) has no `workflow_manifest.py`,
  `workflow_runner.py`, `flatten_verified.py` or `operational_reliability.py`.
  Whole-tree search for `write_manifest`/`workflow_runner` returns zero hits.
- The worktree has the modules, but no `.bat` launcher invokes
  `scripts/workflow_runner.py`; launchers call target scripts directly.
- All ten registered `AI-*` tasks execute `.bat` files in the **live**
  checkout, not the worktree. Deployed code therefore cannot write manifests.
- The only in-repo writers are `flatten_verified.py` and
  `intraday_loop._research_manifest`, neither of which is deployed.

A single `outputs/runs/2026-11-25/research.json` existed in the worktree with
`<MagicMock ...>` exit codes, produced by a unit test that mocked
`subprocess.run` without isolating the module `ROOT`. It was removed, the test
now patches `ROOT` to a temp directory, and `_research_manifest` now refuses
to serialize a non-integer exit code. No historical execution record was
fabricated.

## Verification

`scripts/manifest_rehearsal.py` exercises the **real**
`workflow_runner.run_stage` and `workflow_manifest` code in a temporary root:

- success child -> `VERIFIED` terminal manifest, exit 0;
- failing child -> `FAILED` terminal manifest, exit 7;
- independently recomputed HMAC matches the stored digest;
- tampered manifest is rejected;
- a manifest signed under one generated key is rejected under a different
  generated key (simulated second process).

No repository outputs are written and no real HMAC key is read or modified.

## HMAC key handling

`snapshot_key()` reads `CIO_SNAPSHOT_HMAC_KEY` or `~/.cio/snapshot_hmac.key`;
the manifest key delegates to it. No key value appears in any artifact. Bad
HMAC, cross-task or cross-date replay returns `None` and the dashboard marks
the workflow NOT TESTED.

## Remaining blocker

Owner authorization is required to deploy the 24-file hardened set to the
operational checkout. Until then, terminal manifests from real scheduled runs
cannot exist and the Operational Reliability panel must remain honest about
missing evidence.
