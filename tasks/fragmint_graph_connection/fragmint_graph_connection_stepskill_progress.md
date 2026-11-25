# Fragmint graph connection — execution progress

Plan: `/home/justin/projects/fragmint/tasks/fragmint_graph_connection/fragmint_graph_connection_stepskill.md`
Source: `/home/justin/projects/fragmint/docs/fragmint_plan.md`
Additional required loop files: none.

## Stage 1 — Contract inventory
- Status: complete as source research; runtime unverified.
- Last action: Mapped `Fragmint` host routing, adapters, graph index, and
  `/cmd` execution boundary.
- Evidence: `client.py::list_graphs,create_node` distinguish directory
  hosts with `Path(host).is_dir()`; `destinations.py::HttpDestination.invoke`
  sends `/cmd`; `LocalDestination.list_graphs` currently reads the legacy
  `.fragmint-index` location.
- Remaining: Stage 2 NodeJobs warning proposal and its separate approval.

## Stage 2 — Generic registry and destination implementations
- Status: in progress; approved Fragmint registry/runtime, paired tests,
  and separate NodeJobs cache warnings applied; warning test not run.
- Last action: Applied approved Stage 2 changes to `models.py`, `registries.py`,
  `client.py`, `destinations.py`, and `python/tests/test_graph_registries.py`.
  With the shared venv and documented `PYTHONPATH=/home/justin/projects/ai_services`,
  `python -m pytest -q -s tests/test_graph_registries.py --tb=short` passed
  3 tests (each loops local and remote), with 2 dependency deprecation warnings.
- Evidence: `CachingComponent.load_cache_path/save_cache_path` accept
  caller-chosen filenames; existing `load_cache/save_cache` hash keys.
  `LocalGraphRow` has `name` and `owner`, not a path field.
- Decision: connection dispatches stateless class methods by host and
  supplies context. Registry classes retain no cache context or current
  selection; temporary `CachingComponent` instances perform named-file I/O.
  Project graph files and index belong under `fragmint/graphs` and
  `fragmint/graph_index`; HTTP associations use a content-named directory.
  Configured user-root `fragmint_root` inventories known registrations.
- Remaining: The paired warning test passed in the targeted eight-test run;
  full Python suite did not collect due to legacy test imports. Full pinned
  journey and authoritative HTTP read-back remain later stages.
- Latest edit evidence: approved `CachingComponent.load_cache/save_cache`
  now emit pending-deprecation warnings; `load_cache_path/save_cache_path`
  have docstrings but no warnings. `test_graph_registries.py` now includes
  `test_both_destinations_cache_method_warnings`, looping local and remote.
  This fourth test passed in the later targeted run.
- Test evidence: `test_both_destinations_reject_missing_registration`,
  `test_both_destinations_reopen_named_records`, and
  `test_both_destinations_have_no_current_selection` each printed PROOF for
  local and remote. Run retained three `tests/artifacts/node_mcp_graph_journey_*`
  roots; no coverage percentage measured. Existing `.fragmint-client` cache
  for the connection remains separate from graph index/association storage.

## Stage 3 — Resolve existing local graph files
- Status: in progress; approved lookup and paired test applied and targeted
  test passed, full suite blocked at collection.
- Last action: Applied approved Stage 3 diff to
  `python/src/fragmint/client/registries.py::LocalGraphRegistry.default_graph_path`,
  `python/src/fragmint/client/destinations.py::LocalDestination.get_node,create_node`,
  and `python/tests/test_graph_registries.py::test_both_destinations_reopen_registered_graph_selection`.
- Evidence: default lookup derives `default-<account-hash>`, delegates to
  `LocalGraphRegistry.select`, and requires `executions/<indexed-name>.json`;
  lookup does not create a graph or inventory. New paired reopen test passed
  for local and remote in the targeted run; full suite did not collect.
- Evidence: `destinations.py::LocalDestination.create_node` writes
  `graphs/<ID>/executions/Default.json`; the pinned test's local
  `DataSession` root currently differs from its local host.
- Decision: an existing directory is not an accepted graph path unless
  its root is in the user-root inventory and its ID and owner are present
  in the project-local index.
- Remaining: Validate wrong-owner and missing-row rejection before claiming
  full Stage 3 acceptance. Do not
  force host/session-root equality.

## Stage 4 — Local node invocation
- Status: in progress; approved local execution and paired tests applied,
  not run.
- Last action: Applied approved Stage 4 diff to
  `python/src/fragmint/client/destinations.py::LocalDestination.execute_node`,
  `python/src/fragmint/client/client.py::FragmintConnection._invoke_node`, and
  `python/tests/test_graph_registries.py::test_both_destinations_stage4_selection_and_local_write,test_both_destinations_stage4_reject_invalid_local_calls`.
- Evidence: local branch now selects the registered execution file and invokes
  `FieldSet.set_data` for exactly one matching node; writes the selected JSON
  and reads it back. Tests loop local and remote; local checks real persisted
  value and invalid calls, remote checks real HTTP listing/association only.
  Local persistence test passed; invalid-call test failed because its chosen
  local override root equals the local host, so expected mismatch did not raise.
- Decision: stateless registry selection checks the index on each call;
  `LocalDestination` owns execution; connection supplies call context.
- Remaining: Correct the invalid-call test's override root via separate
  proposal, rerun only when authorized, and retain local read-back evidence.

## Stage 5 — HTTP registration and execute boundary
- Status: in progress; approved HTTP tokenization and paired test applied;
  remote result shape unresolved.
- Last action: Applied approved Stage 5 diff to
  `python/src/fragmint/client/client.py::FragmintConnection._invoke_node` and
  `python/tests/test_graph_registries.py::test_both_destinations_stage5_execute_selected_graph`.
- Evidence: HTTP branch now selects the effective root's named association,
  checks its ID against real `Fragmint.list_graphs`, and constructs a distinct
  `NodeTarget.root_path="<gid-ID->/"` for `ExecuteArgs.data_session`. The new
  test loops local and remote, checks local persisted value, and attempts
  real HTTP calls with the default and mapped override plus unmapped rejection.
  Targeted `tests/test_graph_registries.py` run: 6 passed, 2 failed,
  199 warnings in 62.83s. Stage 5 local iteration passed; remote iteration
  raised `KeyError: 'value'` from an uninspected HTTP result. No authoritative
  remote write/read-back is established. The requested full Python suite
  (`python -m pytest -q --tb=short`) stopped at collection in 1.12s:
  `tests/test_client.py` imports absent `FragmintClient` and
  `tests/test_server.py` imports absent `fragmint.server` (2 errors).
- Decision: stateless `HttpGraphRegistry` methods read/write named
  associations; connection resolves `FRAGMINT_ROOT` on each operation and
  supplies effective call context. The HTTP adapter retains `/cmd`
  transport ownership.
- Remaining: Diagnose real remote execute response without a fabricated
  boundary, then propose correction. Full Python suite's legacy import errors
  need separate scoped resolution. Real HTTP write and authoritative server
  read-back remain unverified until observed.

## Stage 6 — Transfer and explicit destination selection
- Status: not started.
- Last action: Draft post-upload binding call included in plan.
- Evidence: `client.py::upload_graph` allocates a new ID and reads it back;
  `download_graph` retains package provenance and verifies downloaded bytes.
- Remaining: Final proposal, approval, transfer and association read-back.

## Stage 7 — (DOCS) Document the registry interface
- Status: not started.
- Last action: Target identified: `docs/python/client.md`.
- Remaining: Document stateless methods, named `fragmint/*` paths and
  configured inventory against implemented behavior.

## Stage 8 — (TEST) Real local and HTTP acceptance
- Status: not started.
- Last action: Pinned `python/tests/test_node_graph_e2e.py` identified.
- Remaining: Final test diff including unindexed-path rejection and
  standalone registry calls; separate runtime edit/run authorization,
  real persistence and authoritative read-back. Do not import or
  construct `FieldSet` or infer graph ID from a node result.
