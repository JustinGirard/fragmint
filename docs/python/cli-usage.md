# Command-line Python usage

For the draft Connect/V2 graph development outline, see [Graph development and execution](graph-development-outline.md).

There is no separate graph-client CLI executable. For a one-off operation,
run this short Python program **from your shell**. It uses the existing
`Fragmint.run()` command registry. The token is prompted without echo and
is not passed as a shell argument.
For ordinary application development, prefer
[Connect/V2](client.md#ordinary-development-connectv2).

## Local

When prompted for the destination, enter an existing absolute project
directory, such as `/home/me/my-project`. The local request uses that
directory as its project context, not as an HTTP `host`.

## Remote

When prompted for the host, enter the actual running Node MCP HTTP origin
with its port, such as `http://127.0.0.1:8765`. Use an account issued for
that host. The program binds the default graph for its session before
calling the node.

## Run from the shell

The program sets the required `FRAGMINT_ROOT` registration directory.
The session directory is separate from the local project. The download
destination must not already exist; change its name for another run.

```sh
python - <<'PY'
import os
from getpass import getpass
from pathlib import Path

from ai_services.node_mcp import NodeTarget
from ai_services.nodes import field_set
from nodejobs.dependencies.BaseData import BaseData
from nodejobs.dependencies.BaseSession import DataSession
from fragmint import Fragmint
from fragmint.client.models import (
    AccountCredentials, ConnectionSpec, CreateNodeRequest,
    DownloadGraphRequest, NodeDefinition,
)

os.environ["FRAGMINT_ROOT"] = str(Path.home() / "fragmint-state")
destination = input("Project directory or HTTP origin: ").strip()
account = AccountCredentials({
    AccountCredentials.email: input("Account email: "),
    AccountCredentials.token: getpass("Account token: "),
})
local = Path(destination).is_dir()
host = None if local else destination
project_root = Path(destination) if local else Path.home() / "fragmint-session"
class_map = (
    {"FieldSet": str(Path(field_set.__file__).resolve())}
    if local else None
)
created = Fragmint.run(
    __command=["create_node"],
    d_request=CreateNodeRequest({
        CreateNodeRequest.host: host,
        CreateNodeRequest.data_session: (
            DataSession({DataSession.f_root: str(project_root),
                         DataSession.f_unlocked: True})
            if local else None
        ),
        CreateNodeRequest.account: account,
        CreateNodeRequest.node: NodeDefinition({
            NodeDefinition.type: "FieldSet",
            NodeDefinition.name: "Profile",
            NodeDefinition.fields: {"title": "Hello", "count": 2},
        }),
    }),
)
connection = Fragmint.connect(ConnectionSpec({
    ConnectionSpec.host: host,
    ConnectionSpec.account: account,
    ConnectionSpec.data_session: DataSession({
        DataSession.f_root: str(project_root),
        DataSession.f_unlocked: True,
    }),
    ConnectionSpec.execute_class_map: class_map,
}))
graph_id = next(
    graph.id for graph in connection.run(__command=["list_graphs"])
    if graph.name == "Default"
)
if not local:
    connection.bind_graph(graph_id)
result = connection.FieldSet({
    NodeTarget.cache_path: created.id,
}).set_data(BaseData({"value": "hello"}))
package = connection.run(__command=["download_graph"], payload={
    DownloadGraphRequest.id: graph_id,
    DownloadGraphRequest.destination: str(Path.home() / "my-graph-download"),
})
print("Value:", result["value"])
print("Downloaded graph:", package.path)
PY
```

The printed download path is an editable graph package, not an authoritative
server-storage read-back.
