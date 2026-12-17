# R1-TASK12_old_kg_baseline_eval — Notes

## plan

Record the evaluation baseline for the old (v1) knowledge graph `kgv1`: a
read-only structural audit, a maturity assessment of the existing eval
fixture sets, and a scope decision on scenario evaluation. Boundaries: no
graph mutation, no gold-label construction, no model calls, no `data/`
writes and no governance-log append before R1-TASK10 is `validated`.

## changed files

- 2026-12-16: created `docs/tasks/R1-TASK12_old_kg_baseline_eval/brief.md`
- 2026-12-16: created `docs/tasks/R1-TASK12_old_kg_baseline_eval/acceptance.md`
- 2026-12-16: created `docs/tasks/R1-TASK12_old_kg_baseline_eval/notes.md`

## validation

- 2026-12-16: task identity checked. `R1-TASK12` is the next unused
  zero-padded identifier after `R1-TASK11_ontology_diagram` (on disk,
  uncommitted). Overlap checked against R1-TASK01 to R1-TASK11: none owns
  old-KG baseline evaluation (R1-TASK08 evaluates the new release candidate).
- 2026-12-16: sub-letter identifiers (`R1-TASK12A` etc.) rejected because
  `scripts/check_workflow_guard.py` accepts only `R1-TASK\d{2}_<name>/`
  task paths.
- 2026-12-16: `python scripts/check_workflow_guard.py` after package
  creation: "no protected workflow files changed" (exit 0).
- 2026-12-16: scope item 1 executed. Database target `kgv1` confirmed by
  the script (`DB_TARGET kgv1`); run confined to the workspace sandbox with
  no elevation. The audit functions of `scripts/eval/eval_route_a.py`
  (`run_triples_audit` -> `build_audit_report`) were invoked directly so
  that `main()`'s unconditional `eval_run_log` append was withheld:

  ```powershell
  $env:PYTHONUTF8 = "1"            # Windows console is GBK; the summary prints U+2713
  $env:FAULTDX_NEO4J_DATABASE = "kgv1"   # host/user/password via FAULTDX_NEO4J_* at runtime
  .venv\Scripts\python.exe -c "import os, sys, json; sys.path.insert(0, 'scripts/eval'); import eval_route_a as m; r = m.build_audit_report(m.run_triples_audit()); open(os.environ['AUDIT_OUT'], 'w', encoding='utf-8').write(json.dumps(r, ensure_ascii=False, indent=2)); m.print_audit_summary(r)"
  ```

  A first attempt failed only in `print_audit_summary`
  (`UnicodeEncodeError`, GBK console) before the report was written; the
  audit itself had completed. Re-run with `PYTHONUTF8=1` and report written
  first: exit 0. Report retained at
  `%TEMP%\kgv1_audit\triples_audit_report.json` (harness temp directory;
  reproducible from the hashed dump with the command above) until it is
  placed under `data/eval/route_a/` after R1-TASK10 is `validated`.

  Observed baseline (aggregate counts):

  - Node inventory: Station 1, Module 23, Component 361, SubComponent 2,367,
    ErrorCode 116, Fault 116, Cause 236, Action 218, ActionStep 376
    (sum 3,814; matches the R1-TASK10 content check).
  - Structural integrity: all 7 orphan checks OK (Module, Component,
    SubComponent, Fault, Cause, Action, ActionStep).
  - Diagnostic chain completeness: 0 Faults without `HAS_CAUSE`, 0 Causes
    without `RESOLVED_BY`, 0 Actions without `HAS_STEP`; 116 / 116
    ErrorCodes carry the full ErrorCode -> Fault -> Cause -> Action -> Step
    chain; 116 / 116 carry at least `INDICATES` -> Fault.
  - Property completeness: 0 missing on every required property; two
    systematic informational gaps: 361 / 361 Components lack `description`
    (CAD-derived nodes) and 376 / 376 ActionSteps lack `expected_result`
    (flagged by the script as a known gap).
  - Cross-layer coverage (`TRIGGERS`): 7 / 361 Components (1.9%) link to
    any Fault; 65 / 116 Faults (56.0%) are reachable from any asset, so
    51 Faults are not linked to equipment.
  - Content quality (ISO 8000 / W3C DQV): Fault and ErrorCode uniqueness
    100%; 0 duplicate `INDICATES` / `TRIGGERS` triples; 0 ErrorCode
    cardinality violations; 0 multi-label conflicts; 0 `HAS_CAUSE` type
    violations; ErrorCode ID format conformance 77.6%; Fault severity
    domain validity 100%; diagnostic average property fill 94.3%;
    **validated (reviewed) 0 / 1,062 (0.0%)** across ErrorCode, Fault,
    Cause, Action and ActionStep nodes.

  Reading of the baseline: the old graph is structurally clean (no
  orphans, no duplicates, every ErrorCode chain complete) but thinly linked
  to equipment, has two full-class property gaps, a non-conforming ErrorCode
  ID minority, and **no reviewed diagnostic records at all**. The last point
  confirms that kgv1 chains are not reviewed Route A truth and that domain
  review must start from zero; it is the principal input to the follow-on
  gold-set task.

## risks

- `scripts/eval/eval_route_a.py` appends to the append-only governance log
  `data/governance/eval_run_log.jsonl` unconditionally when run through its
  `main()`. Because the R1-TASK10 restore of that log is not yet
  independently reviewed, the audit is executed through the script's own
  audit functions directly and the governance record is deferred.
- The audit report is derived from a database registered as `masked` by user
  attestation (R1-TASK10). Only aggregate counts are recorded here; the full
  report stays outside the repository until it is placed under
  `data/eval/route_a/` with inventory registration.
- The lead executed the read-only audit command. Independent
  `data_quality_reviewer` confirmation is still required for `validated`.
- Scope items 2 and 3 are planned from documents and fixture maturity
  metadata only; classifying fixture contents directly would need a new
  `data/eval/` permission.
- Audit-script observation (recorded, not repaired): the Cause and Action
  chain-completeness lines report a denominator of 116 although the graph
  holds 236 Causes and 218 Actions. The violation counts (0) are
  unaffected; the reviewer should confirm the intended denominator.
- The retained report lives in a temporary directory and may be cleaned up;
  it is reproducible from the hashed dump with the recorded command.

## scope items 2 and 3 — independent assessment 2026-12-17

- Reviewer: independent `data_quality_reviewer` subagent, read-only; no
  `data/` file contents opened (filename/size metadata for `data/eval/`
  only).

### Scope item 2: gold-set maturity assessment

- **No existing fixture set can back a domain-correctness claim for kgv1.**
  Every set is `contract_only`, `pending_*` or `serving_safe_fixture`
  maturity; none contains reviewed KG diagnostic labels; kgv1 itself holds
  0 / 1,062 validated records.
- **The manifest doc describes a fixture layer that is absent on disk.**
  `data/eval/` holds 26 files (18 `route_a/`, 4 `route_b/`, 3 `route_c/`,
  `.gitkeep`); none of the 8 `phase1_*` files described in
  `docs/data/phase1_eval_testset_v0.md` exists. That doc's "67/67 passed"
  result is a historical claim about files not present in this worktree.
  Conversely, 25 fixture files on disk (scenario registry, serving-safe
  fixtures, reviewed-gold v1..v3, expert-ranking inputs, blind-run files,
  route_b/c banks) are not described by that doc; their maturity is
  unverifiable without a content read (out of this task's grant).
- The only 2 inventory rows holding `reviewed` status are eval rows kept as
  provenance (R1-TASK10 E1); their basis is a bulk owner attestation without
  reviewer identity or per-case decisions — not reviewed domain labels.
- **Recommended coverage for the follow-on gold-set task** (recommendations
  to the owner, NOT preregistered thresholds — none exist in any document;
  the release scope requires the owner to preregister them before scoring):
  - Sampling frame bounded by the release scope: ErrorCode-anchored chains
    from the C1STN Error-Code source only.
  - 30 full chains (EC -> Fault -> Cause -> Action -> Step), ~26% of the 116
    complete chains, to expose the two full-class property gaps and the
    ErrorCode ID format minority (77.6%).
  - At least 15 labelled cases per edge type (INDICATES, HAS_CAUSE,
    RESOLVED_BY, HAS_STEP).
  - Asset linkage sampled in the observed 65/116 ratio (~17 linked / ~13
    unlinked of the 30); otherwise record asset linkage as an exclusion.
  - 10 negative/abstention cases (unknown codes, incomplete chains,
    ambiguous multi-cause matches).
  - Label production: a human domain reviewer labels from the governed
    source material BEFORE any comparison against kgv1, graph closed while
    labelling; 4-way label field (correct / incorrect / incomplete /
    ambiguous) plus evidence anchor, reviewer identity and date; dual
    independent review on a >=20% subsample with adjudication; disagreement
    rate reported.
  - Must NOT count: provisional or heuristic `reviewed` labels, KG output as
    label, blind-run outputs without human-review keys, the E1 carried-over
    rows and 2 provenance rows, anything pending the E5 review, and
    historical pass results from absent files.

### Scope item 3: scenario-evaluation scope decision

- **Decision: EXCLUDED from `r1-data`.** Rationale: the scenario half of
  `eval_route_a.py` (text2cypher + model calls) evaluates system runtime
  behavior, which the branch does not own; the required inputs
  (`data/eval/route_a/golden_set.json`) are under the pending E5 user review
  and model calls on them would be unapproved external processing;
  `main()` appends unconditionally to `eval_run_log.jsonl`; and no reviewed
  golden set exists (`golden_set.json` is absent on disk). Owning side:
  system-side release evaluation outside this branch; the data-side input
  preparation (reviewed, masked, independently labelled golden set) stays
  with the follow-on gold-set task, which may use the script's
  blind-query-bank preparation mode under its own permissions and governance
  decisions.

### Acceptance assessment and corrections

- Reviewer's assessment: the acceptance criteria for items 2 and 3 are
  satisfied from documents and metadata alone; the quantitative minimums
  above are recommendations to the owner, not preregistered values.
- Correction to the delegation prompt: "30 eval rows among the 85
  carried-over reviewed rows" appeared in the 2026-12-16 delta review's
  report (source_type mix of the 85) but was never recorded in these notes;
  the recorded per-zone facts are 31 eval rows / 16 absent / 71-of-85
  absent. No conclusion depends on the unrecorded figure.
- 2026-12-17: `notes.md` updated with this section. No other file changed.

## state

`implemented` (scope item 1 executed by the lead 2026-12-16; items 2 and 3
delivered by the independent reviewer 2026-12-17 and recorded above; awaiting
workflow-lead review before `validated`. Remaining item 1 follow-ups, now
unblocked by R1-TASK10 `validated`: place the audit report under
`data/eval/route_a/` with inventory registration and append the deferred
`eval_run_log` record — both lead-owned governance writes)
