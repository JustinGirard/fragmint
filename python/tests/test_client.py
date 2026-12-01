"""Public Fragmint client against the isolated real Node MCP host."""

import json
from pathlib import Path

import pytest
from ai_services.node_mcp import ExecuteArgs, NodeTarget, UserData
from ai_services.nodes import field_set
from nodejobs.dependencies.BaseData import BaseData
from nodejobs.dependencies.BaseSession import DataSession

from fragmint import Fragmint
from fragmint.client.models import (
    AccountCredentials, ConnectionSpec, CreateNodeRequest, ListGraphsRequest,
    NodeDefinition,
)

DEBUG = True


def dprint(*args, **kwargs):
    if DEBUG:
        print(*args, **kwargs)


def test_public_client_creates_and_lists_graph(
    host, test_account, monkeypatch, repository_integrity
):
    root = Path(host.root)
    monkeypatch.setenv("FRAGMINT_ROOT", str(root / "fragmint_root"))
    account = AccountCredentials({
        AccountCredentials.email: test_account.email,
        AccountCredentials.token: test_account.token,
    })
    for name, destination in (
        ("local", root / "client-project"),
        ("remote", host.url),
    ):
        if name == "local":
            destination.mkdir()
        node = Fragmint.create_node(CreateNodeRequest({
            CreateNodeRequest.host: None if name == "local" else str(destination),
            CreateNodeRequest.data_session: (
                DataSession({DataSession.f_root: str(destination), DataSession.f_unlocked: True})
                if name == "local" else None
            ),
            CreateNodeRequest.account: account,
            CreateNodeRequest.node: NodeDefinition({
                NodeDefinition.type: "FieldSet",
                NodeDefinition.name: "Profile",
                NodeDefinition.fields: {"title": "Hello", "count": 2},
            }),
        }))
        graphs = Fragmint.list_graphs(ListGraphsRequest({
            ListGraphsRequest.host: None if name == "local" else str(destination),
            ListGraphsRequest.data_session: (
                DataSession({DataSession.f_root: str(destination), DataSession.f_unlocked: True})
                if name == "local" else None
            ),
            ListGraphsRequest.account: account,
        }))
        defaults = [graph for graph in graphs if graph.name == "Default"]
        assert len(defaults) == 1
        dprint(
            f"PROOF public client: destination={name!r} "
            f"graph_id={defaults[0].id!r} node_id={node.id!r}"
        )
        repository_integrity(destination, name)


@pytest.mark.parametrize("kind", ("local", "remote"))
def test_create_empty_named_graph(
    host, test_account, monkeypatch, repository_integrity, kind
):
    root = Path(host.root)
    monkeypatch.setenv("FRAGMINT_ROOT", str(root / "fragmint_root"))
    project = root / f"{kind}-named-project"
    project.mkdir()
    connection = Fragmint.connect_v2(
        host.url if kind == "remote" else None,
        root_path=project,
        account=test_account.credentials,
    )
    connection.create_node_v2(
        "FieldSet", name="Bootstrap", fields={"title": "Initial", "count": 1},
    )
    graph = connection.graph_ops.create_graph(name="My Workflow")
    assert graph.name == "My Workflow"
    assert graph.id.startswith("graph-")
    assert [(item.id, item.name) for item in connection.graph_ops.list_graphs()
            if item.id == graph.id] == [(graph.id, graph.name)]
    if kind == "local":
        graph_root = project / ".fragmint-client" / "graphs" / graph.id
    else:
        from ai_services.node_mcp import UserData
        graph_root = Path(UserData.user_root_abs(
            public_root_abs=str(root), auth_email=test_account.email,
        )) / "graphs" / graph.id
    assert json.loads((graph_root / "My Workflow_save.json").read_text()) == {
        "nodes": [],
    }
    assert json.loads(
        (graph_root / "executions" / "My Workflow.json").read_text()
    ) == {}
    repository_integrity(project, kind)
    dprint(f"PROOF empty graph: kind={kind!r} id={graph.id!r} name={graph.name!r}")


@pytest.mark.parametrize("kind", ("local", "remote"))
def test_session_root_establishes_repository_without_local_host(
    host, test_account, monkeypatch, repository_integrity, kind
):
    root = Path(host.root)
    monkeypatch.setenv("FRAGMINT_ROOT", str(root / "fragmint_root"))
    project = root / f"{kind}-session-project"
    project.mkdir()
    connection = Fragmint.connect(ConnectionSpec({
        ConnectionSpec.host: None if kind == "local" else host.url,
        ConnectionSpec.account: test_account.credentials,
        ConnectionSpec.data_session: DataSession({
            DataSession.f_root: str(project),
            DataSession.f_unlocked: True,
        }),
        ConnectionSpec.execute_class_map: (
            {"FieldSet": str(Path(field_set.__file__).resolve())}
            if kind == "local" else None
        ),
    }))
    created = connection.create_node_v2(
        "FieldSet", name="Profile", fields={"title": "Hello", "count": 2},
    )
    graphs = connection.graph_ops.list_graphs()
    defaults = [graph for graph in graphs if graph.name == "Default"]
    assert len(defaults) == 1
    if kind == "local":
        assert not (project / "fragmint").exists()
    repository_integrity(project, kind)
    if kind == "remote":
        assert connection.bind_graph(defaults[0].id).graph_id == defaults[0].id
    value = "stage-2b-session-root-execution-proof"
    output = connection.FieldSet.set_data(BaseData({
        ExecuteArgs.data_session: {NodeTarget.cache_path: created.id},
        ExecuteArgs.args: {"value": value},
    }))
    assert output["value"] == value
    if kind == "local":
        managed = project / ".fragmint-client"
        node_root = managed / "graphs" / defaults[0].id / created.id
        assert node_root.is_dir()
        assert node_root.resolve().is_relative_to(managed.resolve())
        assert not (project / created.id).exists()
        values_files = list(node_root.glob("*.json"))
    else:
        user_root = Path(UserData.user_root_abs(
            public_root_abs=str(root), auth_email=test_account.email,
        ))
        values_files = list(
            (user_root / "graphs" / defaults[0].id / created.id).glob("*.json")
        )
    assert len(values_files) == 1, values_files
    assert json.loads(values_files[0].read_text())["value"] == value
    repository_integrity(project, kind, bound=kind == "remote")
    dprint(
        f"PROOF session-rooted repository: kind={kind!r} "
        f"root={str(project)!r} node_id={created.id!r} "
        f"value={value!r} persisted={str(values_files[0])!r}"
    )


if __name__ == "__main__":
    import dotenv

    dotenv.load_dotenv()
    raise SystemExit(pytest.main([__file__]))
