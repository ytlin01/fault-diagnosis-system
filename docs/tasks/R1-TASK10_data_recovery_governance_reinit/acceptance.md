# R1-TASK10_data_recovery_governance_reinit — Acceptance

## Evidence-backed criteria

- [x] `data/` exists in this worktree with the zone subdirectories expected by
      `scripts/governance/init_governance.py` (`serving/`, `processed/`,
      `eval/`, `raw/` as applicable); file counts per zone recorded in
      `notes.md` from a filename-only listing.
- [x] `data/governance/masking_log.jsonl`, `annotation_log.jsonl`,
      `index_registry.jsonl`, `eval_run_log.jsonl` are present and byte-identical
      to the source machine's copies (hash comparison recorded in `notes.md`),
      or their absence is explicitly recorded as an accepted loss with user sign-off.
- [x] `python -m scripts.governance.init_governance --dry-run` was run and its
      classification preview shown to the user before any write.
- [x] `python -m scripts.governance.init_governance` applied; the resulting
      `data/governance/source_inventory.csv` row count equals the pre-apply
      row count plus the newly registered rows (dry-run registrations minus
      rows skipped as already registered), and the figures are recorded in
      `notes.md`. (Wording amended 2026-12-16: the total cannot equal the
      dry-run count while pre-existing rows are kept; 174 + 1,113 = 1,287.
      After the 2026-12-16 correction the table holds 1,288 rows: +11
      registered, -10 duplicates removed.)
- [x] `data/data_governance.xlsx` was NOT restored as a mutation target; any
      review export is regenerated from canonical records only.

## Failure and exclusion behavior

- [x] If any zone is missing on the source machine, the zone is listed as an
      explicit exclusion in `notes.md` with the user's decision (accept loss /
      defer / reconstruct separately).
- [x] If the source machine's logs differ from expectations (empty, truncated,
      or conflicting), the discrepancy is recorded before any inventory rebuild;
      no silent merge or regeneration of append-only logs.
- [x] No file under `data/` had its contents inspected without explicit user
      permission for that path or bounded scope; each permission is recorded
      in `notes.md`.

## Ownership and next gate

- Owner: `data_workflow_lead` (transfer and inventory rebuild).
- Independent check: `data_quality_reviewer` verifies hash evidence and
  inventory-vs-disk consistency before the task moves to `validated`.
- Next gate: with governance records restored, downstream schema/pipeline/KG
  tasks may be planned; none are unblocked by this task alone beyond the
  governance gate.

## Verification record

- 2026-12-16 independent review: `NOT_READY` (defects listed in `notes.md`).
- 2026-12-16 user-approved inventory correction applied after a dry run.
- 2026-12-16 delta re-review: `READY_WITH_EXCLUSIONS`; 2026-12-17 scoped
  re-check of the E1 write: `CONFIRMED`. Every criterion above is
  evidence-backed in `notes.md` ("Corrections to the 2026-11-14 review",
  "independent quality review 2026-12-16", "inventory correction applied
  2026-12-16", "delta re-review 2026-12-16", "user decisions and E1
  downgrade 2026-12-16", "validated 2026-12-17").
- Carried exclusions: E2, E3, E5, E7 (see `notes.md`, "validated
  2026-12-17").
- Next gate: `reviewed` on owner acceptance and commit. The governance gate
  is now open for downstream planning.
