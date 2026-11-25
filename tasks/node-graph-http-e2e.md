---
tags: lifeops-task
title: Node and graph real-HTTP end-to-end journey
project: fragmint
task_type: liveops/general_task
status: pending
status_description: Test design is saved; required contracts and fixtures are not
  yet implemented.
description: Work through the approved eight-stage real-HTTP node and graph test with
  isolated fixtures and agreed wire contracts.
assigned_agent:
  url: http://127.0.0.1:4096/server/aHR0cDovLzEyNy4wLjAuMTo0MDk2/session/ses_e06a4070affeJDQMK3FeqU3Ulv
  name: FragmintConnect
---

# Node and graph real-HTTP end-to-end journey

Status: planned. The approved TDD target is the actual test in [`python/tests/test_node_graph_e2e.py`](../python/tests/test_node_graph_e2e.py); its original design sketch is preserved in [`python/tests/PROPOSED_NODE_GRAPH_E2E.md`](../python/tests/PROPOSED_NODE_GRAPH_E2E.md). The test is not yet passing: its host fixture, data contracts, utility factories, and node/graph operations are not implemented in the current Fragmint scaffold. Keep the real, isolated HTTP boundary and eight-stage flow.

## Work down the test

- [ ] Define the named `BaseData` request/result contracts and the `client.nodes.args` / `client.graphs.args` factories used by the test. Keep data separate from static utility behavior; follow `nodejobs/clients/BaseDataDeveloperGuide.md` (Python behavior is canonical). Specify only genuine optional defaults; require IDs, host, and account where needed.
- [ ] Agree on portable node/graph export formats, identity remapping, graph relationships, edit semantics, and whether a downloaded graph archive is directly importable. Record approved wire contracts under `contracts/` before implementing commands.
- [ ] Provide test-owned, authorized account and real isolated HTTP host fixtures, plus the byte/archive and graph-equivalence assertion helpers. Confirm their output paths are isolated from persistent data.
- [ ] Stage 1: create a node without graph setup; auto-create and reuse a user-scoped default graph.
- [ ] Stage 2: edit that node and confirm persistence through a freshly connected client.
- [ ] Stage 3: export a single node and import a distinct copy into an explicitly selected graph.
- [ ] Stage 4: create/edit a second node in that graph and confirm the default graph is unchanged.
- [ ] Stage 5: export and import a complete graph under a new identity, preserving content and relationships.
- [ ] Stage 6: upload real local bytes and check the server bytes, size, and SHA-256.
- [ ] Stage 7: download the graph archive and verify it includes those uploaded bytes.
- [ ] Stage 8: import the downloaded archive and verify the restored graph and file bytes.
- [ ] Run the real-HTTP Python test and verify all eight stages, then add cross-language contract/conformance coverage where behavior exists in other languages. Report actual results; do not label unrun stages as passing.

Implementation of this task requires separate authorization. Keep `export`/`import_` (portable objects) distinct from `upload`/`download` (host byte transfer), and preserve the bound host/account and explicit-graph semantics in the approved test.
