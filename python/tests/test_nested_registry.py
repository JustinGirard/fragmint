"""Real local and HTTP regression coverage for nested registry creation."""

import json
from pathlib import Path

import dotenv
import pytest
from ai_services.node_mcp import UserData
from nodejobs.dependencies.BaseSession import DataSession

from fragmint import Fragmint
from fragmint.client.models import ListGraphsRequest


DEBUG = True


def dprint(*args, **kwargs):
    if DEBUG:
        print(*args, **kwargs)


@pytest.mark.parametrize("destination_kind", ("local", "remote"))
def test_subdirectory_connection_does_not_create_independent_registry(
    host, test_account, monkeypatch, destination_kind, repository_integrity
):
    root = Path(host.root)
    registration_root = root / "fragmint_root"
    monkeypatch.setenv("FRAGMINT_ROOT", str(registration_root))
    project = root / "nested-registry-project"
    project.mkdir()
    account = test_account.credentials
    destination = project if destination_kind == "local" else host.url

    def connect_and_create(target, session_root):
        connection = Fragmint.connect_v2(
            None if destination_kind == "local" else target,
            account=account,
            data_session=DataSession({
                DataSession.f_root: str(session_root),
                DataSession.f_unlocked: True,
            }),
        )
        return connection.create_node_v2(
            "FieldSet", name="Profile",
            fields={"title": "Initial", "count": 1},
        )

    created = connect_and_create(destination, project)
    graphs_before = Fragmint.list_graphs(ListGraphsRequest({
        ListGraphsRequest.host: None if destination_kind == "local" else str(destination),
        ListGraphsRequest.data_session: (
            DataSession({DataSession.f_root: str(project), DataSession.f_unlocked: True})
            if destination_kind == "local" else None
        ),
        ListGraphsRequest.account: account,
    }))
    defaults = [graph for graph in graphs_before if graph.name == "Default"]
    assert len(defaults) == 1
    original_ids = {graph.id for graph in graphs_before}

    if destination_kind == "local":
        registry = project / ".fragmint-client" / "graph_index" / "graphs.json"
        inventory = registration_root / "registrations" / "projects.json"
        assert inventory.is_file()
    else:
        user_root = Path(UserData.user_root_abs(
            public_root_abs=str(root),
            auth_email=account.email,
        ))
        registry = user_root / "root_graph" / "executions" / "root_graph.json"
        registries_before = sorted(user_root.rglob("root_graph.json"))
        assert registries_before == [registry]
    assert registry.is_file()
    before = json.loads(registry.read_text(encoding="utf-8"))

    subdirectory = project / "subdirectory"
    subdirectory.mkdir()
    nested_destination = (
        subdirectory if destination_kind == "local" else host.url
    )
    dprint(
        f"PROOF subdirectory request: kind={destination_kind!r} "
        f"destination={str(nested_destination)!r} "
        f"session_root={str(subdirectory)!r} "
        f"original_graph_ids={sorted(original_ids)!r} "
        f"created_id={created.id!r}"
    )
    rejection = None
    try:
        connect_and_create(nested_destination, subdirectory)
    except Exception as exc:
        rejection = exc

    after = json.loads(registry.read_text(encoding="utf-8"))
    dprint(
        f"PROOF parent registry: kind={destination_kind!r} "
        f"path={str(registry)!r} changed={before != after!r} "
        f"rejection={type(rejection).__name__ + ': ' + str(rejection) if rejection else None!r}"
    )
    if destination_kind == "local":
        assert not (
            subdirectory / "fragmint" / "graph_index" / "graphs.json"
        ).exists()
        assert not (subdirectory / "fragmint" / "graphs").exists()
        assert not (
            subdirectory / ".fragmint-client" / "graph_index" / "graphs.json"
        ).exists()
        assert not (subdirectory / ".fragmint-client" / "graphs").exists()
        projects = json.loads(inventory.read_text(encoding="utf-8"))["projects"]
        assert not any(
            row["root"] == str(subdirectory.resolve()) for row in projects
        )
    else:
        graphs_after = Fragmint.list_graphs(ListGraphsRequest({
            ListGraphsRequest.host: host.url,
            ListGraphsRequest.account: account,
        }))
        assert {graph.id for graph in graphs_after} == original_ids
        assert sorted(user_root.rglob("root_graph.json")) == registries_before
    if rejection is not None:
        if (destination_kind == "local"
                and type(rejection) is ValueError
                and str(rejection) in (
                    "local_project_not_registered",
                    "nested_local_project_registry",
                )):
            dprint(
                f"PROOF expected repository rejection: kind={destination_kind!r} "
                f"reason={str(rejection)!r}"
            )
            repository_integrity(project, destination_kind)
            return
        raise rejection
    dprint(f"PROOF no independent nested registry: kind={destination_kind!r}")
    repository_integrity(project, destination_kind)


if __name__ == "__main__":
    dotenv.load_dotenv()
    raise SystemExit(pytest.main([__file__]))
