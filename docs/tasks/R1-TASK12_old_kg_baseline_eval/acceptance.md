# R1-TASK12_old_kg_baseline_eval — Acceptance

## Evidence-backed criteria

- [ ] The structural audit was run against database `kgv1` (not the dbms
      default database) with the exact command and database target recorded
      in `notes.md`; node, relationship, label and relationship-type totals
      match the R1-TASK10 content check (3,814 / 16,293 / 9 / 9) or the
      difference is explained.
- [ ] Integrity failures, property failures, chain-completeness and
      cross-layer coverage results are recorded as counts in `notes.md`,
      and the full report is retained at a stated path.
- [ ] Every existing eval fixture set is classified by its recorded maturity
      (`reviewed`, `provisional`, `contract_only`, `pending_*`,
      `serving_safe_fixture`); provisional or contract-only labels are not
      counted towards a reviewed correctness claim.
- [ ] The coverage required from an independent domain-labelled gold set is
      specified (chain types, hierarchy layers, minimum case counts) and
      named as the input to the follow-on gold-set task.
- [ ] The scenario-evaluation decision is recorded as in-scope or excluded,
      with rationale and the owning task.

## Failure and exclusion behavior

- [ ] Audit failures are reported as found; the graph under review is not
      repaired, tuned or filtered during this task.
- [ ] If the audit cannot run against `kgv1`, the blocker is recorded and no
      substitute database is used silently.
- [ ] No file under `data/` was read beyond the recorded 2026-12-16 grant;
      each permission is recorded in `notes.md`.
- [ ] Nothing was written under `data/` and no `eval_run_log` record was
      appended before R1-TASK10 reached `validated`; any later append is
      recorded with its run id.

## Ownership and next gate

- Owner: `data_quality_reviewer` (audit, assessment, decision).
- Independent check: `data_workflow_lead` reviews the recorded evidence
  before the task moves to `reviewed`.
- Next gate: a domain-labelled independent gold set (follow-on task) before
  any domain-correctness claim; R1-TASK08 consumes this baseline for the
  paired old-KG/new-KG comparison.
