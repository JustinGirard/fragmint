# Python client: current methods

For tests of destination-dependent client behavior, require real local and
real remote cases together; flag one-sided coverage as critical. See
[`docs/development.md`](../development.md).

This page documents the methods currently bound by
[`FragmintClient`](../../python/src/fragmint/client/client.py). The graph and
node methods call a real Node MCP host through NodeJobs `/cmd`; they are not
implemented in the other Fragmint language clients yet. Argument factories
under `client.nodes.args` and `client.graphs.args` create typed `BaseData`
request objects. Python behavior is the current reference for the proposed
cross-language parity work.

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
