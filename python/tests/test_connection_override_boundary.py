"""Local and remote per-call overrides stay inside their connection context."""

from pathlib import Path

import dotenv
import pytest
from ai_services.node_mcp import ExecuteArgs, NodeTarget
from nodejobs.dependencies.BaseData import BaseData
from nodejobs.dependencies.BaseSession import DataSession

from fragmint import Fragmint
from fragmint.client.models import CreateNodeRequest, NodeDefinition


DEBUG = True


def dprint(*args, **kwargs):
    if DEBUG:
        print(*args, **kwargs)


@pytest.mark.parametrize("destination_kind", ("local", "remote"))
def test_connection_rejects_outside_command_and_node_targets(
    host, test_account, monkeypatch, destination_kind
):
    root = Path(host.root)
    monkeypatch.setenv("FRAGMINT_ROOT", str(root / "fragmint_root"))
    project = root / f"{destination_kind}-connection-project"
    outside = root / f"{destination_kind}-outside-project"
    project.mkdir()
    outside.mkdir()
    destination = project if destination_kind == "local" else host.url
    outside_host = (
        str(outside) if destination_kind == "local"
        else host.url.rstrip("/") + "/outside"
    )
    connection = Fragmint.connect_v2(
        None if destination_kind == "local" else destination,
        account=test_account.credentials,
        data_session=DataSession({
            DataSession.f_root: str(project),
            DataSession.f_unlocked: True,
        }),
    )

    with pytest.raises(ValueError, match="command_outside_connection"):
        connection.graph_ops.create_node({
            CreateNodeRequest.host: outside_host,
            CreateNodeRequest.node: NodeDefinition({
                NodeDefinition.type: "FieldSet",
                NodeDefinition.name: "Outside",
                NodeDefinition.fields: {"title": "outside", "count": 1},
            }),
        })

    for target in (
        {
            NodeTarget.root_path: str(outside),
            NodeTarget.cache_path: "node",
        },
        {
            NodeTarget.root_path: str(project),
            NodeTarget.cache_path: f"../{outside.name}/node",
        },
    ):
        with pytest.raises(ValueError, match="node_target_outside_connection"):
            connection.FieldSet.set_data(BaseData({
                ExecuteArgs.data_session: target,
                ExecuteArgs.args: {"value": "outside"},
            }))

    assert not (outside / "fragmint").exists()
    dprint(
        f"PROOF connection override boundary: kind={destination_kind!r} "
        f"project={str(project)!r} outside={str(outside)!r}"
    )


if __name__ == "__main__":
    dotenv.load_dotenv()
    raise SystemExit(pytest.main([__file__]))
