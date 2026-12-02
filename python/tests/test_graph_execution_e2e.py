"""Proposed real graph-execution journeys; failures define the next review gate."""

import json
from pathlib import Path

import pytest
from ai_services.nodes import field_set, merge_list, replicate_node
from fragmint import Fragmint
from nodejobs.dependencies.BaseSession import DataSession


MODEL_NAME = "black-forest-labs/flux-schnell"
EVALUATION_MODEL_NAME = "google/gemini-3-pro"


def connect(host, account, root, kind):
    return Fragmint.connect_v2(
        host.url if kind == "http" else None,
        root_path=root,
        email=account.email,
        token=account.token,
        execute_class_map=(
            None if kind == "http" else {
                "FieldSet": str(Path(field_set.__file__).resolve()),
                "MergeList": str(Path(merge_list.__file__).resolve()),
                "ReplicateCachingComponent": str(Path(replicate_node.__file__).resolve()),
            }
        ),
    )


def graph_op(connection, graph_id, op, payload):
    response = connection.graph_ops.graph_op({
        "id": graph_id, "op": op, "payload": payload,
    })
    assert response["status"] == "ok", response
    return response["result"]


def create_cascade(connection):
    inputs = connection.create_node_v2(
        "FieldSet", name="Inputs",
        fields={"character": "a red fox", "scene": "a snowy forest"},
    )
    prompt = connection.create_node_v2("MergeList", name="Prompt", fields={})
    image = connection.create_node_v2(
        "ReplicateCachingComponent", name="Image", fields={},
    )
    evaluation = connection.create_node_v2(
        "ReplicateCachingComponent", name="Evaluation", fields={},
    )

    graphs = [g for g in connection.graph_ops.list_graphs()
              if g.name == "Default"]
    assert len(graphs) == 1
    graph_id = graphs[0].id

    def ref(node, method, slot):
        return ["__ref", node.id, method, slot]

    for node, method, values in (
        (prompt, "collect", {
            "query": [ref(inputs, "set_data", "character"),
                      ref(inputs, "set_data", "scene")],
            "as_string": True,
        }),
        (image, "run_prediction", {
            "query": {"prompt": ref(prompt, "collect", "list")},
            "call_params": {"model_name": MODEL_NAME},
        }),
        (evaluation, "run_prediction", {
            "query": {
                "prompt": "Describe the animal and setting in the supplied image in one sentence.",
                "images": ref(image, "run_prediction", "Output"),
            },
            "call_params": {"model_name": EVALUATION_MODEL_NAME},
        }),
    ):
        graph_op(connection, graph_id, "set_fields", {
            "node_id": node.id, "dep_method": method, "values": values,
        })
    return graph_id


def assert_cascade_executed(connection, graph_id, artifact_dir):
    # Proposed public graph-execution call; not currently part of graph_ops.
    run = connection.graph_ops.execute_graph({"id": graph_id})
    downloaded = connection.graph_ops.download_graph({
        "id": graph_id, "destination": str(artifact_dir),
    })
    root = Path(downloaded.path)
    saved = json.loads((root / "executions" / "Default.json").read_text())
    ids = {
        node["name"]: node_id
        for node_id, node in saved.items() if isinstance(node, dict)
    }
    assert run[ids["Prompt"]]["collect"]["list"] == (
        "a red fox a snowy forest"
    )
    image_outputs = run[ids["Image"]]["run_prediction"]["Output"]
    assert isinstance(image_outputs, list) and image_outputs
    description = run[ids["Evaluation"]]["run_prediction"]["Output"]
    assert isinstance(description, list) and description, (
        description.get("error") if isinstance(description, dict) else description
    )
    description_text = "".join(description).lower()
    assert "fox" in description_text
    assert "snow" in description_text

    assert {n["name"] for n in saved.values() if isinstance(n, dict)} == {
        "Inputs", "Prompt", "Image", "Evaluation",
    }
    prompt_id = next(node_id for node_id, node in saved.items()
                     if isinstance(node, dict) and node["name"] == "Prompt")
    assert any(
        value == ["__ref", prompt_id, "collect", "list"]
        for node in saved.values() if isinstance(node, dict)
        for args in node.get("dependencies", {}).values()
        if isinstance(args, dict)
        for values in args.values()
        for value in (values.values() if isinstance(values, dict) else [values])
    )

    session = DataSession({"root": str(root), "unlocked": True})
    run_files = list((root / "execution" / "executions" / "runs").glob("*.json"))
    assert len(run_files) == 1
    with session.open(str(run_files[0].relative_to(root)), "r") as stored:
        persisted = json.load(stored)
    assert persisted["ok"] is True
    assert persisted["result"][ids["Prompt"]]["collect"]["list"] == (
        "a red fox a snowy forest"
    )
    assert "".join(
        persisted["result"][ids["Evaluation"]]["run_prediction"]["Output"]
    ).lower() == description_text

    asset_path = image_outputs[0]
    manifest = json.loads((root / "__graph_package_info.json").read_text())
    if asset_path.startswith("/execution/"):
        asset_rel = asset_path.lstrip("/")
    else:
        asset_rel = asset_path.split(
            f"/{manifest['source_graph_id']}/", 1
        )[1]
    with session.open(str(asset_rel), "rb") as asset:
        assert asset.read(12).startswith(
            (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"RIFF")
        )


@pytest.mark.parametrize("kind", ["local", "http"])
def test_manual_graph_creation_and_execution(
    host, test_account, monkeypatch, kind,
):
    root = Path(host.root)
    monkeypatch.setenv("FRAGMINT_ROOT", str(root / "fragmint_root"))
    client_root = root / f"graph-execution-{kind}"
    client_root.mkdir()
    connection = connect(host, test_account, client_root, kind)
    graph_id = create_cascade(connection)
    assert_cascade_executed(connection, graph_id, root / f"{kind}-readback")


# @pytest.mark.parametrize("kind", ["local", "http"])
# def test_agent_graph_creation_and_same_execution(
#     host, test_account, monkeypatch, kind,
#     verified_fragmint_agent, agent_reply_for,
# ):
#     from utils.agent_message_service import AgentMessageService
#
#     root = Path(host.root)
#     monkeypatch.setenv("FRAGMINT_ROOT", str(root / "fragmint_root"))
#     client_root = root / f"agent-graph-execution-{kind}"
#     client_root.mkdir()
#     connection = connect(host, test_account, client_root, kind)
#     sent = AgentMessageService.send(
#         endpoint=verified_fragmint_agent.endpoint,
#         session_id=verified_fragmint_agent.session_id,
#         message=(
#             f"Using the supplied real {kind} test destination and model, "
#             "create the Default graph cascade: "
#             "FieldSet(character='a red fox', scene='a snowy forest') → "
#             "MergeList.collect(as_string=True) → "
#             "ReplicateCachingComponent.run_prediction with "
#             "model_name='black-forest-labs/flux-schnell' → "
#             "ReplicateCachingComponent.run_prediction with "
#             "model_name='google/gemini-3-pro' and the generated image "
#             "as input. Persist its bindings; reply "
#             "with the graph ID after reading the graph back."
#         ),
#         from_agent=verified_fragmint_agent.requester_name,
#         from_session=verified_fragmint_agent.requester_session,
#         reply_endpoint=verified_fragmint_agent.reply_endpoint,
#         reply_session=verified_fragmint_agent.reply_session,
#     )
#     assert sent.http_status == 200
#     reply = agent_reply_for(sent.message_id)
#     assert reply.reply_to == sent.message_id
#     assert reply.status == "completed"
#     assert reply.graph_id in {g.id for g in connection.graph_ops.list_graphs()}
#     assert_cascade_executed(connection, reply.graph_id, root / f"agent-{kind}-readback")
