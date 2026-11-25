"""Small developer-facing graph call tests against real local storage."""

import json
from pathlib import Path

import dotenv
import pytest

from ai_services.node_mcp import NodeTarget
from ai_services.nodes import field_set
from nodejobs.dependencies.BaseData import BaseData
from nodejobs.dependencies.BaseSession import DataSession

from fragmint import Fragmint
from fragmint.client.client import FragmintConnection
from fragmint.client.models import (
    AccountCredentials, ConnectionSpec, CreateNodeRequest, NodeDefinition,
)
from fragmint.client.registries import LocalGraphRegistry


DEBUG = True


def dprint(*args, **kwargs):
    if DEBUG:
        print(*args, **kwargs)


def test_bound_fieldset_set_data_persists(host, test_account, monkeypatch):
    root = Path(host.root)
    monkeypatch.setenv("FRAGMINT_ROOT", str(root / "fragmint_root"))
    project = root / "ergonomic-project"
    project.mkdir()
    account = AccountCredentials({
        AccountCredentials.email: test_account.email,
        AccountCredentials.token: test_account.token,
    })
    created = Fragmint.create_node(CreateNodeRequest({
        CreateNodeRequest.host: str(project),
        CreateNodeRequest.account: account,
        CreateNodeRequest.node: NodeDefinition({
            NodeDefinition.type: "FieldSet",
            NodeDefinition.name: "Profile",
            NodeDefinition.fields: {"title": "Initial", "count": 1},
        }),
    }))
    connection = Fragmint.connect(ConnectionSpec({
        ConnectionSpec.host: str(project),
        ConnectionSpec.account: account,
        ConnectionSpec.data_session: DataSession({
            DataSession.f_root: str(root / "ergonomic-session"),
            DataSession.f_unlocked: True,
        }),
        ConnectionSpec.execute_class_map: {
            "FieldSet": str(Path(field_set.__file__).resolve()),
        },
    }))

    fs = connection.FieldSet({NodeTarget.cache_path: created.id})
    result = fs.set_data(BaseData({"value": "hello"}))
    assert result["value"] == "hello"

    graph_path = LocalGraphRegistry.default_graph_path(
        root / "fragmint_root", project, account.email
    )
    saved = json.loads(graph_path.read_text(encoding="utf-8"))
    assert saved[created.id]["dependencies"]["set_data"]["value"] == "hello"
    dprint(
        f"PROOF ergonomic FieldSet persisted: "
        f"node_id={created.id!r} value={result['value']!r}"
    )


def test_static_bound_fieldset_set_data_persists(
    host, test_account, monkeypatch
):
    root = Path(host.root)
    monkeypatch.setenv("FRAGMINT_ROOT", str(root / "fragmint_root"))
    project = root / "static-ergonomic-project"
    project.mkdir()
    account = AccountCredentials({
        AccountCredentials.email: test_account.email,
        AccountCredentials.token: test_account.token,
    })
    created = Fragmint.create_node(CreateNodeRequest({
        CreateNodeRequest.host: str(project),
        CreateNodeRequest.account: account,
        CreateNodeRequest.node: NodeDefinition({
            NodeDefinition.type: "FieldSet",
            NodeDefinition.name: "Profile",
            NodeDefinition.fields: {"title": "Initial", "count": 1},
        }),
    }))
    spec = ConnectionSpec({
        ConnectionSpec.host: str(project),
        ConnectionSpec.account: account,
        ConnectionSpec.data_session: DataSession({
            DataSession.f_root: str(root / "static-ergonomic-session"),
            DataSession.f_unlocked: True,
        }),
        ConnectionSpec.execute_class_map: {
            "FieldSet": str(Path(field_set.__file__).resolve()),
        },
    })

    fs = Fragmint.FieldSet({
        FragmintConnection.spec: spec,
        NodeTarget.cache_path: created.id,
    })
    result = fs.set_data(BaseData({"value": "hello"}))
    assert result["value"] == "hello"

    graph_path = LocalGraphRegistry.default_graph_path(
        root / "fragmint_root", project, account.email
    )
    saved = json.loads(graph_path.read_text(encoding="utf-8"))
    assert saved[created.id]["dependencies"]["set_data"]["value"] == "hello"
    dprint(
        f"PROOF static ergonomic FieldSet persisted: "
        f"node_id={created.id!r} value={result['value']!r}"
    )


if __name__ == "__main__":
    dotenv.load_dotenv()
    raise SystemExit(pytest.main([__file__]))
