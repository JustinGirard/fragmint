"""Static HTTP adapter over the NodeJobs /cmd transport."""

import asyncio
import copy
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

from ai_services.node_mcp import DeleteNodePayload, ExecuteArgs, NodeTarget
from ai_services.graph_node_management import GraphNodeManagement
from ai_services.nodes.merge_list import MergeList
from ai_services.nodes.replicate_node import ReplicateCachingComponent
from clients.python.client_auth import ClientAuth
from clients.python.client_data import ClientData, InvokeSpec, ServerSpec
from clients.python.client_service import ClientService
from nodejobs.dependencies.BaseService import BaseService
from nodejobs.dependencies.BaseSession import DataSession
from nodejobs.dependencies.field_set import FieldSet
from nodejobs.dependencies.graph_executor import GraphExecutionNode
from processing_graph.BaseProcessor import BaseProcessor

from .models import (
    CreateGraphRequest, CreateNodeRequest, DownloadGraphRequest, GetNodeRequest, GraphAssociation,
    GraphOperationRequest, ExecuteGraphRequest,
    GraphDownloadReceipt, GraphRecord, GraphUploadReceipt, HttpInvokeRequest,
    ListGraphsRequest, ListNodesRequest, LocalGraphIndex, LocalGraphRow, LocalGraphSave,
    LocalNodeDataSession, LocalNodeDependencies, LocalNodeEntry,
    LocalNodeSettings, NodeDetail, NodeRecord, ProfileFields, ProjectInventory,
    UploadGraphFileRequest, UploadGraphRequest,
)
from .registries import GraphRegistry, HttpGraphRegistry, LocalGraphRegistry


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
    def validate_repository(root, registration_root, *, server=False,
                            association=None):
        """Read-only reconciliation of declared graphs with managed storage.

        root is a local project directory, or an account's server user root
        when server=True. association, when supplied for a server check, is
        (HTTP host, account email, client local root).
        """
        root = Path(root).resolve()
        registration_root = Path(registration_root).resolve()
        problems = []
        if server:
            LocalDestination._validate_server_repository(
                root, registration_root, association, problems
            )
        else:
            LocalDestination._validate_local_repository(
                root, registration_root, problems
            )
        if problems:
            raise AssertionError(
                "repository_integrity_failed:\n" + "\n".join(problems)
            )

    @staticmethod
    def _repository_json(path, problems):
        if not path.is_file():
            problems.append(f"required_file_missing: expected={path}")
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, UnicodeError) as exc:
            problems.append(f"invalid_repository_json: path={path}: {exc}")
            return None

    @staticmethod
    def _validate_graph_files(graph_root, name, problems):
        save_path = graph_root / f"{name}_save.json"
        saved = LocalDestination._repository_json(save_path, problems)
        if saved is not None:
            try:
                LocalGraphSave(saved)
            except (TypeError, ValueError, KeyError) as exc:
                problems.append(f"invalid_graph_schema: path={save_path}: {exc}")
        execution_path = graph_root / "executions" / f"{name}.json"
        nodes = LocalDestination._repository_json(execution_path, problems)
        if nodes is None:
            return
        if not isinstance(nodes, dict):
            problems.append(f"invalid_execution_graph: path={execution_path}")
            return
        claimed = {}
        for node_id, raw in nodes.items():
            if node_id == "__outputs":
                if not isinstance(raw, dict):
                    problems.append(f"invalid_published_outputs: path={execution_path}")
                continue
            try:
                node = LocalNodeEntry(raw)
                node_root = (
                    graph_root / node.settings.data_session.root /
                    node.settings.cache_path
                )
                resolved = node_root.resolve()
                if not resolved.is_relative_to(graph_root.resolve()):
                    problems.append(
                        f"node_reference_outside_graph: node={node_id} "
                        f"expected_within={graph_root} actual={resolved}"
                    )
                elif node_root.is_symlink():
                    problems.append(f"node_representation_symlink: path={node_root}")
                elif resolved in claimed:
                    problems.append(
                        f"node_directory_collision: nodes={claimed[resolved]},{node_id} "
                        f"actual={resolved}"
                    )
                elif node_root.exists() and not node_root.is_dir():
                    problems.append(
                        f"node_directory_collision: node={node_id} "
                        f"expected_directory={node_root} actual_file={node_root}"
                    )
                else:
                    claimed[resolved] = node_id
                # Node cache files are initialized by execution, not creation.
            except (TypeError, ValueError, KeyError, AttributeError) as exc:
                problems.append(
                    f"invalid_declared_node: node={node_id} "
                    f"execution={execution_path}: {exc}"
                )
        for child in graph_root.iterdir():
            if child.name.startswith("nd_") and child.is_dir():
                if child.resolve() not in claimed:
                    problems.append(
                        f"unclaimed_node_directory: graph={graph_root} actual={child}"
                    )

    @staticmethod
    def _validate_local_repository(project, registration_root, problems):
        inventory_path = registration_root / "registrations" / "projects.json"
        raw = LocalDestination._repository_json(inventory_path, problems)
        if raw is None:
            return
        try:
            inventory = ProjectInventory(raw)
        except (TypeError, ValueError, KeyError) as exc:
            problems.append(f"invalid_project_registration: path={inventory_path}: {exc}")
            return
        matches = [row for row in inventory.projects
                   if Path(row.root).resolve() == project]
        if len(matches) != 1:
            problems.append(
                f"project_registration_count: project={project} "
                f"expected=1 actual={len(matches)}"
            )
            return
        graph_ids = matches[0].graph_ids
        if len(graph_ids) != len(set(graph_ids)):
            problems.append(f"duplicate_registered_graph_ids: project={project}")

        # The design boundary is independent of the current local write path.
        managed = project / ".fragmint-client"
        index_path = managed / "graph_index" / "graphs.json"
        rows = LocalDestination._repository_json(index_path, problems)
        visible = project / "fragmint"
        visible_index = visible / "graph_index" / "graphs.json"
        if visible_index.exists():
            problems.append(
                f"managed_index_outside_hidden_repository: "
                f"expected={index_path} actual={visible_index}"
            )
        # Read the misplaced index only to identify *actual* graph names and
        # locations in the error report; it never satisfies the hidden check.
        diagnostic = (LocalDestination._repository_json(visible_index, problems)
                      if visible_index.is_file() else {})
        if rows is not None and not isinstance(rows, dict):
            problems.append(f"invalid_graph_index: path={index_path}")
            rows = None
        if rows is not None and set(rows) != set(graph_ids):
            problems.append(
                f"graph_index_ids_mismatch: path={index_path} "
                f"registered={sorted(graph_ids)} indexed={sorted(rows)}"
            )
        for graph_id in graph_ids:
            expected = managed / "graphs" / graph_id
            actual = visible / "graphs" / graph_id
            if not expected.is_dir() or expected.is_symlink():
                problems.append(
                    f"registered_graph_missing_or_misplaced: id={graph_id} "
                    f"expected={expected} "
                    f"actual={actual if actual.exists() else '<missing>'}"
                )
            if actual.exists():
                problems.append(
                    f"managed_graph_outside_hidden_repository: "
                    f"id={graph_id} expected={expected} actual={actual}"
                )
            if rows is not None and graph_id in rows and expected.is_dir():
                try:
                    name = LocalGraphRow(rows[graph_id]).name
                except (TypeError, ValueError, KeyError) as exc:
                    problems.append(
                        f"invalid_graph_index_row: id={graph_id} "
                        f"path={index_path}: {exc}"
                    )
                else:
                    LocalDestination._validate_graph_files(expected, name, problems)
            if actual.is_dir() and isinstance(diagnostic, dict):
                if graph_id in diagnostic:
                    name = LocalGraphRow(diagnostic[graph_id]).name
                    LocalDestination._validate_graph_files(actual, name, problems)
        for base in (managed / "graphs", visible / "graphs"):
            if base.is_dir():
                for child in base.iterdir():
                    if child.is_dir() and child.name not in graph_ids:
                        problems.append(
                            f"unregistered_graph_directory: path={child}"
                        )
        for index in project.rglob("graph_index/graphs.json"):
            if index not in (index_path, visible_index):
                problems.append(
                    f"independent_nested_repository: expected={index_path} "
                    f"actual={index}"
                )

    @staticmethod
    def _validate_server_repository(user_root, registration_root,
                                    association, problems):
        registry_path = (
            user_root / "root_graph" / "executions" / "root_graph.json"
        )
        registry = LocalDestination._repository_json(registry_path, problems)
        if registry is None:
            return
        if not isinstance(registry, dict):
            problems.append(f"invalid_server_graph_registry: path={registry_path}")
            return
        graph_ids = set()
        for entry_id, entry in registry.items():
            try:
                metadata = entry["dependencies"]["set_data"]
                graph_id = metadata["graph_id"]
                name = metadata["graph_name"]
                declared = Path(metadata["root_path"]).resolve()
                if entry["clas"] != "GraphExecutionNode":
                    raise ValueError("unexpected_registry_node_class")
            except (TypeError, ValueError, KeyError) as exc:
                problems.append(
                    f"invalid_server_graph_record: entry={entry_id} "
                    f"path={registry_path}: {exc}"
                )
                continue
            expected = user_root / "graphs" / graph_id
            if graph_id in graph_ids:
                problems.append(f"duplicate_server_graph_id: id={graph_id}")
            graph_ids.add(graph_id)
            if declared != expected.resolve():
                problems.append(
                    f"server_graph_reference_mismatch: id={graph_id} "
                    f"expected={expected} actual={declared}"
                )
            if not expected.is_dir() or expected.is_symlink():
                problems.append(
                    f"server_graph_missing: id={graph_id} expected={expected} "
                    f"actual={declared if declared.exists() else '<missing>'}"
                )
            else:
                LocalDestination._validate_graph_files(expected, name, problems)
        graphs_root = user_root / "graphs"
        if graphs_root.is_dir():
            for child in graphs_root.iterdir():
                if child.is_dir() and child.name not in graph_ids:
                    problems.append(f"unregistered_server_graph_directory: path={child}")
        for nested in user_root.rglob("root_graph.json"):
            if nested != registry_path:
                problems.append(
                    f"independent_server_registry: expected={registry_path} "
                    f"actual={nested}"
                )
        if association is not None:
            host, account_email, client_root = association
            _, _, _, filename = HttpGraphRegistry._identity(
                host, account_email, client_root
            )
            path = (registration_root / "fragmint" /
                    "remote_graph_associations" / filename)
            raw = LocalDestination._repository_json(path, problems)
            if raw is not None:
                try:
                    record = GraphAssociation(raw)
                    if (record.host != host.rstrip("/").lower()
                            or record.account_email != account_email.strip().lower()
                            or Path(record.local_root).resolve()
                            != Path(client_root).resolve()
                            or record.graph_id not in graph_ids):
                        problems.append(
                            f"client_association_mismatch: path={path} "
                            f"expected_server_graph_ids={sorted(graph_ids)} "
                            f"actual_graph_id={record.graph_id}"
                        )
                except (TypeError, ValueError, KeyError) as exc:
                    problems.append(
                        f"invalid_client_association: path={path}: {exc}"
                    )

    @staticmethod
    def _index(d_root):
        return LocalGraphRegistry._index(d_root)

    @staticmethod
    def _project_root(d_request):
        if d_request.data_session is None:
            raise ValueError("local_data_session_required")
        root = Path(d_request.data_session.get_root())
        if not root.is_dir():
            raise FileNotFoundError(root)
        return root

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
            destination = d_root / ".fragmint-client" / "graphs" / graph_id
            if not source.is_dir():
                raise FileNotFoundError(source)
            if destination.exists():
                raise FileExistsError(destination)
            shutil.copytree(source, destination)
        cache = GraphRegistry.cache(d_root, ".fragmint-client/graph_index")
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
        d_root = LocalDestination._project_root(d_request)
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
        d_root = LocalDestination._project_root(d_request)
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
        destination = d_root / ".fragmint-client" / "graphs" / graph_id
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
        d_root = LocalDestination._project_root(d_request)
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
    def read_graph(graph_path):
        if not graph_path.resolve().is_relative_to(graph_path.parent.parent.resolve()):
            raise ValueError("local_graph_path_outside_root")
        return json.loads(graph_path.read_text(encoding="utf-8"))

    @staticmethod
    def graph_op(d_request):
        d_request = GraphOperationRequest(d_request)
        if d_request.op not in (
            "set_fields", "delete_node", "create_node", "inspect_node",
            "set_port_value", "add_connection",
            "remove_connection", "get_graph", "graph_invoke",
            "publish_output",
        ):
            raise ValueError(f"local_graph_op_unsupported:{d_request.op}")
        graph_root, row = LocalGraphRegistry.select(
            GraphRegistry.registration_root(),
            LocalDestination._project_root(d_request),
            d_request.id,
            d_request.account.email,
        )
        graph_path = graph_root / "executions" / f"{row.name}.json"
        graph = LocalDestination.read_graph(graph_path)
        if d_request.op == "get_graph":
            return {"status": "ok", "result": {"graph": graph}}
        if d_request.op == "graph_invoke":
            node_id = d_request.payload.get("node_id")
            if node_id is not None and (
                node_id not in graph or node_id == "__outputs"
            ):
                raise KeyError(node_id)
            execution_graph = copy.deepcopy(graph)
            context = {}
            class_map = d_request.execute_class_map or {}
            def load_class(class_name):
                if class_name not in class_map:
                    return None
                class_path = Path(class_map[class_name])
                if not class_path.is_file():
                    raise FileNotFoundError(class_path)
                spec = importlib.util.spec_from_file_location(
                    f"_fragmint_graph_invoke_{class_name}", class_path,
                )
                if spec is None or spec.loader is None:
                    raise ImportError(f"local_node_module_unloadable:{class_path}")
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                return getattr(module, class_name)

            for entry in execution_graph.values():
                if not isinstance(entry, dict) or "clas" not in entry:
                    continue
                class_name = entry["clas"]
                entry["settings"]["data_session"]["root"] = str(graph_root)
                if class_name in context:
                    continue
                if class_name not in class_map:
                    raise ValueError(f"local_node_class_not_mapped:{class_name}")
                context[class_name] = load_class(class_name)
            processor = BaseProcessor(execution_graph, context=context)
            for node in processor.instanceMap.values():
                if callable(getattr(node.inner_instance, "set_context", None)):
                    node.inner_instance.ctx = context
                    node.inner_instance.class_resolver = load_class
            result = processor.process(
                rootIn=node_id or "",
                skip_dependencies=d_request.payload.get(
                    "skip_dependencies", False,
                ),
            )
            persisted = LocalDestination.read_graph(graph_path)
            for executed_id, methods in result.items():
                if executed_id == "__outputs":
                    continue
                if executed_id in persisted and isinstance(methods, dict) and methods:
                    persisted[executed_id].setdefault("output", {}).update(methods)
            graph_path.write_text(
                json.dumps(persisted, indent=2) + "\n", encoding="utf-8",
            )
            if LocalDestination.read_graph(graph_path) != persisted:
                raise RuntimeError("local_graph_invoke_readback_failed")
            return {
                "status": "ok",
                "result": result[node_id] if node_id is not None else result,
            }
        if d_request.op == "inspect_node":
            node_id = d_request.payload["node_id"]
            return {
                "status": "ok",
                "result": GraphNodeManagement.inspect_node(graph, node_id),
            }
        if d_request.op == "create_node":
            payload = d_request.payload
            node_type = payload["clas"]
            method = payload.get("dep_method")
            arguments = payload.get("arguments")
            if arguments is not None and method is None:
                raise ValueError("graph_node_arguments_without_method")
            node_id = f"nd_{uuid.uuid4().hex[:8]}"
            graph[node_id] = {
                "name": payload["name"], "clas": node_type,
                "settings": {
                    "data_session": {"root": "./"}, "cache_path": node_id,
                },
                "dependencies": {method: dict(arguments or {})} if method is not None else {},
            }
            result = {"node_id": node_id}
        elif d_request.op == "set_port_value":
            result = GraphNodeManagement.set_port_value(graph, d_request.payload)
        elif d_request.op == "publish_output":
            result = GraphNodeManagement.publish_output(graph, d_request.payload)
        elif d_request.op == "add_connection":
            payload = d_request.payload
            source_id, destination_id = payload["src_node_id"], payload["dst_node_id"]
            if source_id not in graph or destination_id not in graph:
                raise KeyError("graph_connection_node_missing")
            source, destination = graph[source_id], graph[destination_id]
            source_methods = source.get("dependencies", {})
            if ((source_methods and payload["src_method"] not in source_methods)
                    or GraphNodeManagement.registered_method(destination) != payload["dst_method"]):
                raise ValueError("graph_connection_method_mismatch")
            destination["dependencies"][payload["dst_method"]][payload["dst_arg"]] = [
                "__ref", source_id, payload["src_method"], payload["src_slot"],
            ]
            result = {"dst_node_id": destination_id}
        elif d_request.op == "remove_connection":
            payload = d_request.payload
            destination_id = payload["dst_node_id"]
            if destination_id not in graph:
                raise KeyError(destination_id)
            node = graph[destination_id]
            if GraphNodeManagement.registered_method(node) != payload["dst_method"]:
                raise ValueError("graph_connection_method_mismatch")
            current = node["dependencies"][payload["dst_method"]].get(payload["dst_arg"])
            if not (isinstance(current, list) and len(current) == 4 and current[0] == "__ref"):
                raise ValueError("graph_connection_not_found")
            node["dependencies"][payload["dst_method"]][payload["dst_arg"]] = None
            result = {"dst_node_id": destination_id}
        elif d_request.op == "set_fields":
            payload = d_request.payload
            node_id = payload["node_id"]
            method = payload["dep_method"]
            values = payload["values"]
            if (not isinstance(method, str) or not method.strip()
                    or not isinstance(values, dict) or not values
                    or any(not isinstance(k, str) or not k.strip()
                           for k in values)):
                raise ValueError("invalid_set_fields_payload")
            if node_id not in graph:
                raise KeyError(node_id)
            dependencies = graph[node_id].setdefault("dependencies", {})
            fields = dependencies.setdefault(method, {})
            if not isinstance(fields, dict):
                raise ValueError("local_graph_dep_method_not_object")
            fields.update(values)
            result = {
                "node_id": node_id,
                "dep_method": method,
                "updated_fields": list(values),
            }
        else:
            payload = DeleteNodePayload(d_request.payload)
            if payload.node_id not in graph:
                raise KeyError(payload.node_id)

            def scrub(value):
                if isinstance(value, list):
                    if (len(value) >= 4 and value[0] == "__ref"
                            and value[1] == payload.node_id):
                        if payload.replacement_value is not None:
                            return payload.replacement_value
                        if payload.allow_null:
                            return None
                        raise ValueError(
                            "delete_node: inbound __ref requires "
                            "replacement_value or allow_null"
                        )
                    return [scrub(item) for item in value]
                if isinstance(value, dict):
                    return {key: scrub(item) for key, item in value.items()}
                return value

            for node_id, node in graph.items():
                if node_id != "__outputs" and isinstance(node, dict):
                    node["dependencies"] = scrub(node.get("dependencies") or {})
            if isinstance(graph.get("__outputs"), dict):
                graph["__outputs"] = scrub(graph["__outputs"])
            graph.pop(payload.node_id)
            result = {"deleted_node_id": payload.node_id}

        graph_path.write_text(json.dumps(graph, indent=2) + "\n", encoding="utf-8")
        if LocalDestination.read_graph(graph_path) != graph:
            raise RuntimeError("local_graph_readback_failed")
        return {
            "status": "ok",
            "result": result,
        }

    @staticmethod
    def execute_graph(d_request):
        d_request = ExecuteGraphRequest(d_request)
        graph_root, row = LocalGraphRegistry.select(
            GraphRegistry.registration_root(),
            LocalDestination._project_root(d_request),
            d_request.id,
            d_request.account.email,
        )
        graph_path = graph_root / "executions" / f"{row.name}.json"
        runner = GraphExecutionNode({
            "data_session": DataSession({
                DataSession.f_root: str(graph_root),
                DataSession.f_unlocked: True,
            }),
            "cache_path": "execution",
        })
        runner.ctx = {
            "MergeList": MergeList,
            "ReplicateCachingComponent": ReplicateCachingComponent,
        }
        return runner.execute(LocalDestination.read_graph(graph_path))

    @staticmethod
    def execute_node(graph_path, target, method, payload, class_map,
                     *, persist_graph_result=True):
        if not class_map or target.class_name not in class_map:
            raise ValueError("local_node_class_not_mapped")
        graph = LocalDestination.read_graph(graph_path)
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
        if not persist_graph_result:
            return result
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
        d_root = LocalDestination._project_root(d_request)
        d_graph_path = LocalGraphRegistry.default_graph_path(
            GraphRegistry.registration_root(), d_root, d_request.account.email
        )
        d_graph = LocalDestination.read_graph(d_graph_path)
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
        d_root = LocalDestination._project_root(d_request)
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
    def list_nodes(d_request):
        d_request = ListNodesRequest(d_request)
        d_root = LocalDestination._project_root(d_request)
        graph_root, graph_row = LocalGraphRegistry.select(
            GraphRegistry.registration_root(), d_root,
            d_request.id, d_request.account.email,
        )
        graph = LocalDestination.read_graph(
            graph_root / "executions" / f"{graph_row.name}.json"
        )
        return [
            NodeRecord({
                NodeRecord.id: node_id,
                NodeRecord.name: entry["name"],
                NodeRecord.type: entry["clas"],
            })
            for node_id, entry in graph.items()
            if node_id != "__outputs"
        ]

    @staticmethod
    def _create_graph(d_root, d_index, d_rows, graph_id, name, account_email):
        graph_root = d_root / ".fragmint-client" / "graphs" / graph_id
        (graph_root / "executions").mkdir(parents=True, exist_ok=False)
        (graph_root / f"{name}_save.json").write_text(
            json.dumps(
                LocalGraphSave({LocalGraphSave.nodes: []}),
                separators=(",", ": "),
            ) + "\n",
            encoding="utf-8",
        )
        (graph_root / "executions" / f"{name}.json").write_text(
            "{}\n", encoding="utf-8",
        )
        d_rows[graph_id] = LocalGraphRow({
            LocalGraphRow.name: name,
            LocalGraphRow.owner: account_email.strip().lower(),
        })
        d_index.save_cache_path("graphs.json", d_rows)
        if {
            d_id: LocalGraphRow(d_row)
            for d_id, d_row in d_index.load_cache_path("graphs.json").items()
        } != d_rows:
            raise RuntimeError("local_index_readback_failed")
        LocalGraphRegistry.register(
            GraphRegistry.registration_root(), d_root, graph_id,
        )
        return GraphRecord({
            GraphRecord.id: graph_id,
            GraphRecord.name: name,
        })

    @staticmethod
    def create_graph(d_request):
        d_request = CreateGraphRequest(d_request)
        d_root = LocalDestination._project_root(d_request)
        d_index, d_rows = LocalDestination._index(d_root)
        return LocalDestination._create_graph(
            d_root, d_index, d_rows, f"graph-{uuid.uuid4().hex}",
            d_request.name, d_request.account.email,
        )

    @staticmethod
    def create_node(d_request):
        d_request = CreateNodeRequest(d_request)
        d_root = LocalDestination._project_root(d_request)
        d_account = d_request.account
        d_graph_id = "default-" + hashlib.sha256(
            d_account.email.strip().lower().encode()
        ).hexdigest()[:24]
        d_index = GraphRegistry.cache(d_root, ".fragmint-client/graph_index")
        if d_index.load_cache_path("graphs.json") is None:
            if (d_root / ".fragmint-index").is_dir():
                LocalDestination._migrate_legacy(d_root)
            else:
                for ancestor in d_root.resolve().parents:
                    if (
                        ancestor / ".fragmint-client" / "graph_index" / "graphs.json"
                    ).is_file():
                        raise ValueError("nested_local_project_registry")
                    if (
                        ancestor / "fragmint" / "graph_index" / "graphs.json"
                    ).is_file():
                        raise ValueError("nested_local_project_registry")
                d_index.save_cache_path("graphs.json", {})
        d_index, d_rows = LocalDestination._index(d_root)
        if d_graph_id not in d_rows:
            LocalDestination._create_graph(
                d_root, d_index, d_rows, d_graph_id, "Default", d_account.email,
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
