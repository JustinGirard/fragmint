"""Isolated real-HTTP Node MCP setup shared by Fragmint tests."""

import json
import socket
import sys
from pathlib import Path
from types import SimpleNamespace

from ai_services import node_mcp
from ai_services.nodes import merge_list, replicate_node
from ai_services.nodes.auth_user_directory import AuthUserDirectory
from clients.python.client_auth import ClientAuth
from clients.python.client_data import (
    ClientData,
    LifecycleSpec,
    ServerAliasSpec,
    ServerSpec,
    WaitReadySpec,
)
from clients.python.client_service import ClientService
from fragmint.client.models import AccountCredentials
from nodejobs.dependencies.BaseSession import DataSession
from nodejobs.dependencies import graph_executor, python_command


def start_test_host(root: Path):
    """Launch NodeMcpServer against only this test's root."""
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]

    d_spec = node_mcp.NodeMcpServer.tHostSpec({
        node_mcp.NodeMcpServer.tHostSpec.host: "127.0.0.1",
        node_mcp.NodeMcpServer.tHostSpec.port: str(port),
        node_mcp.NodeMcpServer.tHostSpec.command_uri: "/cmd",
        node_mcp.NodeMcpServer.tHostSpec.public_root: str(root),
        node_mcp.NodeMcpServer.tHostSpec.authorize_rules: {
            "launch": {"enabled": True},
            "ping": {"enabled": True},
        },
        node_mcp.NodeMcpServer.tHostSpec.auth_user_directory: {
            "data_session": {
                DataSession.f_root: str(root),
                DataSession.f_unlocked: True,
            },
            "cache_path": "data/auth_user_directory",
        },
        node_mcp.NodeMcpServer.tHostSpec.execute_class_map: {
            "FieldSet": str(
                Path(node_mcp.__file__).parent / "nodes" / "field_set.py"
            ),
            "GraphExecutionNode": str(Path(graph_executor.__file__).resolve()),
            "MergeList": str(Path(merge_list.__file__).resolve()),
            "PythonCommand": str(Path(python_command.__file__).resolve()),
            "ReplicateCachingComponent": str(
                Path(replicate_node.__file__).resolve()
            ),
        },
    })
    (root / "mcpSpec.json").write_text(json.dumps(d_spec))

    d_lifecycle = LifecycleSpec({
        LifecycleSpec.db_path: str(root / "jobs.db"),
        LifecycleSpec.launch_command: [
            sys.executable, node_mcp.__file__, "launch",
            "[[server=./mcpSpec.json]]",
        ],
        LifecycleSpec.launch_cwd: str(root),
    })
    d_server = ServerSpec({
        ServerSpec.host: "127.0.0.1",
        ServerSpec.port: port,
        ServerSpec.lifecycle: d_lifecycle,
    })
    d_client = ClientData({ClientData.servers: {"local": d_server}})
    client = ClientService(data=d_client, auth=ClientAuth(None))
    d_alias = ServerAliasSpec({ServerAliasSpec.server_alias: "local"})
    try:
        started = client.start_server(d_alias)
        client.wait_ready(WaitReadySpec({
            WaitReadySpec.server_alias: "local",
            WaitReadySpec.timeout_s: 8.0,
        }))
    except BaseException:
        try:
            client.stop_server(d_alias)
        finally:
            client.close()
        raise
    return SimpleNamespace(
        url=d_server.base_url,
        root=str(root),
        client=client,
        alias=d_alias,
        db_path=d_lifecycle.db_path,
        job_id=started["job_id"],
    )


def register_test_account(root: str):
    """Register an account and token hash in this host's real user directory."""
    email = "test@example.invalid"
    token = node_mcp.NodeMcpServer._mint_auth_token()
    directory = AuthUserDirectory({
        "data_session": DataSession({
            DataSession.f_root: root,
            DataSession.f_unlocked: True,
        }),
        "cache_path": "data/auth_user_directory",
    })
    directory.directory_operation(
        operation="register_user", principal={"email": email}
    )
    user = directory.directory_operation(
        operation="get_user", email=email
    )["user"]
    meta = dict(user["meta"])
    meta["auth_token_sha256"] = node_mcp.NodeMcpServer._hash_auth_token(token)
    properties = dict(meta.get("properties") or {})
    for command in (
        "list_graphs", "register_graph", "add_graph",
        "graph_op", "graph_op_create_node", "graph_op_set_fields",
        "graph_op_delete_node", "graph_op_inspect_node",
        "graph_op_save_local_fields", "graph_op_set_port_value",
        "graph_op_add_connection", "graph_op_remove_connection",
        "graph_op_get_graph", "graph_op_graph_invoke",
        "graph_op_publish_output",
        "execute", "execute_graphexecutionnode_execute",
        "execute_fieldset_get_fields", "execute_fieldset_set_fields",
        "execute_fieldset_get_data", "execute_fieldset_set_data",
        "execute_mergelist_collect",
        "execute_pythoncommand_run_command",
        "execute_replicatecachingcomponent_run_prediction",
        "fs", "fs_list", "fs_read_bytes",
        "prepare_download", "download_ticket_status",
        "request_download_bytes", "register_upload", "upload_chunk",
        "finalize_upload", "install_graph_package",
    ):
        properties[f"command_access:{command}"] = True
    meta["properties"] = properties
    directory.directory_operation(
        operation="update_user_meta", email=email, meta=meta
    )
    node_mcp.NodeMcpServer.auth_add_allowed_root(
        auth_user_directory={
            "data_session": {
                DataSession.f_root: root,
                DataSession.f_unlocked: True,
            },
            "cache_path": "data/auth_user_directory",
        },
        email=email,
        root=root,
    )
    return AccountCredentials({
        AccountCredentials.email: email,
        AccountCredentials.token: token,
    })
