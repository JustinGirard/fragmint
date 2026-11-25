"""Public Fragmint client against the isolated real Node MCP host."""

import pytest

from fragmint import Fragmint
from fragmint.client.models import (
    AccountCredentials, CreateNodeRequest, ListGraphsRequest, NodeDefinition,
)

DEBUG = True


def dprint(*args, **kwargs):
    if DEBUG:
        print(*args, **kwargs)


def test_public_client_creates_and_lists_graph(host, test_account):
    account = AccountCredentials({
        AccountCredentials.email: test_account.email,
        AccountCredentials.token: test_account.token,
    })
    node = Fragmint.create_node(CreateNodeRequest({
        CreateNodeRequest.host: host.url,
        CreateNodeRequest.account: account,
        CreateNodeRequest.node: NodeDefinition({
            NodeDefinition.type: "FieldSet",
            NodeDefinition.name: "Profile",
            NodeDefinition.fields: {"title": "Hello", "count": 2},
        }),
    }))
    graphs = Fragmint.list_graphs(ListGraphsRequest({
        ListGraphsRequest.host: host.url,
        ListGraphsRequest.account: account,
    }))
    defaults = [graph for graph in graphs if graph.name == "Default"]
    assert len(defaults) == 1
    dprint(f"PROOF public client real-host graph: graph_id={defaults[0].id!r} node_id={node.id!r}")


if __name__ == "__main__":
    import dotenv

    dotenv.load_dotenv()
    raise SystemExit(pytest.main([__file__]))
