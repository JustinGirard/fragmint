# Fragmint TDD — working record

Task: [task.md](task.md)
Ordered test: [test_node_graph_e2e.py](../../python/tests/test_node_graph_e2e.py)
Background: [node-graph-http-e2e.md](../node-graph-http-e2e.md)

Additional required loop files:
- `/home/justin/projects/liveops/.opencode/skills/general-task/SKILL.md`
- `/home/justin/projects/liveops/task_types/general_task/task_type.md`
- `/home/justin/projects/fragmint/AGENTS.md`
- `/home/justin/projects/justin_skills/nodejobs/clients/BaseDataDeveloperGuide.md`
- `/home/justin/projects/fragmint/python/tests/test_node_graph_e2e.py`
- `/home/justin/projects/fragmint/tasks/node-graph-http-e2e.md`

Current test location: beginning of the Python journey; no assertion has been verified.
Evidence so far: the test was saved as a TDD target. No run after saving was reported.
Next decision: inspect the existing Python client, host, and relevant backend contracts before proposing the first change.
Approval gate: this task grants no implementation edit or test execution.

## Iteration record

Append each subsequent iteration with the test expression being addressed, proposal revision and owner decision, architectural decisions and reasons, affected paths and identifiers, checks actually run with results, last verified boundary, first unresolved boundary, and precise next approval gate. Preserve earlier entries. Do not convert this record into a stage checklist.

### Loop kickoff — first Python boundary

- Status: in progress; no assertion verified and no test executed.
- Last action: read the required loop files in the user-specified order and inspected the Python scaffold and NodeJobs HTTP client contracts.
- First unresolved expression: `from fragmint import Fragmint` at `python/tests/test_node_graph_e2e.py:3`; `python/src/fragmint/__init__.py` exports `FragmintClient` but not `Fragmint`. The next expression at line 16 calls `Fragmint.connect(host=host.url, account=Fragmint.account(...))`.
- Supporting findings: `python/src/fragmint/client/client.py:20-37` builds a NodeJobs `ClientService`; `nodejobs/clients/python/client_data.py:59-72` defines the HTTP server specification. `nodejobs/clients/python/network_http.py:16-29` sends only `command_id` and `data` to `/cmd`, without the `ClientAuth` holder. `python/src/fragmint/server/commands.py:17-29` registers only `hello_world`. `python/tests/` has no `conftest.py`; the `host` and `test_account` fixtures are not defined there. These are source observations, not execution outcomes.
- Architectural decision pending: how the authorized test account is transmitted and enforced at the real HTTP boundary. Do not claim that holding credentials in `ClientAuth` authenticates requests; preserve the NodeJobs command envelope and obtain owner review before specifying account-scoped graph behavior.
- What remains: present the smallest complete proposal for the first import/connect boundary, then agree on account transport before implementing node commands or running the isolated test.
- Next approval gate: explicit owner approval of the exact implementation proposal; test execution requires separate authorization.

### Revision 1 application — import and connection facade

- Status: applied, not verified. Owner approved the exact proposal and the patch tool reported updates to `python/src/fragmint/client/models.py` (`AccountCredentials`), `python/src/fragmint/client/client.py` (`Fragmint.account`, `Fragmint.connect`), `python/src/fragmint/client/__init__.py`, `python/src/fragmint/__init__.py` (exports), and `python/README.md` (account-binding limitation).
- Checks: none executed after application; no Python assertion is verified. The HTTP transport still does not send the bound credential holder.
- Current boundary: `host` and `test_account` fixture dependencies at `python/tests/test_node_graph_e2e.py:14` and the first stage expression `client.nodes.args.create(type="FieldSet", name="Profile")` at line 26 remain unimplemented.
- Next gate: present and obtain owner approval of an exact proposal advancing the first stage; no automatic test or deployment authority.

### Node creation wiring — approved application and pinned run

- Owner direction: this is the straight up wiring phase. Import and use Node MCP's verbose standardized specifications behind ergonomic `client.nodes` and `client.graphs` operations; hide graph setup and other backend details from the end user and pinned test.
- Applied revision: the owner-approved BaseData-oriented node-creation diff updated `python/src/fragmint/client/models.py`, `python/src/fragmint/client/nodes.py`, and `python/tests/node_mcp_test_host.py`. `Nodes.create` composes real `list_graphs`, `register_graph`, `add_graph`, and `graph_op/create_node` operations; the isolated registered test user receives the corresponding command permissions.
- Check performed: from `fragmint/python`, with `/home/justin/projects/venv` activated, `PYTHONPATH=/home/justin/projects/ai_services python3 -m pytest -q tests/test_node_graph_e2e.py --tb=line` exited 1. The first failure was `AttributeError: 'FragmintClient' object has no attribute 'graphs'` at `python/tests/test_node_graph_e2e.py:28`.
- Last observed boundary: `client.nodes.create(...)` returned and execution reached `client.graphs.default(...)`. No journey assertion, persisted read-back, or account-isolation assertion has passed.
- Next unit: propose a complete BaseData-compliant diff for ergonomic `client.graphs.args.default()`, `default(...)`, `args.list()`, and `list(...)` using real Node MCP reads. Preserve the pinned test and real-HTTP boundary; rerun only that test after an authorized edit.

### Graph read wiring — applied, first run

- Decision: after the approved task-focus update, owner directed resuming the loop; applied the previously visible bounded graph-read revision in `python/src/fragmint/client/models.py`, `client/nodes.py`, `client/graphs.py`, and `client/client.py`. `Graphs.default` and `Graphs.list` are intended to compose Node MCP `list_graphs` with bound account credentials; the implementation is not yet validated.
- Pinned check: from `fragmint/python` using `/home/justin/projects/venv`, `PYTHONPATH=/home/justin/projects/ai_services python3 -m pytest -q tests/test_node_graph_e2e.py --tb=line` exited 1 in 6.62s: `TypeError: 'function' object is not subscriptable` at `python/src/fragmint/client/graphs.py:48`.
- First failure: the class method named `list` shadows the built-in `list` in the evaluated return annotation `list[GraphRecord]` on the later `_list` method; graph reads and journey assertions remain unverified.
- Next gate: show the complete minimal annotation correction for approval, then rerun the same pinned test after authorization.

### Annotation correction and pinned rerun

- Owner rejected postponed annotations as incompatible with BaseData and requested a durable `AGENTS.md` prohibition. The rejected `from __future__ import annotations` proposal was never applied. Added the prohibition to `fragmint/AGENTS.md`; qualified the shadowed `_list` return annotation as `builtins.list[GraphRecord]` in `client/graphs.py`.
- With `/home/justin/projects/venv` activated, ran `PYTHONPATH=/home/justin/projects/ai_services python3 -m pytest -q tests/test_node_graph_e2e.py --tb=line` from `fragmint/python`: exited 1 in 6.83s. Captured `PROOF default graph: graph_id='default-852e7b941ea2052143c1b0a0' node_id='nd_14819a57'`; first failure is `AttributeError: 'Nodes' object has no attribute 'edit'` at test line 34.
- Verified boundary: stage-one default-graph ID equality and graph-list equality assertions passed in this run. Persisted node edit/read-back and later stages remain unverified. Next gate: propose owner-reviewed node edit/get wiring for stage two without changing the pinned test or real-HTTP boundary.

### Stateless BaseService revision — approved and checked

- Owner rejected stateful `Nodes`/`Graphs` utility classes and duplicate SDK/CLI methods. Applied the explicitly approved refactor in `python/src/fragmint/client/nodes.py`, `graphs.py`, and `client.py`: both utilities inherit `BaseService`, expose a command map pointing to their one public operation each, receive `client` as an argument rather than storing it, and the SDK facade binds the client with `partial`. Removed the existing postponed-annotations import from `client.py`. No CLI entrypoint or separate CLI implementation was added.
- Pinned real-HTTP rerun: shared venv, `PYTHONPATH=/home/justin/projects/ai_services python3 -m pytest -q tests/test_node_graph_e2e.py --tb=line` from `fragmint/python`, exited 1 in 6.80s. `PROOF default graph: graph_id='default-852e7b941ea2052143c1b0a0' node_id='nd_167addf3'`; first failure at test line 34: `AttributeError: 'types.SimpleNamespace' object has no attribute 'edit'`.
- Verified boundary remains stage-one graph equality and graph-list assertions only. Next gate: propose the stage-two edit/read-through-fresh-client code as a separate owner-reviewed complete diff; no extra code changes are approved by this refactor.

### Stage-two edit wiring — approved and first run

- Applied exact owner-approved revision in `python/src/fragmint/client/models.py` (`ProfileFields`, `NodeEditArgs`), `nodes.py` (`NodeArgs.edit/profile_fields`, `Nodes.edit/_edit` and command map), `client.py` (bound edit method), and `python/tests/node_mcp_test_host.py` (isolated `graph_op_set_fields` permission). No test edits or additional CLI handlers.
- Pinned real-HTTP run from `fragmint/python` with shared venv and `PYTHONPATH=/home/justin/projects/ai_services python3 -m pytest -q tests/test_node_graph_e2e.py --tb=line`: exit 1 in 6.84s. Stage-one proof emitted `graph_id='default-852e7b941ea2052143c1b0a0' node_id='nd_37577aa9'`. First failure: `AttributeError: type object 'GraphOpArgs' has no attribute 'auth_email'` in `client/nodes.py:92` while constructing the edit request, before the edit HTTP operation.
- Cause: prior working `Nodes._create` uses `ListGraphsArgs.auth_email`/`auth_token` as named key constants in `GraphOpArgs`; the new `Nodes._edit` instead references fields not declared on `GraphOpArgs`. Next gate: propose exact two-key correction for owner approval; rerun the pinned test only after its application.

### Edit credential-key correction — approved and checked

- Owner approved the exact two-line `Nodes._edit` credential-key substitution. Applied `ListGraphsArgs.auth_email` and `ListGraphsArgs.auth_token` in `python/src/fragmint/client/nodes.py:92-93`; no other code change.
- Pinned real-HTTP run with shared venv: `PYTHONPATH=/home/justin/projects/ai_services python3 -m pytest -q tests/test_node_graph_e2e.py --tb=line` from `fragmint/python` exited 1 in 6.80s. Stage-one proof emitted `graph_id='default-852e7b941ea2052143c1b0a0' node_id='nd_df633db1'`. First failure at test line 39: `AttributeError: 'types.SimpleNamespace' object has no attribute 'get'`. Edit returned, then a fresh client was connected; read-back and persisted equality are not yet verified.
- Backend evidence: `ai_services/node_mcp.py:9791-9797` supports `graph_op/get_graph` returning `result.graph`, and `:9896-9901` creates nodes with `name`, `clas`, and `dependencies`; `:10425-10444` persists `set_fields` values at `dependencies[dep_method]`, here `set_data`. Isolated test account `python/tests/node_mcp_test_host.py:112-115` has `graph_op` and `graph_op_set_fields`, but no `graph_op_get_graph` authorization. Next gate: propose the smallest owner-reviewed `Nodes.get` read path and isolated permission, then rerun only the pinned test after approval.

### Fresh-client node read — approved and checked

- Owner approved the exact `Nodes.get` proposal. Applied the proposed named BaseData contracts (`NodeGetArgs`, `NodeDetail`, `NodeDependencies`, `GraphNodeEntry`, `GraphSnapshot`, `GraphReadResult`) in `python/src/fragmint/client/models.py`; `NodeArgs.get`, stateless `Nodes.get/_get` and its single command-map entry in `nodes.py`; facade binding in `client.py`; and isolated `graph_op_get_graph` permission in `python/tests/node_mcp_test_host.py`. The pinned test was unchanged.
- Shared-venv pinned real-HTTP run: `PYTHONPATH=/home/justin/projects/ai_services python3 -m pytest -q tests/test_node_graph_e2e.py --tb=line` from `fragmint/python`; exit 1 in 6.81s. `PROOF default graph: graph_id='default-852e7b941ea2052143c1b0a0' node_id='nd_46978dc3'` and `PROOF node edit persisted: node_id='nd_46978dc3'` were emitted. Both stage-one assertions and the stage-two fresh-client `.data` equality assertion passed. First unresolved expression: `reopened.nodes.export(...)` at test line 45 (`AttributeError: 'types.SimpleNamespace' object has no attribute 'export'`). No node export or later stage verified.
- Standards-routing concern: `nodejobs/clients/BaseDataDeveloperGuide.md` references `docs/conding_standards_py.md`, but this path was not present under `/home/justin/projects/nodejobs/docs/` and targeted filename searches under `/home/justin/projects` found no match. Follow the available root guide and repository AGENTS until the correct location is provided.
- Next gate: inspect only the stage-three portable node export backend and contracts, then present a complete owner-reviewed diff before any further code edit.

### Protocol-first graph-bundle export — approved and pinned run

- Owner approved the complete revision to `task.md`, `python/src/fragmint/client/{models.py,graphs.py,nodes.py,client.py}`, and `python/tests/node_mcp_test_host.py`. Applied exactly that revision: `GraphExport` holds bytes for all files discovered through authenticated `list_graphs` → `fs/list` → `fs/read_bytes`; `NodeExport` holds selected node ID plus the full `GraphExport`, after `graph_op/get_graph` verifies node presence. No Node MCP code or pinned-test code changed.
- Shared-venv real-HTTP run: `PYTHONPATH=/home/justin/projects/ai_services python3 -m pytest -q tests/test_node_graph_e2e.py --tb=line` from `fragmint/python` exited 1 in 7.16s. Output contained `PROOF default graph: graph_id='default-852e7b941ea2052143c1b0a0' node_id='nd_7c3d8440'` and `PROOF node edit persisted: node_id='nd_7c3d8440'`. First observed failure: `AttributeError: 'types.SimpleNamespace' object has no attribute 'create'` at test line 48, after `nodes.export` returned.
- Verified boundary: stage-one assertions and stage-two fresh-client equality passed again; export returned without exception over real HTTP, but its graph-file completeness and any import round trip are not asserted by this run. Next gate: research real Node MCP graph creation and propose an exact separately approved client diff for `graphs.create`.

### Graph creation — approved and checked

- Owner approved the exact `GraphCreateArgs`, `Graphs.create/_create`, command-map entry, and facade-binding diff in `python/src/fragmint/client/{models.py,graphs.py,client.py}`. Applied exactly that code; graph creation composes existing authenticated `register_graph` (new UUID ID, account-scoped root) and `add_graph` (execution graph files).
- Shared-venv pinned real-HTTP run: `PYTHONPATH=/home/justin/projects/ai_services python3 -m pytest -q tests/test_node_graph_e2e.py --tb=line` from `fragmint/python` exited 1 in 7.16s; `PROOF default graph` and `PROOF node edit persisted` emitted. First failure now `AttributeError: 'types.SimpleNamespace' object has no attribute 'import_'` at test line 51; `graphs.create` returned before that expression.
- Next gate: design node import preserving complete node entry and associated file bytes against actual Node MCP commands; no import code approved. `graph_op/create_node` initializes `settings` and empty `dependencies` (`ai_services/node_mcp.py:9856-9911`), so it alone does not restore full export. Existing `fs/write_bytes` is a separate privileged write (`:10789-10798`, `:10645-10649`). Preserve account isolation and do not claim the export/import round trip before a real read-back.
