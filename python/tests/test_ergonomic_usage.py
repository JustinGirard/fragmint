"""Developer-facing V2 graph calls against real local and remote storage."""

import json
from pathlib import Path

import dotenv
import pytest

from ai_services.nodes import field_set

from fragmint import Fragmint
from fragmint.client.models import ListGraphsRequest
from fragmint.client.registries import LocalGraphRegistry


DEBUG = True


def dprint(*args, **kwargs):
    if DEBUG:
        print(*args, **kwargs)


def _assert_saved_value(host, root, destination, account, created, value):
    if Path(destination).is_dir():
        graph_path = LocalGraphRegistry.default_graph_path(
            root / "fragmint_root", destination, account.email
        )
        saved = json.loads(graph_path.read_text(encoding="utf-8"))
        assert saved[created.id]["dependencies"]["set_data"]["value"] == value
        return
    graphs = Fragmint.list_graphs(ListGraphsRequest({
        ListGraphsRequest.host: str(destination),
        ListGraphsRequest.account: account,
    }))
    matching = [graph for graph in graphs if graph.name == "Default"]
    assert len(matching) == 1
    values_files = list(
        (Path(host.root) / ".node_mcp_server" / "user_data").glob(
            f"*/graphs/{matching[0].id}/{created.id}/*.json"
        )
    )
    assert len(values_files) == 1, values_files
    assert json.loads(values_files[0].read_text())["value"] == value


@pytest.mark.parametrize("destination_kind", ("local", "remote"))
def test_bound_fieldset_set_data_persists(
    host, test_account, monkeypatch, destination_kind, repository_integrity
):
    root = Path(host.root)
    monkeypatch.setenv("FRAGMINT_ROOT", str(root / "fragmint_root"))
    project = root / "ergonomic-project"
    if destination_kind == "local":
        project.mkdir()
    destination = project if destination_kind == "local" else host.url

    connection = (
        Fragmint.connect_v2(
            root_path=project,
            email=test_account.email,
            token=test_account.token,
            execute_class_map={"FieldSet": str(Path(field_set.__file__).resolve())},
        )
        if destination_kind == "local"
        else Fragmint.connect_v2(
            root_path=root,
            host=host.url,
            email=test_account.email,
            token=test_account.token,
        )
    )
    created = connection.create_node_v2(
        "FieldSet", name="profile", fields={"title": "Initial", "count": 1}
    )
    profile = connection.FieldSet_v2("profile")
    result = profile.set_data({"value": "hello"})
    assert result["value"] == "hello"

    _assert_saved_value(
        host, root, destination, test_account.credentials, created, "hello"
    )
    dprint(
        f"PROOF ergonomic V2 FieldSet persisted: destination={destination_kind!r} "
        f"node_id={created.id!r} value={result['value']!r}"
    )
    repository_integrity(
        Path(connection.spec.data_session.get_root()),
        destination_kind, bound=destination_kind == "remote",
    )


@pytest.mark.parametrize("destination_kind", ("local", "remote"))
def test_static_bound_fieldset_set_data_persists(
    host, test_account, monkeypatch, destination_kind, repository_integrity
):
    root = Path(host.root)
    monkeypatch.setenv("FRAGMINT_ROOT", str(root / "fragmint_root"))
    project = root / "static-ergonomic-project"
    if destination_kind == "local":
        project.mkdir()
    destination = project if destination_kind == "local" else host.url

    connection = (
        Fragmint.connect_v2(
            root_path=project,
            email=test_account.email,
            token=test_account.token,
            execute_class_map={"FieldSet": str(Path(field_set.__file__).resolve())},
        )
        if destination_kind == "local"
        else Fragmint.connect_v2(
            root_path=root,
            host=host.url,
            email=test_account.email,
            token=test_account.token,
        )
    )
    created = connection.create_node_v2(
        "FieldSet", name="profile", fields={"title": "Initial", "count": 1}
    )
    profile = Fragmint.FieldSet_v2("profile", connection=connection)
    result = profile.set_data({"value": "hello"})
    assert result["value"] == "hello"

    _assert_saved_value(
        host, root, destination, test_account.credentials, created, "hello"
    )
    dprint(
        f"PROOF static ergonomic V2 FieldSet persisted: destination={destination_kind!r} "
        f"node_id={created.id!r} value={result['value']!r}"
    )
    repository_integrity(
        Path(connection.spec.data_session.get_root()),
        destination_kind, bound=destination_kind == "remote",
    )


if __name__ == "__main__":
    dotenv.load_dotenv()
    raise SystemExit(pytest.main([__file__]))
