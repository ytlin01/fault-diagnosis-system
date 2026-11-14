# R1-TASK10_data_recovery_governance_reinit — Acceptance

## Evidence-backed criteria

- [ ] `data/` exists in this worktree with the zone subdirectories expected by
      `scripts/governance/init_governance.py` (`serving/`, `processed/`,
      `eval/`, `raw/` as applicable); file counts per zone recorded in
      `notes.md` from a filename-only listing.
- [ ] `data/governance/masking_log.jsonl`, `annotation_log.jsonl`,
      `index_registry.jsonl`, `eval_run_log.jsonl` are present and byte-identical
      to the source machine's copies (hash comparison recorded in `notes.md`),
      or their absence is explicitly recorded as an accepted loss with user sign-off.
- [ ] `python -m scripts.governance.init_governance --dry-run` was run and its
      classification preview shown to the user before any write.
- [ ] `python -m scripts.governance.init_governance` applied; the resulting
      `data/governance/source_inventory.csv` row count matches the dry-run
      registration count and is recorded in `notes.md`.
- [ ] `data/data_governance.xlsx` was NOT restored as a mutation target; any
      review export is regenerated from canonical records only.

## Failure and exclusion behavior

- [ ] If any zone is missing on the source machine, the zone is listed as an
      explicit exclusion in `notes.md` with the user's decision (accept loss /
      defer / reconstruct separately).
- [ ] If the source machine's logs differ from expectations (empty, truncated,
      or conflicting), the discrepancy is recorded before any inventory rebuild;
      no silent merge or regeneration of append-only logs.
- [ ] No file under `data/` had its contents inspected without explicit user
      permission for that path or bounded scope; each permission is recorded
      in `notes.md`.

## Ownership and next gate

- Owner: `data_workflow_lead` (transfer and inventory rebuild).
- Independent check: `data_quality_reviewer` verifies hash evidence and
  inventory-vs-disk consistency before the task moves to `validated`.
- Next gate: with governance records restored, downstream schema/pipeline/KG
  tasks may be planned; none are unblocked by this task alone beyond the
  governance gate.
