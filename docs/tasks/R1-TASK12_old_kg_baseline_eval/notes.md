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

## deferred governance writes 2026-12-17

Unblocked by R1-TASK10 `validated` (2026-12-17). User granted write access
for exactly this scope (asked and answered 2026-12-17): create
`data/eval/route_a/kgv1_triples_audit_report.json`, append one record to
`data/governance/eval_run_log.jsonl`, and append the inventory registration
row to `data/governance/source_inventory.csv`, with reads of those
governance files as needed to append correctly. The 2026-12-16 read grant on
the kgv1 database was confirmed to still stand for the re-run.

- The retained temp report was gone (`%TEMP%\kgv1_audit` deleted by the
  system), so the audit was re-run first. Dump re-verified before the re-run:
  `kgv1_20261114.dump` sha256
  `CDB887CB8C2CBB40F0701670E383A094D24EC6BFBB9DF47970EA9D71F465B27E`
  (matches the brief).
- Two failed re-run attempts before the successful one, both recorded here:
  first connection refused (Neo4j Desktop app running, dbms `91039c71` not
  started), then authentication failure once the user started the dbms
  (credentials supplied at runtime through the environment per the
  constraints; never recorded in this package or any file). Each failed
  attempt made `eval_route_a.py` exit 0 after writing a skipped/zero report;
  both invalid artifacts were deleted immediately so no zero-count report
  could be mistaken for a baseline.
- Successful re-run 2026-12-17: same command shape as recorded above
  (audit functions invoked directly, `FAULTDX_NEO4J_DATABASE=kgv1`,
  `PYTHONUTF8=1`), report written to
  `data/eval/route_a/kgv1_triples_audit_report.json`. Every printed count is
  identical to the 2026-12-16 baseline recorded above (node inventory sums
  3,814; 116/116 full chains; 7/361 TRIGGERS components; 65/116 reachable
  faults; 0/1,062 validated; 77.6% ErrorCode ID format conformance).
- `eval_run_log.jsonl` append via `services/governance/eval_run_log.py`
  `record()`, matching the established `main()` field shape (`eval_set`,
  `model=route_a_pipeline`, `route=route_a`, `notes` with report path):
  run id `eval_20261217T063907Z_8efe8257`. Known cosmetic gap, left
  uncorrected because the log is append-only: `score_summary.baseline.nodes_total`
  is `null` (the report stores per-label counts, not a total field); the
  total (3,814) is in the report and in these notes.
- Inventory registration appended as one row:
  `eval__route_a__kgv1_triples_audit_report`,
  `data/eval/route_a/kgv1_triples_audit_report.json`, zone `eval`, type
  `eval_set`, `n_a` / `yes` / `masked` / `pending`, date 2026-12-17, notes
  naming the dump hash, the audit script and the run id. `reviewed_status`
  is `pending` because this is a deterministic script output, not a
  domain-reviewed label set.
- `scripts/check_workflow_guard.py` after the writes: "no protected workflow
  files changed" (exit 0).

## independent review 2026-12-17

Independent `data_quality_reviewer` subagent (read-only) confirmed the
deferred governance writes: the report is a real audit with counts matching
these notes and the R1-TASK10 content check (3,814 nodes; 116/116 full
chains; 7/361 TRIGGERS; 65/116 reachable; 0/1,062 validated; 77.6% ID format
conformance); `eval_run_log.jsonl` gained exactly one line
(`eval_20261217T063907Z_8efe8257`), purely additive, no run_id duplicates,
the three 2026-07-21 records byte-identical; `source_inventory.csv` is
exactly +1 row registering the report with the dump sha256 and run id; the
report holds aggregate counts only — no credentials, absolute paths, or
record-level data. Verdict: READY for `validated` (scope items 2 and 3 were
already independently confirmed 2026-12-17). Non-blocking finding: the
worktree's `source_inventory.csv` diff also contains a pre-existing line-1290
edit (`processed__route_b__route_b_graphrag_v1`) belonging to separate
concurrent work (R1-TASK13); it must be excluded from any R1-TASK12 commit.

## old_kg consolidation 2026-12-17

User-directed governance write (asked and answered 2026-12-17), executed by
the lead: consolidate the three surviving v1 development artifacts under
`data/processed/old_kg/`, registered as **history version-1 development
artifacts (not demo artifacts)** per the user's explicit designation.

- Created `data/processed/old_kg/` and copied (not moved; no source artifact
  was modified or removed):
  - `kgv1.dump` <- `artifacts/kgv1-demo/dumps/kgv1.dump`; sha256
    `CDB887CB8C2CBB40F0701670E383A094D24EC6BFBB9DF47970EA9D71F465B27E`,
    byte-identical to the registered primary
    `data/processed/kg/kgv1_20261114.dump`.
  - `route_b_graphrag_v1.cypher` <- `artifacts/kgv1-demo/dumps/`; sha256
    `7DE6514C4F8DBA2169FBBD4D9C2B5996B61C84BAFE35F0395AC2E79B6F7C4F19`,
    byte-identical to the registered primary under `data/processed/kg/`.
  - `route_c_demo.sqlite3` (filename retained) <-
    `artifacts/kgv1-demo/index/`; sha256
    `EAADDE11F4766DD905E815D1313C045063D9E77F378E8002FE0673A7E5937935`;
    SQLite vector/RAG index; no prior inventory row existed; contents not
    inspected (hash and size only); masking_status unknown pending user
    attestation.
- Appended three rows to `data/governance/source_inventory.csv`
  (`processed__old_kg__kgv1_dump_history_v1`,
  `processed__old_kg__route_b_graphrag_v1_history`,
  `processed__old_kg__route_c_rag_vector_sqlite_v1`), each marked as a
  history v1 development artifact with source, hash, and the statement that
  the `data/processed/kg/` copies remain the registered primaries.
- The 2026-12-16 read grant scoped to `data/processed/kg/` is unchanged; the
  new copies were created by copying bytes only, no content inspection.
- Operational note: the source sqlite file's explicit permission list
  (owner/SYSTEM/Administrators only) blocked sandboxed reads; the confined
  copy was denied, folder-level sandbox provisioning was repaired and
  verified via the bundled ACL diagnostic (report and rollback commands in
  `.acl-reports/`, untracked), and the final copy ran once unrestricted.
- Follow-up decision left open: whether `data/processed/old_kg/` should
  become the primary home (deprecating the `data/processed/kg/` copies) or a
  consolidated archive; the sqlite row's `masking_status` needs a user
  attestation; independent `data_quality_reviewer` confirmation of these
  three appended rows has not yet occurred.

## incident and restoration 2026-12-17

The owner ran `eval_route_a.py --skip-scenarios` manually while the
dbms was up but without working credentials (root `.env` holds stale
ones). The script's failure semantics caused two problems, both
predicted above: (1) it overwrote
`data/eval/route_a/kgv1_triples_audit_report.json` with a skipped
zero-count report (CONN check failed, auth error); (2) it appended
governance log record `eval_20261217T091642Z_1d3c5fc7`
(`eval_set route_a_triples_audit`) whose `score_summary` claims
`integrity_failures: 0, property_failures: 0` for a run that never
queried the graph — misleading in an append-only log; the record is
retained (append-only) and documented here rather than removed. A
corrective record `eval_20261217T091918Z_d7bb39b2` (user-approved) was
appended, so the log explains the failed record itself.

Remediation: the lead re-ran the audit via the direct-function command
with a success assertion (abort before writing unless every check
passed) and restored the report; all counts identical to the validated
baseline. The report path is git-ignored, so no git restore was
possible. Follow-up candidates: fail-loud exit and no-log-on-failure
in `main()`; stale `.env` credentials.

## state

`validated` (2026-12-17: scope items 1–3 delivered; deferred governance
writes completed 2026-12-17 — report placed at
`data/eval/route_a/kgv1_triples_audit_report.json` with inventory
registration and `eval_run_log` record `eval_20261217T063907Z_8efe8257`;
independent `data_quality_reviewer` confirmed all governance writes and
scope items 2026-12-17. Not committed; commit requires code-review approval
per the branch workflow.)
