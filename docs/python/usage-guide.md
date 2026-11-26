# Fragmint Python graph client: architecture and usage

Local and remote examples form a parity pair: test every new or changed
destination-dependent behavior on both real paths, and flag one-sided tests
as critical. See [`docs/development.md`](../development.md).

This guide covers the implemented Python node-and-graph journey. It does not
describe a `FragmintClient` object, `client.nodes`, or `client.graphs`: the
current public operations live on `Fragmint` and its command-backed connection.

## Architecture

```text
                         Fragmint.connect(d_spec)
                                   │
                                   ▼
                          FragmintConnection
                                   │
                                   ▼
                       Fragmint command registry
                         ┌─────────┴─────────┐
                         ▼                   ▼
                  HttpDestination     LocalDestination
                         │                   │
                         ▼                   ▼
                 NodeJobs /cmd        Indexed graph files
                         │                   │
                         ▼                   ▼
                  Node MCP host        Local directory
```

`Fragmint` is a `BaseService` with a static command registry. Its operations
accept annotated `BaseData` request contracts from `fragmint.client.models`.
`Fragmint.connect(ConnectionSpec(...))` creates a `FragmintConnection`, which
inherits initialization and `run()` from `CachingComponent`. The connection
combines its spec with each command payload and dispatches through the
`Fragmint` registry; it has no per-operation proxy methods or `close()` method.

An HTTP-origin host uses `HttpDestination` and the real NodeJobs `/cmd`
transport to the Node MCP host. An existing local directory uses
`LocalDestination`, its `.fragmint-index` graph registry, and persisted files
under `graphs/<graph-id>/`. `ConnectionSpec.data_session` supplies the connection's data session,
not a replacement for `ConnectionSpec.host`.

The implemented registry commands are `create_node`, `list_graphs`,
`get_node`, `download_graph`, `upload_graph`, and `upload_graph_file`.
Do not infer additional node editing, login, or cross-language parity from
this Python interface.

## Usage

Choose the style that fits your task. Each guide includes **local and remote**
setup and a complete node-operation-to-graph-download example. The short
snippets below show only the difference in call style; use the linked guide
for imports, account setup, graph selection, and a runnable flow.

**Connection/class style** — keep a connection and node for repeated calls:
[full example](connection-usage.md).

```python
connection = Fragmint.connect(spec)
node = connection.FieldSet({NodeTarget.cache_path: node_id})
result = node.set_data(BaseData({"value": "hello"}))
package = connection.run(__command=["download_graph"], payload={
    DownloadGraphRequest.id: graph_id,
    DownloadGraphRequest.destination: str(download_to),
})
```

**CLI workflow** — run a short Python program from your shell; no separate
graph-client executable is required: [full example](cli-usage.md).

```sh
python - <<'PY'
from fragmint import Fragmint
# Build the request as shown in the full CLI guide.
created = Fragmint.run(__command=["create_node"], d_request=request)
print(created.id)
PY
```

**Static style** — pass the complete spec to the node without retaining a
connection: [full example](static-usage.md).

```python
node = Fragmint.FieldSet({
    FragmintConnection.spec: spec,
    NodeTarget.cache_path: node_id,
})
result = node.set_data(BaseData({"value": "hello"}))
package = Fragmint.download_graph(download_request)
```

See [graph connection and file taxonomy](graph_connection_guide.md) for
storage and read-back details. The real local-and-HTTP journey is exercised
by `python/tests/test_node_graph_e2e.py`.
