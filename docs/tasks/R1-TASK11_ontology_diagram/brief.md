# R1-TASK11: ontology_diagram

## Identity

- Owner: `data_contract_engineer`
- Reviewer: `data_workflow_lead`
- Decision state: `validated`
- Source/candidate version: `contracts/schema/tpdx_kg_ontology_v4_2.md` (`FROZEN`)
- Dependencies: none; contract-only work, no `data/` access
- Downstream consumers: project readers and the user-facing ontology presentation

## Goal

Create an editable visual map of the frozen Schema 4.2 ontology in the supplied slide's clean, labeled relationship style. Preserve the distinction between equipment hierarchy, MappingRecord assertions and their direct projections, and replacement compatibility.

## Background

The repository contract defines a three-layer Route A graph. The requested visual is a representation of the schema contract, not a claim about the current contents of a loaded graph or a release state.

## Inputs

- `AGENTS.md`
- `docs/agents/data_engineering_workflow.md`
- `docs/agents/data_contract_engineer.md`
- `contracts/schema/tpdx_kg_ontology_v4_2.md`

No file under `data/` is in scope.

## Scope

- Show Station, Module, Component, and SubComponent topology and exact hierarchy relationship names.
- Show MappingRecord membership edges, the diagnostic chain projections, and Module-only assertion scope.
- Show ReplacementPart compatibility and explicit action part requirements.
- Use line styles and a legend to distinguish the relationship classes.

## Non-goals

- Do not alter either frozen contract or its schema JSON.
- Do not inspect or represent data payloads, runtime graph instances, or private source records.
- Do not add runtime routing, UI, release, or deployment behavior.
- Do not infer diagnostic or replacement relationships absent from Schema 4.2.

## Write set

- `docs/tasks/R1-TASK11_ontology_diagram/*`

The user-facing native presentation is a separate personal artifact and is not a contract or runtime source of truth.

## Constraints

- Preserve existing user changes and mixed-worktree safety.
- Do not inspect `data/` file contents without explicit user permission.
- Do not modify `Faultdx_ref/`.
- Preserve Route A/B/C boundaries and `Phenomenon` / `MappingRecord` provenance.
- Keep Schema 4.2's frozen status distinct from data, runtime, or release readiness.

## Deliverables

- [x] editable ontology diagram artifact
- [x] exact changed files
- [x] visual and semantic validation record
- [x] exclusions and risks recorded in `notes.md`

## Acceptance

See `acceptance.md`.

## Notes contract

See `notes.md`.
