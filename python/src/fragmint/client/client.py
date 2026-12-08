"""Static Fragmint operations over destination adapters."""

import base64
import hashlib
import io
from functools import partial
from pathlib import Path, PurePosixPath
import re
import stat
import time
from urllib.parse import urlsplit
import uuid
import zipfile

from ai_services.node_mcp import (
    AddGraphArgs, CreateNodePayload, DownloadTicketStatusArgs, ExecuteArgs,
    NodeTarget,
    FinalizeUploadArgs, GraphOpArgs, InstallGraphPackageArgs, ListGraphsArgs,
    PrepareDownloadArgs, RegisterGraphByIdArgs, RegisterUploadArgs,
    RequestDownloadBytesArgs, SetFieldsPayload, UploadChunkArgs,
)
from ai_services.graph_node_management import GraphNodeManagement
from clients.python.client_data import InvokeSpec
from nodejobs.dependencies.BaseData import BaseData
from nodejobs.dependencies.BaseService import BaseService
from nodejobs.dependencies.BaseSession import DataSession
from nodejobs.dependencies.CachingComponent import CachingComponent

from .destinations import HttpDestination, LocalDestination
from .registries import GraphRegistry, HttpGraphRegistry, LocalGraphRegistry
from .models import (
    AccountCredentials, ConnectionSpec, CreateGraphRequest, CreateNodeRequest, DownloadBytesResult, DownloadGraphRequest,
    DownloadTicketResult, GraphDownloadReceipt, GraphFileResult, GraphListResult,
    GraphNodeEntry, GraphBoundNode, GraphOperationResult, GraphReadResult, GraphRecord,
    GraphOperationRequest, ExecuteGraphRequest, GraphRegistrationResult, GraphUploadReceipt,
    GetNodeRequest, HttpInvokeRequest,
    ListGraphsRequest, ListNodesRequest, NodeDetail, NodeRecord, PreparedDownload, InstallResult,
    NodeDefinition, UploadGraphFileRequest, UploadGraphRequest, UploadResult,
)


class _NodeMethods:
    def __init__(self, invoke, *, resolve_name=False):
        self.invoke = invoke
        self.resolve_name = resolve_name

    def __call__(self, data_session):
        return _NodeMethods(
            lambda method, args, **kwargs: self.invoke(method, BaseData({
                ExecuteArgs.data_session: data_session,
                ExecuteArgs.args: args,
            }), **kwargs),
            resolve_name=self.resolve_name,
        )

    def __getattr__(self, method):
        if method.startswith("_"):
            raise AttributeError(method)

        def call(data):
            if self.resolve_name:
                return self.invoke(method, BaseData(data), resolve_name=True)
            return self.invoke(method, BaseData(data))

        return call


class FragmintMeta(type):
    def __getattr__(cls, name):
        if name.startswith("_"):
            raise AttributeError(name)
        if name.endswith("_v2"):
            node_type = name[:-3]

            def bind(cache_path, *, connection):
                if not isinstance(connection, FragmintConnection):
                    raise TypeError("connection_must_be_fragmint_connection")
                return connection._bind_node_v2(node_type, cache_path)

            return bind

        def invoke(method, data):
            if (FragmintConnection.spec in data
                    and isinstance(data.get(ExecuteArgs.data_session), dict)
                    and FragmintConnection.spec in data[ExecuteArgs.data_session]):
                raise ValueError("duplicate_static_connection_spec")
            spec = (
                data[FragmintConnection.spec]
                if FragmintConnection.spec in data
                else data[ExecuteArgs.data_session][FragmintConnection.spec]
            )
            return getattr(
                getattr(cls.connect(ConnectionSpec(spec)), name),
                method,
            )(data)

        return _NodeMethods(invoke)


class Fragmint(BaseService, metaclass=FragmintMeta):
    @staticmethod
    def _reject_local_host(host):
        if host is not None and urlsplit(host).scheme != "http":
            raise ValueError("local_host_not_allowed")

    @classmethod
    def get_command_map(cls):
        return {
            "create_graph": {
                "required_args": ["d_request"],
                "method": cls.create_graph,
                "request_type": CreateGraphRequest,
            },
            "create_node": {
                "required_args": ["d_request"],
                "method": cls.create_node,
                "request_type": CreateNodeRequest,
            },
            "graph_op": {
                "required_args": ["d_request"],
                "method": cls.graph_op,
                "request_type": GraphOperationRequest,
            },
            "execute_graph": {
                "required_args": ["d_request"],
                "method": cls.execute_graph,
                "request_type": ExecuteGraphRequest,
            },
            "list_graphs": {
                "required_args": ["d_request"],
                "method": cls.list_graphs,
                "request_type": ListGraphsRequest,
            },
            "list_nodes": {
                "required_args": ["d_request"],
                "method": cls.list_nodes,
                "request_type": ListNodesRequest,
            },
            "get_node": {
                "required_args": ["d_request"],
                "method": cls.get_node,
                "request_type": GetNodeRequest,
            },
            "download_graph": {
                "required_args": ["d_request"],
                "method": cls.download_graph,
                "request_type": DownloadGraphRequest,
            },
            "upload_graph": {
                "required_args": ["d_request"],
                "method": cls.upload_graph,
                "request_type": UploadGraphRequest,
            },
            "upload_graph_file": {
                "required_args": ["d_request"],
                "method": cls.upload_graph_file,
                "request_type": UploadGraphFileRequest,
            },
        }

    @staticmethod
    def connect(d_spec):
        return Fragmint._connect_spec(ConnectionSpec(d_spec))

    @staticmethod
    def _connect_spec(d_spec):
        d_spec = ConnectionSpec(d_spec)
        Fragmint._reject_local_host(d_spec.host)
        d_connection = FragmintConnection({
            CachingComponent.data_session: d_spec.data_session,
            CachingComponent.cache_path: ".fragmint-client",
            FragmintConnection.spec: d_spec,
        })
        d_connection.awake()
        return d_connection

    @staticmethod
    def connect_v2(
        host=None, *, root_path=None, email=None, token=None, account=None,
        data_session=None, execute_class_map=None,
    ):
        if root_path is not None and data_session is not None:
            raise ValueError("duplicate_connection_context")
        if root_path is not None:
            data_session = DataSession({
                DataSession.f_root: str(root_path),
                DataSession.f_unlocked: True,
            })
        if data_session is None:
            raise ValueError("connection_target_required")
        if account is not None and (email is not None or token is not None):
            raise ValueError("duplicate_account_credentials")
        if account is None:
            if email is None or token is None:
                raise ValueError("account_credentials_required")
            account = AccountCredentials({
                AccountCredentials.email: email,
                AccountCredentials.token: token,
            })
        return Fragmint._connect_spec(ConnectionSpec({
            ConnectionSpec.host: str(host) if host is not None else None,
            ConnectionSpec.account: account,
            ConnectionSpec.data_session: data_session,
            ConnectionSpec.execute_class_map: execute_class_map,
        }))

    @staticmethod
    def invoke(d_request, command_id, data):
        invocation = InvokeSpec({
            InvokeSpec.server_alias: "local",
            InvokeSpec.command_id: command_id,
            InvokeSpec.data: data,
        })
        if command_id == "execute":
            invocation.timeout_s = 120.0
        return HttpDestination.invoke(HttpInvokeRequest(
            d_request | {
                HttpInvokeRequest.invocation: invocation,
            }
        ))

    @staticmethod
    def graph_op(d_request):
        d_request = GraphOperationRequest(d_request)
        Fragmint._reject_local_host(d_request.host)
        if d_request.host is None:
            return LocalDestination.graph_op(d_request)
        matching = [
            graph for graph in Fragmint.list_graphs(ListGraphsRequest(d_request))
            if graph.id == d_request.id
        ]
        if len(matching) != 1:
            raise ValueError("graph_not_registered_for_account")
        return Fragmint.invoke(d_request, "graph_op", GraphOpArgs({
            GraphOpArgs.root_path: f"<gid-{d_request.id}->/",
            GraphOpArgs.execution_graph_path: f"executions/{matching[0].name}.json",
            GraphOpArgs.op: d_request.op,
            GraphOpArgs.payload: d_request.payload,
            ListGraphsArgs.auth_email: d_request.account.email,
            ListGraphsArgs.auth_token: d_request.account.token,
        }))

    @staticmethod
    def execute_graph(d_request):
        d_request = ExecuteGraphRequest(d_request)
        Fragmint._reject_local_host(d_request.host)
        if d_request.host is None:
            return LocalDestination.execute_graph(d_request)
        return Fragmint.invoke(d_request, "execute", ExecuteArgs({
            ExecuteArgs.data_session: NodeTarget({
                NodeTarget.root_path: f"<gid-{d_request.id}->/",
                NodeTarget.cache_path: "execution",
                NodeTarget.class_path: "",
                NodeTarget.class_name: "GraphExecutionNode",
            }),
            ExecuteArgs.name: "execute",
            ExecuteArgs.args: {"graph": "executions/Default.json"},
            ListGraphsArgs.auth_email: d_request.account.email,
            ListGraphsArgs.auth_token: d_request.account.token,
        }))

    @staticmethod
    def _upload_bytes(d_request, graph_id, relative_path, raw):
        d_account = d_request.account
        digest = hashlib.sha256(raw).hexdigest()
        chunk_size = 256 * 1024
        d_upload = UploadResult(Fragmint.invoke(
            d_request, "register_upload", RegisterUploadArgs({
                RegisterUploadArgs.auth_email: d_account.email,
                RegisterUploadArgs.auth_token: d_account.token,
                RegisterUploadArgs.graph_id: graph_id,
                RegisterUploadArgs.relative_path: relative_path,
                RegisterUploadArgs.file_size: len(raw),
                RegisterUploadArgs.file_sha256: digest,
                RegisterUploadArgs.chunk_size: chunk_size,
            })
        ))
        if d_upload.status != "ok":
            raise RuntimeError("register_upload_failed")
        upload_id = d_upload.upload.upload_id
        for index, offset in enumerate(range(0, len(raw), chunk_size)):
            d_chunk = UploadResult(Fragmint.invoke(
                d_request, "upload_chunk", UploadChunkArgs({
                    UploadChunkArgs.auth_email: d_account.email,
                    UploadChunkArgs.auth_token: d_account.token,
                    UploadChunkArgs.graph_id: graph_id,
                    UploadChunkArgs.upload_id: upload_id,
                    UploadChunkArgs.chunk_index: index,
                    UploadChunkArgs.chunk_b64: base64.b64encode(
                        raw[offset:offset + chunk_size]
                    ).decode("ascii"),
                })
            ))
            if d_chunk.status != "ok":
                raise RuntimeError("upload_chunk_failed")
        d_final = UploadResult(Fragmint.invoke(
            d_request, "finalize_upload", FinalizeUploadArgs({
                FinalizeUploadArgs.auth_email: d_account.email,
                FinalizeUploadArgs.auth_token: d_account.token,
                FinalizeUploadArgs.graph_id: graph_id,
                FinalizeUploadArgs.upload_id: upload_id,
            })
        ))
        if d_final.status != "ok" or d_final.upload.status != "finalized":
            raise RuntimeError("finalize_upload_failed")
        return upload_id

    @staticmethod
    def _register_empty_graph(d_request, graph_id, name):
        account = d_request.account
        registered = GraphRegistrationResult(Fragmint.invoke(
            d_request, "register_graph", RegisterGraphByIdArgs({
                RegisterGraphByIdArgs.auth_email: account.email,
                RegisterGraphByIdArgs.auth_token: account.token,
                RegisterGraphByIdArgs.graph_id: graph_id,
                RegisterGraphByIdArgs.graph_name: name,
                RegisterGraphByIdArgs.overwrite: False,
            })
        ))
        if registered.status != "ok" or registered.graph_id != graph_id:
            raise RuntimeError(
                f"register_graph_failed: {registered.error or registered.status}"
            )
        added = GraphFileResult(Fragmint.invoke(
            d_request, "add_graph", AddGraphArgs({
                AddGraphArgs.auth_email: account.email,
                AddGraphArgs.auth_token: account.token,
                AddGraphArgs.key: f"{name}_save.json",
                AddGraphArgs.root_path: f"<gid-{graph_id}->/",
                AddGraphArgs.affect_files: True,
            })
        ))
        if added.status != "ok" or not added.files_created:
            raise RuntimeError("create_graph_files_failed")

    @staticmethod
    def create_graph(d_request):
        d_request = CreateGraphRequest(d_request)
        Fragmint._reject_local_host(d_request.host)
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _-]{0,63}", d_request.name):
            raise ValueError("invalid_graph_name")
        if d_request.host is None:
            return LocalDestination.create_graph(d_request)
        graph_id = f"graph-{uuid.uuid4().hex}"
        Fragmint._register_empty_graph(d_request, graph_id, d_request.name)
        matching = [
            graph for graph in Fragmint.list_graphs(ListGraphsRequest(d_request))
            if graph.id == graph_id and graph.name == d_request.name
        ]
        if len(matching) != 1:
            raise RuntimeError("created_graph_readback_failed")
        return matching[0]

    @staticmethod
    def list_graphs(d_request):
        d_request = ListGraphsRequest(d_request)
        Fragmint._reject_local_host(d_request.host)
        if d_request.host is None:
            return LocalDestination.list_graphs(d_request)
        d_result = GraphListResult(Fragmint.invoke(
            d_request, "list_graphs", ListGraphsArgs({
                ListGraphsArgs.auth_email: d_request.account.email,
                ListGraphsArgs.auth_token: d_request.account.token,
            })
        ))
        if d_result.status != "ok":
            raise RuntimeError("list_graphs_failed")
        return [
            GraphRecord({
                GraphRecord.id: d_graph.graph_id,
                GraphRecord.name: d_graph.graph_name,
            })
            for d_graph in d_result.graph_nodes
            if d_graph.owner_subject == d_request.account.email.strip().lower()
        ]

    @staticmethod
    def _read_graph(d_request, graph_id, graph_name="Default"):
        d_account = d_request.account
        d_result = GraphReadResult(Fragmint.invoke(
            d_request, "graph_op", GraphOpArgs({
                GraphOpArgs.root_path: f"<gid-{graph_id}->/",
                GraphOpArgs.execution_graph_path: f"executions/{graph_name}.json",
                GraphOpArgs.op: "get_graph",
                ListGraphsArgs.auth_email: d_account.email,
                ListGraphsArgs.auth_token: d_account.token,
            })
        ))
        if d_result.status != "ok":
            raise RuntimeError("get_graph_failed")
        return d_result.result.graph

    @staticmethod
    def list_nodes(d_request):
        d_request = ListNodesRequest(d_request)
        Fragmint._reject_local_host(d_request.host)
        if d_request.host is None:
            return LocalDestination.list_nodes(d_request)
        matching = [
            graph for graph in Fragmint.list_graphs(ListGraphsRequest(d_request))
            if graph.id == d_request.id
        ]
        if len(matching) != 1:
            raise ValueError("graph_not_registered_for_account")
        graph = Fragmint._read_graph(d_request, d_request.id, matching[0].name)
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
    def get_node(d_request):
        d_request = GetNodeRequest(d_request)
        Fragmint._reject_local_host(d_request.host)
        if d_request.host is None:
            return LocalDestination.get_node(d_request)
        d_account = d_request.account
        graph_id = "default-" + hashlib.sha256(
            d_account.email.strip().lower().encode()
        ).hexdigest()[:24]
        graph = Fragmint._read_graph(d_request, graph_id)
        if d_request.id not in graph:
            raise KeyError(d_request.id)
        d_node = GraphNodeEntry(graph[d_request.id])
        return NodeDetail({
            NodeDetail.id: d_request.id,
            NodeDetail.name: d_node.name,
            NodeDetail.type: d_node.clas,
            NodeDetail.data: d_node.dependencies.set_data,
        })

    @staticmethod
    def download_graph(d_request):
        d_request = DownloadGraphRequest(d_request)
        Fragmint._reject_local_host(d_request.host)
        destination = Path(d_request.destination)
        if destination.exists():
            raise FileExistsError(destination)
        if d_request.host is None:
            return LocalDestination.download_graph(d_request)
        d_account = d_request.account
        deadline = time.monotonic() + 120
        while True:
            d_prepared = PreparedDownload(Fragmint.invoke(
                d_request, "prepare_download", PrepareDownloadArgs({
                    PrepareDownloadArgs.auth_email: d_account.email,
                    PrepareDownloadArgs.auth_token: d_account.token,
                    PrepareDownloadArgs.graph_id: d_request.id,
                    PrepareDownloadArgs.item_id: d_request.id,
                    PrepareDownloadArgs.row_kind: "graph",
                })
            ))
            if d_prepared.status != "ok":
                raise RuntimeError("prepare_download_failed")
            if d_prepared.policy_reason_code != "download.prepare.cooldown":
                ticket_id = d_prepared.ticket.ticket_id
                break
            if (d_prepared.retry_after_s <= 0
                    or time.monotonic() + d_prepared.retry_after_s >= deadline):
                raise TimeoutError("download_prepare_cooldown_timeout")
            time.sleep(d_prepared.retry_after_s)

        while True:
            d_status = DownloadTicketResult(Fragmint.invoke(
                d_request, "download_ticket_status", DownloadTicketStatusArgs({
                    DownloadTicketStatusArgs.auth_email: d_account.email,
                    DownloadTicketStatusArgs.auth_token: d_account.token,
                    DownloadTicketStatusArgs.ticket_id: ticket_id,
                })
            ))
            if d_status.status != "ok":
                raise RuntimeError("download_ticket_status_failed")
            if d_status.ticket.status == "ready":
                break
            if d_status.ticket.status not in ("queued", "building", "running"):
                raise RuntimeError("download_ticket_failed")
            if time.monotonic() >= deadline:
                raise TimeoutError("download_ticket_timeout")
            time.sleep(0.25)

        d_bytes = DownloadBytesResult(Fragmint.invoke(
            d_request, "request_download_bytes", RequestDownloadBytesArgs({
                RequestDownloadBytesArgs.auth_email: d_account.email,
                RequestDownloadBytesArgs.auth_token: d_account.token,
                RequestDownloadBytesArgs.ticket_id: ticket_id,
            })
        ))
        if d_bytes.status != "ok":
            raise RuntimeError("request_download_bytes_failed")
        raw = base64.b64decode(d_bytes.b64, validate=True)
        digest = hashlib.sha256(raw).hexdigest()
        if len(raw) != d_bytes.artifact_size or digest != d_bytes.artifact_sha256:
            raise RuntimeError("download_integrity_mismatch")
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            members = archive.infolist()
            for member in members:
                parts = PurePosixPath(member.filename).parts
                mode = (member.external_attr >> 16) & 0o170000
                if (not parts or member.filename.startswith(("/", "\\"))
                        or "\\" in member.filename
                        or any(part in ("", ".", "..") for part in parts)
                        or mode == stat.S_IFLNK):
                    raise ValueError("unsafe_graph_package_path")
            if "__graph_package_info.json" not in archive.namelist():
                raise ValueError("graph_package_manifest_missing")
            destination.mkdir(parents=True, exist_ok=False)
            for member in members:
                member_path = destination.joinpath(*PurePosixPath(member.filename).parts)
                if member.is_dir():
                    member_path.mkdir(parents=True, exist_ok=True)
                else:
                    member_path.parent.mkdir(parents=True, exist_ok=True)
                    with archive.open(member) as source, member_path.open("xb") as output:
                        while chunk := source.read(1024 * 1024):
                            output.write(chunk)
        return GraphDownloadReceipt({
            GraphDownloadReceipt.graph_id: d_request.id,
            GraphDownloadReceipt.path: str(destination),
            GraphDownloadReceipt.size: len(raw),
            GraphDownloadReceipt.sha256: digest,
        })

    @staticmethod
    def upload_graph(d_request):
        d_request = UploadGraphRequest(d_request)
        Fragmint._reject_local_host(d_request.host)
        source = Path(d_request.source)
        if not source.is_dir():
            raise NotADirectoryError(source)
        if source.is_symlink() or any(
            path.is_symlink() for path in source.rglob("*")
        ):
            raise ValueError("graph_package_symlink")
        if not (source / "__graph_package_info.json").is_file():
            raise FileNotFoundError("graph_package_manifest_missing")
        if d_request.host is None:
            return LocalDestination.upload_graph(d_request)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(source.rglob("*")):
                if path.is_file():
                    archive.write(path, path.relative_to(source).as_posix())
        raw = buffer.getvalue()
        if not raw:
            raise ValueError("empty_upload")
        graph_id = f"graph-{uuid.uuid4().hex}"
        d_account = d_request.account
        d_registered = GraphRegistrationResult(Fragmint.invoke(
            d_request, "register_graph", RegisterGraphByIdArgs({
                RegisterGraphByIdArgs.auth_email: d_account.email,
                RegisterGraphByIdArgs.auth_token: d_account.token,
                RegisterGraphByIdArgs.graph_id: graph_id,
                RegisterGraphByIdArgs.graph_name: d_request.name,
                RegisterGraphByIdArgs.overwrite: False,
            })
        ))
        if d_registered.status != "ok" or d_registered.graph_id != graph_id:
            raise RuntimeError("register_upload_graph_failed")

        upload_id = Fragmint._upload_bytes(
            d_request, graph_id, f"uploads/{graph_id}.zip", raw,
        )
        d_installed = InstallResult(Fragmint.invoke(
            d_request, "install_graph_package", InstallGraphPackageArgs({
                InstallGraphPackageArgs.auth_email: d_account.email,
                InstallGraphPackageArgs.auth_token: d_account.token,
                InstallGraphPackageArgs.graph_id: graph_id,
                InstallGraphPackageArgs.graph_name: d_request.name,
                InstallGraphPackageArgs.package_upload_id: upload_id,
            })
        ))
        if d_installed.status != "ok":
            raise RuntimeError("install_graph_package_failed")
        matching = [
            d_graph for d_graph in Fragmint.list_graphs(
                ListGraphsRequest(d_request)
            )
            if d_graph.id == graph_id
        ]
        if len(matching) != 1:
            raise RuntimeError("installed_graph_readback_failed")
        return matching[0]

    @staticmethod
    def upload_graph_file(d_request):
        d_request = UploadGraphFileRequest(d_request)
        Fragmint._reject_local_host(d_request.host)
        source = Path(d_request.source)
        if not source.is_file():
            raise FileNotFoundError(source)
        raw = source.read_bytes()
        if not raw:
            raise ValueError("empty_upload")
        if d_request.host is None:
            return LocalDestination.upload_graph_file(d_request)
        Fragmint._upload_bytes(d_request, d_request.id, d_request.path, raw)
        return GraphUploadReceipt({
            GraphUploadReceipt.size: len(raw),
            GraphUploadReceipt.sha256: hashlib.sha256(raw).hexdigest(),
        })

    @staticmethod
    def create_node(d_request):
        d_request = CreateNodeRequest(d_request)
        Fragmint._reject_local_host(d_request.host)
        if d_request.host is None:
            return LocalDestination.create_node(d_request)
        d_account = d_request.account
        graph_id = "default-" + hashlib.sha256(
            d_account.email.strip().lower().encode()
        ).hexdigest()[:24]

        d_graphs = GraphListResult(Fragmint.invoke(
            d_request, "list_graphs", ListGraphsArgs({
                ListGraphsArgs.auth_email: d_account.email,
                ListGraphsArgs.auth_token: d_account.token,
            })
        ))
        if d_graphs.status != "ok":
            raise RuntimeError("list_graphs_failed")
        matching = [
            d_graph for d_graph in d_graphs.graph_nodes
            if d_graph.graph_id == graph_id
        ]
        if matching:
            if len(matching) != 1 or (
                matching[0].owner_subject != d_account.email.strip().lower()
            ):
                raise RuntimeError("default_graph_owner_mismatch")
        else:
            Fragmint._register_empty_graph(d_request, graph_id, "Default")

        d_created = GraphOperationResult(Fragmint.invoke(
            d_request, "graph_op", GraphOpArgs({
                GraphOpArgs.root_path: f"<gid-{graph_id}->/",
                GraphOpArgs.execution_graph_path: "executions/Default.json",
                GraphOpArgs.op: "create_node",
                GraphOpArgs.payload: CreateNodePayload({
                    CreateNodePayload.clas: d_request.node.type,
                    CreateNodePayload.name: d_request.node.name,
                }),
                ListGraphsArgs.auth_email: d_account.email,
                ListGraphsArgs.auth_token: d_account.token,
            })
        ))
        if d_created.status != "ok":
            raise RuntimeError("create_node_failed")

        if d_request.node.fields:
            d_edited = Fragmint.invoke(
                d_request, "graph_op", GraphOpArgs({
                    GraphOpArgs.root_path: f"<gid-{graph_id}->/",
                    GraphOpArgs.execution_graph_path: "executions/Default.json",
                    GraphOpArgs.op: "set_fields",
                    GraphOpArgs.payload: SetFieldsPayload({
                        SetFieldsPayload.node_id: d_created.result.node_id,
                        SetFieldsPayload.dep_method: "set_data",
                        SetFieldsPayload.values: d_request.node.fields,
                    }),
                    ListGraphsArgs.auth_email: d_account.email,
                    ListGraphsArgs.auth_token: d_account.token,
                })
            )
            if d_edited["status"] != "ok":
                raise RuntimeError("edit_node_failed")
        return NodeRecord({
            NodeRecord.id: d_created.result.node_id,
            NodeRecord.name: d_request.node.name,
            NodeRecord.type: d_request.node.type,
        })


class _GraphOps:
    def __init__(self, dispatch):
        self._dispatch = dispatch

    def create_graph(self, *, name):
        return self._dispatch({CreateGraphRequest.name: name}, command="create_graph")

    def list_nodes(self, *, graph_id):
        return self._dispatch({ListNodesRequest.id: graph_id}, command="list_nodes")

    def get_graph(self, *, graph_id):
        return self._op(graph_id, "get_graph", {})["graph"]

    def publish_output(self, *, graph_id, node_id, slot, alias):
        return self._op(graph_id, "publish_output", {
            "node_id": node_id, "slot": slot, "alias": alias,
        })

    def graph_invoke(self, *, graph_id, node_id=None, skip_dependencies=False):
        return self._op(graph_id, "graph_invoke", {
            "node_id": node_id,
            "skip_dependencies": skip_dependencies,
        })

    def _op(self, graph_id, op, payload):
        response = self._dispatch({
            GraphOperationRequest.id: graph_id,
            GraphOperationRequest.op: op,
            GraphOperationRequest.payload: payload,
        }, command="graph_op")
        if response["status"] != "ok":
            raise RuntimeError(f"graph_op_failed:{op}:{response}")
        return response["result"]

    def create_node(self, request=None, *, graph_id=None, node_type=None, name=None,
                    method=None, arguments=None):
        if request is not None:
            return self._dispatch(request, command="create_node")
        if arguments is not None and method is None:
            raise ValueError("graph_node_arguments_without_method")
        created = self._op(graph_id, "create_node", {
            CreateNodePayload.clas: node_type,
            CreateNodePayload.name: name,
            CreateNodePayload.dep_method: method,
            CreateNodePayload.arguments: arguments,
        })
        return NodeRecord({
            NodeRecord.id: created["node_id"],
            NodeRecord.name: name,
            NodeRecord.type: node_type,
        })

    def configure_method(self, *, graph_id, node_id, method, arguments):
        return self._op(graph_id, "set_fields", {
            "node_id": node_id, "dep_method": method, "values": arguments,
        })

    def get_node(self, *, graph_id, node_id):
        return GraphBoundNode(self._op(graph_id, "inspect_node", {
            "node_id": node_id,
        }))

    def get_port_value(self, *, graph_id, node_id, argument):
        return self.get_node(graph_id=graph_id, node_id=node_id).inputs[argument]

    def get_output_value(self, *, graph_id, node_id, slot):
        return self.get_node(graph_id=graph_id, node_id=node_id).outputs[slot]

    def set_port_value(self, *, graph_id, node_id, argument, value):
        method = self.get_node(graph_id=graph_id, node_id=node_id).method
        return self._op(graph_id, "set_port_value", {
            "node_id": node_id, "method": method,
            "argument": argument, "value": value,
        })

    def connect(self, *, graph_id, source_id, source_slot, destination_id, argument,
                source_method=None, destination_method=None):
        graph = self.get_graph(graph_id=graph_id)
        if source_id not in graph or destination_id not in graph:
            raise KeyError("graph_connection_node_missing")
        source_method = source_method or GraphNodeManagement.registered_method(graph[source_id])
        destination_method = destination_method or GraphNodeManagement.registered_method(graph[destination_id])
        return self._op(graph_id, "add_connection", {
            "src_node_id": source_id, "src_method": source_method,
            "src_slot": source_slot, "dst_node_id": destination_id,
            "dst_method": destination_method, "dst_arg": argument,
        })

    def disconnect(self, *, graph_id, node_id, argument):
        node = self.get_node(graph_id=graph_id, node_id=node_id)
        return self._op(graph_id, "remove_connection", {
            "dst_node_id": node_id, "dst_method": node.method,
            "dst_arg": argument, "allow_null": True,
        })

    def __getattr__(self, name):
        if name.startswith("_") or name not in Fragmint.get_command_map():
            raise AttributeError(name)
        return partial(self._dispatch, command=name)

    def __dir__(self):
        return sorted(set(super().__dir__()) | Fragmint.get_command_map().keys())


class _VirtualGraphNode:
    def __init__(self, graph, record):
        self.graph = graph
        self.id = record.id
        self.name = record.name
        self.type = record.type
        self._methods = graph.connection._bind_node_v2(
            self.type, self.id, graph_id=graph.id,
        )

    def inspect(self):
        return self.graph.connection.graph_ops.get_node(
            graph_id=self.graph.id, node_id=self.id,
        )

    def invoke(self, method, arguments):
        return getattr(self._methods, method)(arguments)

    def run(self, *, skip_dependencies=False):
        return self.graph.connection.graph_ops.graph_invoke(
            graph_id=self.graph.id, node_id=self.id,
            skip_dependencies=skip_dependencies,
        )

    def __getattr__(self, method):
        return getattr(self._methods, method)


class _VirtualGraph:
    def __init__(self, connection, record):
        self.connection = connection
        self.id = record.id
        self.name = record.name
        self._nodes = {}

    def list_nodes(self):
        return self.connection.graph_ops.list_nodes(graph_id=self.id)

    def create_node(self, node_type, *, name, method=None, arguments=None):
        record = self.connection.graph_ops.create_node(
            graph_id=self.id, node_type=node_type, name=name,
            method=method, arguments=arguments,
        )
        node = _VirtualGraphNode(self, record)
        self._nodes[record.id] = node
        return node

    def get_node(self, node_id):
        if node_id in self._nodes:
            return self._nodes[node_id]
        record = self.connection.graph_ops.get_node(
            graph_id=self.id, node_id=node_id,
        )
        node = _VirtualGraphNode(self, record)
        self._nodes[node_id] = node
        return node

    def run(self, *, skip_dependencies=False):
        return self.connection.graph_ops.graph_invoke(
            graph_id=self.id, skip_dependencies=skip_dependencies,
        )


class FragmintConnection(CachingComponent):
    """Connection data and dynamic dispatch to static Fragmint commands."""

    spec: ConnectionSpec

    def __init__(self, in_dict=None, trim=True):
        super().__init__(in_dict, trim=trim)
        self._virtual_graphs = {}

    def _invalidate_graph_nodes(self, graph_id=None):
        if graph_id is None:
            for graph in self._virtual_graphs.values():
                graph._nodes.clear()
        elif graph_id in self._virtual_graphs:
            self._virtual_graphs[graph_id]._nodes.clear()

    @property
    def graph_ops(self):
        return _GraphOps(self._dispatch)

    def get_graph(self, graph_id):
        if graph_id in self._virtual_graphs:
            return self._virtual_graphs[graph_id]
        matches = [
            graph for graph in self.graph_ops.list_graphs()
            if graph.id == graph_id
        ]
        if len(matches) != 1:
            raise ValueError("graph_not_registered_for_account")
        graph = _VirtualGraph(self, matches[0])
        self._virtual_graphs[graph_id] = graph
        return graph

    def select_graph(self, graph_id=None, *, project_root=None):
        registration_root = GraphRegistry.registration_root()
        root = project_root or self.data_session.get_root()
        if self.spec.host is None:
            if graph_id is None:
                raise ValueError("local_graph_id_required")
            return LocalGraphRegistry.select(
                registration_root, self.data_session.get_root(), graph_id,
                self.spec.account.email,
            )
        return HttpGraphRegistry.select(
            registration_root, self.spec.host, self.spec.account.email, root
        )

    def bind_graph(self, graph_id, *, project_root=None):
        binding = self._bind_graph(graph_id, project_root=project_root)
        if self.spec.host is None:
            self._bound_graph_id = graph_id
        return binding

    def _bind_graph(self, graph_id, *, project_root=None):
        registration_root = GraphRegistry.registration_root()
        root = project_root or self.data_session.get_root()
        if self.spec.host is None:
            return LocalGraphRegistry.bind(
                registration_root, self.data_session.get_root(), graph_id,
                self.spec.account.email,
            )
        matching = [
            graph for graph in Fragmint.list_graphs(ListGraphsRequest(self.spec))
            if graph.id == graph_id
        ]
        if len(matching) != 1:
            raise ValueError("remote_graph_not_registered_for_account")
        return HttpGraphRegistry.bind(
            registration_root, self.spec.host, self.spec.account.email,
            root, graph_id,
        )

    def create_node_v2(self, node_type, *, name, fields):
        return self._dispatch({
            CreateNodeRequest.node: NodeDefinition({
                NodeDefinition.type: node_type,
                NodeDefinition.name: name,
                NodeDefinition.fields: fields,
            }),
        }, command="create_node")

    def bind_default_graph_v2(self):
        raise ValueError("redundant_public_default_graph_binding")
        graphs = self.graph_ops.list_graphs()
        matching = [graph for graph in graphs if graph.name == "Default"]
        if len(matching) != 1:
            raise ValueError("default_graph_not_unique")
        return self._bind_graph(matching[0].id)

    def _select_remote_graph(self, root_path):
        try:
            selected = HttpGraphRegistry.select(
                GraphRegistry.registration_root(), self.spec.host,
                self.spec.account.email, root_path,
            )
        except ValueError as exc:
            if str(exc) != "remote_graph_binding_missing":
                raise
            defaults = [
                graph for graph in Fragmint.list_graphs(ListGraphsRequest(self.spec))
                if graph.name == "Default"
            ]
            if len(defaults) != 1:
                raise ValueError("default_graph_not_unique") from exc
            selected = self._bind_graph(defaults[0].id, project_root=root_path)
        matches = [
            graph for graph in Fragmint.list_graphs(ListGraphsRequest(self.spec))
            if graph.id == selected.graph_id
        ]
        if len(matches) != 1:
            raise ValueError("remote_graph_not_registered_for_account")
        return selected

    def _bind_node_v2(self, node_type, cache_path, *, graph_id=None):
        if not isinstance(cache_path, str) or not cache_path:
            raise ValueError("cache_path_required")
        methods = (
            getattr(self, node_type)
            if graph_id is None
            else _NodeMethods(
                lambda method, data, *, resolve_name=False: self._invoke_node(
                    method, node_type=node_type, data=data,
                    resolve_name=resolve_name, graph_id=graph_id,
                )
            )
        )
        bound = methods(
            BaseData({NodeTarget.cache_path: cache_path})
        )
        bound.resolve_name = True
        return bound

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        if name.endswith("_v2"):
            return partial(self._bind_node_v2, name[:-3])
        return _NodeMethods(
            lambda method, data, *, resolve_name=False: self._invoke_node(
                method, node_type=name, data=data, resolve_name=resolve_name
            )
        )

    def _invoke_node(self, method, *, node_type, data, resolve_name=False,
                     graph_id=None):
        supplied = data.get(ExecuteArgs.data_session, {})
        target = NodeTarget({
            NodeTarget.root_path: self.data_session.get_root(),
            NodeTarget.cache_path: self.spec.cache_path,
            NodeTarget.class_path: "",
        } | supplied | {NodeTarget.class_name: node_type})
        # Per-call target overrides may select a location within this
        # connection's local context, but may not escape that context.
        if self.spec.host is None:
            connection_root = Path(self.data_session.get_root()).resolve()
            target_root = (
                Path(target.root_path)
                if NodeTarget.root_path in supplied else connection_root
            )
        else:
            connection_root = Path(self.data_session.get_root()).resolve()
            target_root = Path(target.root_path)
        if not (target_root / target.cache_path).resolve().is_relative_to(
            connection_root
        ):
            raise ValueError("node_target_outside_connection")
        if self.spec.host is None:
            selected_graph_id = (
                graph_id if graph_id is not None
                else getattr(self, "_bound_graph_id", None)
            )
            if selected_graph_id is not None:
                graph_root, row = LocalGraphRegistry.select(
                    GraphRegistry.registration_root(), self.data_session.get_root(),
                    selected_graph_id, self.spec.account.email,
                )
                graph_path = graph_root / "executions" / f"{row.name}.json"
            else:
                graph_path = LocalGraphRegistry.default_graph_path(
                    GraphRegistry.registration_root(), self.data_session.get_root(),
                    self.spec.account.email,
                )
            if resolve_name:
                resolved = NodeRecord.resolve_cache_path(
                    LocalDestination.read_graph(graph_path), node_type,
                    target.cache_path,
                )
                target = NodeTarget(target | {NodeTarget.cache_path: resolved})
                if not (target_root / target.cache_path).resolve().is_relative_to(
                    connection_root
                ):
                    raise ValueError("node_target_outside_connection")
            return LocalDestination.execute_node(
                graph_path, target, method, data[ExecuteArgs.args],
                self.spec.execute_class_map,
                persist_graph_result=selected_graph_id is None,
            )
        if graph_id is None:
            selected = self._select_remote_graph(target.root_path)
            selected_graph_id = selected.graph_id
        else:
            matching = [
                graph for graph in Fragmint.list_graphs(ListGraphsRequest(self.spec))
                if graph.id == graph_id
            ]
            if len(matching) != 1:
                raise ValueError("remote_graph_not_registered_for_account")
            selected_graph_id = graph_id
        if resolve_name:
            matches = [graph for graph in Fragmint.list_graphs(ListGraphsRequest(self.spec))
                       if graph.id == selected_graph_id]
            if len(matches) != 1:
                raise ValueError("remote_graph_not_registered_for_account")
            resolved = NodeRecord.resolve_cache_path(
                Fragmint._read_graph(self.spec, selected_graph_id, matches[0].name),
                node_type, target.cache_path,
            )
            target = NodeTarget(target | {NodeTarget.cache_path: resolved})
            if not (target_root / target.cache_path).resolve().is_relative_to(
                connection_root
            ):
                raise ValueError("node_target_outside_connection")
        outbound = NodeTarget({
            NodeTarget.root_path: f"<gid-{selected_graph_id}->/",
            NodeTarget.cache_path: target.cache_path,
            NodeTarget.class_path: target.class_path,
            NodeTarget.class_name: node_type,
        })
        return Fragmint.invoke(self.spec, "execute", ExecuteArgs({
            ExecuteArgs.data_session: outbound,
            ExecuteArgs.name: method,
            ExecuteArgs.args: data[ExecuteArgs.args],
            ListGraphsArgs.auth_email: self.spec.account.email,
            ListGraphsArgs.auth_token: self.spec.account.token,
        }))

    def get_command_map(self):
        return CachingComponent.tCommandMap({
            name: CachingComponent.tCommandSpec({
                CachingComponent.tCommandSpec.required_args: [],
                CachingComponent.tCommandSpec.method:
                    partial(self._dispatch, command=name),
            })
            for name in Fragmint.get_command_map()
        })

    def _dispatch(self, payload=None, *, command):
        registered = Fragmint.get_command_map()[command]
        request_type = registered["request_type"]
        if payload is not None and ConnectionSpec.account in payload:
            raise ValueError("duplicate_connection_account")
        request = request_type(
            self.spec | (payload if payload is not None else {})
        )
        # Request-level values may override connection defaults, but may not
        # redirect an operation outside the connected directory or HTTP host.
        if self.spec.host is None:
            if (request.host is not None
                    or request.data_session is None
                    or not Path(request.data_session.get_root()).resolve()
                    .is_relative_to(Path(self.data_session.get_root()).resolve())):
                raise ValueError("command_outside_connection")
        elif request.host.rstrip("/") != self.spec.host.rstrip("/"):
            raise ValueError("command_outside_connection")
        result = registered["method"](request)
        if command == "graph_op" and request.op not in (
            "get_graph", "inspect_node", "graph_invoke",
        ):
            self._invalidate_graph_nodes(request.id)
        elif command == "create_node":
            self._invalidate_graph_nodes()
        return result
