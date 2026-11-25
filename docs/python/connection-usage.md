# Connection/class-style Python usage

Use a connection when you expect to make several calls. Before running either
example, set the required `FRAGMINT_ROOT` registration directory to an absolute
writable path:

```python
import os
from pathlib import Path

os.environ["FRAGMINT_ROOT"] = str(Path.home() / "fragmint-state")
```

## Local

Use an **existing** project directory. Local node execution needs the
`FieldSet` module path:

```python
from ai_services.nodes import field_set

host = str(Path.home() / "my-existing-project")
class_map = {"FieldSet": str(Path(field_set.__file__).resolve())}
```

## Remote

Use the actual running Node MCP HTTP origin and port. The server runs
`FieldSet`, so no local class mapping is needed:

```python
host = "http://127.0.0.1:8765"  # Replace with your host's actual origin.
class_map = None
```

## Create a node, call it, and download its graph

Run the registration block and **one** destination block above first. Enter
credentials issued for that destination when prompted. A connection does not
create an account. The session directory and download path below are separate
from the local project; the download path must not already exist.

```python
from getpass import getpass
from ai_services.node_mcp import NodeTarget
from nodejobs.dependencies.BaseData import BaseData
from nodejobs.dependencies.BaseSession import DataSession
from fragmint import Fragmint
from fragmint.client.models import (
    AccountCredentials, ConnectionSpec, CreateNodeRequest,
    DownloadGraphRequest, NodeDefinition,
)

account = AccountCredentials({
    AccountCredentials.email: input("Account email: "),
    AccountCredentials.token: getpass("Account token: "),
})
created = Fragmint.create_node(CreateNodeRequest({
    CreateNodeRequest.host: host,
    CreateNodeRequest.account: account,
    CreateNodeRequest.node: NodeDefinition({
        NodeDefinition.type: "FieldSet",
        NodeDefinition.name: "Profile",
        NodeDefinition.fields: {"title": "Hello", "count": 2},
    }),
}))
connection = Fragmint.connect(ConnectionSpec({
    ConnectionSpec.host: host,
    ConnectionSpec.account: account,
    ConnectionSpec.data_session: DataSession({
        DataSession.f_root: str(Path.home() / "fragmint-session"),
        DataSession.f_unlocked: True,
    }),
    ConnectionSpec.execute_class_map: class_map,
}))
graph_id = next(
    graph.id for graph in connection.run(__command=["list_graphs"])
    if graph.name == "Default"
)
if host.startswith(("http://", "https://")):
    connection.bind_graph(graph_id)

node = connection.FieldSet({NodeTarget.cache_path: created.id})
result = node.set_data(BaseData({"value": "hello"}))
package = connection.run(__command=["download_graph"], payload={
    DownloadGraphRequest.id: graph_id,
    DownloadGraphRequest.destination: str(Path.home() / "my-graph-download"),
})
print(result["value"], package.path)
```

Choose a fresh download directory each time. The downloaded directory is an
editable graph package, not authoritative server storage.
