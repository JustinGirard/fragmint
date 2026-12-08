# Python graph connection: tested calls and file taxonomy

For the draft comprehensive Connect/V2 outline, see [Graph development and execution](graph-development-outline.md). This tested-call and file-taxonomy guide remains authoritative for its own scope.

Review gate: every new or changed destination-dependent test case must use
both real local and real remote destinations. Flag one-sided coverage as
critical; see [`docs/development.md`](../development.md).

This guide describes the Python operations exercised by
[`test_node_graph_e2e.py`](../../python/tests/test_node_graph_e2e.py) and
[`test_graph_registries.py`](../../python/tests/test_graph_registries.py).
For ordinary graph construction, start with the Connect/V2 journey in
[current Python client methods](client.md). The typed examples below
document the separate, lower-level journey tested here.
These tests use an isolated real Node MCP host, real HTTP `/cmd` calls, local
files, and separate persisted-data read-back. They do not demonstrate
TypeScript, JavaScript, or C# parity.

## Where the files live

Current local Connect/V2 projects use
`<project>/.fragmint-client/graph_index/graphs.json` and
`<project>/.fragmint-client/graphs/<graph-id>/`. The tree below describes
the specifically retained test run, not the current V2 project layout.
The registration root remains separate (`FRAGMINT_ROOT` or `~/.fragmint`).

The following names came from the retained `node_mcp_graph_journey_cb81226c8114488ba9374a7b2b7666b3`
test run. Graph IDs, node IDs, hash filenames, and test roots change between
runs. Paths below are relative to that run's artifact root. `fragmint/` is
not a hidden `.fragmint/` directory.

Local project (`local-client/fragmint/`; complete tree):

```text
local-client/fragmint/
├── graph_index/
│   └── graphs.json
└── graphs/
    ├── default-852e7b941ea2052143c1b0a0/
    │   ├── Default_save.json
    │   ├── executions/
    │   │   └── Default.json
    │   └── nd_2264c915/
    │       └── f09cc7ee3a9a93273f4b80601cafb00c.json
    ├── graph-2207e3fc7a124ef4a5a29127f2e3c7e4/
    │   ├── Restored Project_save.json
    │   ├── assets/
    │   │   └── example.bin
    │   └── executions/
    │       └── Restored Project.json
    └── graph-a1184618468e4b6288a669714826d48c/
        ├── Round Trip_save.json
        ├── assets/
        │   └── example.bin
        └── executions/
            └── Round Trip.json
```

The configured `FRAGMINT_ROOT` is separate from the project. Its
`registrations/projects.json` inventories local project roots and graph IDs.
In that run, `fragmint/graph_index/graphs.json` indexes its graphs, while
`fragmint/graphs/<graph-id>/` holds graph files. Current local V2 projects
use the `.fragmint-client/` paths above. Selection requires both the
registration and the account-owned project index row. `executions/Default.json`
holds the graph's node entries; the `nd_.../*.json` file is node cache data.
The connection also uses a separate `.fragmint-client/` cache under its
`DataSession` root; that cache is not the project graph index.

Remote association (`fragmint_root/fragmint/`; complete tree for this journey):

```text
fragmint_root/fragmint/
└── remote_graph_associations/
    └── association-546abbc85a798fbef3a76b58b1cae93da3ed7c5f61b9be2bfbd3b7a43c5d4a39.json
```

That association records host, account email, local root, and graph ID—not
the credential token. The server stores the actual graph separately. Here is
**one** remote graph from the same run, not the server's entire graph inventory:

```text
.node_mcp_server/user_data/testexampleinvalid_852e7b94/graphs/
└── default-852e7b941ea2052143c1b0a0/
    ├── Default_save.json
    ├── executions/
    │   └── Default.json
    └── nd_75abfbfd/
        └── f09cc7ee3a9a93273f4b80601cafb00c.json
```

The HTTP journey reads the selected node's server-side cache JSON back and
asserts its `value` is `hello`. A successful method response alone is not
the persistence check. Downloaded editable graph packages and their assets
are retained separately under `client-http/` and `client-local/` in the run
artifacts; they are not the server's authoritative storage.

## Set up a connection and identify a graph

Use a real account issued for the selected host; `AccountCredentials` only
packages an existing email and token. Configure `FRAGMINT_ROOT` to an
absolute writable registration root before these operations. In the current
connector, local storage uses `host=None` with a project-root `data_session`;
an HTTP origin with an explicit port chooses the remote destination.
The older typed snippets below assume `host`, `account`,
`session_root`, `graph_id`, and `node_id` have been obtained for that
destination; they are not placeholder credentials or fabricated server IDs.

```python
from nodejobs.dependencies.BaseData import BaseData
from nodejobs.dependencies.BaseSession import DataSession
from ai_services.node_mcp import ExecuteArgs, NodeTarget
from fragmint import Fragmint
from fragmint.client.client import FragmintConnection
from fragmint.client.models import (
    AccountCredentials, ConnectionSpec, CreateNodeRequest, NodeDefinition,
    ListGraphsRequest, GetNodeRequest, DownloadGraphRequest,
    UploadGraphRequest, UploadGraphFileRequest,
)

account = AccountCredentials({
    AccountCredentials.email: account_email,
    AccountCredentials.token: account_token,
})
spec = ConnectionSpec({
    ConnectionSpec.host: host,
    ConnectionSpec.account: account,
    ConnectionSpec.data_session: DataSession({
        DataSession.f_root: str(session_root),
        DataSession.f_unlocked: True,
    }),
    ConnectionSpec.cache_path: node_id,
})
connection = Fragmint.connect(spec)
graphs = Fragmint.list_graphs(ListGraphsRequest({
    ListGraphsRequest.host: host,
    ListGraphsRequest.account: account,
}))
graph_id = next(graph.id for graph in graphs if graph.name == "Default")
```

`connection.run(__command=["list_graphs"])` is the connection-decorated
equivalent used by the journey. `select_graph(graph_id)` selects a registered
local graph and returns its graph root and index row. For HTTP,
`bind_graph(graph_id)` first verifies the ID with `list_graphs`, persists
the association for the connection's session root, and reads it back;
`select_graph()` then reads that association. These methods do not keep a
mutable current graph selection. For a different mapped HTTP project root,
pass `project_root=that_root` to `bind_graph` or `select_graph`.

## Operations covered by the tests

| Operation | How it is used | Checked result |
| --- | --- | --- |
| `Fragmint.create_node(CreateNodeRequest(...))` | Supply `host`, `account`, and a `NodeDefinition(type="FieldSet", name="Profile", fields=...)`; the test creates the default graph's node. | Returned node ID; default graph ID is obtained separately from `list_graphs`. |
| `Fragmint.list_graphs(ListGraphsRequest(...))` or `connection.run(__command=["list_graphs"])` | List the account's graphs and find `Default`. | Exactly one matching default graph in the journey. |
| `connection.run(__command=["get_node"], payload={GetNodeRequest.id: node_id})` | Reopen the created node. | Stored `title` and `count` fields match the creation data. |
| `connection.run(__command=["download_graph"], payload={DownloadGraphRequest.id: graph_id, DownloadGraphRequest.destination: str(new_directory)})` | Download an editable graph package into a destination that does not already exist. | Graph JSON and package metadata are read back; the transfer checks package integrity. |
| `connection.run(__command=["upload_graph"], payload={UploadGraphRequest.source: downloaded_path, UploadGraphRequest.name: "Restored Project"})` | Install that package as another graph. | A new graph ID, distinct from the source ID; a fresh download contains the same graph entries. |
| `connection.run(__command=["upload_graph_file"], payload={UploadGraphFileRequest.id: restored_id, UploadGraphFileRequest.source: str(file_path), UploadGraphFileRequest.path: "assets/example.bin"})` | Upload bytes to a relative path in the selected graph. | Receipt size/SHA-256 match; a fresh graph download contains identical asset bytes. |
| `connection.FieldSet.set_data(call)` | Execute a node method with one `BaseData` call object, as shown below. | Response value and independent local/server persisted read-back. |

The journey also uploads the downloaded graph a second time under
`Round Trip`, downloads it, and compares both graph entries and asset bytes.
The returned upload IDs are destination graph IDs, not package provenance.

### Node call shape and selection

For a node call without `ConnectionSpec.cache_path`, supply its node ID as
the **flat** `NodeTarget.cache_path` in the nested location. The graph is
located by the connection's local host or its HTTP root association; the
node is located by `cache_path`. `ExecuteArgs.args` holds the handler payload.

```python
call = BaseData({
    ExecuteArgs.data_session: {NodeTarget.cache_path: node_id},
    ExecuteArgs.args: {"value": "hello"},
})
result = connection.FieldSet.set_data(call)
```

When the connection's `ConnectionSpec.cache_path` already names the node,
the call may contain just `ExecuteArgs.args`; the connection backfills the
target location. The test also exercises the static node-method form:

```python
bound_call = BaseData({ExecuteArgs.args: {"value": "hello"}})
bound_result = connection.FieldSet.set_data(bound_call)
static_result = Fragmint.FieldSet.set_data(BaseData(
    call | {FragmintConnection.spec: spec}
))
```

Here `bound_call` requires a connection whose spec includes
`ConnectionSpec.cache_path`. The static form receives the connection spec
inside the same call object. A call-level `NodeTarget.root_path` override
must identify a mapped HTTP project root; an unmapped one is rejected before
execution. Local calls reject an incompatible override root. HTTP execution
translates the selected graph into `<gid-<graph-id>->/` for the server;
the client does not send its local filesystem root as the server target.
Local execution selects a single unambiguous node in the default graph and
loads its class from `ConnectionSpec.execute_class_map` (class name to local
module file). The requested method is invoked on that class. An unmapped
class, missing method, or zero/multiple node matches fails explicitly.

### Ergonomic usage

Bind a node's flat cache path once when making several calls to the same
node. The connection still supplies the graph location:

```python
fs = connection.FieldSet({NodeTarget.cache_path: node_id})
result = fs.set_data(BaseData({"value": "hello"}))
```

This uses the same execution path as
`connection.FieldSet.set_data(BaseData({ExecuteArgs.data_session:
{NodeTarget.cache_path: node_id}, ExecuteArgs.args: {"value": "hello"}}))`.
The bound method receives handler arguments directly; the existing
one-object call remains supported.

Without constructing a connection object first, bind through `Fragmint`.
Supply a complete `ConnectionSpec` (including its `DataSession`) and the
node's flat cache path:

```python
fs = Fragmint.FieldSet({
    FragmintConnection.spec: spec,
    NodeTarget.cache_path: node_id,
})
result = fs.set_data(BaseData({"value": "hello"}))
```

The existing static one-object call remains supported.

### Direct registry and cache operations

`GraphRegistry.registration_root()` resolves `FRAGMINT_ROOT`.
`LocalGraphRegistry.select(registration_root, project_root, graph_id,
account_email)` returns the registered graph root and row;
`LocalGraphRegistry.bind` performs that selection without an index write.
`LocalGraphRegistry.default_graph_path(registration_root, project_root,
account_email)` resolves the indexed default execution JSON and requires
that it exist. `HttpGraphRegistry.select(registration_root, host, email,
local_root)` reads a named association; `HttpGraphRegistry.bind(...,
graph_id)` writes one and verifies its read-back. The paired tests call
the registries directly as well as through connections, reopen records,
reject missing registrations and unmapped roots, and verify that previous
selection does not affect the next call.

`GraphRegistry.cache(root, cache_path)` creates a `CachingComponent` for
named records. Use `save_cache_path("named.json", data)` and
`load_cache_path("named.json")` for a chosen filename. The older
`save_cache(key, data)` and `load_cache(key)` generate hash filenames and
emit pending-deprecation warnings; the tests verify both behaviors.

The applicable BaseData contract is
[`nodejobs/clients/BaseDataDeveloperGuide.md`](../../../nodejobs/clients/BaseDataDeveloperGuide.md).
