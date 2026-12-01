---
tags: lifeops-task
title: Fragmint TDD — Python node and graph journey
project: fragmint
task_type: liveops/general_task
status: pending
status_description: Moved from active to pending
description: Wire Node MCP's standardized operations into an ergonomic Fragmint Python
  client, advancing the approved eight-stage real-HTTP node-and-graph test in order.
assigned_agent:
  url: http://127.0.0.1:4096/server/aHR0cDovLzEyNy4wLjAuMTo0MDk2/session/ses_e06a4070affeJDQMK3FeqU3Ulv
  name: FragmintConnect
labels:
- Backlog
---

# Fragmint TDD — Python node and graph journey

## Objective and context

Make [`python/tests/test_node_graph_e2e.py`](../../python/tests/test_node_graph_e2e.py) real, from its first unresolved expression to its final assertion, using an isolated real HTTP host. The test itself is the ordered work surface; do not reproduce its stages as a task checklist. [`node-graph-http-e2e.md`](../node-graph-http-e2e.md) records earlier scope and design context, but does not replace the test or later owner decisions.

This is the straight up wiring phase: import and use Node MCP's verbose, standardized graph, path, permission, and request specifications behind simple `client.nodes` and `client.graphs` operations. The client library should perform necessary setup on the user's behalf—for example, find or create the account's default graph when creating a node—rather than exposing that setup to the end user or the test. Preserve real Node MCP calls and results; do not substitute a scaffold host or fabricated responses.

The pinned test establishes the desired ergonomic interaction, not a substitute Node MCP protocol. Implement against existing server operations and preserve their functionality and information: graph and node creation/deletion, edge connection/disconnection, saving, and other supported operations remain available for subsequent client wiring. Compose calls and supply reasonable, relevant defaults, but do not change Node MCP behavior to mimic the test, hide data, or relabel partial results as complete operations. A portable graph export must contain the whole persisted graph bundle, including graph definitions and graph-owned files; a node export must not mistake a selected node read for that complete data.

The Python test is an approved TDD target, not a demonstrated passing journey. In the latest pinned run, node creation returned, then `client.graphs.default(...)` failed at line 28 because `FragmintClient` has no `graphs` attribute. No journey assertion has passed. The next client unit is ergonomic default-graph and graph-list reads backed by real Node MCP operations; use [`task_progress.md`](task_progress.md) for subsequent evidence and resume points. Finish only when the full Python journey is verified with actual execution evidence and the agreed contracts are recorded. TypeScript, JavaScript, and C# implementation is later work, informed by Python's canonical behavior.

## How to work together

Use the existing LifeOps `step-skill-loop/SKILL.md` with `general-task/SKILL.md` as the strategy. Read this task, [`task_progress.md`](task_progress.md), the current Python test, relevant owner revisions, and only the implementation and standards needed for the next boundary. Recover the last verified assertion and first unresolved expression from evidence, not from a remembered stage number.

For each iteration, inspect the relevant client, command, host, and backend contracts. Present the smallest coherent architecture and code proposal that advances the next test boundary with as little concession to the approved journey as possible. Show the exact diff, affected paths, expected behavior, decisions requiring owner input, and proposed verification. A necessary prerequisite may come first when its connection to that boundary is explained; do not build speculative machinery for later assertions.

Work as a peer programmer under the owner's direction. The owner may revise a proposal repeatedly. Re-present the **complete revised proposal** until the owner approves that exact revision; do not interpret discussion, task kickoff, or approval of this task page as approval of an implementation diff. Apply only approved edits, perform only separately authorized checks, report their actual results, and resume from the newly established boundary. Stop at the next approval gate.

## Architectural constraints

Follow `nodejobs/clients/BaseDataDeveloperGuide.md`: **Python behavior is canonical**. Named BaseData classes own typed request and result contracts, not domain behavior or service runtime. Keep `client.nodes` and `client.graphs` as behavioral utilities with small `args` factories producing named requests. Prefix data-object variables `d_`, bind host and account once, respect explicit graph selection, and retain the NodeJobs command boundary.

Use a test-owned account, server, files, and cleanup; do not replace real isolated HTTP with a mock or affect persistent non-test data. Keep portable `export`/`import_` separate from host-byte `upload`/`download`. Bring unresolved identity, relationship, equivalence, archive, or wire-contract decisions to the owner when the next test boundary requires them. Changing an assertion, weakening the real-HTTP requirement, or reordering the approved journey requires an explicit owner-reviewed proposal.

For each client command, establish the actual Node MCP command, permission, persisted-data boundary, and response before proposing implementation. Prefer composing existing authenticated commands to adding a server operation. The test governs interface simplicity; the actual server protocol governs semantics and completeness. Mark unsupported or unverified restoration explicitly instead of declaring a round trip from a partial test result.

## Evidence and completion

Keep [`task_progress.md`](task_progress.md) as a chronological engineering record rather than a checklist. For every meaningful iteration, retain the test location, proposal revision and decision, architecture reasoning, exact affected identifiers, checks actually performed and their output, last verified boundary, first unresolved boundary, and next approval gate. Do not claim an unrun test or source-code presence as a verified result.

When authorized work begins, update this general task's `status`, `status_description`, and `assigned_agent` according to [[liveops/task_types/general_task/task_type|General task]]; use only an actual assigned session URL. Set `finished` only after the complete Python journey meets the objective with recorded evidence. This task page grants no code, test, deployment, tracker, or agent-assignment authority by itself.

Task type: [[liveops/task_types/general_task/task_type|General task]].
