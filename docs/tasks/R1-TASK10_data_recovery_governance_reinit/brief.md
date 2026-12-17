# R1-TASK10_data_recovery_governance_reinit

## Identity

- Owner: data_workflow_lead
- Reviewer: data_quality_reviewer
- Decision state: `validated` (2026-12-17; independent review
  `NOT_READY` -> correction -> delta re-review `READY_WITH_EXCLUSIONS` ->
  user decisions R3, E1, `serving/` zone -> E1 write -> independent re-check
  `CONFIRMED`; exclusions E2, E3, E5, E7 carried; not reviewed, not released)
- Source/candidate version: n/a (recovery task; no new source version)
- Dependencies: data payload and `data/governance/*.jsonl` logs exist on the
  original execution machine (user-confirmed 2026-11-11)
- Downstream consumers: all governance reads (`services/governance/*`),
  inventory-driven gates, Route A/B/C pipelines and eval runs

## Goal

Restore the lost `data/` payload in this worktree from the original execution
machine, carry over the append-only governance audit logs unchanged, and rebuild
only the derived `data/governance/source_inventory.csv` from the restored
artifacts.

## Background

On 2026-11-10 a read-only inventory found that `data/` does not exist at all in
this worktree (`D:\GitHub Portfolio\fault-diagnosis-system`, branch `r1-data`).
`git ls-files data legacy/data` returns nothing and `git log --all -- data/` is
empty across all local and remote branches, so git history contains no
recoverable data — consistent with the data-safety rule that raw data is never
committed. `Faultdx_ref/` and `reference_work/` are also absent from disk.
The user confirmed the pipelines were originally executed on another machine,
which is the authoritative recovery source.

Canonical governance storage is defined by `AGENTS.md` and
`services/governance/storage.py`:
`data/governance/source_inventory.csv`, `masking_log.jsonl`,
`annotation_log.jsonl`, `index_registry.jsonl`, `eval_run_log.jsonl`.
`data/data_governance.xlsx` is retired and must not be restored as a mutation
target.

## Inputs

- `AGENTS.md`
- `docs/agents/data_engineering_workflow.md`
- `docs/agents/data_workflow_lead.md`
- `services/governance/storage.py`
- `scripts/governance/init_governance.py`
- `.gitignore` (zone layout and whitelist exceptions)

Before inspecting the contents of any file under `data/`, ask the user for
explicit permission for the intended path or bounded scope. This includes
indirect reads through scripts, tests, validators, or other tools.

## Scope

1. Define and document a secure transfer procedure for `data/` (raw,
   processed, serving, eval) and `data/governance/*.jsonl` from the original
   execution machine into this worktree.
2. Restore the payload via that procedure (user performs or explicitly
   authorizes the transfer).
3. Verify restored file counts and zone layout against the layout expected by
   `scripts/governance/init_governance.py` and `.gitignore`.
4. Carry over `masking_log.jsonl`, `annotation_log.jsonl`,
   `index_registry.jsonl`, `eval_run_log.jsonl` verbatim; never regenerate.
5. Rebuild `source_inventory.csv` via
   `python -m scripts.governance.init_governance --dry-run`, review the
   classification preview with the user, then apply.
6. If specific zones are confirmed unrecoverable, initialize headers-only
   scaffolding for those zones and record the loss explicitly in `notes.md`.

## Non-goals

- Re-running masking, CAD extraction, KG construction, or eval pipelines.
- Reconstructing data contents from configs/contracts/docs (accepted only as a
  last resort and requires a separate decision record).
- Restoring or mutating `Faultdx_ref/` or `reference_work/` beyond what the
  user explicitly transfers.
- Restoring `data/data_governance.xlsx` as a mutation target.
- Any `r1-integration` merge or data activation work.

## Write set

- `docs/tasks/R1-TASK10_data_recovery_governance_reinit/*` (this package)
- `data/` (restored payload; the payload is untracked by git per
  `.gitignore`, but `data/governance/` records and 11 eval fixtures were
  committed in `9253cb2` and are under the user's data-security review)
- `data/governance/source_inventory.csv` (rebuild only, after review)
- `data/governance/*.jsonl` (verbatim carry-over only; append-only)

## Constraints

- Preserve existing user changes and mixed-worktree safety.
- Do not inspect `data/` file contents without explicit user permission.
- Do not modify `Faultdx_ref/`.
- Do not send unapproved data to external services; transfer stays under the
  user's control (external drive or private channel).
- Preserve Route A/B/C meaning and `Phenomenon`/`MappingRecord` provenance.
- Do not turn a proposal, candidate, or future milestone into a completion claim.

## Deliverables

- [ ] documented transfer and restore procedure (transfer recorded in
      `notes.md`; a written procedure for transfer from the original machine
      is not separately documented)
- [x] restored `data/` payload with verified zone layout (zones and per-zone
      counts recorded 2026-12-16; `serving/` absent, decision pending)
- [x] governance JSONL logs carried over verbatim (hash comparison recorded
      2026-12-16)
- [ ] rebuilt and user-reviewed `source_inventory.csv`
- [x] validation commands and observed results
- [x] `notes.md` updated

## Acceptance

See `acceptance.md`.

## Notes contract

See `notes.md`.
