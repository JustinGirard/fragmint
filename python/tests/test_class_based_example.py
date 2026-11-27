"""Class-based graph-node example for local and real HTTP destinations."""

from pathlib import Path

import dotenv
import pytest
from PIL import Image

from ai_services.node_mcp import ExecuteArgs, NodeTarget
from ai_services.nodes import field_set, replicate_node
from nodejobs.dependencies import python_command
from nodejobs.dependencies.BaseData import BaseData
from nodejobs.dependencies.BaseSession import DataSession

from fragmint import Fragmint
from fragmint.client.models import (
    AccountCredentials, ConnectionSpec, CreateNodeRequest,
    DownloadGraphRequest, ListGraphsRequest, NodeDefinition,
)


DEBUG = True


def dprint(*args, **kwargs):
    if DEBUG:
        print(*args, **kwargs)


def test_class_based_fieldset_python_and_image(
    host, test_account, monkeypatch, repository_integrity
):
    root = Path(host.root)
    monkeypatch.setenv("FRAGMINT_ROOT", str(root / "fragmint_root"))
    account = AccountCredentials({
        AccountCredentials.email: test_account.email,
        AccountCredentials.token: test_account.token,
    })

    for name, destination in (
        ("local", root / "example-project"),
        ("remote", host.url),
    ):
        if name == "local":
            destination.mkdir()
        project = root / f"{name}-example-session"
        project.mkdir()
        dprint(f"PROOF example setup: destination={name!r} host={str(destination)!r}")

        nodes = {
            node_type: Fragmint.create_node(CreateNodeRequest({
                CreateNodeRequest.host: None if name == "local" else str(destination),
                CreateNodeRequest.data_session: (
                    DataSession({DataSession.f_root: str(destination), DataSession.f_unlocked: True})
                    if name == "local" else None
                ),
                CreateNodeRequest.account: account,
                CreateNodeRequest.node: NodeDefinition({
                    NodeDefinition.type: node_type,
                    NodeDefinition.fields: fields,
                }),
            }))
            for node_type, fields in (
                ("FieldSet", {"title": "Hello", "count": 1}),
                ("PythonCommand", {"job_id": "example_concat"}),
                ("ReplicateCachingComponent", {"job_id": "example_image"}),
            )
        }
        connection = Fragmint.connect(ConnectionSpec({
            ConnectionSpec.host: None if name == "local" else str(destination),
            ConnectionSpec.account: account,
            ConnectionSpec.data_session: DataSession({
                DataSession.f_root: str(destination if name == "local" else project),
                DataSession.f_unlocked: True,
            }),
            ConnectionSpec.execute_class_map: (
                {
                    "FieldSet": str(Path(field_set.__file__).resolve()),
                    "PythonCommand": str(Path(python_command.__file__).resolve()),
                    "ReplicateCachingComponent": str(
                        Path(replicate_node.__file__).resolve()
                    ),
                }
                if name == "local" else None
            ),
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
        if name == "remote":
            connection.bind_graph(graph_id)

        fieldset = connection.FieldSet({
            NodeTarget.cache_path: nodes["FieldSet"].id,
        })
        field_result = fieldset.set_data(BaseData({
            "value": "hello",
        }))
        assert field_result["value"] == "hello"
        dprint(f"PROOF FieldSet: destination={name!r} value={field_result['value']!r}")

        python_node = connection.PythonCommand({
            NodeTarget.cache_path: nodes["PythonCommand"].id,
        })
        python_result = python_node.run_command(BaseData({
            "script": (
                "def main(**kwargs):\n"
                "    return {'message': kwargs['left'] + kwargs['right']}\n"
            ),
            "job_id": "example_concat",
            "left": "Hello, ",
            "right": "world!",
        }))
        assert python_result == {"message": "Hello, world!"}
        dprint(f"PROOF PythonCommand: destination={name!r} result={python_result!r}")

        image_node = connection.ReplicateCachingComponent({
            NodeTarget.cache_path: nodes["ReplicateCachingComponent"].id,
        })
        image_result = image_node.run_prediction(BaseData({
            "query": {
                "prompt": "A small watercolor lighthouse beside a calm sea",
            },
            "call_params": {
                "model_name": "black-forest-labs/flux-schnell",
                "overwrite": True,
            },
        }))
        assert len(image_result["Output"]) == 1
        if name == "remote":
            reference = Path(image_result["Output"][0])
            assert reference.is_absolute()
            assert reference.parts[1] == nodes["ReplicateCachingComponent"].id
            downloaded = connection.graph_ops.download_graph({
                DownloadGraphRequest.id: graph_id,
                DownloadGraphRequest.destination: str(project / "example-graph"),
            })
            image_path = (
                Path(downloaded.path) / reference.relative_to("/")
            ).resolve()
            assert image_path.is_relative_to(Path(downloaded.path).resolve())
        else:
            image_path = Path(image_result["Output"][0]).resolve()
            assert image_path.is_relative_to(root.resolve())
        assert image_path.is_file()
        with Image.open(image_path) as image:
            image.verify()
        dprint(f"PROOF image: destination={name!r} path={str(image_path)!r}")
        repository_integrity(
            destination if name == "local" else project,
            name, bound=name == "remote",
        )


if __name__ == "__main__":
    dotenv.load_dotenv()
    raise SystemExit(pytest.main([__file__]))
