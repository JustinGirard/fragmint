"""Real-HTTP graph transfer journey against an isolated Node MCP host."""

import hashlib
import json
from pathlib import Path
import pytest
from ai_services.nodes import field_set
from ai_services.node_mcp import NodeTarget
from ai_services.node_mcp import ExecuteArgs
from nodejobs.dependencies.BaseData import BaseData
from nodejobs.dependencies.BaseSession import DataSession

from fragmint import Fragmint
from fragmint.client.client import FragmintConnection
from fragmint.client.models import (
    AccountCredentials,
    ConnectionSpec,
    CreateNodeRequest,
    NodeDefinition,
    GetNodeRequest,
    ListGraphsRequest,
    DownloadGraphRequest,
    UploadGraphRequest,
    UploadGraphFileRequest,
)

Create = CreateNodeRequest
Node = NodeDefinition
Get = GetNodeRequest
List = ListGraphsRequest
Download = DownloadGraphRequest
Upload = UploadGraphRequest
UploadFile = UploadGraphFileRequest


DEBUG = True


def dprint(*a, **k):
    if DEBUG:
        print(*a, **k)


def test_developer_can_take_a_node_and_graph_full_circle(
    host, test_account, monkeypatch, repository_integrity
):
    d_root = Path(host.root)
    monkeypatch.setenv("FRAGMINT_ROOT", str(d_root / "fragmint_root"))
    for d_name, d_destination in (
        ("http", host.url),
        ("local", str(d_root / "local-client")),
    ):
        d_artifacts = d_root / f"client-{d_name}"
        d_artifacts.mkdir()
        if d_name == "local":
            Path(d_destination).mkdir()
        dprint(f"PROOF client destination: kind={d_name!r} destination={d_destination!r}")
        run_node_graph_journey(d_destination, test_account, d_artifacts, d_name)
        repository_integrity(
            d_destination if d_name == "local" else d_artifacts,
            d_name, bound=d_name == "http",
        )


def run_node_graph_journey(destination, test_account, d_artifacts, kind):
    d_account = AccountCredentials({
        AccountCredentials.email: test_account.email,
        AccountCredentials.token: test_account.token,
    })

    # 1. Static call: one complete request; no graph setup for the first node.
    d_created_node = Fragmint.create_node(Create({
        Create.host: None if kind == "local" else destination,
        Create.data_session: (
            DataSession({
                DataSession.f_root: str(destination), DataSession.f_unlocked: True,
            }) if kind == "local" else None
        ),
        Create.account: d_account,
        Create.node: {
            Node.type: "FieldSet",
            Node.name: "Profile",
            Node.fields: {"title": "Hello", "count": 2},
        },
    }))
    d_connection = Fragmint.connect(ConnectionSpec({
        ConnectionSpec.host: None if kind == "local" else destination,
        ConnectionSpec.account: d_account,
        ConnectionSpec.data_session: DataSession({
            DataSession.f_root: str(
                destination if kind == "local" else d_artifacts
            ),
            DataSession.f_unlocked: True,
        }),
        ConnectionSpec.execute_class_map: (
            {"FieldSet": str(Path(field_set.__file__).resolve())}
            if Path(destination).is_dir() else None
        ),
    }))
    d_default_graphs = [
        d_graph for d_graph in d_connection.run(__command=["list_graphs"])
        if d_graph.name == "Default"
    ]
    assert len(d_default_graphs) == 1, d_default_graphs
    d_graph_id = d_default_graphs[0].id
    if not Path(destination).is_dir():
        d_binding = d_connection.bind_graph(d_graph_id)
        assert d_binding.graph_id == d_graph_id
    dprint(f"PROOF created node: graph_id={d_graph_id!r} node_id={d_created_node.id!r}")

    # 2. Read with a separate operation to prove the created fields persisted.
    d_saved = d_connection.run(__command=["get_node"], payload={
        Get.id: d_created_node.id,
    })
    assert d_saved.data == {"title": "Hello", "count": 2}
    dprint(f"PROOF node edit persisted: node_id={d_created_node.id!r}")

    # 3. Download the entire graph through Node MCP's ticketed package API.
    d_download = d_connection.run(__command=["download_graph"], payload={
        Download.id: d_graph_id,
        Download.destination: str(d_artifacts / "default-graph"),
    })
    d_source_graph = json.loads(
        (Path(d_download.path) / "executions" / "Default.json").read_text()
    )
    assert list(d_source_graph) == [d_created_node.id]
    d_source_node = d_source_graph[d_created_node.id]
    assert d_source_node["name"] == "Profile"
    assert d_source_node["clas"] == "FieldSet"
    assert d_source_node["settings"]["data_session"]["root"] == "./"
    assert d_source_node["settings"]["cache_path"] == d_created_node.id
    assert d_source_node["dependencies"]["set_data"] == {"title": "Hello", "count": 2}
    assert set(d_source_node) == {"name", "clas", "settings", "dependencies"}
    dprint(f"PROOF graph downloaded: graph_id={d_graph_id!r} path={d_download.path!r}")

    # 4. Upload that editable local graph directory under a new identity.
    d_restored = d_connection.run(__command=["upload_graph"], payload={
        Upload.source: d_download.path, Upload.name: "Restored Project",
    })
    assert d_restored.id != d_graph_id
    d_restored_download = d_connection.run(__command=["download_graph"], payload={
        Download.id: d_restored.id,
        Download.destination: str(d_artifacts / "restored-graph"),
    })
    d_restored_graph = json.loads(
        (Path(d_restored_download.path) / "executions" / "Restored Project.json").read_text()
    )
    assert d_restored_graph == d_source_graph
    dprint(f"PROOF graph restored: source={d_graph_id!r} copy={d_restored.id!r}")

    # 5. Upload real local bytes into the restored graph.
    d_test_bytes = b"Fragmint real HTTP graph asset\x00\xff"
    d_test_file = d_artifacts / "example.bin"
    d_test_file.write_bytes(d_test_bytes)
    d_receipt = d_connection.run(__command=["upload_graph_file"], payload={
        UploadFile.id: d_restored.id,
        UploadFile.source: str(d_test_file),
        UploadFile.path: "assets/example.bin",
    })
    assert d_receipt.size == len(d_test_bytes)
    assert d_receipt.sha256 == hashlib.sha256(d_test_bytes).hexdigest()
    dprint(f"PROOF upload bytes: size={d_receipt.size!r} sha256={d_receipt.sha256!r}")

    # 6. Download the graph again to verify server-persisted file bytes.
    d_asset_download = d_connection.run(__command=["download_graph"], payload={
        Download.id: d_restored.id,
        Download.destination: str(d_artifacts / "graph-with-asset"),
    })
    assert (Path(d_asset_download.path) / "assets" / "example.bin").read_bytes() == d_test_bytes
    d_with_asset_graph = json.loads(
        (Path(d_asset_download.path) / "executions" / "Restored Project.json").read_text()
    )
    assert d_with_asset_graph == d_source_graph
    dprint(f"PROOF graph asset downloaded: graph_id={d_restored.id!r}")

    # 7. Re-upload the downloaded graph and verify both node and file survived.
    d_round_trip = d_connection.run(__command=["upload_graph"], payload={
        Upload.source: d_asset_download.path, Upload.name: "Round Trip",
    })
    assert d_round_trip.id not in {d_graph_id, d_restored.id}
    d_round_trip_download = d_connection.run(__command=["download_graph"], payload={
        Download.id: d_round_trip.id,
        Download.destination: str(d_artifacts / "round-trip"),
    })
    d_round_trip_root = Path(d_round_trip_download.path)
    assert (d_round_trip_root / "assets" / "example.bin").read_bytes() == d_test_bytes
    d_round_trip_graph = json.loads(
        (d_round_trip_root / "executions" / "Round Trip.json").read_text()
    )
    assert d_round_trip_graph == d_source_graph
    dprint(f"PROOF graph round trip: graph_id={d_round_trip.id!r}")

    # Verify the retained inspection set before the host fixture tears down.
    for name in ("default-graph", "restored-graph", "graph-with-asset", "round-trip"):
        assert (d_artifacts / name / "__graph_package_info.json").is_file()
    assert d_test_file.read_bytes() == d_test_bytes
    dprint(f"PROOF retained node and asset artifacts: root={d_artifacts!s}")
    graph_call = BaseData({
        ExecuteArgs.data_session: {NodeTarget.cache_path: d_created_node.id},
        ExecuteArgs.args: {"value": "hello"},
    })
    with pytest.raises((ValueError, TypeError)):
        d_connection.FieldSet.set_data(BaseData({
            ExecuteArgs.args: {"value": "hello"},
        }))
    d_output = d_connection.FieldSet.set_data(graph_call)
    dprint(f"PROOF FieldSet set_data response: {d_output!r}")
    assert d_output.get("value") == "hello", d_output
    dprint(f"PROOF FieldSet set_data output: value={d_output['value']!r}")
    bound = Fragmint.connect(ConnectionSpec({
        ConnectionSpec.host: None if kind == "local" else destination,
        ConnectionSpec.account: d_account,
        ConnectionSpec.data_session: DataSession({
            DataSession.f_root: str(
                destination if kind == "local" else d_artifacts
            ),
            DataSession.f_unlocked: True,
        }),
        ConnectionSpec.cache_path: d_created_node.id,
        ConnectionSpec.execute_class_map: (
            {"FieldSet": str(Path(field_set.__file__).resolve())}
            if Path(destination).is_dir() else None
        ),
    }))
    assert bound.FieldSet.set_data(BaseData({
        ExecuteArgs.args: {"value": "hello"},
    }))["value"] == "hello"
    assert Fragmint.FieldSet.set_data(BaseData(
        graph_call | {FragmintConnection.spec: d_connection.spec}
    ))["value"] == "hello"
    dprint(f"PROOF graph/node/static call parity: node_id={d_created_node.id!r}")
    d_written = d_connection.run(__command=["download_graph"], payload={
        Download.id: d_graph_id,
        Download.destination: str(d_artifacts / "after-set-data"),
    })
    d_written_graph = json.loads(
        (Path(d_written.path) / "executions" / "Default.json").read_text()
    )
    assert d_created_node.id in d_written_graph
    if not Path(destination).is_dir():
        values_files = list((
            d_artifacts.parent / ".node_mcp_server" / "user_data"
        ).glob(f"*/graphs/{d_graph_id}/{d_created_node.id}/*.json"))
        assert len(values_files) == 1, values_files
        assert json.loads(values_files[0].read_text())["value"] == "hello"
        dprint(f"PROOF remote FieldSet persisted: graph_id={d_graph_id!r} value='hello'")



if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__]))
