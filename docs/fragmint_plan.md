# Fragmint connection-library plan — source-backed revision

For the draft Connect/V2 graph development outline, see [Graph development and execution](python/graph-development-outline.md).

> **Scope:** Package and organize existing graph, node, transport, and metadata
> behavior in the Fragmint connection library. Node MCP and the existing editor
> already solve substantial parts of these problems. A server test or editor
> convention is a reference, not proof that its behavior is packaged in
> Fragmint. Diagrams show integration boundaries, not new protocols. This plan
> does not authorize implementation.

Pinned real-HTTP/local journey: `/home/justin/projects/fragmint/python/tests/test_node_graph_e2e.py`.

## Stage 1 — Inventory and reuse the running application's contracts

**Status:** Source-contract inventory complete. This establishes an
implementation handoff, not a passing connector test.

**Main objective:** Reuse Node MCP's existing `/cmd`, graph registration,
discovery, execution, token resolution, and transfer contracts. The connector
already owns static commands, local graph files, graph transfers, and a generic
node-method surface. The work in subsequent stages is to connect these
existing parts and organize their metadata, not to define another system.

**Acceptance test:** The crosswalk below names an existing application/server
reference, the corresponding Fragmint implementation, and the precise
remaining connector responsibility for each contract. Source inspection
satisfies this Stage 1 inventory only; it does not establish that the pinned
real-HTTP/local journey passes.

```text
          Existing editor conventions     Node MCP HTTP examples
                      │                           │
                      └────────────┬──────────────┘
                                   ▼
                      Fragmint contract crosswalk
                                   │
                                   ▼
                    Existing call / packaging gap
```

**Implementation handoff:** These references identify existing behavior and
the owner of the next connector change. HTTP test helpers demonstrate server
contracts; they are not functions to import into Fragmint.

| Concern | Existing reference | Fragmint owner and remaining work |
| --- | --- | --- |
| HTTP envelope | `ai_services/ai_services/test_node_host_http.py:944-954` constructs `McpCommand(command_id, data)`; `nodejobs/docs/http_service_guide.md`, §2 documents `/cmd`. | `python/src/fragmint/client/client.py:75-109,123-132` already registers static operations and dispatches through `Fragmint.invoke`/`HttpDestination.invoke`. Keep that envelope and the registered `execute` operation; no new RPC contract. |
| Register and discover | `_register_graph_id` at `test_node_host_http.py:1202-1220` posts `register_graph`; `test_list_graphs_default_registry` at `:4998-5035` reads rows by `graph_id`; user-scope test starts at `:5054`. Active server storage/list/register methods are in `graph_registry.py:355-395,465-522,769-829`. | `client.py:181-199` already calls `list_graphs`; `:400-448` checks or registers the default graph during HTTP node creation. Stage 2 must organize the selected connection's local/remote identity metadata; do not copy the server registry. |
| Graph files and IDs | `graph_id_convergence_onboarding_guide.md:12-48,84-125` distinguishes graph ID, root, name, save key, and registry node ID. `test_node_graph_e2e.py:91-122` inspects a downloaded execution JSON and observes a different ID after upload. | `client.py:293-305,323-356` already requires `__graph_package_info.json` and allocates a fresh HTTP upload ID; `destinations.py:282-305,308-357` uses `.fragmint-index`. Stage 2 must use these existing records and returned IDs; the execution JSON alone is not established as an identity manifest. |
| Execute and classes | `test_node_host_http.py:5376-5403` posts token-rooted `execute`; `:7490-7569` exercises FieldSet `set_fields`/`get_fields`; `:7309-7350` verifies no auto-registration. `node_mcp.py:9131-9153` resolves classes from the server's `execute_class_map`. | `client.py:36-59,489-513` already exposes generic node methods and calls `execute` for HTTP. Stage 4 connects the local branch; Stage 5 fixes HTTP graph-root routing. A registered graph does not establish class availability. |
| Boundary | `path_error_debugging_guide.md:11-57` separates editor boundary mapping from server registration; `node_mcp.py:2936-2975` resolves inbound token-bearing values. | `client.py:499-513` currently puts `self.data_session.get_root()` into the HTTP target, while `_NodeMethods.call` accepts a call-level override at `:45-56`. Stage 5 must translate the outbound root using the existing graph-token contract without replacing the connection's local root or discarding the override. |
| Transfer | `test_node_host_http.py:10525-10602` registers a graph and uploads chunks; `:13328-13397` prepares a download ticket and verifies ZIP bytes. `test_node_graph_e2e.py:109-170` exercises Fragmint transfer and read-back. | `client.py:135-178,233-320,323-397` already implements chunked upload, ticketed download, digest verification, package install, and file upload. Stage 6 organizes the returned ID and selected destination around those operations, rather than replacing them. |

**Stage 1 completion boundary:** The source-to-connector mapping above is the
deliverable. Stage 2 owns identity metadata; Stages 3–4 own local graph
resolution and invocation; Stage 5 owns outbound HTTP root translation; Stage
6 owns transfer association metadata. Their acceptance tests must exercise
the real connector, not substitute a passing Node MCP server unit test.

## Stage 2 — Package existing graph identity and metadata

**Main objective:** Add a connector-owned association between an explicitly
selected local graph root and its registered remote graph. Use the connection's
existing `.fragmint-client` `CachingComponent` cache, not a new Node MCP
registry or a graph manifest. The association key is normalized HTTP host +
normalized account email + resolved local graph root; its value is the remote
`graph_id`. Store no auth token. Define a typed record in
`python/src/fragmint/client/models.py`; load/save it through the connection
configured in `client.py:112-120`. The association is selected explicitly
after a verified registration/transfer, never inferred from a node result or
matching graph name. A changed host or account has no implicit association.

**Implementation boundary:** `ConnectionSpec.data_session` remains the local
filesystem session (`models.py:29-32`). `list_graphs` already discovers server
graph IDs (`client.py:181-199`). Downloaded
`__graph_package_info.json` records `source_graph_id` as package provenance
(`destinations.py:224-233`); it does not itself authorize a remote association.
HTTP whole-graph upload currently allocates a fresh ID and confirms it through
`list_graphs` (`client.py:344-380`). Before coding, confirm the existing
`CachingComponent` field read/write contract and use it without a parallel
JSON writer.

**Acceptance test:** Bind a local root to a verified remote ID, reconnect with
the same root/host/account, and read back that ID from the connector cache.
Selecting another account or host yields no association. Missing, duplicate,
or mismatched records fail explicitly without rewriting `.fragmint-index` or
the graph package. An upload's fresh ID is stored as the remote ID, not
reported as preservation of the source ID.

```text
             Local graph root + .fragmint-index
                                │
                                ▼
                   .fragmint-client association
                                │
                   host + account + local root
                                │
                                ▼
                  Verified remote graph_id
```

## Stage 3 — Connect to existing local graph storage

**Main objective:** Resolve an explicitly selected graph against the existing
local index and files. Keep the connection's `DataSession` rooted in a real
local directory. Use `LocalDestination.list_graphs` and its `.fragmint-index`
(`destinations.py:282-305`) to identify the selected account's graph ID, then
require the corresponding `graphs/<graph-id>/` directory and execution file.
Do not substitute a package extraction directory for a registered graph root.
Reuse the existing creation path (`destinations.py:308-393`) when creation is
explicitly requested; ordinary connect/lookup must not create a graph.

**Failure behavior:** No index row, more than one matching selection, owner
mismatch, or missing graph files is an explicit error. Lookup must not repair,
replace, or silently create `.fragmint-index` records.

**Acceptance test:** Create a local graph using the existing operation; open a
new connection to the same root and account; resolve the same ID and read the
same execution file. A missing or stale row fails without changing disk data.

```text
                   Fragmint DataSession root
                                │
                                ▼
                   .fragmint-index (account + ID)
                                │
                                ▼
               graphs/<ID>/executions/<name>.json
```

## Stage 4 — Package generic local node invocation

**Main objective:** Replace only the local
`local_node_execute_not_implemented` branch in
`FragmintConnection._invoke_node` (`client.py:499-513`) with a local
destination call for the selected graph. Preserve
`connection.<NodeType>.<method>` and the optional call-level `data_session`
(`client.py:36-59`). For the first acceptance slice, implement the pinned
`FieldSet.set_data` method using the existing local FieldSet capability and
persist/read back real selected-graph data. Establish the exact FieldSet call
contract in the stage-specific code diff; do not add a speculative class
loader or assume every named class is installed.

**Failure behavior:** Missing graph, missing selected node, unsupported local
class/method, and incompatible call-level root report explicit errors. Do not
fall back to HTTP or silently create a graph during execution.

**Acceptance test:** In the pinned real local journey, call
`connection.FieldSet.set_data(value="hello")` without importing or
constructing `FieldSet` in the test. Reconnect, read the persisted value from
the same graph, and verify the unsupported-class path fails explicitly.

```text
                  connection.FieldSet.set_data
                                │
                                ▼
               Stage 3 selected local graph
                      ┌─────────┴─────────┐
                      ▼                   ▼
              Existing node files   Local FieldSet capability
                      │                   │
                       └─────────┬─────────┘
                                 ▼
                   Persist and read back
```

## Stage 5 — Package the existing HTTP execution boundary

**Main objective:** At `FragmintConnection._invoke_node`
(`client.py:499-513`), resolve the effective local root: the explicit
call-level `data_session` root when present, otherwise the connection's
`DataSession` root. Require an unambiguous Stage 2 association for that
resolved root, current HTTP host, and account; confirm its graph ID against
the existing server registration view. Construct a separate outbound
`NodeTarget` with `root_path` set to `<gid-REMOTE_GRAPH_ID->/` for `/cmd`
`execute`. Keep the connection's `DataSession` and caller-provided override
unchanged. Reuse Node MCP's existing inbound token resolution
(`node_mcp.py:2936-2975`), authorization, and server class map; do not edit
those server mechanisms.

**Failure behavior:** An absent association, unknown remote graph, or unmapped
call-level override fails before HTTP. Server authorization or missing-class
failures remain server results; a token is not proof of either permission.

**Acceptance test:** The pinned real-HTTP
`connection.FieldSet.set_data(value="hello")` call reaches the registered
graph without a client absolute path crossing `/cmd`, returns the expected
value, and is checked by an authoritative read-back. A different local root
without an association fails before transport.

```text
                     Dynamic node-method call
                                │
                                ▼
              Effective local root + host/account
                      ┌─────────┴─────────┐
                      ▼                   ▼
             Local session stays   Verified association
                      │                   │
                      ▼                   ▼
             Local filesystem      <gid-ID->/ → /cmd execute
```

## Stage 6 — Organize transfer metadata around existing operations

**Main objective:** Keep `Fragmint.upload_graph`, `upload_graph_file`, and
`download_graph` (`client.py:233-397`) as the transfer implementations. After
upload package installation succeeds and `list_graphs` reads back the
allocated remote ID (`client.py:344-380`), record the Stage 2 association
between the selected local source graph root and that ID for the current
host/account. Preserve download package `source_graph_id` as provenance; a
download into an arbitrary directory does not silently register a local
graph or switch the active association. Preserve existing chunk, digest,
safe extraction, and file read-back checks.

**Failure behavior:** A failed upload/install/read-back writes no successful
association. If the selected source root is not an identified local graph,
request explicit selection instead of assigning the returned ID to an
unrelated directory. Do not silently overwrite a previous host/account
binding.

**Acceptance test:** Upload from an identified local graph, verify the new
remote ID through `list_graphs`, download that ID, and compare actual graph
and asset bytes. Reconnect with the same host/account/local root and read the
same stored association. A different account has no inferred association;
the extracted package remains an unregistered local directory until an
explicit local registration operation. No fingerprint, automatic merge, or
new transfer protocol is required.

```text
                  Existing Fragmint transfer calls
                                │
                                ▼
                   Upload + server read-back
                      ┌─────────┴─────────┐
                      ▼                   ▼
                Selected local root   Returned remote ID
                      │                   │
                      ▼                   ▼
                 Downloaded bytes    Selected host/account
                       └────────┬────────┘
                                ▼
                  .fragmint-client association
```

**Sequence:** Stage 2 defines the association; Stage 3 resolves existing
local graph files; Stage 4 connects local invocation; Stage 5 maps HTTP
invocation through the existing token contract; Stage 6 attaches verified
transfer results to the association. Review and approve each stage's
runtime diff separately. The first execution milestone is real local and
HTTP invocation in the pinned test, not a new graph protocol.
