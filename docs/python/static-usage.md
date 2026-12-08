# Static Python usage

For the draft Connect/V2 graph development outline, see [Graph development and execution](graph-development-outline.md).

For ordinary graph construction use [Connect/V2](client.md#ordinary-development-connectv2).
Use this specialized style when you do not want to retain a connection object. A static
node call still needs a complete `ConnectionSpec`, including a `DataSession`.
Set the required `FRAGMINT_ROOT` registration directory first:

```python
import os
from pathlib import Path

os.environ["FRAGMINT_ROOT"] = str(Path.home() / "fragmint-state")
```

## Local

Use an existing project directory and map the local `FieldSet` class:

```python
from ai_services.nodes import field_set

project_root = Path.home() / "my-existing-project"
host = None
class_map = {"FieldSet": str(Path(field_set.__file__).resolve())}
```

## Remote

Use the actual running Node MCP HTTP origin and port. The server runs
`FieldSet`, so no local mapping is needed:

```python
host = "http://127.0.0.1:8765"  # Replace with your host's actual origin.
class_map = None
```

## Create a node, call it, and download its graph

Run the registration block and **one** destination block above first. Enter
credentials issued for that destination. Remote node execution also needs a
graph association for the session root; the one-off binding below establishes
it without retaining a connection object. The download destination must not
already exist.

```python
from getpass import getpass
from ai_services.node_mcp import NodeTarget
from nodejobs.dependencies.BaseData import BaseData
from nodejobs.dependencies.BaseSession import DataSession
from fragmint import Fragmint
from fragmint.client.client import FragmintConnection
from fragmint.client.models import (
    AccountCredentials, ConnectionSpec, CreateNodeRequest,
    DownloadGraphRequest, ListGraphsRequest, NodeDefinition,
)

account = AccountCredentials({
    AccountCredentials.email: input("Account email: "),
    AccountCredentials.token: getpass("Account token: "),
})
created = Fragmint.create_node(CreateNodeRequest({
    CreateNodeRequest.host: host,
    CreateNodeRequest.data_session: (
        DataSession({DataSession.f_root: str(project_root),
                     DataSession.f_unlocked: True})
        if host is None else None
    ),
    CreateNodeRequest.account: account,
    CreateNodeRequest.node: NodeDefinition({
        NodeDefinition.type: "FieldSet",
        NodeDefinition.name: "Profile",
        NodeDefinition.fields: {"title": "Hello", "count": 2},
    }),
}))
graph_id = next(
    graph.id for graph in Fragmint.list_graphs(ListGraphsRequest({
        ListGraphsRequest.host: host,
        ListGraphsRequest.data_session: (
            DataSession({DataSession.f_root: str(project_root),
                         DataSession.f_unlocked: True})
            if host is None else None
        ),
        ListGraphsRequest.account: account,
    }))
    if graph.name == "Default"
)
spec = ConnectionSpec({
    ConnectionSpec.host: host,
    ConnectionSpec.account: account,
    ConnectionSpec.data_session: DataSession({
        DataSession.f_root: str(project_root if host is None
                                else Path.home() / "fragmint-session"),
        DataSession.f_unlocked: True,
    }),
    ConnectionSpec.execute_class_map: class_map,
})
if host.startswith(("http://", "https://")):
    Fragmint.connect(spec).bind_graph(graph_id)

node = Fragmint.FieldSet({
    FragmintConnection.spec: spec,
    NodeTarget.cache_path: created.id,
})
result = node.set_data(BaseData({"value": "hello"}))
package = Fragmint.download_graph(DownloadGraphRequest({
    DownloadGraphRequest.host: host,
    DownloadGraphRequest.data_session: (
        DataSession({DataSession.f_root: str(project_root),
                     DataSession.f_unlocked: True})
        if host is None else None
    ),
    DownloadGraphRequest.account: account,
    DownloadGraphRequest.id: graph_id,
    DownloadGraphRequest.destination: str(Path.home() / "my-graph-download"),
}))
print(result["value"], package.path)
```

Choose a fresh download directory each time. The downloaded directory is an
editable graph package, not authoritative server storage.
