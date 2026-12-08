## Status

For the draft Connect/V2 graph development outline, see [Graph development and execution](python/graph-development-outline.md).

**Status:** Proposed design; these classes are not yet implemented.

This is a living development roadmap, **not a description of completed
features or a hardened checklist**. Each milestone is a candidate architecture
to refine against real tests. Keep [the data model](data_model.md) as the
identity/boundary contract; update this roadmap as decisions and evidence
change. The class diagrams below are design sketches, not runnable wiring.

**Research 1 — quarantined client.** The retained copy is
`/tmp/opencode/fragmint-quarantine/fragmint/client/`. Its
`client.py.disabled:193-215` built a `FragmintConnection` with a local
`DataSession` and `.fragmint-client` cache path. Its
`destinations.py.disabled:243` used `.fragmint-index` for local indexing.
No `.fragmint/registry.json` or client-side graph-boundary processor was found
in that copy. `FragmintConnection.py.disabled:1` explicitly warns that the
architecture was broken and should not be copied wholesale. This is evidence
of a missing durable *client workspace mapping* in the inspected copy, **not
proof that a previous registry was deleted**; investigate revision history
separately before making a deletion claim.

**Research 2 — Node MCP registry and boundary.** In the server,
`ai_services/graph_registry.py:355-395` ensures an empty, user-scoped root
registry at `root_graph/executions/root_graph.json`;
`:769-892` registers graph ID, owner subject, name and server root with
conflict handling; `:895-977` looks up a registered graph by ID. This
`GraphRegistry` is an active server-side class, **not** the proposed local
`CachingComponent`. Its old `RegisterGraph`/`GetGraphDataSessionFromPath`
prototype is in a disabled string block (`:12-308`); the tests referencing
those names in `ai_services/graph_registry_tests.py:40-104` do not establish
that they run against the active class. The HTTP test
`ai_services/test_node_host_http.py:5376-5403` passes a graph token directly
to execute; `:7309-7350` verifies execute does not auto-register an unknown
graph. `node_mcp.py:2935-2975` processes inbound tokens and
`:9127-9153` resolves approved server classes from the host class map.
Output boundary tokenization is exercised by the HTTP test helper at
`test_node_host_http.py:1497-1504`. Reuse these as *protocol and test
references*; do not import the server registry into the client or copy its
server storage/auth policy as a client workspace implementation.

**Present Fragmint boundary.** `python/src/fragmint/client/client.py:499-513`
places the connection's local root directly into the HTTP execute target;
the real journey in `python/tests/test_node_graph_e2e.py` observed
`illegal_path_supplied:data_session.root_path`. The local adapter currently
uses `.fragmint-index` and `graphs/<graph-id>/`
(`python/src/fragmint/client/destinations.py:282-305,308-357`), while
HTTP default creation currently occurs during `create_node`
(`client.py:399-448`). Neither observation demonstrates a completed
workspace registry or local dynamic execution. `docs/python/client.md`
describes an older public surface: verify actual Python source before using
that page as an implementation contract.

## Class diagram

**Milestone 1 — inventory and test the current identity boundary.** Pin
`python/tests/test_node_graph_e2e.py`. Add incremental tests distinguishing
the local index, the server registry, node identity and transport roots;
capture current behavior without replacing real HTTP responses. Compare
quarantine and history before any migration. No new persistence is assumed.

```text
                         Fragmint.connect
                                 │
                                 ▼
                        FragmintConnection
                                 │
                                 ▼
                       DestinationAdapter
                        ┌────────┴────────┐
                        ▼                 ▼
                 LocalDestination   HttpDestination
                        │                 │
                        ▼                 ▼
                .fragmint-index       NodeJobs /cmd
                        │                 │
                        ▼                 ▼
                 Local graph files   Node MCP registry
```

`DestinationAdapter` is a **proposed** shared contract; the existing
destinations do not currently inherit it. Exit evidence: tests show where
each registry is read, when the default ID is made, and the first HTTP
precheck rejection. Do not call the quarantined prototype a migration source.

**Milestone 2 — persistent local identity.** Propose one workspace
`GraphRegistry` backed by a `CachingComponent` and a versioned JSON file
under `.fragmint/`. Define its cache path, record format, durable write/read
behavior, collision rules, default graph, and the relationship to the
existing `.fragmint-index` *before* migration. Graph ID remains stable when
a path moves; update the path mapping explicitly. A directory without a
known ID is not automatically the same graph. `connect` selects the
workspace default; a proposed graph-specific connection resolves an
absolute or relative graph path by walking upward to `.fragmint`. Reject
out-of-workspace, ambiguous, stale or conflicting mappings. A remote
server/account is a separate registration view, not another local path.

```text
                       Fragmint.graph_connect
                                 │
                                 ▼
                        FragmintConnection
                                 │
                                 ▼
                          GraphRegistry
                        ┌────────┴────────┐
                        ▼                 ▼
                 Default graph root   Selected graph root
                        │                 │
                        ▼                 ▼
                  .fragmint JSON      Workspace lookup
                        │                 │
                        ▼                 ▼
                 Stable graph ID      Stable graph ID
```

Exit evidence: reconnect retains IDs, path relocation preserves IDs after
an explicit mapping update, missing metadata is not silently regenerated,
and two workspace/account contexts do not overwrite each other's records.
Do not infer a server registration merely from a local registry entry.

**Milestone 3 — HTTP boundary mapping and reconciliation.** Keep the
connection's `DataSession` rooted in a *local directory*. Resolve the
selected local graph ID from the workspace registry; query `list_graphs`
for the chosen server/account, and require an explicit register/upload step
if the graph is absent. On HTTP dispatch, run `GraphBoundaryProcessor` to
replace outbound root-bearing fields with transport-safe graph tokens;
apply the same rule to call-level `data_session` overrides. Reject
unmapped paths before HTTP. Never pass tokens into local file operations,
and never use a graph token as proof of server authorization. Server
precheck, command authorization and resource scope remain separate.

```text
                         Fragmint.connect
                                 │
                                 ▼
                        FragmintConnection
                                 │
                                 ▼
                       DestinationAdapter
                        ┌────────┴────────┐
                        ▼                 ▼
                 LocalDestination   HttpDestination
                        │                 │
                        ▼                 ▼
                  GraphRegistry    GraphBoundaryProcessor
                        │                 │
                        ▼                 ▼
                 Local graph files   Node MCP /cmd ingress
```

Exit evidence: a real HTTP execute receives a mapped token, not a client
absolute path; an unknown graph fails before transport; server registration
is observed separately from local registration. No Node MCP edit is implied.

**Milestone 4 — switch destinations without switching graph identity.** A
user may create locally, upload explicitly to a selected remote, perform
operations on the same graph/node identity, download/back up, and work
locally again when the remote is unavailable. Test the *actual* upload
contract: today's whole-graph upload may allocate a new graph ID, so this
workflow must either preserve identity or record an explicit, verified
per-remote association; it must not claim parity from matching graph names.
Keep remote host and authenticated account scoped: changing either may
expose missing graphs or conflicts, never silently overwrite another
account's work. Downloads must be explicitly incorporated into local
state before claiming an offline continuation. This is Git-like identity
and synchronization **as a goal**, not an implicit auto-sync promise.

```text
                         Fragmint.connect
                                 │
                                 ▼
                        FragmintConnection
                                 │
                                 ▼
                       DestinationAdapter
                        ┌────────┴────────┐
                        ▼                 ▼
                 LocalDestination   HttpDestination
                        │                 │
                        ▼                 ▼
                  GraphRegistry    Server registration
                        │                 │
                        ▼                 ▼
                 Local graph files   Account graph files
```

Exit evidence: local → upload → remote read/write → download → local
readback preserves the intended graph and node identities and file bytes;
test a missing remote, conflicting remote and account switch separately.

**Milestone 5 — class routing for local and remote node execution.** The
local workspace needs a separate, user-managed class-name → import-path
mapping, distinct from graph identity. A developer is responsible for
supplying and maintaining local code and class mappings; Fragmint routes
them, not certifies their correctness. For local execution, resolve the
class against that map and fail explicitly when missing. For remote
execution, check what the selected server actually registers: the current
Node MCP loader selects its host `execute_class_map` by class name and
overwrites the supplied `class_path` (`node_mcp.py:9131-9153`). Merely
sending a local class path does **not** make it executable remotely.
Before claiming arbitrary remote class routing, specify and verify the
server API and permissions; do not imply that `FieldSet` availability
proves `House`, `Doggy`, or user code is installed there. Keep graph and
class registries separate. Continue with missing-class errors rather
than silent substitutions. Check compatibility with existing RawCommand
and PythonCommand behavior as research, not as an assumed Fragmint API.

```text
                       Fragmint node call
                                 │
                                 ▼
                        FragmintConnection
                                 │
                                 ▼
                        ExecutionRouter
                        ┌────────┴────────┐
                        ▼                 ▼
                   ClassResolver     Server class map
                        │                 │
                        ▼                 ▼
                 Local import lookup    Node MCP execute
                        │                 │
                        ▼                 ▼
                   Local class      Registered server class
```

Exit evidence: registered local class invokes locally; registered server
class invokes remotely; missing and mismatched mappings fail explicitly.
Local dynamic node execution is not implemented today.

**Milestone 6 — future code distribution or callback.** Specify later
whether a user class is uploaded and installed under controlled server
authorization, or the server requests a bounded client-side invocation.
Mixed client/server graph execution, class provenance, trust, callbacks,
permissions, package transfer, and failure recovery are unresolved. Do
not implement a callback, automatic upload or arbitrary server import as
part of initial node invocation or pretend the existing class map solves
it. Continue maintaining local and remote graph identity separately
from where executable code resides.

```text
                       Fragmint node call
                                 │
                                 ▼
                        FragmintConnection
                                 │
                                 ▼
                        ExecutionRouter
                        ┌────────┴────────┐
                        ▼                 ▼
                  Client callback    Server code install
                        │                 │
                        ▼                 ▼
                   Scoped request     Scoped package
                        │                 │
                        ▼                 ▼
                   Local class      User server class
```

Exit decision: choose and security-review one explicit execution contract
before building either branch. Both branches are **future possibilities**,
not current registered capabilities.

## Class skeleton

Illustrative signatures only; these show responsibilities, not runnable
code or a claim about current inheritance. Interface first, then
destination implementations in diagram order:

```python
class DestinationAdapter:
    def invoke_node(self, d_request): ...
    def list_graphs(self, d_request): ...


class Fragmint:
    def connect(self, d_spec): ...
    def graph_connect(self, d_spec): ...


class FragmintConnection:
    def invoke_node(self, d_request): ...


class LocalDestination(DestinationAdapter):
    # Local graph files; resolves local class routes before invocation.
    def invoke_node(self, d_request): ...


class HttpDestination(DestinationAdapter):
    # Runs boundary processing before Node MCP /cmd dispatch.
    def invoke_node(self, d_request): ...


class GraphRegistry:
    # Proposed CachingComponent-backed workspace identity store.
    def resolve_path(self, d_path): ...
    def record_graph(self, d_registration): ...
    def move_graph(self, d_move): ...


class GraphBoundaryProcessor:
    def process_root_fields(self, d_request, d_registry): ...


class ClassResolver:
    def resolve_class(self, d_request): ...


class ExecutionRouter:
    def invoke_node(self, d_request): ...
```

## Review notes

**Public API:** Keep existing static Fragmint command names and the generic
node-method interface; graph-specific connection and local execution are
proposed additions. Local paths remain local, with remote identity and
transport rewriting confined to the HTTP destination boundary.

**Verification needed:** Validate the quarantined source against revision
history, current server class/graph registration APIs, local index migration,
upload identity preservation, permissions, and real HTTP responses before
implementation. Build up `python/tests/test_node_graph_e2e.py` incrementally;
do not claim either client-side boundary processing or cross-destination
identity preservation already works.
