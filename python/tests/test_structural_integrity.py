"""Real local/HTTP structural integrity regression scenarios."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import dotenv
import pytest
from ai_services.node_mcp import UserData
from nodejobs.dependencies.BaseSession import DataSession

from fragmint import Fragmint
from fragmint.client.models import (
    CreateNodeRequest, DownloadGraphRequest, ListGraphsRequest,
    NodeDefinition, UploadGraphFileRequest, UploadGraphRequest,
)
from fragmint.client.registries import GraphRegistry, HttpGraphRegistry


DEBUG = True


def dprint(*args, **kwargs):
    if DEBUG:
        print(*args, **kwargs)


def _connect(destination, account, session_root):
    return Fragmint.connect_v2(
        destination, account=account,
        data_session=DataSession({
            DataSession.f_root: str(session_root),
            DataSession.f_unlocked: True,
        }),
    )


def _graphs(destination, account):
    return Fragmint.list_graphs(ListGraphsRequest({
        ListGraphsRequest.host: str(destination),
        ListGraphsRequest.account: account,
    }))


def _create(destination, account, name):
    return Fragmint.create_node(CreateNodeRequest({
        CreateNodeRequest.host: str(destination),
        CreateNodeRequest.account: account,
        CreateNodeRequest.node: NodeDefinition({
            NodeDefinition.type: "FieldSet",
            NodeDefinition.name: name,
            NodeDefinition.fields: {"title": name, "count": 1},
        }),
    }))


def _download(destination, account, graph_id, path):
    return Fragmint.download_graph(DownloadGraphRequest({
        DownloadGraphRequest.host: str(destination),
        DownloadGraphRequest.account: account,
        DownloadGraphRequest.id: graph_id,
        DownloadGraphRequest.destination: str(path),
    }))


def _server_registry(host, account):
    user_root = Path(UserData.user_root_abs(
        public_root_abs=str(host.root), auth_email=account.email,
    ))
    return user_root, (
        user_root / "root_graph" / "executions" / "root_graph.json"
    )


@pytest.mark.parametrize("kind", ("local", "remote"))
def test_overlapping_graphs_remain_isolated(host, test_account, monkeypatch, kind):
    root = Path(host.root)
    monkeypatch.setenv("FRAGMINT_ROOT", str(root / "fragmint_root"))
    account = test_account.credentials
    project = root / "overlapping-project"
    project.mkdir()
    destination = project if kind == "local" else host.url
    created = _create(destination, account, "Same")
    default = next(graph for graph in _graphs(destination, account)
                   if graph.name == "Default")
    package = _download(destination, account, default.id, root / "source-package")
    copies = [
        Fragmint.upload_graph(UploadGraphRequest({
            UploadGraphRequest.host: str(destination),
            UploadGraphRequest.account: account,
            UploadGraphRequest.source: package.path,
            UploadGraphRequest.name: name,
        }))
        for name in ("First", "Second")
    ]
    assert copies[0].id != copies[1].id
    for graph in copies:
        assert graph.id in {row.id for row in _graphs(destination, account)}

    for graph, value in (
        (copies[0], "first"), (copies[1], "second"),
        (copies[0], "first-again"),
    ):
        downloaded = _download(
            destination, account, graph.id,
            root / f"edit-{graph.name}-{value}",
        )
        execution = Path(downloaded.path) / "executions" / f"{graph.name}.json"
        saved = json.loads(execution.read_text(encoding="utf-8"))
        assert saved[created.id]["name"] == "Same"
        assert saved[created.id]["clas"] == "FieldSet"
        saved[created.id]["dependencies"]["set_data"]["title"] = value
        execution.write_text(json.dumps(saved) + "\n", encoding="utf-8")
        Fragmint.upload_graph_file(UploadGraphFileRequest({
            UploadGraphFileRequest.host: str(destination),
            UploadGraphFileRequest.account: account,
            UploadGraphFileRequest.id: graph.id,
            UploadGraphFileRequest.source: str(execution),
            UploadGraphFileRequest.path: f"executions/{graph.name}.json",
        }))

    for graph, expected in zip(copies, ("first-again", "second")):
        final = _download(
            destination, account, graph.id, root / f"final-{graph.name}"
        )
        saved = json.loads(
            (Path(final.path) / "executions" / f"{graph.name}.json").read_text()
        )
        assert saved[created.id]["dependencies"]["set_data"]["title"] == expected
        dprint(
            f"PROOF graph isolation: kind={kind!r} graph_id={graph.id!r} "
            f"node_id={created.id!r} value={expected!r}"
        )


@pytest.mark.parametrize("kind", ("local", "remote"))
def test_repeated_initialization_preserves_repository(
    host, test_account, monkeypatch, kind
):
    root = Path(host.root)
    registration_root = root / "fragmint_root"
    monkeypatch.setenv("FRAGMINT_ROOT", str(registration_root))
    account = test_account.credentials
    project = root / "repeated-project"
    project.mkdir()
    destination = project if kind == "local" else host.url
    graph_id = None
    created_ids = []
    for number in range(3):
        connection = _connect(destination, account, project)
        created = connection.create_node_v2(
            "FieldSet", name=f"Profile-{number}",
            fields={"title": f"value-{number}", "count": number},
        )
        del connection
        created_ids.append(created.id)
        defaults = [graph for graph in _graphs(destination, account)
                    if graph.name == "Default"]
        assert len(defaults) == 1
        if graph_id is None:
            graph_id = defaults[0].id
        assert defaults[0].id == graph_id
        downloaded = _download(
            destination, account, graph_id, root / f"repeated-{kind}-{number}"
        )
        saved = json.loads(
            (Path(downloaded.path) / "executions" / "Default.json").read_text()
        )
        assert set(saved) == set(created_ids)
        for index, node_id in enumerate(created_ids):
            assert saved[node_id]["dependencies"]["set_data"]["title"] == (
                f"value-{index}"
            )
    if kind == "local":
        inventory = json.loads(
            (registration_root / "registrations" / "projects.json").read_text()
        )["projects"]
        assert len([row for row in inventory
                    if row["root"] == str(project.resolve())]) == 1
        index = json.loads(
            (project / "fragmint" / "graph_index" / "graphs.json").read_text()
        )
        assert set(index) == {graph_id}
    else:
        user_root, registry = _server_registry(host, account)
        assert registry.is_file()
        assert len(list(user_root.rglob("root_graph.json"))) == 1
        assert {graph.id for graph in _graphs(destination, account)} == {graph_id}
    dprint(f"PROOF repeated initialization: kind={kind!r} graph_id={graph_id!r} nodes={created_ids!r}")


@pytest.mark.parametrize("kind", ("local", "remote"))
def test_deep_descendants_do_not_create_registries(
    host, test_account, monkeypatch, kind
):
    root = Path(host.root)
    registration_root = root / "fragmint_root"
    monkeypatch.setenv("FRAGMINT_ROOT", str(registration_root))
    account = test_account.credentials
    project = root / "deep-project"
    project.mkdir()
    destination = project if kind == "local" else host.url
    original = _create(destination, account, "Original")
    original_graph = next(graph for graph in _graphs(destination, account)
                          if graph.name == "Default")
    descendants = (project / "a" / "b", project / "other" / "c" / "d")
    for descendant in descendants:
        descendant.mkdir(parents=True)
        target = descendant if kind == "local" else host.url
        rejection = None
        try:
            _connect(target, account, descendant).create_node_v2(
                "FieldSet", name="Additional",
                fields={"title": "Additional", "count": 1},
            )
        except ValueError as exc:
            rejection = str(exc)
        if kind == "local":
            assert rejection == "nested_local_project_registry"
            assert not (descendant / "fragmint" / "graph_index" /
                        "graphs.json").exists()
            assert not (descendant / "fragmint" / "graphs").exists()
        else:
            assert rejection is None
        dprint(
            f"PROOF deep descendant: kind={kind!r} "
            f"descendant={str(descendant)!r} rejection={rejection!r}"
        )
    assert [graph.id for graph in _graphs(destination, account)
            if graph.name == "Default"] == [original_graph.id]
    saved = _download(destination, account, original_graph.id, root / "deep-proof")
    graph = json.loads(
        (Path(saved.path) / "executions" / "Default.json").read_text()
    )
    assert original.id in graph
    if kind == "local":
        projects = json.loads(
            (registration_root / "registrations" / "projects.json").read_text()
        )["projects"]
        assert [row["root"] for row in projects] == [str(project.resolve())]
    else:
        user_root, registry = _server_registry(host, account)
        assert registry.is_file()
        assert len(list(user_root.rglob("root_graph.json"))) == 1


@pytest.mark.parametrize("kind", ("local", "remote"))
def test_independent_siblings_remain_separate(
    host, test_account, monkeypatch, kind
):
    root = Path(host.root)
    registration_root = root / "fragmint_root"
    monkeypatch.setenv("FRAGMINT_ROOT", str(registration_root))
    account = test_account.credentials
    siblings = (root / "sibling-a", root / "sibling-b")
    for sibling in siblings:
        sibling.mkdir()
    if kind == "local":
        graph_ids = []
        node_ids = []
        for sibling, value in zip(siblings, ("A", "B")):
            node = _create(sibling, account, value)
            node_ids.append(node.id)
            graph = next(graph for graph in _graphs(sibling, account)
                         if graph.name == "Default")
            graph_ids.append(graph.id)
        inventory = json.loads(
            (registration_root / "registrations" / "projects.json").read_text()
        )["projects"]
        assert {row["root"] for row in inventory} == {
            str(sibling.resolve()) for sibling in siblings
        }
        assert len(inventory) == 2
        for sibling, graph_id, node_id, value in zip(
            siblings, graph_ids, node_ids, ("A", "B")
        ):
            saved = _download(
                sibling, account, graph_id, root / f"sibling-proof-{value}"
            )
            data = json.loads(
                (Path(saved.path) / "executions" / "Default.json").read_text()
            )
            assert list(data) == [node_id]
            assert data[node_id]["dependencies"]["set_data"]["title"] == value
            assert set(json.loads(
                (sibling / "fragmint" / "graph_index" / "graphs.json").read_text()
            )) == {graph_id}
    else:
        source = _create(host.url, account, "Source")
        default = next(graph for graph in _graphs(host.url, account)
                       if graph.name == "Default")
        package = _download(host.url, account, default.id, root / "sibling-source")
        graph_ids = []
        for sibling, value in zip(siblings, ("A", "B")):
            graph = Fragmint.upload_graph(UploadGraphRequest({
                UploadGraphRequest.host: host.url,
                UploadGraphRequest.account: account,
                UploadGraphRequest.source: package.path,
                UploadGraphRequest.name: f"Sibling-{value}",
            }))
            graph_ids.append(graph.id)
            _connect(host.url, account, sibling).bind_graph(graph.id)
            saved = _download(
                host.url, account, graph.id, root / f"sibling-edit-{value}"
            )
            execution = Path(saved.path) / "executions" / f"Sibling-{value}.json"
            data = json.loads(execution.read_text())
            data[source.id]["dependencies"]["set_data"]["title"] = value
            execution.write_text(json.dumps(data) + "\n")
            Fragmint.upload_graph_file(UploadGraphFileRequest({
                UploadGraphFileRequest.host: host.url,
                UploadGraphFileRequest.account: account,
                UploadGraphFileRequest.id: graph.id,
                UploadGraphFileRequest.source: str(execution),
                UploadGraphFileRequest.path: f"executions/Sibling-{value}.json",
            }))
        assert graph_ids[0] != graph_ids[1]
        for sibling, graph_id, value in zip(siblings, graph_ids, ("A", "B")):
            selected = HttpGraphRegistry.select(
                GraphRegistry.registration_root(),
                host.url, account.email, sibling,
            )
            assert selected.graph_id == graph_id
            saved = _download(
                host.url, account, graph_id, root / f"sibling-proof-{value}"
            )
            data = json.loads(
                (Path(saved.path) / "executions" /
                 f"Sibling-{value}.json").read_text()
            )
            assert data[source.id]["dependencies"]["set_data"]["title"] == value
    dprint(f"PROOF sibling isolation: kind={kind!r} graph_ids={graph_ids!r}")


@pytest.mark.parametrize("kind", ("local", "remote"))
def test_equivalent_destination_representations_preserve_identity(
    host, test_account, monkeypatch, kind
):
    root = Path(host.root)
    monkeypatch.setenv("FRAGMINT_ROOT", str(root / "fragmint_root"))
    account = test_account.credentials
    project = root / "equivalent-project"
    project.mkdir()
    first = project if kind == "local" else host.url
    second = (
        "equivalent-project/." if kind == "local"
        else host.url.rstrip("/") + "/"
    )
    first_node = _connect(first, account, project).create_node_v2(
        "FieldSet", name="First", fields={"title": "first", "count": 1},
    )
    original = next(graph for graph in _graphs(first, account)
                    if graph.name == "Default")
    second_node = _connect(second, account, project).create_node_v2(
        "FieldSet", name="Second", fields={"title": "second", "count": 2},
    )
    assert [graph.id for graph in _graphs(first, account)
            if graph.name == "Default"] == [original.id]
    saved = _download(first, account, original.id, root / "equivalent-proof")
    data = json.loads(
        (Path(saved.path) / "executions" / "Default.json").read_text()
    )
    assert set(data) == {first_node.id, second_node.id}
    if kind == "local":
        inventory = json.loads(
            (root / "fragmint_root" / "registrations" /
             "projects.json").read_text()
        )["projects"]
        assert [row["root"] for row in inventory] == [str(project.resolve())]
    else:
        user_root, registry = _server_registry(host, account)
        assert registry.is_file()
        assert len(list(user_root.rglob("root_graph.json"))) == 1
        assert {graph.id for graph in _graphs(first, account)} == {original.id}
    dprint(
        f"PROOF equivalent destination: kind={kind!r} "
        f"first={str(first)!r} second={second!r} graph_id={original.id!r}"
    )


@pytest.mark.parametrize("kind", ("local", "remote"))
def test_concurrent_first_use_leaves_valid_registry(
    host, test_account, monkeypatch, kind
):
    root = Path(host.root)
    registration_root = root / "fragmint_root"
    monkeypatch.setenv("FRAGMINT_ROOT", str(registration_root))
    account = test_account.credentials
    project = root / "concurrent-project"
    project.mkdir()
    destination = project if kind == "local" else host.url
    start = Barrier(2)

    def first_use(number):
        start.wait(timeout=10)
        return _connect(destination, account, project).create_node_v2(
            "FieldSet", name=f"Concurrent-{number}",
            fields={"title": f"value-{number}", "count": number},
        )

    results = []
    errors = []
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(first_use, number) for number in (1, 2)]
        for future in futures:
            try:
                results.append(future.result(timeout=60))
            except Exception as exc:
                errors.append(exc)
    dprint(
        f"PROOF concurrent outcome: kind={kind!r} "
        f"created={[node.id for node in results]!r} "
        f"errors={[(type(exc).__name__, str(exc)) for exc in errors]!r}"
    )
    assert results, "no_first_use_succeeded"
    defaults = [graph for graph in _graphs(destination, account)
                if graph.name == "Default"]
    assert len(defaults) == 1
    graph_id = defaults[0].id
    saved = _download(destination, account, graph_id, root / "concurrent-proof")
    data = json.loads(
        (Path(saved.path) / "executions" / "Default.json").read_text()
    )
    assert all(node.id in data for node in results)
    if kind == "local":
        inventory = json.loads(
            (registration_root / "registrations" / "projects.json").read_text()
        )["projects"]
        assert len([row for row in inventory
                    if row["root"] == str(project.resolve())]) == 1
        assert set(json.loads(
            (project / "fragmint" / "graph_index" / "graphs.json").read_text()
        )) == {graph_id}
    else:
        user_root, registry = _server_registry(host, account)
        assert registry.is_file()
        assert len(list(user_root.rglob("root_graph.json"))) == 1
        assert {graph.id for graph in _graphs(destination, account)} == {graph_id}
    for error in errors:
        if kind == "local" and isinstance(error, FileExistsError):
            continue
        if kind == "remote" and (
            isinstance(error, RuntimeError)
            and str(error) == "register_default_graph_failed"
        ):
            continue
        raise error


if __name__ == "__main__":
    dotenv.load_dotenv()
    raise SystemExit(pytest.main([__file__]))
