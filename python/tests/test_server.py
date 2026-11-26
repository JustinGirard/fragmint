"""Real Node MCP host compatibility through Fragmint's public client."""

from pathlib import Path

import pytest

from fragmint import Fragmint
from fragmint.client.models import (
    AccountCredentials, CreateNodeRequest, ListGraphsRequest, NodeDefinition,
)

DEBUG = True


def dprint(*args, **kwargs):
    if DEBUG:
        print(*args, **kwargs)


def test_real_host_lists_created_graph(host, test_account, monkeypatch):
    root = Path(host.root)
    monkeypatch.setenv("FRAGMINT_ROOT", str(root / "fragmint_root"))
    account = AccountCredentials({
        AccountCredentials.email: test_account.email,
        AccountCredentials.token: test_account.token,
    })
    for name, destination in (
        ("local", root / "server-project"),
        ("remote", host.url),
    ):
        if name == "local":
            destination.mkdir()
        node = Fragmint.create_node(CreateNodeRequest({
            CreateNodeRequest.host: str(destination),
            CreateNodeRequest.account: account,
            CreateNodeRequest.node: NodeDefinition({
                NodeDefinition.type: "FieldSet",
                NodeDefinition.name: "Profile",
                NodeDefinition.fields: {"title": "Hello", "count": 2},
            }),
        }))
        graphs = Fragmint.list_graphs(ListGraphsRequest({
            ListGraphsRequest.host: str(destination),
            ListGraphsRequest.account: account,
        }))
        defaults = [graph for graph in graphs if graph.name == "Default"]
        assert len(defaults) == 1
        dprint(
            f"PROOF graph listed: destination={name!r} "
            f"graph_id={defaults[0].id!r} node_id={node.id!r}"
        )


if __name__ == "__main__":
    import dotenv

    dotenv.load_dotenv()
    raise SystemExit(pytest.main([__file__]))
