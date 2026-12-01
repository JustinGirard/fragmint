---
name: Fragmint Connect
description: Plan, assemble, and verify Fragmint graph-and-node workflows using the existing Python SDK and a selected real destination.
---

# Fragmint Connect

Use this skill for Fragmint graph and node workflows through the ergonomic
Python V2 interface. Start with this repository's `AGENTS.md` and the
ordinary Connect/V2 journey in `docs/python/client.md`, then the V2 test
cases indexed below. Consult `docs/python/usage-guide.md` and
`docs/python/graph_connection_guide.md` for their specialized and storage
contexts; preserve their supported interfaces without treating them as the
default application recipe. Check
`python/src/fragmint/client/client.py` and `client/models.py` for the current
callable contract before giving invocation instructions; distinguish
implemented methods, verified tests, and proposed tests.

## Build a workflow

1. Define the desired inputs, node operations, dependencies, outputs, destination, and evidence of success. Identify which operations may write files, call an external service, or spend resources; obtain authorization before those operations.
2. Choose an existing local project directory or the actual Node MCP HTTP origin and port with its client project context. Use credentials issued for that destination; a connection does not create an account or graph. Follow the developer guide's `Fragmint.connect_v2(...)` setup and select a durable `FRAGMINT_ROOT` or its documented default. Use distinct non-nested roots for independent local projects. Do not invent graph IDs, node IDs, credentials, or a server URL.
3. For a new local project, initialize Default with its first `create_node_v2(...)`; use `connection.graph_ops.create_graph(name=...)` for a separate empty named graph. Read back identities with `graph_ops.list_graphs()`. `select_graph` checks registration, not a mutable current graph; `create_node_v2` still targets Default. Named-graph node creation through this convenience method is unsupported.
4. Configure existing nodes with `graph_ops.graph_op` `set_fields` and actual node IDs, method names and output references; pass the graph ID explicitly. `python/tests/test_graph_execution_e2e.py` contains a proposed real local/HTTP cascade, execution and read-back, not a reported passing test. Do not present either its manual or agent-created case as verified without a real passing result.
5. Execute only the authorized workflow on the selected real destination. Inspect the returned result and independently read back the relevant graph, node data, and persisted execution or output artifacts. A method response, a downloaded package, and authoritative server storage are different evidence boundaries; report each separately.

## Ergonomic V2 operation index

- **Connect, create a Default-graph FieldSet, and save a value:** Read
  `python/tests/test_ergonomic_usage.py`, especially
  `test_bound_fieldset_set_data_persists`. It covers local and HTTP
  `connect_v2`, `create_node_v2`, a bound `FieldSet_v2(...).set_data(...)`
  call, and persisted-value readback. Its paired
  `test_static_bound_fieldset_set_data_persists` shows
  `Fragmint.FieldSet_v2(..., connection=connection)`.
- **Create a registered empty named graph:** Read the paired real local/HTTP
  `test_create_empty_named_graph` in `python/tests/test_client.py`.
- **Proposed multi-node execution journey:** Read `create_cascade`,
  `assert_cascade_executed`, and
  `test_manual_graph_creation_and_execution` in
  `python/tests/test_graph_execution_e2e.py`. These show
  `graph_ops.list_graphs`, `graph_ops.graph_op` field bindings,
  `graph_ops.execute_graph`, `graph_ops.download_graph`, and readback of
  the intended saved graph, run, and image-byte checks. Execution results
  use node IDs; the test file labels this journey proposed.

## V2 boundary references, not usage recipes

These tests contain V2 calls but also exercise older interfaces or
infrastructure details. Read only the relevant V2 assertions when that
boundary matters:

- `python/tests/test_inappropriate_interface_usage_v2.py` — rejected V2
  argument combinations and bound V2 calls; not its older static calls.
- `python/tests/test_client.py` — the `create_node_v2` and
  `graph_ops.list_graphs()` calls in
  `test_session_root_establishes_repository_without_local_host`.
- `python/tests/test_connection_override_boundary.py` — connection-scoped
  rejection of outside targets.
- `python/tests/test_nested_registry.py` — V2 creation within a
  nested-registry boundary.
- `python/tests/test_structural_integrity.py` — V2 calls inside repository
  integrity regressions, not a graph-building recipe.

Do not use `python/tests/test_class_based_example.py`,
`python/tests/test_node_graph_e2e.py`, or
`python/tests/test_graph_registries.py` as ergonomic V2 recipes. Add further
operations to this index as ergonomic V2 examples are verified.

## Limits

- The Python graph/node path is the documented reference; do not assert equivalent TypeScript, JavaScript, or C# capabilities without evidence. `execute_graph({"id": ...})` is implemented but does not expose general cache invalidation or overwrite controls.
- Do not infer arbitrary workflow actions, publication, authentication setup, or production integrations from an SDK example. If a required node type, graph operation, or execution path is not established, identify the exact gap and propose that work separately.
- For new or changed destination-dependent tests, follow `AGENTS.md` and `docs/development.md`: exercise real local and real HTTP destinations rather than counting a mock or a one-sided run as parity.
