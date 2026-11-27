"""V2 inappropriate calls followed by real local and HTTP operations."""

from pathlib import Path

import dotenv
import pytest

from ai_services.node_mcp import ExecuteArgs, NodeTarget
from ai_services.nodes import field_set
from nodejobs.dependencies.BaseData import BaseData
from nodejobs.dependencies.BaseSession import DataSession

from fragmint import Fragmint
from fragmint.client.client import FragmintConnection
from fragmint.client.models import ListGraphsRequest
from test_ergonomic_usage import _assert_saved_value


DEBUG = True


def dprint(*args, **kwargs):
    if DEBUG:
        print(*args, **kwargs)


@pytest.mark.parametrize("destination_kind", ("local", "remote"))
def test_bound_fieldset_set_data_persists_v2(
    host, test_account, monkeypatch, destination_kind, repository_integrity
):
    root = Path(host.root)
    monkeypatch.setenv("FRAGMINT_ROOT", str(root / "fragmint_root"))
    project = root / "ergonomic-project"
    if destination_kind == "local":
        project.mkdir()
    destination = project if destination_kind == "local" else host.url
    account = test_account.credentials
    execute_class_map = (
        {"FieldSet": str(Path(field_set.__file__).resolve())}
        if destination_kind == "local" else None
    )
    if destination_kind == "local":
        with pytest.raises(ValueError, match="^local_host_not_allowed$"):
            Fragmint.connect_v2(
                destination,
                account=account,
                data_session=DataSession({
                    DataSession.f_root: str(root / "ergonomic-session"),
                    DataSession.f_unlocked: True,
                }),
                execute_class_map=execute_class_map,
            )
    connection = Fragmint.connect_v2(
        None if destination_kind == "local" else destination,
        account=account,
        data_session=DataSession({
            DataSession.f_root: str(
                project if destination_kind == "local"
                else root / "ergonomic-session"
            ),
            DataSession.f_unlocked: True,
        }),
        execute_class_map=execute_class_map,
    )
    created = connection.create_node_v2(
        "FieldSet", name="Profile", fields={"title": "Initial", "count": 1},
    )
    with pytest.raises(ValueError, match="^duplicate_connection_account$"):
        connection.graph_ops.list_graphs({
            ListGraphsRequest.account: account,
        })
    assert len([
        graph for graph in connection.graph_ops.list_graphs()
        if graph.name == "Default"
    ]) == 1
    if destination_kind == "remote":
        with pytest.raises(
            ValueError, match="^redundant_public_default_graph_binding$"
        ):
            connection.bind_default_graph_v2()
    fs = connection.FieldSet_v2(created.id)
    result = fs.set_data({"value": "hello"})
    assert result["value"] == "hello"
    _assert_saved_value(host, root, destination, account, created, "hello")
    dprint(
        f"PROOF ergonomic V2 FieldSet persisted: destination={destination_kind!r} "
        f"node_id={created.id!r} value={result['value']!r}"
    )
    repository_integrity(
        project if destination_kind == "local" else root / "ergonomic-session",
        destination_kind, bound=destination_kind == "remote",
    )


@pytest.mark.parametrize("destination_kind", ("local", "remote"))
def test_static_bound_fieldset_set_data_persists_v2(
    host, test_account, monkeypatch, destination_kind, repository_integrity
):
    root = Path(host.root)
    monkeypatch.setenv("FRAGMINT_ROOT", str(root / "fragmint_root"))
    project = root / "static-ergonomic-project"
    if destination_kind == "local":
        project.mkdir()
    destination = project if destination_kind == "local" else host.url
    account = test_account.credentials
    execute_class_map = (
        {"FieldSet": str(Path(field_set.__file__).resolve())}
        if destination_kind == "local" else None
    )
    if destination_kind == "local":
        with pytest.raises(ValueError, match="^local_host_not_allowed$"):
            Fragmint.connect_v2(
                destination,
                account=account,
                data_session=DataSession({
                    DataSession.f_root: str(root / "static-ergonomic-session"),
                    DataSession.f_unlocked: True,
                }),
                execute_class_map=execute_class_map,
            )
    connection = Fragmint.connect_v2(
        None if destination_kind == "local" else destination,
        account=account,
        data_session=DataSession({
            DataSession.f_root: str(
                project if destination_kind == "local"
                else root / "static-ergonomic-session"
            ),
            DataSession.f_unlocked: True,
        }),
        execute_class_map=execute_class_map,
    )
    created = connection.create_node_v2(
        "FieldSet", name="Profile", fields={"title": "Initial", "count": 1},
    )
    if destination_kind == "remote":
        with pytest.raises(
            ValueError, match="^redundant_public_default_graph_binding$"
        ):
            connection.bind_default_graph_v2()
    with pytest.raises(ValueError, match="^duplicate_static_connection_spec$"):
        Fragmint.FieldSet.set_data(BaseData({
            FragmintConnection.spec: connection.spec,
            ExecuteArgs.data_session: {
                FragmintConnection.spec: connection.spec,
                NodeTarget.cache_path: created.id,
            },
            ExecuteArgs.args: {"value": "structured-static-proof"},
        }))
    assert Fragmint.FieldSet.set_data(BaseData({
        FragmintConnection.spec: connection.spec,
        ExecuteArgs.data_session: {NodeTarget.cache_path: created.id},
        ExecuteArgs.args: {"value": "structured-static-proof"},
    }))["value"] == "structured-static-proof"
    _assert_saved_value(
        host, root, destination, account, created, "structured-static-proof"
    )
    fs = Fragmint.FieldSet_v2(created.id, connection=connection)
    result = fs.set_data({"value": "hello"})
    assert result["value"] == "hello"
    _assert_saved_value(host, root, destination, account, created, "hello")
    dprint(
        f"PROOF static ergonomic V2 FieldSet persisted: destination={destination_kind!r} "
        f"node_id={created.id!r} value={result['value']!r}"
    )
    repository_integrity(
        project if destination_kind == "local"
        else root / "static-ergonomic-session",
        destination_kind, bound=destination_kind == "remote",
    )


if __name__ == "__main__":
    dotenv.load_dotenv()
    raise SystemExit(pytest.main([__file__]))
