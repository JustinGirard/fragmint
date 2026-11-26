"""Static HTTP adapter over the NodeJobs /cmd transport."""

import asyncio
import hashlib
import importlib.util
import io
import json
from pathlib import Path
from pathlib import PurePosixPath
import shutil
from urllib.parse import urlsplit
import uuid
import zipfile

from ai_services.node_mcp import ExecuteArgs, NodeTarget
from clients.python.client_auth import ClientAuth
from clients.python.client_data import ClientData, InvokeSpec, ServerSpec
from clients.python.client_service import ClientService
from nodejobs.dependencies.BaseService import BaseService
from nodejobs.dependencies.BaseSession import DataSession
from nodejobs.dependencies.field_set import FieldSet

from .models import (
    CreateNodeRequest, DownloadGraphRequest, GetNodeRequest,
    GraphDownloadReceipt, GraphRecord, GraphUploadReceipt, HttpInvokeRequest,
    ListGraphsRequest, LocalGraphIndex, LocalGraphRow, LocalGraphSave,
    LocalNodeDataSession, LocalNodeDependencies, LocalNodeEntry,
    LocalNodeSettings, NodeDetail, NodeRecord, ProfileFields,
    UploadGraphFileRequest, UploadGraphRequest,
)
from .registries import GraphRegistry, LocalGraphRegistry


class HttpExecuteData(ExecuteArgs):
    target: NodeTarget


class HttpDestination(BaseService):
    @classmethod
    def get_command_map(cls):
        return {
            "invoke": {
                "required_args": ["d_request"],
                "method": cls.invoke,
            },
        }

    @staticmethod
    def invoke(d_request):
        d_request = HttpInvokeRequest(d_request)
        parsed = urlsplit(d_request.host)
        if (parsed.scheme != "http" or not parsed.hostname or parsed.port is None
                or parsed.path not in ("", "/") or parsed.query or parsed.fragment
                or parsed.username or parsed.password):
            raise ValueError("invalid_http_host")
        invocation = d_request.invocation
        if invocation.command_id == "execute":
            data = HttpExecuteData(invocation.data | {
                HttpExecuteData.target: invocation.data[ExecuteArgs.data_session],
            })
            invocation = InvokeSpec(invocation | {InvokeSpec.data: data})
        d_server = ServerSpec({
            ServerSpec.host: parsed.hostname,
            ServerSpec.port: parsed.port,
            ServerSpec.base_url: d_request.host.rstrip("/"),
            ServerSpec.path: "/cmd",
        })
        d_service = ClientService(
            ClientData({ClientData.servers: {
                d_request.invocation.server_alias: d_server,
            }}),
            ClientAuth(d_request.account),
        )
        try:
            return asyncio.run(d_service.invoke_async(invocation))
        finally:
            d_service.close()


class LocalDestination(BaseService):
    @staticmethod
    def _index(d_root):
        return LocalGraphRegistry._index(d_root)

    @staticmethod
    def _migrate_legacy(d_root):
        legacy = FieldSet({
            FieldSet.data_session: DataSession({
                DataSession.f_root: str(d_root.resolve()),
                DataSession.f_unlocked: True,
            }),
            FieldSet.cache_path: ".fragmint-index",
        })
        stored = legacy.load_cache(LocalGraphIndex.graphs)
        if stored is None:
            stored = legacy.get_data()
            if stored is None:
                return
            stored = LocalGraphIndex(stored).graphs
        rows = {
            graph_id: LocalGraphRow(row) for graph_id, row in stored.items()
        }
        for graph_id in rows:
            source = d_root / "graphs" / graph_id
            destination = d_root / "fragmint" / "graphs" / graph_id
            if not source.is_dir():
                raise FileNotFoundError(source)
            if destination.exists():
                raise FileExistsError(destination)
            shutil.copytree(source, destination)
        cache = GraphRegistry.cache(d_root, "fragmint/graph_index")
        cache.save_cache_path("graphs.json", rows)
        if {
            graph_id: LocalGraphRow(row)
            for graph_id, row in cache.load_cache_path("graphs.json").items()
        } != rows:
            raise RuntimeError("local_index_readback_failed")
        for graph_id in rows:
            LocalGraphRegistry.register(
                GraphRegistry.registration_root(), d_root, graph_id
            )

    @classmethod
    def get_command_map(cls):
        return {
            "create_node": {
                "required_args": ["d_request"],
                "method": cls.create_node,
            },
            "list_graphs": {
                "required_args": ["d_request"],
                "method": cls.list_graphs,
            },
            "get_node": {
                "required_args": ["d_request"],
                "method": cls.get_node,
            },
            "download_graph": {
                "required_args": ["d_request"],
                "method": cls.download_graph,
            },
            "upload_graph": {
                "required_args": ["d_request"],
                "method": cls.upload_graph,
            },
            "upload_graph_file": {
                "required_args": ["d_request"],
                "method": cls.upload_graph_file,
            },
        }

    @staticmethod
    def upload_graph_file(d_request):
        d_request = UploadGraphFileRequest(d_request)
        d_root = Path(d_request.host)
        if not d_root.is_dir():
            raise FileNotFoundError(d_root)
        parts = PurePosixPath(d_request.path).parts
        if (not parts or d_request.path.startswith(("/", "\\"))
                or "\\" in d_request.path
                or any(part in ("", ".", "..") for part in parts)):
            raise ValueError("unsafe_graph_file_path")
        graph_root, _ = LocalGraphRegistry.select(
            GraphRegistry.registration_root(), d_root, d_request.id,
            d_request.account.email,
        )
        file_path = graph_root.joinpath(*parts)
        if not file_path.resolve().is_relative_to(graph_root.resolve()):
            raise ValueError("unsafe_graph_file_path")
        raw = Path(d_request.source).read_bytes()
        if not raw:
            raise ValueError("empty_upload")
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_bytes(raw)
        if file_path.read_bytes() != raw:
            raise RuntimeError("local_graph_file_readback_failed")
        return GraphUploadReceipt({
            GraphUploadReceipt.size: len(raw),
            GraphUploadReceipt.sha256: hashlib.sha256(raw).hexdigest(),
        })

    @staticmethod
    def upload_graph(d_request):
        d_request = UploadGraphRequest(d_request)
        d_root = Path(d_request.host)
        if not d_root.is_dir():
            raise FileNotFoundError(d_root)
        source = Path(d_request.source)
        manifest = json.loads(
            (source / "__graph_package_info.json").read_text(encoding="utf-8")
        )
        old_name = manifest["source_graph_name"]
        old_save = f"{old_name}_save.json"
        old_execution = f"executions/{old_name}.json"
        if (manifest["canonical_save_filename"] != old_save
                or manifest["canonical_execution_rel_path"] != old_execution):
            raise ValueError("graph_package_manifest_mismatch")
        if not (source / old_save).is_file():
            raise FileNotFoundError(source / old_save)
        if not (source / old_execution).is_file():
            raise FileNotFoundError(source / old_execution)
        graph_id = f"graph-{uuid.uuid4().hex}"
        d_index, d_rows = LocalDestination._index(d_root)
        destination = d_root / "fragmint" / "graphs" / graph_id
        shutil.copytree(source, destination)
        (destination / old_save).rename(
            destination / f"{d_request.name}_save.json"
        )
        (destination / old_execution).rename(
            destination / "executions" / f"{d_request.name}.json"
        )
        (destination / "__graph_package_info.json").unlink()
        d_rows[graph_id] = LocalGraphRow({
            LocalGraphRow.name: d_request.name,
            LocalGraphRow.owner: d_request.account.email.strip().lower(),
        })
        d_index.save_cache_path("graphs.json", d_rows)
        if {
            d_id: LocalGraphRow(d_row)
            for d_id, d_row in d_index.load_cache_path("graphs.json").items()
        } != d_rows:
            raise RuntimeError("local_index_readback_failed")
        LocalGraphRegistry.register(
            GraphRegistry.registration_root(), d_root, graph_id
        )
        return GraphRecord({
            GraphRecord.id: graph_id,
            GraphRecord.name: d_request.name,
        })

    @staticmethod
    def download_graph(d_request):
        d_request = DownloadGraphRequest(d_request)
        d_root = Path(d_request.host)
        if not d_root.is_dir():
            raise FileNotFoundError(d_root)
        source, d_row = LocalGraphRegistry.select(
            GraphRegistry.registration_root(), d_root, d_request.id,
            d_request.account.email,
        )
        destination = Path(d_request.destination)
        shutil.copytree(source, destination)
        manifest = {
            "source_graph_id": d_request.id,
            "source_graph_name": d_row.name,
            "canonical_save_filename": f"{d_row.name}_save.json",
            "canonical_execution_rel_path": f"executions/{d_row.name}.json",
            "source_graph_root_path": f"<gid-{d_request.id}->",
        }
        (destination / "__graph_package_info.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8",
        )
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(destination.rglob("*")):
                if path.is_file():
                    archive.write(path, path.relative_to(destination).as_posix())
        raw = buffer.getvalue()
        return GraphDownloadReceipt({
            GraphDownloadReceipt.graph_id: d_request.id,
            GraphDownloadReceipt.path: str(destination),
            GraphDownloadReceipt.size: len(raw),
            GraphDownloadReceipt.sha256: hashlib.sha256(raw).hexdigest(),
        })

    @staticmethod
    def execute_node(graph_path, target, method, payload, class_map):
        if not class_map or target.class_name not in class_map:
            raise ValueError("local_node_class_not_mapped")
        graph = json.loads(graph_path.read_text(encoding="utf-8"))
        matches = [
            (node_id, LocalNodeEntry(node))
            for node_id, node in graph.items()
            if LocalNodeEntry(node).clas == target.class_name
            and LocalNodeEntry(node).settings.cache_path == target.cache_path
        ]
        if len(matches) != 1:
            raise ValueError("local_node_selection_ambiguous_or_missing")
        node_id, node = matches[0]
        class_path = Path(class_map[target.class_name])
        if not class_path.is_file():
            raise FileNotFoundError(class_path)
        spec = importlib.util.spec_from_file_location(
            f"_fragmint_local_{target.class_name}", class_path
        )
        if spec is None or spec.loader is None:
            raise ImportError(f"local_node_module_unloadable: {class_path}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        component_class = getattr(module, target.class_name)
        component = component_class({
            "data_session": DataSession({
                DataSession.f_root: str(graph_path.parent.parent),
                DataSession.f_unlocked: True,
            }),
            "cache_path": node.settings.cache_path,
        })
        handler = getattr(component, method, None)
        if not callable(handler):
            raise AttributeError(f"local_node_method_not_found: {method}")
        result = handler(**payload)
        if isinstance(result, dict) and "error" in result:
            raise RuntimeError(result["error"])
        persisted = (
            {key: value for key, value in result.items() if key != "_as_json"}
            if isinstance(result, dict) else result
        )
        node.dependencies.update({method: persisted})
        graph[node_id] = node
        graph_path.write_text(
            json.dumps(graph, indent=2) + "\n", encoding="utf-8"
        )
        saved = LocalNodeEntry(json.loads(
            graph_path.read_text(encoding="utf-8")
        )[node_id])
        if saved.dependencies[method] != persisted:
            raise RuntimeError("local_node_readback_failed")
        return result

    @staticmethod
    def get_node(d_request):
        d_request = GetNodeRequest(d_request)
        d_root = Path(d_request.host)
        if not d_root.is_dir():
            raise FileNotFoundError(d_root)
        d_graph_path = LocalGraphRegistry.default_graph_path(
            GraphRegistry.registration_root(), d_root, d_request.account.email
        )
        d_graph = json.loads(d_graph_path.read_text(encoding="utf-8"))
        d_node = LocalNodeEntry(d_graph[d_request.id])
        return NodeDetail({
            NodeDetail.id: d_request.id,
            NodeDetail.name: d_node.name,
            NodeDetail.type: d_node.clas,
            NodeDetail.data: ProfileFields(d_node.dependencies.set_data),
        })

    @staticmethod
    def list_graphs(d_request):
        d_request = ListGraphsRequest(d_request)
        d_root = Path(d_request.host)
        if not d_root.is_dir():
            raise FileNotFoundError(d_root)
        _, d_rows = LocalDestination._index(d_root)
        return [
            GraphRecord({
                GraphRecord.id: d_id,
                GraphRecord.name: d_row.name,
            })
            for d_id, d_row in d_rows.items()
            if d_row.owner == d_request.account.email.strip().lower()
            and LocalGraphRegistry.select(
                GraphRegistry.registration_root(), d_root, d_id,
                d_request.account.email,
            )
        ]

    @staticmethod
    def create_node(d_request):
        d_request = CreateNodeRequest(d_request)
        d_root = Path(d_request.host)
        if not d_root.is_dir():
            raise FileNotFoundError(d_root)
        d_account = d_request.account
        d_graph_id = "default-" + hashlib.sha256(
            d_account.email.strip().lower().encode()
        ).hexdigest()[:24]
        d_index = GraphRegistry.cache(d_root, "fragmint/graph_index")
        if d_index.load_cache_path("graphs.json") is None:
            if (d_root / ".fragmint-index").is_dir():
                LocalDestination._migrate_legacy(d_root)
            else:
                for ancestor in d_root.resolve().parents:
                    if (
                        ancestor / "fragmint" / "graph_index" / "graphs.json"
                    ).is_file():
                        raise ValueError("nested_local_project_registry")
                d_index.save_cache_path("graphs.json", {})
        d_index, d_rows = LocalDestination._index(d_root)
        if d_graph_id not in d_rows:
            d_graph_root = d_root / "fragmint" / "graphs" / d_graph_id
            (d_graph_root / "executions").mkdir(parents=True, exist_ok=False)
            (d_graph_root / "Default_save.json").write_text(
                json.dumps(
                    LocalGraphSave({LocalGraphSave.nodes: []}),
                    separators=(",", ": "),
                ) + "\n",
                encoding="utf-8",
            )
            (d_graph_root / "executions" / "Default.json").write_text(
                "{}\n", encoding="utf-8",
            )
            d_rows[d_graph_id] = LocalGraphRow({
                LocalGraphRow.name: "Default",
                LocalGraphRow.owner: d_account.email.strip().lower(),
            })
            d_index.save_cache_path("graphs.json", d_rows)
            if {
                d_id: LocalGraphRow(d_row)
                for d_id, d_row in d_index.load_cache_path("graphs.json").items()
            } != d_rows:
                raise RuntimeError("local_index_readback_failed")
            LocalGraphRegistry.register(
                GraphRegistry.registration_root(), d_root, d_graph_id
            )
        d_graph_path = LocalGraphRegistry.default_graph_path(
            GraphRegistry.registration_root(), d_root, d_account.email
        )
        d_graph = {
            d_id: LocalNodeEntry(d_node)
            for d_id, d_node in json.loads(
                d_graph_path.read_text(encoding="utf-8")
            ).items()
        }
        d_node_id = f"nd_{uuid.uuid4().hex[:8]}"
        d_graph[d_node_id] = LocalNodeEntry({
            LocalNodeEntry.name: d_request.node.name,
            LocalNodeEntry.clas: d_request.node.type,
            LocalNodeEntry.settings: LocalNodeSettings({
                LocalNodeSettings.data_session: LocalNodeDataSession({
                    LocalNodeDataSession.root: "./",
                }),
                LocalNodeSettings.cache_path: d_node_id,
            }),
            LocalNodeEntry.dependencies: LocalNodeDependencies({
                LocalNodeDependencies.set_data: d_request.node.fields,
            }),
        })
        d_graph_path.write_text(
            json.dumps(d_graph, indent=2) + "\n", encoding="utf-8",
        )
        if {
            d_id: LocalNodeEntry(d_node)
            for d_id, d_node in json.loads(
                d_graph_path.read_text(encoding="utf-8")
            ).items()
        } != d_graph:
            raise RuntimeError("local_graph_readback_failed")
        return NodeRecord({
            NodeRecord.id: d_node_id,
            NodeRecord.name: d_request.node.name,
            NodeRecord.type: d_request.node.type,
        })
