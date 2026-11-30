"""Stage 2 local and remote registry parity against real storage."""

import json
from pathlib import Path
import warnings

import dotenv
import pytest
from PIL import Image
from ai_services.nodes import field_set
from ai_services.nodes import replicate_node
from nodejobs.dependencies import python_command

from nodejobs.dependencies.BaseSession import DataSession
from nodejobs.dependencies.BaseData import BaseData
from nodejobs.dependencies.CachingComponent import CachingComponent
from ai_services.node_mcp import ExecuteArgs, NodeTarget

from fragmint import Fragmint
from fragmint.client.models import (
    AccountCredentials, ConnectionSpec, CreateNodeRequest, ListGraphsRequest,
    DownloadGraphRequest, NodeDefinition,
)
from fragmint.client.registries import (
    GraphRegistry, HttpGraphRegistry, LocalGraphRegistry,
)


DEBUG = True


def dprint(*args, **kwargs):
    if DEBUG:
        print(*args, **kwargs)


def test_registration_root_defaults_to_user_storage(monkeypatch, tmp_path):
    monkeypatch.delenv("FRAGMINT_ROOT", raising=False)
    assert GraphRegistry.registration_root() == (Path.home() / ".fragmint").resolve()
    monkeypatch.setenv("FRAGMINT_ROOT", str(tmp_path / "fragmint_root"))
    assert GraphRegistry.registration_root() == (tmp_path / "fragmint_root").resolve()


def _node_call(value, target=None):
    data = {ExecuteArgs.args: {"value": value}}
    if target is not None:
        data[ExecuteArgs.data_session] = target
    return BaseData(data)


def _connection(destination, account, session_root, cache_path=None, *, kind):
    return Fragmint.connect(ConnectionSpec({
        ConnectionSpec.host: None if kind == "local" else str(destination),
        ConnectionSpec.account: account,
        ConnectionSpec.data_session: DataSession({
            DataSession.f_root: str(destination if kind == "local" else session_root),
            DataSession.f_unlocked: True,
        }),
        ConnectionSpec.cache_path: cache_path,
        ConnectionSpec.execute_class_map: (
            {"FieldSet": str(Path(field_set.__file__).resolve())}
            if kind == "local" else None
        ),
    }))


def _destinations(host, test_account, monkeypatch):
    root = Path(host.root)
    registration_root = root / "fragmint_root"
    monkeypatch.setenv("FRAGMINT_ROOT", str(registration_root))
    account = AccountCredentials({
        AccountCredentials.email: test_account.email,
        AccountCredentials.token: test_account.token,
    })
    contexts = []
    for name, destination in (
        ("local", root / "local-project"),
        ("remote", host.url),
    ):
        project = root / f"{name}-project"
        project.mkdir(exist_ok=True)
        if name == "local":
            destination.mkdir(exist_ok=True)
        created = Fragmint.create_node(CreateNodeRequest({
            CreateNodeRequest.host: None if name == "local" else str(destination),
            CreateNodeRequest.data_session: (
                DataSession({DataSession.f_root: str(destination), DataSession.f_unlocked: True})
                if name == "local" else None
            ),
            CreateNodeRequest.account: account,
            CreateNodeRequest.node: NodeDefinition({
                NodeDefinition.type: "FieldSet",
                NodeDefinition.name: "Profile",
                NodeDefinition.fields: {"title": "Stage 2", "count": 2},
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
        matching = [graph for graph in graphs if graph.name == "Default"]
        assert len(matching) == 1
        graph_id = matching[0].id
        connection = _connection(
            destination, account, project, cache_path=created.id, kind=name
        )
        if name == "remote":
            connection.bind_graph(graph_id)
        contexts.append((name, destination, project, graph_id, connection))
    return registration_root, account, contexts


def _direct_select(registration_root, account, context, project=None):
    name, destination, bound_project, graph_id, _ = context
    if name == "local":
        return LocalGraphRegistry.select(
            registration_root, destination, graph_id, account.email
        )
    return HttpGraphRegistry.select(
        registration_root, str(destination), account.email,
        project if project is not None else bound_project,
    )


def _connection_select(context):
    name, _, _, graph_id, connection = context
    if name == "local":
        return connection.select_graph(graph_id)
    return connection.select_graph()


def _verify_contexts(contexts, repository_integrity):
    for name, destination, project, _, _ in contexts:
        repository_integrity(
            destination if name == "local" else project,
            name, bound=name == "remote",
        )


def test_both_destinations_reject_missing_registration(
    host, test_account, monkeypatch, repository_integrity
):
    registration_root, account, contexts = _destinations(
        host, test_account, monkeypatch
    )
    for context in contexts:
        name, destination, project, graph_id, _ = context
        if name == "local":
            path = registration_root / "registrations" / "projects.json"
        else:
            files = list(
                (registration_root / "fragmint" /
                 "remote_graph_associations").glob("association-*.json")
            )
            assert len(files) == 1
            path = files[0]
        original = path.read_bytes()
        path.unlink()
        error = (
            "local_project_not_registered" if name == "local"
            else "remote_graph_binding_missing"
        )
        with pytest.raises(ValueError, match=error):
            _direct_select(registration_root, account, context)
        with pytest.raises(ValueError, match=error):
            _connection_select(context)
        assert not path.exists()
        path.write_bytes(original)
        assert _direct_select(registration_root, account, context)
        dprint(
            f"PROOF missing registration rejected: destination={name!r} "
            f"graph_id={graph_id!r}"
        )
    _verify_contexts(contexts, repository_integrity)


def test_both_destinations_reopen_named_records(
    host, test_account, monkeypatch, repository_integrity
):
    registration_root, account, contexts = _destinations(
        host, test_account, monkeypatch
    )
    for context in contexts:
        name, destination, project, graph_id, connection = context
        direct = _direct_select(registration_root, account, context)
        assert _connection_select(context) == direct
        reopened = _connection(destination, account, project, kind=name)
        if name == "local":
            index_path = (
                destination / ".fragmint-client" / "graph_index" / "graphs.json"
            )
            inventory_path = (
                registration_root / "registrations" / "projects.json"
            )
            assert graph_id in json.loads(index_path.read_text())
            inventory = json.loads(inventory_path.read_text())
            assert any(
                row["root"] == str(destination.resolve())
                and graph_id in row["graph_ids"]
                for row in inventory["projects"]
            )
            assert reopened.select_graph(graph_id) == direct
            index = GraphRegistry.cache(destination, ".fragmint-client/graph_index")
            original = index.load_cache_path("graphs.json")
            index.save_cache_path(
                "graphs.json",
                {key: row for key, row in original.items()
                 if key != graph_id},
            )
            with pytest.raises(KeyError):
                _direct_select(registration_root, account, context)
            assert graph_id not in index.load_cache_path("graphs.json")
            index.save_cache_path("graphs.json", original)
        else:
            association_dir = (
                registration_root / "fragmint" /
                "remote_graph_associations"
            )
            files = list(association_dir.glob("association-*.json"))
            assert len(files) == 1
            saved = json.loads(files[0].read_text(encoding="utf-8"))
            assert saved["graph_id"] == graph_id
            assert saved["local_root"] == str(project.resolve())
            assert account.token not in files[0].read_text(encoding="utf-8")
            assert reopened.select_graph() == direct
        dprint(
            f"PROOF named record reopened: destination={name!r} "
            f"graph_id={graph_id!r}"
        )
    _verify_contexts(contexts, repository_integrity)


def test_both_destinations_have_no_current_selection(
    host, test_account, monkeypatch, repository_integrity
):
    registration_root, account, contexts = _destinations(
        host, test_account, monkeypatch
    )
    for context in contexts:
        name, destination, project, graph_id, connection = context
        first = _direct_select(registration_root, account, context)
        assert _connection_select(context) == first
        if name == "local":
            other = Path(host.root) / "unregistered-local-project"
            other.mkdir()
            with pytest.raises(ValueError, match="local_project_not_registered"):
                LocalGraphRegistry.select(
                    registration_root, other, graph_id, account.email
                )
            assert connection.bind_graph(graph_id) == first
        else:
            other = Path(host.root) / "unmapped-remote-project"
            other.mkdir()
            with pytest.raises(ValueError, match="remote_graph_binding_missing"):
                _direct_select(
                    registration_root, account, context, project=other
                )
            assert connection.bind_graph(graph_id) == first
        assert _direct_select(registration_root, account, context) == first
        assert _connection_select(context) == first
        dprint(
            f"PROOF selection isolated: destination={name!r} "
            f"graph_id={graph_id!r}"
        )
    _verify_contexts(contexts, repository_integrity)


def test_both_destinations_cache_method_warnings(
    host, test_account, monkeypatch, repository_integrity
):
    _, _, contexts = _destinations(host, test_account, monkeypatch)
    for name, _, project, graph_id, _ in contexts:
        cache = GraphRegistry.cache(project, "cache-method-check")
        expected = {"graph_id": graph_id, "destination": name}
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", DeprecationWarning)
            cache.save_cache_path("named.json", expected)
            assert cache.load_cache_path("named.json") == expected
        assert not [
            warning for warning in caught
            if issubclass(warning.category, DeprecationWarning)
        ]
        assert (
            project / "cache-method-check" / "named.json"
        ).is_file()

        with pytest.warns(
            DeprecationWarning, match="save_cache is pending deprecation"
        ):
            cache.save_cache("generated", expected)
        with pytest.warns(
            DeprecationWarning, match="load_cache is pending deprecation"
        ):
            assert cache.load_cache("generated") == expected
        generated = cache._generate_cache_filepath("generated", None)
        assert (
            project / "cache-method-check" / generated
        ).is_file()
        dprint(
            f"PROOF cache methods: destination={name!r} "
            f"named='named.json' generated={generated!r}"
        )
    _verify_contexts(contexts, repository_integrity)


def test_both_destinations_reopen_registered_graph_selection(
    host, test_account, monkeypatch, repository_integrity
):
    registration_root, account, contexts = _destinations(
        host, test_account, monkeypatch
    )
    for context in contexts:
        name, destination, project, graph_id, _ = context
        reopened = _connection(destination, account, project, kind=name)
        if name == "local":
            graph_path = LocalGraphRegistry.default_graph_path(
                registration_root, destination, account.email
            )
            assert graph_path == (
                destination / ".fragmint-client" / "graphs" / graph_id /
                "executions" / "Default.json"
            )
            assert graph_path.is_file()
            assert reopened.select_graph(graph_id)[0] == graph_path.parent.parent

            original = graph_path.read_bytes()
            graph_path.unlink()
            with pytest.raises(FileNotFoundError):
                LocalGraphRegistry.default_graph_path(
                    registration_root, destination, account.email
                )
            assert not graph_path.exists()
            graph_path.write_bytes(original)

            inventory_path = (
                registration_root / "registrations" / "projects.json"
            )
            inventory = inventory_path.read_bytes()
            inventory_path.unlink()
            with pytest.raises(ValueError, match="local_project_not_registered"):
                LocalGraphRegistry.default_graph_path(
                    registration_root, destination, account.email
                )
            assert not inventory_path.exists()
            inventory_path.write_bytes(inventory)
            assert LocalGraphRegistry.default_graph_path(
                registration_root, destination, account.email
            ) == graph_path
        else:
            selected = HttpGraphRegistry.select(
                registration_root, str(destination), account.email, project
            )
            assert selected.graph_id == graph_id
            assert reopened.select_graph() == selected
        dprint(
            f"PROOF registered graph reopened: destination={name!r} "
            f"graph_id={graph_id!r}"
        )
    _verify_contexts(contexts, repository_integrity)


def test_both_destinations_stage4_selection_and_local_write(
    host, test_account, monkeypatch, repository_integrity
):
    registration_root, account, contexts = _destinations(
        host, test_account, monkeypatch
    )
    for name, destination, project, graph_id, connection in contexts:
        reopened = _connection(destination, account, project, kind=name)
        if name == "local":
            graph_path = LocalGraphRegistry.default_graph_path(
                registration_root, destination, account.email
            )
            graph_before = json.loads(graph_path.read_text(encoding="utf-8"))
            assert len(graph_before) == 1
            node_id = next(iter(graph_before))
            result = connection.FieldSet.set_data(_node_call("hello"))
            assert result["value"] == "hello"
            saved = json.loads(graph_path.read_text(encoding="utf-8"))
            assert saved[node_id]["dependencies"]["set_data"] == {
                "value": "hello"
            }
            assert reopened.select_graph(graph_id)[0] == graph_path.parent.parent
            assert json.loads(graph_path.read_text(encoding="utf-8")) == saved
            dprint(
                f"PROOF local FieldSet persisted: graph_id={graph_id!r} "
                f"node_id={node_id!r} value={result['value']!r}"
            )
        else:
            assert reopened.select_graph().graph_id == graph_id
            graphs = Fragmint.list_graphs(ListGraphsRequest({
                ListGraphsRequest.host: str(destination),
                ListGraphsRequest.account: account,
            }))
            assert len([graph for graph in graphs if graph.id == graph_id]) == 1
            dprint(f"PROOF remote graph still listed: graph_id={graph_id!r}")
    _verify_contexts(contexts, repository_integrity)


def test_both_destinations_stage4_reject_invalid_local_calls(
    host, test_account, monkeypatch, repository_integrity
):
    registration_root, account, contexts = _destinations(
        host, test_account, monkeypatch
    )
    for name, destination, project, graph_id, connection in contexts:
        if name == "local":
            graph_path = LocalGraphRegistry.default_graph_path(
                registration_root, destination, account.email
            )
            original = graph_path.read_bytes()
            with pytest.raises(AttributeError, match="local_node_method_not_found"):
                connection.FieldSet.unsupported_method(_node_call("hello"))
            with pytest.raises(ValueError, match="node_target_outside_connection"):
                connection.FieldSet.set_data(
                    _node_call("hello", {
                        NodeTarget.root_path: str(
                            Path(host.root) / "unmapped-local-override"
                        ),
                        NodeTarget.cache_path: "ignored",
                        NodeTarget.class_path: "",
                        NodeTarget.class_name: "FieldSet",
                    }),
                )
            graph_path.write_text("{}\n", encoding="utf-8")
            with pytest.raises(
                ValueError, match="local_node_selection_ambiguous_or_missing"
            ):
                connection.FieldSet.set_data(_node_call("hello"))
            graph = json.loads(original)
            node = next(iter(graph.values()))
            graph["second-node"] = node
            graph_path.write_text(
                json.dumps(graph) + "\n", encoding="utf-8"
            )
            with pytest.raises(
                ValueError, match="local_node_selection_ambiguous_or_missing"
            ):
                connection.FieldSet.set_data(_node_call("hello"))
            assert json.loads(graph_path.read_text(encoding="utf-8")) == graph
            graph_path.write_bytes(original)
            dprint(f"PROOF invalid local calls rejected: graph_id={graph_id!r}")
        else:
            assert connection.select_graph().graph_id == graph_id
            graphs = Fragmint.list_graphs(ListGraphsRequest({
                ListGraphsRequest.host: str(destination),
                ListGraphsRequest.account: account,
            }))
            assert len([graph for graph in graphs if graph.id == graph_id]) == 1
            dprint(f"PROOF remote selection unchanged: graph_id={graph_id!r}")
    _verify_contexts(contexts, repository_integrity)


def test_both_destinations_stage5_execute_selected_graph(
    host, test_account, monkeypatch, repository_integrity
):
    registration_root, account, contexts = _destinations(
        host, test_account, monkeypatch
    )
    for name, destination, project, graph_id, connection in contexts:
        original_session_root = connection.data_session.get_root()
        if name == "local":
            result = connection.FieldSet.set_data(_node_call("stage5"))
            assert result["value"] == "stage5"
            graph_path = LocalGraphRegistry.default_graph_path(
                registration_root, destination, account.email
            )
            graph = json.loads(graph_path.read_text(encoding="utf-8"))
            assert len(graph) == 1
            node = next(iter(graph.values()))
            assert node["dependencies"]["set_data"]["value"] == "stage5"
            dprint(f"PROOF local Stage 5 parity: graph_id={graph_id!r}")
        else:
            dprint(
                "PROOF outbound execute contract: "
                f"data_session_key={ExecuteArgs.data_session!r} "
                f"target_alias={ExecuteArgs.target!r} "
                f"graph_id={graph_id!r}"
            )
            result = connection.FieldSet.set_data(_node_call("stage5"))
            if result.get("reason") == "command_not_allowed":
                proof = result["details"]["permission_proof"]
                dprint(
                    "PROOF remote execute permission decision: "
                    f"command_id={proof['command_id']!r} "
                    f"command_access={proof['command_access']!r} "
                    f"op_command_id={proof['op_command_id']!r} "
                    f"op_command_access={proof['op_command_access']!r}"
                )
            response_shape = {
                "keys": sorted(result),
                "status": result.get("status"),
                "error": result.get("error"),
                "reason": result.get("reason"),
                "reason_detail": result.get("reason_detail"),
                "error_code": (
                    result["error"].get("code")
                    if isinstance(result.get("error"), dict) else None
                ),
            }
            dprint(f"PROOF remote execute response shape: {response_shape!r}")
            assert result.get("value") == "stage5", response_shape
            override_root = project / "mapped-remote-override"
            override_root.mkdir()
            connection.bind_graph(graph_id, project_root=override_root)
            override = {
                NodeTarget.root_path: str(override_root),
                NodeTarget.cache_path: connection.spec.cache_path,
                NodeTarget.class_path: "",
                NodeTarget.class_name: "FieldSet",
            }
            original_override = override.copy()
            override_result = connection.FieldSet.set_data(
                _node_call("override", override)
            )
            assert override_result["value"] == "override"
            assert override == original_override
            assert HttpGraphRegistry.select(
                registration_root, str(destination), account.email,
                override_root
            ).graph_id == graph_id
            unmapped = override | {
                NodeTarget.root_path: str(
                    Path(host.root) / "unmapped-remote-override"
                )
            }
            with pytest.raises(
                ValueError, match="node_target_outside_connection"
            ):
                connection.FieldSet.set_data(
                    _node_call("rejected", unmapped)
                )
            dprint(
                f"PROOF remote HTTP graph execution: graph_id={graph_id!r} "
                f"override_root={str(override_root)!r}"
            )
        assert connection.data_session.get_root() == original_session_root
    _verify_contexts(contexts, repository_integrity)


def test_both_destinations_python_command_concatenates_inline_code(
    host, test_account, monkeypatch, repository_integrity
):
    root = Path(host.root)
    monkeypatch.setenv("FRAGMINT_ROOT", str(root / "fragmint_root"))
    account = AccountCredentials({
        AccountCredentials.email: test_account.email,
        AccountCredentials.token: test_account.token,
    })
    for name, destination in (
        ("local", root / "python-command-project"),
        ("remote", host.url),
    ):
        if name == "local":
            destination.mkdir()
        created = Fragmint.create_node(CreateNodeRequest({
            CreateNodeRequest.host: None if name == "local" else str(destination),
            CreateNodeRequest.data_session: (
                DataSession({DataSession.f_root: str(destination), DataSession.f_unlocked: True})
                if name == "local" else None
            ),
            CreateNodeRequest.account: account,
            CreateNodeRequest.node: NodeDefinition({
                NodeDefinition.type: "PythonCommand",
                NodeDefinition.name: "Hello concatenation",
                NodeDefinition.fields: {"job_id": "hello_concat"},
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
        matching = [graph for graph in graphs if graph.name == "Default"]
        assert len(matching) == 1
        graph_id = matching[0].id
        project = root / f"{name}-python-command-session"
        project.mkdir()
        connection = _connection(
            destination, account, project, cache_path=created.id, kind=name
        )
        connection.spec.execute_class_map = {
            "PythonCommand": str(Path(python_command.__file__).resolve()),
        }
        if name == "remote":
            connection.bind_graph(graph_id)

        result = connection.PythonCommand.run_command(BaseData({
            ExecuteArgs.args: {
                "script": (
                    "def main(**kwargs):\n"
                    "    return {'message': kwargs['left'] + kwargs['right']}\n"
                ),
                "job_id": "hello_concat",
                "left": "Hello, ",
                "right": "world!",
            },
        }))
        assert result == {"message": "Hello, world!"}

        downloaded = connection.run(__command=["download_graph"], payload={
            DownloadGraphRequest.id: graph_id,
            DownloadGraphRequest.destination: str(project / "downloaded-graph"),
        })
        graph_path = Path(downloaded.path) / "executions" / "Default.json"
        saved = json.loads(graph_path.read_text(encoding="utf-8"))
        assert saved[created.id]["clas"] == "PythonCommand"
        assert saved[created.id]["name"] == "Hello concatenation"
        dprint(
            f"PROOF inline PythonCommand: destination={name!r} "
            f"node_id={created.id!r} result={result!r}"
        )
        repository_integrity(
            destination if name == "local" else project,
            name, bound=name == "remote",
        )


def test_both_destinations_replicate_node_generates_image(
    host, test_account, monkeypatch, repository_integrity
):
    root = Path(host.root)
    monkeypatch.setenv("FRAGMINT_ROOT", str(root / "fragmint_root"))
    account = AccountCredentials({
        AccountCredentials.email: test_account.email,
        AccountCredentials.token: test_account.token,
    })
    for name, destination in (
        ("local", root / "replicate-project"),
        ("remote", host.url),
    ):
        if name == "local":
            destination.mkdir()
        created = Fragmint.create_node(CreateNodeRequest({
            CreateNodeRequest.host: None if name == "local" else str(destination),
            CreateNodeRequest.data_session: (
                DataSession({DataSession.f_root: str(destination), DataSession.f_unlocked: True})
                if name == "local" else None
            ),
            CreateNodeRequest.account: account,
            CreateNodeRequest.node: NodeDefinition({
                NodeDefinition.type: "ReplicateCachingComponent",
                NodeDefinition.name: "Generated Image",
                NodeDefinition.fields: {"job_id": "replicate_image"},
            }),
        }))
        project = root / f"{name}-replicate-session"
        project.mkdir()
        connection = _connection(
            destination, account, project, cache_path=created.id, kind=name,
        )
        connection.spec.execute_class_map = {
            "ReplicateCachingComponent": str(
                Path(replicate_node.__file__).resolve()
            ),
        }
        if name == "remote":
            graphs = Fragmint.list_graphs(ListGraphsRequest({
                ListGraphsRequest.host: str(destination),
                ListGraphsRequest.account: account,
            }))
            matching = [graph for graph in graphs if graph.name == "Default"]
            assert len(matching) == 1
            connection.bind_graph(matching[0].id)
        result = connection.ReplicateCachingComponent.run_prediction(BaseData({
            ExecuteArgs.args: {
                "query": {
                    "prompt": "A small watercolor lighthouse beside a calm sea",
                },
                "call_params": {
                    "model_name": "black-forest-labs/flux-schnell",
                    "overwrite": True,
                },
            },
        }))
        assert isinstance(result["Output"], list)
        assert len(result["Output"]) == 1
        if name == "remote":
            reference = Path(result["Output"][0])
            assert reference.is_absolute()
            assert reference.parts[1] == created.id
            downloaded = connection.run(__command=["download_graph"], payload={
                DownloadGraphRequest.id: matching[0].id,
                DownloadGraphRequest.destination: str(project / "replicate-graph"),
            })
            image_path = (Path(downloaded.path) / reference.relative_to("/")).resolve()
            assert image_path.is_relative_to(Path(downloaded.path).resolve())
        else:
            image_path = Path(result["Output"][0]).resolve()
            assert image_path.is_relative_to(root.resolve())
        assert image_path.is_file()
        assert image_path.stat().st_size > 0
        with Image.open(image_path) as image:
            image.verify()

        if name == "local":
            graph_path = LocalGraphRegistry.default_graph_path(
                root / "fragmint_root", destination, account.email
            )
            saved = json.loads(graph_path.read_text(encoding="utf-8"))
            assert saved[created.id]["dependencies"]["run_prediction"] == result
        dprint(
            f"PROOF real Replicate image: destination={name!r} "
            f"node_id={created.id!r} image_path={str(image_path)!r}"
        )
        repository_integrity(
            destination if name == "local" else project,
            name, bound=name == "remote",
        )


if __name__ == "__main__":
    dotenv.load_dotenv()
    raise SystemExit(pytest.main([__file__]))
