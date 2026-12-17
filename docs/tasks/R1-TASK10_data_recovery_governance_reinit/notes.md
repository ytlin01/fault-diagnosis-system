# R1-TASK10_data_recovery_governance_reinit — Notes

## plan

Restore the lost `data/` payload from the original execution machine, carry the
append-only governance JSONL logs over verbatim, and rebuild only the derived
`source_inventory.csv` after a user-reviewed dry run. Fallback: headers-only
scaffolding for zones confirmed unrecoverable, with losses recorded explicitly.
Out of scope: re-running pipelines, content reconstruction, `Faultdx_ref/`
restoration beyond explicit transfer, `r1-integration` work.

## changed files

- 2026-11-11: created `docs/tasks/R1-TASK10_data_recovery_governance_reinit/brief.md`
  (originally numbered R1-TASK01 before renumbering)
- 2026-11-11: created `docs/tasks/R1-TASK10_data_recovery_governance_reinit/acceptance.md`
- 2026-11-11: created `docs/tasks/R1-TASK10_data_recovery_governance_reinit/notes.md`
- 2026-11-14: package renumbered from `R1-TASK01_data_recovery_governance_reinit`
  to `R1-TASK10_data_recovery_governance_reinit`; `R1-TASK01` was already
  allocated to `R1-TASK01_scope_governance`, and AGENTS.md forbids reusing a
  task identifier. Directory renamed and internal references updated; no other
  files reference the old identifier.
- 2026-11-14: created empty `data/raw/old_kg/` (destination for old-KG dump) and
  empty `data/governance/` scaffolding; no file contents written.
- 2026-11-14: created empty `data/processed/kg/` (destination for the processed
  old-KG cypher export); no file contents written.
- 2026-11-14: old-KG dump restored to
  `data/processed/kg/kgv1_20261114.dump` (1,163,116 bytes; sha256
  CDB887CB8C2CBB40F0701670E383A094D24EC6BFBB9DF47970EA9D71F465B27E; produced
  by user via neo4j-admin on Neo4j Desktop 5.x dbms-91039c71).
- 2026-11-14: initialized canonical governance tables (headers-only
  `source_inventory.csv` + 4 empty JSONL logs) via `ensure_table`; registered
  `processed__kg__kgv1_20261114` (zone=processed, source_type=kg_dump,
  route_a, serving_safe=no, masking_status=masked per user attestation,
  reviewed_status=pending). No file contents under `data/` were read; only
  filename/metadata listing and the user-supplied dump were used.
- 2026-11-14: user located the old payload at `D:\FaultDx_Code\FaultDx_local`
  (copied from nicole-gemini machine; local, not the other machine — Neo4j
  Desktop with the old KG also lives on this machine). `FaultDx_local\data`
  chosen as authoritative (only copy with non-empty governance logs);
  `FaultDx_data` and `fdx数据` are export packages with empty logs.
- 2026-11-14: restored 3,457 files / 1.724 GB from `FaultDx_local\data` into
  worktree `data/` via robocopy (governance dir excluded; 0 failures, exit 3).
- 2026-11-14: carried governance JSONL logs over verbatim (masking_log 5 lines,
  annotation_log 10, eval_run_log 3, index_registry 0), replacing empty
  scaffolds.
- 2026-11-14: merged old `source_inventory.csv` (173 rows) with the kgv1
  registration via `services.governance.inventory.record`; total 174 rows;
  verified all 173 old rows byte-identical after merge (0 content
  differences). User granted read permission scoped to governance record
  files only.
- 2026-11-14: commit `9253cb2` added 31 files under `data/` to Git
  (`source_inventory.csv`, the 4 JSONL logs, 11 eval fixture JSON files,
  15 `.gitkeep` files) and the branch was pushed. Recorded here only on
  2026-12-16 after the independent review flagged it; see "tracked
  governance records" under risks.
- 2026-12-16: `notes.md` updated with the kgv1 content check, closure
  evidence, the independent review record and corrections to earlier
  statements; `brief.md` decision state and write-set note updated;
  `acceptance.md` criterion A4 wording amended.
- 2026-12-17: received `data/processed/kg/route_b_graphrag_v1.cypher`
  (Route B GraphRAG v1 evidence-only export, from Nicole via user transfer),
  relocated it from `data/raw/old_kg/` to `data/processed/kg/` per user
  re-zoning decision, and registered it in
  `data/governance/source_inventory.csv` as
  `processed__route_b__route_b_graphrag_v1`; `notes.md` addendum added. No
  other file changed; the cypher file itself is git-ignored and uncommitted.

(The line "No `data/` files read, written, or modified yet" dated from
before the 2026-11-14 restore and is superseded by the entries above and
below.)

## validation

- 2026-11-10: `Get-ChildItem` — no `data/` directory in worktree.
- 2026-11-10: `git ls-files data legacy/data` — empty; `git log --all -- data/`
  — empty across `r1-data`, `v2-data-pipeline`, and remotes.
- 2026-11-11: `glob docs/tasks/R1-TASK*` — no prior R1-TASK packages;
  `R1-TASK01` allocated per AGENTS.md convention. (Superseded 2026-11-14:
  the tracked `R1-TASK01_scope_governance` package had not been visible in
  that check; this package was renumbered to `R1-TASK10`.)
- Transfer, hash comparison, and inventory dry-run: not yet run. (State on
  2026-11-11. Superseded: transfer 2026-11-14, inventory dry-run
  2026-11-14, JSONL hash comparison 2026-12-16; see the dated sections.)
- Decisions: restored old-KG Neo4j database will be named `kgv1` (user choice,
  2026-11-14); KG artifacts for old and new graph share
  `data/processed/kg/` with kgv1/kgv2 filename prefixes; masking_status of
  kgv1 registered as `masked` per user attestation 2026-11-14.
- 2026-11-14: `Get-FileHash` on kgv1 dump → CDB887CB8C2CBB40F0701670E383A094D24EC6BFBB9DF47970EA9D71F465B27E.
- 2026-11-14: governance init + registration run; `Get-Content` of the
  resulting CSV shows exactly the one kgv1 row with the intended
  classification.

- 2026-11-14: robocopy restore: 3,457 copied / 0 failed / 1.724 GB; JSONL line
  counts recorded; CSV merge verified with 0 content differences across all
  173 old ids; row counts by zone: processed 74, serving 8, eval 31, raw 60,
  local_reference 1 (+1 processed kg row).

## governance review 2026-11-14

- Inventory-vs-disk consistency check: 140 of 174 merged rows referenced
  paths absent on disk AND absent from `FaultDx_local` source, both export
  copies, and all three zips (`fdx数据.zip`, `L_data_onboarding.zip`,
  `交付物.zip`). These register an earlier pipeline generation
  (`data/serving/*`, `data/processed/structured/*`, `data/processed/diagnostic/*`)
  lost before the nicole-gemini snapshot. Includes the old serving layer
  (masked HIVE/DFM/SOP serving JSONs) and structured KG intermediates
  (triples, parts lists, diagnostic chains).
- User decision: annotate and keep the 140 rows (lineage history), not
  delete. Applied: each row's notes now carries
  `artifact_missing_after_2026-11-14_recovery_check`.
- Accepted-loss posture: raw/ inputs and eval/ fixtures survived; lost
  artifacts are derivable in principle by re-running pipelines against
  surviving `raw/`.
- `init_governance --dry-run` previewed 1,141 registrations from the restored
  tree; applied with user approval: 1,113 registered, 28 skipped (existing).
  Final inventory: 1,287 rows; 1,144 paths present on disk; 140 annotated
  missing; top source_types: structured_extract 1077, eval_set 41,
  review_pending 24, component_manual 18, sop 16.
- Remaining unverified: kgv1 dump content review (load into `kgv1` database,
  node/rel count check) still pending; `reference_work/` not yet restored.

### Corrections to the 2026-11-14 review (independent review, 2026-12-16)

The 2026-11-14 entry above is kept as the record of what was believed then.
The independent review reproduced its counts and found these statements
inaccurate; the corrected figures are authoritative:

- "raw/ inputs and eval/ fixtures survived" does not hold for the registered
  rows: 57 of 60 `raw` rows and 16 of 31 `eval` rows point at absent paths
  (56 raw rows carry a stale `faultdx_data/` prefix). Only 3 of the 1,746
  files on disk under `raw/` are registered by path. Re-deriving the lost
  SOP / DFM / manual inputs from `raw/` is therefore unsupported.
- "28 skipped (existing)" was 17 pre-existing rows plus 11 files dropped
  by `source_id` collisions (see 3.3 below), not 28 existing registrations.
- "140 annotated missing" overstates the loss: 49 of the 140 rows have a
  file with the same leaf name elsewhere under `data/` (28 unique names,
  21 generic names with two matches each; content identity not verified).
  The accepted loss is the remaining 91 rows (serving 4, processed 13,
  eval 16, raw 57, local_reference 1), which have no same-named file
  anywhere under `data/`.
- "1,144 paths present on disk" is a row count: it includes 4 rows whose
  path is an existing directory and 7 file paths registered twice. The
  full 1,287 rows reconcile as 1,144 present + 140 annotated missing + 3
  legacy-directory stub rows registered twice under different ids.
- Per-zone file counts on disk (filename-only listing, observed
  2026-12-16): `raw` 1,746; `processed` 1,686; `eval` 26; `governance` 5;
  `serving` 0; total 3,463 files (1,853,568,291 bytes = robocopy 3,457 +
  kgv1 dump + 5 governance records). Only 1,133 of the 3,463 files are
  registered by path; `raw/` is not scanned by `init_governance.py`.

## kgv1 content check 2026-12-16

- User granted read permission scoped to `data/processed/kg/` (dump file) and
  the loaded local database. Dump sha256 re-verified:
  CDB887CB8C2CBB40F0701670E383A094D24EC6BFBB9DF47970EA9D71F465B27E
  (unchanged from 2026-11-14).
- Loaded into Neo4j Desktop 2026.04.0 dbms-91039c71 as database `kgv1` via
  `neo4j-admin database load` (staged copy in `%TEMP%\kgv1_load`; original
  dump untouched). `neo4j-admin` PowerShell wrapper failed on this host
  (duplicate environment-variable keys); invoked the admin tool directly
  through Java with the same classpath and arguments.
- Observed: 3,814 nodes, 16,293 relationships, 9 labels, 9 relationship types.
  Labels: Action, ActionStep, Cause, Component, ErrorCode, Fault, Module,
  Station, SubComponent. Relationship types: HAS_CAUSE, HAS_COMPONENT,
  HAS_CONNECTION, HAS_MODULE, HAS_STEP, HAS_SUBCOMPONENT, INDICATES,
  RESOLVED_BY, TRIGGERS.
- Cross-check: identical to the statistics Neo4j Desktop records for the
  dbms default `neo4j` database (3,814 / 16,293 / 9 / 9), so the dump is a
  consistent copy of the old KG.
- Ontology note: kgv1 is the v1 `Fault -> Cause -> Action` diagnostic graph.
  It carries none of the Schema 4.2 constructs (no MappingRecord, Phenomenon,
  ReplacementPart, SCOPED_TO, HAS_ACTION). This is the expected old-KG
  baseline for the old-KG/new-KG comparison, not a contract violation.
- kgv1 content check: complete. Remaining before `validated`: independent
  quality review; `reference_work/` not yet restored.

## closure evidence 2026-12-16

- JSONL carry-over hash comparison (acceptance requirement not previously
  recorded). User granted permission to hash the source snapshot's
  governance records at `D:\FaultDx_code\FaultDx_local\data\governance`
  (outside the repository); only hashes were recorded, no content displayed.
  `Get-FileHash -Algorithm SHA256`, worktree versus source, all four match:

  | file | sha256 (both sides) |
  | --- | --- |
  | `masking_log.jsonl` | 95F8C5D0DA3CF77BD7DD8FAFD68758F0E89FA00EBDC2C79AFDC54393F6CE70ED |
  | `annotation_log.jsonl` | 3A85835C6B802EC7306740071D39E64FE656CB35F96A5CA6294F855157BF66DB |
  | `index_registry.jsonl` | E3B0C44298FC1C149AFBF4C8996FB92427AE41E4649B934CA495991B7852B855 |
  | `eval_run_log.jsonl` | 8A8B88A7B29C6447835EB09ECE48921F383E5E2C5BAB0C8F3801899FA2775B00 |

  `index_registry.jsonl` is the SHA-256 of empty input on both sides: the
  registry was empty at the source as well, so this is empty-by-origin, not
  a transfer failure. `source_inventory.csv` intentionally differs
  (267,413 bytes versus 40,669 at the source) because only that derived
  table was rebuilt and merged; it was never carried over verbatim.
- `data/data_governance.xlsx`: confirmed absent from the worktree
  (filename check); the retired workbook was not restored.
- `reference_work/`: user decision 2026-12-16, **deferred and excluded**
  from this task. Not restored; no active task requires it. It may be
  transferred and inventoried later under a separate decision if a task
  names it.

## independent quality review 2026-12-16

- Reviewer: `data_quality_reviewer` (independent subagent, read-only; no
  file modified). Evidence read: this package, `AGENTS.md`, the workflow and
  reviewer guides, `init_governance.py`, `.gitignore`, `storage.py`; the five
  governance records under `data/governance/` (within the 2026-11-14 grant);
  filename-only listings and `Test-Path` over every inventory path. No other
  `data/` file was opened; `D:\FaultDx_code` was not accessed. The reviewer
  sent four wording corrections before closing (absorbed below; no count or
  status changed).
- **Recommendation: `NOT_READY` for `validated`.** Payload restore and
  verbatim JSONL carry-over verified; the rebuilt `source_inventory.csv`
  and these notes misstate what exists on disk.
- Verified by the reviewer: worktree JSONL hashes equal the recorded values
  (4/4), 18 lines all parse, `eval_run_log` still 3 lines, last-write times
  predate the restore; CSV 1,287 rows, header equals `SHEET_HEADERS`;
  1,141 = 1,113 + 28 and 174 + 1,113 = 1,287; `data_governance.xlsx`
  absent; dry-run candidate count 1,141 reproduced from the scan rules.
- Defects found (3.x numbering follows the reviewer's report):
  - 3.1 Three legacy-directory stub rows (`processed_Y24_C1STN_Di_matched`,
    `processed_diagnostic`, `processed_unstructured_masked_vlm`) duplicate
    older annotated stub rows; absent on disk, not annotated,
    `reviewed_status=legacy_pending_cleanup`.
  - 3.2 49 "missing" rows have same-named files elsewhere (see Corrections).
    For 4 old serving rows the new auto-row says `unmasked` /
    `unstructured_canonical` where the original row says `masked` /
    `sop|error_code|system_arch|synthetic`.
  - 3.3 11 files never registered because `_source_id_from_path` truncates
    ids to 100 characters and 14 files collided in 3 groups: two
    `task044_c1stn_error_code_seed` manifests (`…_183917.json`,
    `…_194929.json`); eight files under
    `data/processed/review_pending/route_a/v2_task015_cad_2d_cleaned_handoff/cad2d_handoff_b5e6f06e/run_results/`
    (`C01_relationships/C01_bom_edges.json`, `C01_relationships/C01_combined.json`,
    `A01_classification/drawing_class_merged.json`, `A02_title_fields/title_fields.json`,
    `A03_drawing_index/drawing_index.json`, `B01_asm_bom/asm_bom.json`,
    `B02_audit/asm_bom_audit_report.json`,
    `B02_audit/asm_bom_audit_report_V1_20260611_record.json`); and
    `…/user_inputs/manual_review_notes/Round2_review_A_S.json`.
    (List corrected by the dry run: `…_183917.json` holds the truncated id
    and was already registered; the dropped manifests are `…_194929.json`
    and `…_195218.json`. See "inventory correction applied 2026-12-16".)
  - 3.4 10 `file_path` values are registered twice (the 3 stub pairs plus 7
    real files). The original rows carry `pending` or
    `assumed_label_provisional`; the 2026-11-14 auto-rows all say
    `reviewed`. Example: `data/processed/masked/structured/C1STN Trouble
    shooting-C1STN.xlsx`, which `annotation_log` line 1 records as
    `blind_only`, `serving_eligible=false`.
  - 3.6 `reviewed_status=reviewed` on 1,087 of the 1,114 rows dated
    2026-11-14 was assigned by path rules in `init_governance.py`; it is not
    a record of human review and must not be read as one.
  - 3.7 Coverage: 1,133 of 3,463 files registered (see Corrections); 581
    `processed` files unregistered, including 507 files under
    `processed/masked/CAD/Y24_C1STN_Di_2D`.
  - 3.8 Tracked governance records: commit `9253cb2` tracks and pushes the
    governance records and 11 eval fixtures under `data/`, contrary to the
    brief's write-set note; `annotation_log` contains a reviewer username and
    `masking_log` a non-empty operator field. Fitness of the eval fixtures
    for versioning is unverified (contents not read).
  - 3.9 Stale statements (corrected in this revision). 3.10 Observed, not
    caused by this task: the JSONL logs are event-style and do not match the
    column layouts in `services/governance/schema.py`; `annotation_log` line
    7 references an absent workbook under `docs/outputs/`; one `raw` row
    (`CG Link  Trouble shooting.xlsx`) may have been renamed to
    `C1 Link  Trouble shooting.xlsx` (not verifiable without a content read).
  - Record gaps: no zone-level exclusion entry for the absent `serving/`
    zone and no scaffolding (brief scope 6); the 2026-11-14 `Get-FileHash` on
    the kgv1 dump predates the recorded `data/processed/kg/` grant.
- User decisions 2026-12-16: **full inventory correction** approved
  (remove auto-generated duplicate rows keeping the originals' governance
  status; downgrade the heuristic `reviewed` rows to `pending`; re-annotate
  the 49 mislocated rows with the located path, identity unverified, no
  content read; register the 11 dropped files; follow-up code fix for the id
  truncation under code review). Tracked governance records: **user reviews
  the 31 files' contents first**; decision pending.
- Remediation before `validated`: R1 inventory correction as a lead-owned
  governance write after a dry-run preview; R2 notes corrections (this
  revision; remaining: record the correction result); R3 record the
  permission basis for the 2026-11-14 dump hash and whether the user
  authorized the robocopy transfer (pending user confirmation); R4 record the
  coverage limitation and the heuristic basis of `reviewed_status` as
  explicit exclusions (recorded above); R5 user data-security decision on
  the tracked records (pending); R6 commit this package; R7 acceptance A4
  wording (done). A delta re-review of the corrected CSV and notes follows.

## inventory correction applied 2026-12-16

- Authority: lead-owned governance write under the write set
  `data/governance/source_inventory.csv`; user approved the dry-run preview
  on 2026-12-16 ("apply as previewed"). One-off correction script executed
  from the harness temp directory (not committed); its logic is recorded
  here. Pre-correction state is recoverable from git HEAD.
- Operations (dry-run first, then apply; identical results):
  1. Removed the 10 auto-generated duplicate rows, keeping each original
     with its recorded status (`legacy_pending_cleanup` x3, `pending` x6,
     `assumed_label_provisional` x1).
  2. Downgraded `reviewed_status` from `reviewed` to `pending` on 1,080
     rows dated 2026-11-14 (heuristic path-rule assignment), each annotated
     `reviewed_status_downgraded_2026-12-16`; with the 7 removed duplicate
     rows this covers the 1,087 rows the review identified.
  3. Re-annotated 49 "missing" rows with the located same-named file path(s)
     (`relocated_candidate_after_2026-12-16_review`, content identity
     unverified; no file contents were read).
  4. Registered 11 previously dropped files as `pending`, dated 2026-12-16,
     with collision-proof ids (truncated base id plus an 8-character path
     hash): task044 manifests `…_194929.json` and `…_195218.json`; eight
     files under `cad2d_handoff_b5e6f06e/run_results/` (`final_json/` or
     `intermediate_json/`); `Round2_review_A_S.json`.
- Post-write verification (fresh read from disk): 1,288 rows; 0 duplicate
  `file_path`; 0 duplicate `source_id`; `reviewed` 85, `pending` 1,193;
  11 rows dated 2026-12-16; 49 rows carry the relocated tag; 1,080 rows
  carry the downgraded tag; 1,148 paths present + 140 absent (all annotated
  missing) = 1,288. `git diff --stat`: 1,140 insertions / 1,139 deletions.
- Dry-run findings: (a) original rows use the legacy `2026/7/22` date format
  while auto-rows use `2026-11-14`, so naive string sorting would have kept
  the wrong twin of the C1STN workbook; dates are now parsed before
  comparison. (b) Correction to the review's 3.3 list: `task044…_183917.json`
  is registered (it holds the truncated id); the dropped manifests are
  `…_194929.json` and `…_195218.json`. The total of 11 dropped files is
  unchanged.
- 85 rows still carry `reviewed_status=reviewed`. They all predate
  2026-11-14 and originate from the original 173-row inventory; the
  correction did not change their `reviewed_status` (49 received a
  relocation note only). Basis check by the delta re-review: 2 of 85 have a
  `source_id` entry in `annotation_log.jsonl` (one a
  line-7 `route_a_annotation_bulk_attestation` event with
  `review_basis=bulk_data_owner_attestation`, `label_maturity=reviewed`,
  recording no reviewer identity or per-case decisions; the other logged on
  line 8 as `canonical_mapping_proposal_created` / `pending_domain_review`
  and on line 9 as `canonical_mapping_proposal_accepted`; the log's field is
  `event_type`, there is no `annotation_type` key); 83 of 85 have no log
  entry; 71 of 85
  point at paths absent on disk (49 with a relocated candidate, 22 without).
  **Exclusion E1 (user decision pending):** these are carried-over
  provenance, not verified human review; downstream gates must not read them
  as reviewed Route A truth.
- Id scheme for the 11 registered rows: `base[:91] + "_" +
  sha1(repo-relative POSIX path)[:8]` (100 characters). The id-truncation
  code fix must reproduce this scheme, or the next `init_governance` scan
  will re-register these files as path duplicates.
- The CSV was written with CRLF line endings; git normalizes to LF on
  commit (warning observed), with no content effect.
- Not done: no record was appended to `annotation_log.jsonl` (the approval
  covered the inventory write only). An audit record can be appended on a
  separate decision.
- Remediation status: R1 applied; R2 notes corrected (this revision); R4
  recorded; R7 amended; R3 (permission basis for the 2026-11-14 dump hash and
  transfer authorization) and R5 (tracked governance records) await the
  user; R6 commit pending. Delta re-review: in progress.

## delta re-review 2026-12-16

- Reviewer: independent `data_quality_reviewer` subagent, read-only; same
  permission boundary (five governance records only). No file changed.
- **Recommendation: `READY_WITH_EXCLUSIONS` for `validated`.** The
  correction was reproduced exactly (1,288 rows; 0 duplicate paths or ids;
  10 removed / 11 added / 1,129 changed / 148 identical versus HEAD; no
  column changed other than `reviewed_status` and `notes`; JSONL logs
  unchanged, hashes 4/4). All 70 relocation candidates exist; all 11 added
  rows exist on disk; the 3 collision directories hold 14 files with none
  left unregistered.
- Stale wording found and corrected in this revision: the risks bullet that
  described the inventory defects as current; the brief's "correction in
  progress"; the 85-row wording; the 3.3 list; the acceptance row-count
  parenthetical.
- Exclusions carried into `validated`, each depending on a user decision:
  - E1 the 85 carried-over `reviewed` rows (see above).
  - E2 the 49 relocated rows rest on a name match only; content identity
    unverified.
  - E3 coverage: 1,148 registered paths against about 3,463 files on disk;
    `raw/` is not scanned (scan scope is a separate decision).
  - E4 permission basis for the 2026-11-14 kgv1 dump hash and the robocopy
    transfer authorization (R3).
  - E5 governance records and eval fixtures tracked in git at `9253cb2`
    (R5); user is reviewing their contents.
  - E6 `serving/` zone absent with no zone-level decision or scaffolding.
  - E7 id-truncation code fix open under code review (scheme recorded
    above).
- Legacy values outside the four expected `reviewed_status` values (6 rows,
  dated 2026-08-08, identical to HEAD) were observed and left unchanged.
- Residual before `validated`: record the user's decisions for R3, the
  `serving/` zone and E1, or carry E4, E6 and E1 explicitly as exclusions;
  then commit the task package and the CSV only.

## user decisions and E1 downgrade 2026-12-16

- R3 / E4 closed: the user confirmed on 2026-12-16 that they supplied the
  kgv1 dump and authorized both the 2026-11-14 robocopy transfer from
  `FaultDx_local` and the hashing of that dump. Permission basis for the
  2026-11-14 hash: user authorization as the dump's provider.
- E6 `serving/` zone, user decision: **accept loss, defer reconstruction**.
  The old serving layer is an accepted loss; regeneration from `raw/` is a
  separate task if a release needs it; no scaffolding is created. This is
  the zone-level exclusion acceptance.md requires.
- E1, user decision: **downgrade the 83 carried-over `reviewed` rows without
  annotation-log basis to `pending`**. The 2 rows with a `source_id` entry in
  `annotation_log.jsonl` (`eval__route_a__v2_task001_c1stn_error_code_reviewed_gold_v1`,
  `eval__route_a__v2_task001_c1stn_canonical_mapping_proposal_v1`) keep
  `reviewed` as recorded provenance, with the caveats noted in the delta
  re-review.
- E1 write applied 2026-12-16 (lead-owned governance write; dry run first,
  with the basis set asserted equal to the 2 expected ids before writing):
  83 rows `reviewed` -> `pending`, each tagged
  `reviewed_status_downgraded_2026-12-16_e1`. Fresh read from disk: 1,288
  rows; `reviewed` 2; `pending` 1,276; 83 E1 tags. `git diff --numstat`
  versus HEAD: 1,174 / 1,173 (34 further changed lines; the other 49 of the
  83 were already changed by the relocation annotation).
- E5 / R5 unchanged: the user is reviewing the contents of the 31 files
  tracked at `9253cb2`; carried as an explicit exclusion into `validated`.
- Lead verification 2026-12-17 against git HEAD (read-only script): the E1
  set equals the 85 carried-over `reviewed` rows of the pre-E1 working copy
  (all dated before 2026-11-14; literal HEAD holds 1,172 `reviewed` rows,
  of which the first correction had already downgraded 1,087) minus the 2
  kept ids; 83 of 83 notes end with the E1 tag; 0 of
  83 changed in any column other than `reviewed_status` / `notes`; 49 of
  the 83 also carry the relocation annotation from the first correction and
  the other 34 have notes exactly HEAD + tag (34 + 49 = 83); both kept rows
  identical to HEAD; 114 rows identical to HEAD in all columns (148 - 34);
  regression counts unchanged (1,288 rows, 0 duplicates, 49 relocated,
  1,080 downgraded, 11 dated 2026-12-16, 0 `reviewed` dated 2026-11-14).
- Independent scoped re-check: the 2026-12-16 attempt stopped on a provider
  rate limit before reporting; relaunched 2026-12-17. `validated` follows on
  its confirmation.

## validated 2026-12-17

- Independent scoped re-check (`data_quality_reviewer`, read-only):
  **CONFIRMED**. Every content check passed (83/83 rows, both kept rows
  identical to HEAD, regression sweep, numstat 1,174 / 1,173). Two
  documentation corrections were requested and are applied in this
  revision: (a) the E1 basis is the pre-E1 working copy, not literal HEAD;
  (b) the re-check prompt had abbreviated the `eval_run_log` hash tail as
  `…7B00`; the recorded full value ends `…5B00`, is correct, and the file is
  unmodified versus HEAD.
- Evidence chain for `validated`: independent review 2026-12-16
  (`NOT_READY`) -> user-approved correction -> delta re-review
  (`READY_WITH_EXCLUSIONS`) -> user decisions R3, E6, E1 -> E1 write -> lead
  verification + independent re-check (`CONFIRMED`).
- Carried exclusions: E2 (49 relocations rest on a name match only); E3
  (coverage: 1,148 registered paths against about 3,463 files; `raw/`
  unscanned); E5 (31 `data/` files tracked at `9253cb2`, user reviewing
  contents); E7 (id-truncation code fix open under code review; scheme
  recorded above).
- Next: `reviewed` on owner acceptance of this evidence and the commit of
  the task package and the CSV. Not released; Data RC remains R1-TASK08.

## route_b cypher receipt and re-zoning 2026-12-17

- User received `route_b_graphrag_v1.cypher` (11,281,823 bytes) from Nicole
  and placed it at `data/raw/old_kg/`. The filename plus a bounded header
  check identify it as the retired Route B GraphRAG v1 evidence-only export
  (`docs/data/route_b_graphrag_v1.md`; retired 2026-08-08, generator removed
  from this repository), not old-KG kgv1 material: the header declares
  `FaultDx Route B evidence-only graph export`, version
  `route_b_graphrag_v1`; nodes are
  `RouteBGraphNode:RouteBDocument:DocumentAsset` / `RouteBBlock` /
  `RouteBConcept` carrying `route_b_status: "evidence_only"`; no kgv1
  vocabulary (Cause/Action/ErrorCode/INDICATES/RESOLVED_BY) appears in the
  sampled lines. It is the only surviving copy of that artifact here; the
  generator cannot re-emit it.
- sha256 (verified before and after the relocation, unchanged):
  7DE6514C4F8DBA2169FBBD4D9C2B5996B61C84BAFE35F0395AC2E79B6F7C4F19.
- Permission: the user granted 2026-12-17 scoped access to hash the file,
  read a bounded header sample (first 30 lines, display truncated to 200
  characters per line), and read/write
  `data/governance/source_inventory.csv`. No other `data/` content was read;
  the bulk of the file remains unread.
- Sequence: registered first as `raw__route_b__route_b_graphrag_v1`
  (zone=raw) at `data/raw/old_kg/route_b_graphrag_v1.cypher` per the user's
  keep-in-place decision; on the user's re-zoning decision the same day,
  relocated the file to `data/processed/kg/route_b_graphrag_v1.cypher` and
  replaced the row with `processed__route_b__route_b_graphrag_v1`
  (zone=processed, source_type=cypher_export, route_eligibility=route_b,
  serving_safe=unknown, masking_status=masked per user attestation
  2026-12-17 that it was built from the masked serving layer on Nicole's
  machine, reviewed_status=pending, date_added=2026-12-17). Both writes ran
  dry-run previews first; the replacement used the same
  `read_csv_rows`/`write_csv_rows` path as
  `services.governance.inventory`.
- Rationale for the re-zoning: a derived graph export received from outside
  matches the kgv1 dump precedent (externally received KG artifact under
  `data/processed/kg/`, zone=processed) rather than the raw-input zone. It
  is Route B evidence-only material and must not be read as diagnostic-KG
  (kgv1/kgv2) content; the row's route_eligibility carries that boundary.
- Post-write verification (fresh reads from disk): 1,289 rows; 0 duplicate
  source_id; 0 duplicate file_path; the old id absent; the new row present
  as written; exactly two rows under `data/processed/kg/`
  (`processed__kg__kgv1_20261114`,
  `processed__route_b__route_b_graphrag_v1`); git numstat versus HEAD
  1,175/1,173 - one appended line versus the pre-receipt state, no other
  row changed. `data/raw/old_kg/` is empty again.
- The cypher file is git-ignored in both locations (`data/raw/**` /
  `data/processed/**`) and is not committed; E5 (tracked `data/` files) is
  unchanged. This registration post-dates the `validated` evidence chain
  (row count 1,288 -> 1,289) and joins the pending R6 commit of the CSV and
  this package.
- Not done: the graph is not loaded into any Neo4j database and its shape
  is not verified against the documented 4,941 nodes / 12,276 edges; if a
  task needs it, load it into a separate database and verify counts first.

## risks

- (Resolved 2026-11-14) Recovery source: the payload was found on a local
  snapshot, `D:\FaultDx_Code\FaultDx_local`, not on the original execution
  machine. Byte-identity of the logs is established against that snapshot
  only, not against the original machine.
- (Resolved 2026-11-14) Append-only logs were carried over verbatim and
  hash-verified on 2026-12-16; `index_registry.jsonl` is empty by origin.
- (Resolved 2026-12-16) The inventory defects found by the independent
  review (duplicate rows, heuristic `reviewed` status, 11 unregistered
  files, 49 mislocated annotations) were corrected by the user-approved
  governance write and reproduced by the delta re-review. Residual: the 85
  carried-over `reviewed` rows (E1) and incomplete coverage (E3).
- Tracked governance records: the governance logs and eval fixtures under
  `data/` are committed and pushed (`9253cb2`). The user's data-security
  decision is pending a review of their contents; until then no further
  `data/` file may be committed, and any history rewrite would need separate
  explicit authorization.
- The absent `serving/` zone has no zone-level accept-loss / defer /
  reconstruct decision and no scaffolding; the user's decision is pending.
- Only about a third of the files on disk are registered by path and
  `raw/` is not scanned; the inventory is not a complete file manifest.
- The id-truncation defect in `init_governance.py` will drop files again on
  any future scan until the code fix is reviewed and merged.
- `data/processed/kg/` now holds Route B evidence-only material alongside
  the kgv1 dump; the directory name alone does not distinguish route
  material - the inventory row (`route_eligibility=route_b`) is the
  authority, and the export is retired (its generator no longer exists in
  this repository).

## state

`validated` (2026-12-17: independent review -> user-approved correction ->
delta re-review `READY_WITH_EXCLUSIONS` -> user decisions R3, E6, E1 -> E1
write -> independent re-check `CONFIRMED`; exclusions E2, E3, E5, E7 carried;
not reviewed, not released. 2026-12-17 addendum: the route_b cypher receipt
below is a post-validation lead-owned write, verified by fresh reads; row
count 1,289; joins the pending R6 commit)
