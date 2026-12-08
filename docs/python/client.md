# Python client: current methods

For the draft comprehensive Connect/V2 outline, see [Graph development and execution](graph-development-outline.md). Verify examples against the current API before treating the draft as a runnable guide.

For tests of destination-dependent client behavior, require real local and
real remote cases together; flag one-sided coverage as critical. See
[`docs/development.md`](../development.md).

For ordinary Python application development, use the Connect/V2 journey
below. The specialized `FragmintClient` and typed-request reference remains
below it; those interfaces are useful for their own purposes, but are not
the default graph-construction recipe. Python behavior is the current
reference for proposed cross-language parity work.

## Ordinary development: Connect/V2

A project repository is a root that contains graphs; a graph contains nodes.
Several nodes in Default are not several graphs. A nested project directory
is not a subgraph. Use Fragmint's connector rather than maintaining a second
graph catalog or editing its managed graph files.

### 1. Connect and initialize a local project

Use an existing, writable, non-nested project directory and credentials
belonging to the selected destination:

```python
from fragmint import Fragmint

connection = Fragmint.connect_v2(
    root_path=project_root, email=email, token=token,
)
first = connection.create_node_v2(
    "FieldSet", name="Inputs", fields={"title": "Initial", "count": 1},
)
default = next(g for g in connection.graph_ops.list_graphs()
               if g.name == "Default")
nodes = connection.graph_ops.list_nodes(graph_id=default.id)
```

`list_nodes(graph_id=...)` returns the graph's actual node IDs, names, and
types as `NodeRecord` values; an empty graph returns an empty list. Supply the
selected graph ID explicitly. Use the connector rather than reading managed
graph files in an application.

Connecting does not persist a graph or create an account. On a new local
project, the first node creation initializes the project index and registered
Default graph, then adds that node. Further `create_node_v2` calls add nodes
to Default. A real remote destination uses the same local project context
and its actual HTTP origin with an explicit port:

```python
remote = Fragmint.connect_v2(
    host_url, root_path=client_project_root, email=email, token=token,
)
```

`connect_v2` accepts `host`, `root_path`, `email`, `token`, `account`,
`data_session`, and `execute_class_map`. Supply either `root_path` or
`data_session`, and either `email`/`token` or an existing `account` object;
do not combine the alternatives. Omit `host` locally. Local individual
node-method execution additionally needs `execute_class_map` for its node
classes; remote execution uses classes installed on the selected server.
`FRAGMINT_ROOT`, when configured, selects the durable registration root;
otherwise the connector uses `~/.fragmint`.

### 2. Create or select a graph

```python
named = connection.graph_ops.create_graph(name="My Workflow")
graphs = connection.graph_ops.list_graphs()
assert named.id in {graph.id for graph in graphs}
connection.select_graph(named.id)  # Verify this local graph is registered.
```

`create_graph` registers an **empty** named graph; it does not clone Default,
add a node, or import a graph package. On a new local project, first
initialize Default as above: named creation requires an existing project
index. Names start with an ASCII letter or digit, followed by at most 63
ASCII letters, digits, spaces, underscores or hyphens.

`select_graph(id)` verifies local registration and ownership; it does not
set a mutable current graph for future calls. For HTTP, `bind_graph(id)`
verifies an account-visible graph and associates it with the connection's
local project context; `select_graph()` reads that association. Pass the
graph ID explicitly to each graph operation. General graph rename and
deletion operations are not established by this interface.

For independent local repositories, connect with different, non-nested
`root_path` values. They may share an account identity or use different
identities; local graph access checks both repository registration and
owner email. The Default ID is derived from email, so the same ID can
occur in two independent repositories. A local owner check does not
authenticate an account to a remote server.

### 3–4. Create nodes, configure fields and establish dependencies

Graph management is class-agnostic. An incomplete node has no configured
functional method until you configure it; alternatively provide the method
and initial arguments at creation. Existing `create_node_v2` remains the
Default-graph convenience API:

```python
graph = connection.graph_ops.create_graph(name="My Workflow")
source = connection.graph_ops.create_node(
    graph_id=graph.id, node_type="FieldSet", name="Source",
    method="set_data", arguments={"name": None},
)
target = connection.graph_ops.create_node(
    graph_id=graph.id, node_type="FieldSet", name="Target",
    method="set_data", arguments={"name": None},
)
connection.bind_graph(graph.id)
fieldset = connection.FieldSet_v2(target.id)
fieldset.set_fields({"query": {"name": {"type": "str"}}})
fieldset.set_data({"name": None})
connection.graph_ops.connect(
    graph_id=graph.id, source_id=source.id, source_slot="name",
    destination_id=target.id, argument="name",
)
node = connection.graph_ops.get_node(graph_id=graph.id, node_id=target.id)
assert node.method == "set_data"
assert node.inputs["name"]["connected"]
assert node.outputs == {}  # No persisted execution output yet.
fieldset.set_data({"name": "Bob"})
fieldset.set_data({"name": None})
assert connection.graph_ops.get_port_value(
    graph_id=graph.id, node_id=target.id, argument="name",
)["connected"]
```

`get_node` reads graph assignments and persisted outputs without requiring
FieldSet or loading a node class. Use ordinary bound-node Invoke for node-local
FieldSet definitions and values; `get_graph` returns the canonical graph
entry data. An unresolved connection has
`available=False`; an available null has `available=True, value=None`.
`set_port_value` writes a literal only to an unconnected input. Use
`disconnect` to replace a connection explicitly; saving local values never
replaces it. To create a GraphExecutionNode with a configured functional
method, supply `method="execute"`; graph-context execution (GraphInvoke) is
covered separately by Stage 3. Ordinary dynamic Invoke remains available.

`create_node_v2(type, name=..., fields=...)` returns a node ID, name and
type; its `fields` initialize `set_data` inputs in **Default**. To configure
another method on an existing Default node, pass the graph and node IDs:

```python
prompt = connection.create_node_v2("MergeList", name="Prompt", fields={})
response = connection.graph_ops.graph_op({
    "id": default.id,
    "op": "set_fields",
    "payload": {
        "node_id": prompt.id,
        "dep_method": "collect",
        "values": {
            "query": [["__ref", first.id, "set_data", "title"]],
            "as_string": True,
        },
    },
})
assert response["status"] == "ok"
```

Use actual returned IDs and method/output names supported by those node
classes. The reference form is `[ "__ref", source_node_id, method, field ]`.
The `set_fields` operation is implemented locally and remotely; the
multi-node dependency journey is present as a **proposed** real integration
test, not a reported passing cascade. `create_node_v2` always creates in
Default: selecting a named graph does not redirect it, and this ergonomic
method does not support creating nodes in named graphs. Local `graph_op`
currently supports `set_fields`, not a general local `get_graph` operation.

### 5–6. Execute and retrieve results

```python
result = connection.graph_ops.execute_graph({"id": default.id})
```

Whole-graph execution is implemented for local and HTTP destinations.
Inspect the returned node-ID-keyed result and independently read back any
persisted run or output assets at the selected destination. The currently
proposed image-cascade integration test does not establish a passing result.
The underlying graph executor caches runs, and individual nodes may cache
outputs; this public `execute_graph` call exposes neither overwrite/cache-key
controls nor a general invalidation method. Do not infer that changing
fields forces a fresh run.

`connection.graph_ops.download_graph({"id": default.id,
"destination": str(new_directory)})` retrieves an editable package at a
destination that does not already exist. It is a copy, not authoritative
live storage; graph-package upload/import is separate from empty
`create_graph(name=...)`. Local authoritative graph files are under the
project's `.fragmint-client/`; HTTP graph files belong to the server.
See [graph connection and file taxonomy](graph_connection_guide.md)
for read-back boundaries and [development](../development.md) for paired
real local/HTTP integrity tests.

Paired Default and named-graph creation/read-back:
[`test_client.py`](../../python/tests/test_client.py). Nested-project
boundary: [`test_nested_registry.py`](../../python/tests/test_nested_registry.py).
Proposed execution journey:
[`test_graph_execution_e2e.py`](../../python/tests/test_graph_execution_e2e.py).

## Specialized `FragmintClient` method reference

The following tables document the separate client facade and its typed
argument factories. They remain available for specialized consumers; use
Connect/V2 above for ordinary graph construction.

## Connect

| Method | Purpose | Result |
| --- | --- | --- |
| `Fragmint.create_account(email=..., token=...)` | Construct `AccountCredentials`; this does not register or log in a user. | `AccountCredentials` |
| `Fragmint.connect(host=..., account=...)` | Bind an HTTP host and account to a new client. The host must be an HTTP origin with an explicit port. | `FragmintClient` |
| `client.close()` | Close the underlying NodeJobs client service when it supports closing. | `None` |

The account supplies credentials to individual Node MCP operations. Connecting
alone does not authenticate a request or create an account on the server.

## Nodes

| Method | Argument factory | Result / boundary |
| --- | --- | --- |
| `client.nodes.create(d_args)` | `client.nodes.args.create(type=..., name=...)` | `NodeRecord` (`id`, `graph_id`, `name`, `type`); creates the default graph if needed, then creates a node there. |
| `client.nodes.edit(d_args)` | `client.nodes.args.edit(id=..., data=...)` | Node MCP operation response; sets the `set_data` dependency on a node in the default graph. |
| `client.nodes.get(d_args)` | `client.nodes.args.get(id=...)` | `NodeDetail` with the node's `ProfileFields` in `data`; reads from the default graph. |
| — | `client.nodes.args.create_profile_fields(title=..., count=...)` | `ProfileFields` for `nodes.edit`; this factory does not make an HTTP request. |

The current node create/get/edit methods target the account's default graph
and the `FieldSet`/`ProfileFields` journey. They do not provide direct node
package download/upload or arbitrary-graph node editing.

## Graphs

### Named graph creation with Connect/V2

For a local project already initialized as above (or for an HTTP
destination with its actual `host`), create a separate empty graph:

```python
graph = connection.graph_ops.create_graph(name="My Workflow")
assert graph.id in {item.id for item in connection.graph_ops.list_graphs()}
```

`create_graph` returns `GraphRecord` (`id`, `name`) and registers a new empty
named graph. Names must start with an ASCII letter or digit, followed by at
most 63 ASCII letters, digits, spaces, underscores, or hyphens. Local projects
must already have an initialized graph index; the first `create_node_v2(...)`
initializes the `Default` graph automatically. Explicit creation does not
clone `Default` or add a node. This operation is implemented in the Python
connector for local and HTTP destinations, not the other language clients.

| Method | Argument factory | Result / boundary |
| --- | --- | --- |
| `client.graphs.create(d_args)` | `client.graphs.args.create(name=...)` | `GraphRecord` (`id`, `name`); registers a graph and creates its graph files. |
| `client.graphs.get_default(d_args)` | `client.graphs.args.get_default()` | `GraphRecord` for the default graph; lookup only, and raises if it does not exist. |
| `client.graphs.list(d_args)` | `client.graphs.args.list()` | List of the account's `GraphRecord` values. |
| `client.graphs.download(d_args)` | `client.graphs.args.download(id=..., destination=...)` | `GraphDownloadReceipt` (`graph_id`, `path`, package `size`, `sha256`); waits for Node MCP's ticketed package, checks its digest, and unpacks it into a new local directory. The destination must not already exist. |
| `client.graphs.upload(d_args)` | `client.graphs.args.upload(source=..., name=...)` | Uploads an editable local graph-package directory using chunked upload and package installation under a new graph ID; returns its `GraphRecord`. |
| `client.graphs.upload(d_args)` | `client.graphs.args.upload(source=..., id=..., path=...)` | Uploads a local file into an existing graph at its relative path; returns `GraphUploadReceipt` (`size`, `sha256`). |

`graphs.download` and `graphs.upload` complete or raise an error; callers do
not manage tickets or chunks. A directory upload requires a downloaded graph
package containing `__graph_package_info.json`. The facade does **not** expose
separate graph or node `export`/`import_` methods.

## Lower-level client methods

| Method | Purpose |
| --- | --- |
| `await client.invoke(server_alias, command_id, data)` | Invoke a NodeJobs command directly using a mapping payload; this is the lower-level transport boundary, not a graph convenience method. |
| `await client.hello_world(name="world", server_alias="local")` | Invoke the existing Hello World demonstrator. |

See [`test_node_graph_e2e.py`](../../python/tests/test_node_graph_e2e.py)
for the real-HTTP node and graph journey. Its ignored
`python/tests/artifacts/node_mcp_graph_journey_<id>/` directory retains the
unpacked graph JSON, binary asset, and isolated host data for inspection.
Current passing Python coverage is not evidence that the TypeScript,
JavaScript, or C# clients implement the same methods yet.
