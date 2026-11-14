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

No `data/` files read, written, or modified yet.

## validation

- 2026-11-10: `Get-ChildItem` — no `data/` directory in worktree.
- 2026-11-10: `git ls-files data legacy/data` — empty; `git log --all -- data/`
  — empty across `r1-data`, `v2-data-pipeline`, and remotes.
- 2026-11-11: `glob docs/tasks/R1-TASK*` — no prior R1-TASK packages;
  `R1-TASK01` allocated per AGENTS.md convention. (Superseded 2026-11-14:
  the tracked `R1-TASK01_scope_governance` package had not been visible in
  that check; this package was renumbered to `R1-TASK10`.)
- Transfer, hash comparison, and inventory dry-run: not yet run.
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

## risks

- Recovery depends entirely on the other machine still holding the payload and
  logs; until transfer, no evidence exists that they survive there.
- Append-only logs cannot be regenerated; if lost, their history is permanently
  gone and the loss must be recorded, not reconstructed.
- Zone layout on the source machine may differ from what
  `init_governance.py`'s classifiers expect (e.g. legacy dirs); dry-run review
  must catch misclassification before apply.
- User must perform or explicitly authorize the physical transfer; agent does
  not handle the transfer channel.

## state

`implemented` (recovery + governance rebuild complete; awaiting independent
quality review and kgv1 content check before `validated`)
