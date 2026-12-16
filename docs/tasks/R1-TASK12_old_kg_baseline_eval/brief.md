# R1-TASK12: old_kg_baseline_eval

## Identity

- Owner: `data_quality_reviewer`
- Reviewer: `data_workflow_lead`
- Decision state: `planned`
- Source/candidate version: `data/processed/kg/kgv1_20261114.dump`
  (sha256 CDB887CB8C2CBB40F0701670E383A094D24EC6BFBB9DF47970EA9D71F465B27E),
  loaded as Neo4j database `kgv1` on dbms-91039c71 (2026-12-16)
- Dependencies: R1-TASK10 (payload recovery; kgv1 content check complete
  2026-12-16; governance restore still awaiting independent review)
- Downstream consumers: R1-TASK08 (paired old-KG/new-KG comparison); the
  follow-on independent gold-set task; old-KG/new-KG release evidence

## Goal

Establish the evaluation baseline for the old (v1) knowledge graph `kgv1`:
its structural integrity, diagnostic-chain completeness and hierarchy
coverage, together with an honest assessment of what can and cannot be
evaluated against it with the gold sets that exist today.

## Background

`kgv1` is the only surviving copy of the old diagnostic chains: the 140
artifacts missing after the R1-TASK10 recovery include
`data/processed/diagnostic/*`. Its content check (R1-TASK10 notes,
2026-12-16) found 3,814 nodes, 16,293 relationships, 9 labels and 9
relationship types in the v1 `Fault -> Cause -> Action` ontology, with none
of the Schema 4.2 constructs (`MappingRecord`, `Phenomenon`,
`ReplacementPart`, `SCOPED_TO`, `HAS_ACTION`). Any later paired comparison
between the old and new graphs needs this baseline recorded first, from the
hashed dump rather than from memory.

`scripts/eval/eval_route_a.py` already contains a read-only triples audit
for this graph shape. The existing eval fixtures described in
`docs/data/phase1_eval_testset_v0.md` are `contract_only`, `pending_*` or
`serving_safe_fixture` maturity and contain no reviewed KG diagnostic labels.

## Inputs

- `AGENTS.md`
- `docs/agents/data_engineering_workflow.md`
- `docs/agents/data_quality_reviewer.md`
- `scripts/eval/eval_route_a.py` (triples audit half)
- `services/governance/eval_run_log.py`
- `docs/data/phase1_eval_testset_v0.md`
- `docs/tasks/R1-TASK10_data_recovery_governance_reinit/notes.md`

Data-content permission: the user granted read access on 2026-12-16 to
`data/processed/kg/` and to the loaded local `kgv1` database. That grant
covers scope item 1 only. No file under `data/eval/` may be read under this
task without a new explicit permission.

## Scope

1. Structural audit of `kgv1`: run the `eval_route_a.py` triples audit
   against database `kgv1` and record integrity failures, property failures,
   chain completeness and cross-layer coverage together with the exact
   command used.
2. Gold-set maturity assessment: classify the existing eval fixture sets by
   their recorded maturity and specify the coverage an independent
   domain-labelled set must provide before domain correctness can be
   claimed. Assessment only; no labels are built in this task.
3. Scenario / answer-evaluation feasibility: decide and record whether the
   scenario half of `eval_route_a.py` (text2cypher plus model calls) is in
   scope for this branch, with the rationale and the owning task.

## Non-goals

- Mutating `kgv1` or any graph; re-running masking, extraction or KG build.
- Building or labelling gold sets (separate task; requires domain review).
- Running scenario evaluation, text2cypher or any model call.
- Writing fixtures or reports under `data/eval/`, or appending to
  `data/governance/eval_run_log.jsonl`, before R1-TASK10 is `validated`.
- Evaluating the new Schema 4.2 graph (R1-TASK08 owns that).

## Write set

- `docs/tasks/R1-TASK12_old_kg_baseline_eval/*` (this package)

Deferred until R1-TASK10 is `validated`, and then lead-owned: placing the
audit report under `data/eval/route_a/` with inventory registration, and the
append-only `eval_run_log.jsonl` record for this baseline run.

## Constraints

- Preserve existing user changes and mixed-worktree safety.
- Do not inspect `data/` file contents beyond the recorded 2026-12-16 grant.
- Do not modify `Faultdx_ref/`.
- Do not send unapproved data to external services; the audit is local and
  read-only.
- Preserve Route A/B/C meaning and `Phenomenon`/`MappingRecord` provenance;
  the v1 ontology is recorded as a baseline, not promoted to Schema 4.2 truth.
- Do not turn a proposal, candidate, or future milestone into a completion claim.
- Supply Neo4j credentials at runtime through the environment; never record
  them in this package.
- The lead may execute the read-only audit command mechanically; the
  `validated` state requires independent `data_quality_reviewer` confirmation.

## Deliverables

- [ ] structural audit results with command, database target and counts
- [ ] gold-set maturity assessment and coverage gap specification
- [ ] scenario-evaluation scope decision with rationale and owner
- [ ] exact changed files
- [ ] validation commands and observed results
- [ ] exclusions, risks, and open decisions in `notes.md`

## Acceptance

See `acceptance.md`.

## Notes contract

See `notes.md`.
