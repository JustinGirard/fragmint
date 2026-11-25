"""Fixtures for the isolated real-HTTP Node MCP host."""

from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from nodejobs.jobs import Jobs

from node_mcp_test_host import register_test_account, start_test_host


@pytest.fixture
def test_account(host):
    d_credentials = register_test_account(host.root)
    return SimpleNamespace(
        email=d_credentials.email,
        token=d_credentials.token,
        credentials=d_credentials,
    )


@pytest.fixture
def host(monkeypatch):
    root = Path(__file__).parent / "artifacts" / f"node_mcp_graph_journey_{uuid4().hex}"
    root.mkdir(parents=True)
    monkeypatch.chdir(root)
    server = start_test_host(root)
    print(f"PROOF retained test artifacts: root={root}")
    try:
        yield server
    finally:
        try:
            _, stderr = Jobs(db_path=server.db_path, verbose=False).job_logs(
                server.job_id
            )
            if "Traceback (most recent call last):" in stderr:
                print(f"PROOF isolated host stderr:\n{stderr}")
        finally:
            try:
                server.client.stop_server(server.alias)
            finally:
                server.client.close()
