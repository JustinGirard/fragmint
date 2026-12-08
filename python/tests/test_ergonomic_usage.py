"""Developer-facing V2 graph calls against real local and remote storage."""

import hashlib
import json
from pathlib import Path

import dotenv
import pytest

from nodejobs.dependencies import field_set, graph_executor
from ai_services.nodes import merge_list
from ai_services.node_mcp import UserData

from fragmint import Fragmint
from fragmint.client.models import ListGraphsRequest
from fragmint.client.registries import LocalGraphRegistry


DEBUG = True


def dprint(*args, **kwargs):
    if DEBUG:
        print(*args, **kwargs)


@pytest.fixture(params=("local", "remote"))
def graph_connection(host, test_account, monkeypatch, request):
    root = Path(host.root)
    monkeypatch.setenv("FRAGMINT_ROOT", str(root / "fragmint_root"))
    project = root / f"stage2-{request.param}"
    if request.param == "local":
        project.mkdir()
    connection = Fragmint.connect_v2(
        root_path=project if request.param == "local" else root,
        host=host.url if request.param == "remote" else None,
        email=test_account.email,
        token=test_account.token,
        execute_class_map={
            "FieldSet": str(Path(field_set.__file__).resolve()),
            "GraphExecutionNode": str(Path(graph_executor.__file__).resolve()),
            "MergeList": str(Path(merge_list.__file__).resolve()),
        } if request.param == "local" else None,
    )
    if request.param == "local":
        connection.create_node_v2("FieldSet", name="bootstrap", fields={})
    return connection, request.param


def test_graph_bound_named_inspection(graph_connection):
    connection, destination = graph_connection
    graph = connection.graph_ops.create_graph(name="NamedInspection")
    other = connection.graph_ops.create_graph(name="OtherInspection")
    node = connection.graph_ops.create_node(
        graph_id=graph.id, node_type="FieldSet", name="Alice"
    )
    assert connection.graph_ops.get_node(graph_id=graph.id, node_id=node.id).name == "Alice"
    with pytest.raises(Exception):
        connection.graph_ops.get_node(graph_id=other.id, node_id=node.id)
    dprint(f"PROOF graph isolation: {destination=} {graph.id=} {node.id=}")


def test_virtual_graph_mergelist_invoke_and_run(graph_connection):
    connection, destination = graph_connection
    created = connection.graph_ops.create_graph(name="VirtualMerge")
    graph = connection.get_graph(created.id)
    node = graph.create_node(
        "MergeList", name="Merge", method="collect",
        arguments={"query": ["red", "blue"], "merge": True},
    )
    assert graph.name == created.name
    assert [item.id for item in graph.list_nodes()] == [node.id]
    fetched = graph.get_node(node.id)
    assert fetched.inspect().method == "collect"
    assert fetched.collect({"query": ["green"], "merge": True})["list"] == ["green"]
    assert fetched.invoke(
        "collect", {"query": ["blue"], "merge": True},
    )["list"] == ["blue"]
    assert fetched.inspect().outputs == {}
    assert fetched.run()["collect"]["list"] == ["red", "blue"]
    assert graph.run()[node.id]["collect"]["list"] == ["red", "blue"]
    assert connection.graph_ops.get_graph(graph_id=graph.id)[node.id][
        "output"]["collect"]["list"] == ["red", "blue"]
    dprint(f"PROOF virtual graph MergeList: {destination=} {graph.id=} {node.id=}")


def test_virtual_graphs_keep_independent_fieldset_context(graph_connection):
    connection, destination = graph_connection
    first = connection.get_graph(
        connection.graph_ops.create_graph(name="VirtualFirst").id
    )
    second = connection.get_graph(
        connection.graph_ops.create_graph(name="VirtualSecond").id
    )
    a = first.create_node(
        "FieldSet", name="Fields", method="set_data",
        arguments={"value": "first-graph"},
    )
    b = second.create_node(
        "FieldSet", name="Fields", method="set_data",
        arguments={"value": "second-graph"},
    )
    connection.bind_graph(second.id)
    assert a.set_data({"value": "first-private"})["value"] == "first-private"
    assert b.invoke("set_data", {"value": "second-private"})[
        "value"] == "second-private"
    assert first.get_node(a.id).get_data({})["value"] == "first-private"
    assert second.get_node(b.id).get_data({})["value"] == "second-private"
    assert a.run()["set_data"]["value"] == "first-graph"
    assert b.run()["set_data"]["value"] == "second-graph"
    assert first.run()[a.id]["set_data"]["value"] == "first-graph"
    assert second.run()[b.id]["set_data"]["value"] == "second-graph"
    assert first.get_node(a.id).get_data({})["value"] == "first-graph"
    assert second.get_node(b.id).get_data({})["value"] == "second-graph"
    assert connection.graph_ops.get_graph(graph_id=first.id)[a.id][
        "output"]["set_data"]["value"] == "first-graph"
    assert connection.graph_ops.get_graph(graph_id=second.id)[b.id][
        "output"]["set_data"]["value"] == "second-graph"
    dprint(f"PROOF independent virtual graphs: {destination=} "
           f"{first.id=} {second.id=}")


def test_connection_retains_virtual_bindings(graph_connection):
    connection, destination = graph_connection
    graph = connection.get_graph(
        connection.graph_ops.create_graph(name="RetainedBindings").id
    )
    assert connection.get_graph(graph.id) is graph
    node = graph.create_node(
        "FieldSet", name="Fields", method="set_data",
        arguments={"value": "initial"},
    )
    assert graph.get_node(node.id) is node
    assert node.set_data({"value": "first"})["value"] == "first"
    assert node.get_data({})["value"] == "first"

    other = Fragmint.connect(connection.spec)
    assert other.get_graph(graph.id).get_node(node.id).get_data({})[
        "value"
    ] == "first"
    assert other.get_graph(graph.id).get_node(node.id).set_data({
        "value": "from-other",
    })["value"] == "from-other"
    assert node.get_data({})["value"] == "from-other"
    assert graph.get_node(node.id) is node
    dprint(f"PROOF virtual binding freshness: {destination=} {graph.id=}")

    connection.graph_ops.configure_method(
        graph_id=graph.id, node_id=node.id,
        method="set_data", arguments={"value": "configured"},
    )
    rebound = graph.get_node(node.id)
    assert rebound is not node
    assert rebound.inspect().inputs["value"]["value"] == "configured"
    assert rebound.get_data({})["value"] == "from-other"

    connection.graph_ops._op(
        graph.id, "delete_node",
        {"node_id": node.id, "allow_null": True},
    )
    with pytest.raises(Exception):
        graph.get_node(node.id)
    with pytest.raises(Exception):
        node.get_data({})
    replacement = graph.create_node(
        "FieldSet", name="Replacement", method="set_data",
        arguments={"value": "replacement"},
    )
    assert graph.get_node(replacement.id) is replacement
    assert replacement.set_data({"value": "persisted"})[
        "value"
    ] == "persisted"
    assert other.get_graph(graph.id).get_node(replacement.id).get_data({})[
        "value"
    ] == "persisted"
    dprint(
        f"PROOF virtual binding invalidation/write-through: "
        f"{destination=} {graph.id=} {replacement.id=}"
    )


@pytest.mark.parametrize("selected", (False, True))
def test_graph_invoke_persists_canonical_outputs(
    graph_connection, selected, repository_integrity,
):
    connection, destination = graph_connection
    graph = connection.graph_ops.create_graph(name="GraphInvokeFirstItem")
    source = connection.graph_ops.create_node(
        graph_id=graph.id, node_type="FieldSet", name="Source",
        method="set_data", arguments={"name": "Alice"},
    )
    target = connection.graph_ops.create_node(
        graph_id=graph.id, node_type="FieldSet", name="Target",
        method="set_data", arguments={"name": None},
    )
    connection.graph_ops.connect(
        graph_id=graph.id, source_id=source.id, source_slot="name",
        destination_id=target.id, argument="name",
    )
    before = connection.graph_ops.get_graph(graph_id=graph.id)
    assert "output" not in before[source.id]
    assert "output" not in before[target.id]
    response = connection.graph_ops.graph_invoke(
        graph_id=graph.id, **({"node_id": target.id} if selected else {}),
    )
    executed = response if selected else response[target.id]
    assert executed["set_data"]["name"] == "Alice"
    persisted = connection.graph_ops.get_graph(graph_id=graph.id)
    assert persisted[source.id]["output"]["set_data"]["name"] == "Alice"
    assert persisted[target.id]["output"]["set_data"]["name"] == "Alice"
    assert persisted[source.id]["dependencies"] == before[source.id]["dependencies"]
    assert persisted[target.id]["dependencies"] == before[target.id]["dependencies"]
    assert persisted[target.id]["dependencies"]["set_data"]["name"] == [
        "__ref", source.id, "set_data", "name",
    ]
    dprint(
        f"PROOF GraphInvoke persisted: {destination=} {selected=} "
        f"{graph.id=} {source.id=} {target.id=} "
        f"{persisted[target.id]['output']=}"
    )
    repository_integrity(
        Path(connection.spec.data_session.get_root()), destination,
    )


@pytest.mark.parametrize(
    "dependency_mode",
    ("evaluate_missing", "skip_missing", "skip_existing"),
)
def test_graph_invoke_dependency_evaluation(
    graph_connection, dependency_mode, repository_integrity,
):
    connection, destination = graph_connection
    graph = connection.graph_ops.create_graph(name="GraphInvokeDependencies")
    a = connection.graph_ops.create_node(
        graph_id=graph.id, node_type="FieldSet", name="A",
        method="set_data", arguments={"value": "Alice"},
    )
    b = connection.graph_ops.create_node(
        graph_id=graph.id, node_type="FieldSet", name="B",
        method="set_data", arguments={"value": None},
    )
    c = connection.graph_ops.create_node(
        graph_id=graph.id, node_type="FieldSet", name="C",
        method="set_data", arguments={"value": None},
    )
    connection.graph_ops.connect(
        graph_id=graph.id, source_id=a.id, source_slot="value",
        destination_id=b.id, argument="value",
    )
    connection.graph_ops.connect(
        graph_id=graph.id, source_id=b.id, source_slot="value",
        destination_id=c.id, argument="value",
    )
    before = connection.graph_ops.get_graph(graph_id=graph.id)
    assert all("output" not in before[node.id] for node in (a, b, c))

    if dependency_mode == "skip_existing":
        seeded = connection.graph_ops.graph_invoke(
            graph_id=graph.id, node_id=b.id,
        )
        assert seeded["set_data"]["value"] == "Alice"
        seeded_graph = connection.graph_ops.get_graph(graph_id=graph.id)
        assert seeded_graph[b.id]["output"]["set_data"]["value"] == "Alice"
        connection.bind_graph(graph.id)
        bound_b = connection.FieldSet_v2(b.id)
        assert bound_b.set_data({"value": "not re-executed"})["value"] == (
            "not re-executed"
        )
        assert bound_b.get_data({})["value"] == "not re-executed"

    result = connection.graph_ops.graph_invoke(
        graph_id=graph.id,
        node_id=c.id,
        skip_dependencies=dependency_mode != "evaluate_missing",
    )
    expected = None if dependency_mode == "skip_missing" else "Alice"
    assert result["set_data"]["value"] == expected

    persisted = connection.graph_ops.get_graph(graph_id=graph.id)
    assert persisted[c.id]["output"]["set_data"]["value"] == expected
    assert all(
        persisted[node.id]["dependencies"] == before[node.id]["dependencies"]
        for node in (a, b, c)
    )
    if dependency_mode == "skip_missing":
        assert "output" not in persisted[a.id]
        assert "output" not in persisted[b.id]
    else:
        assert persisted[a.id]["output"]["set_data"]["value"] == "Alice"
        assert persisted[b.id]["output"]["set_data"]["value"] == "Alice"
    if dependency_mode == "skip_existing":
        assert bound_b.get_data({})["value"] == "not re-executed"
        assert persisted[b.id]["output"] == seeded_graph[b.id]["output"]

    dprint(
        f"PROOF GraphInvoke dependency control: {destination=} "
        f"{dependency_mode=} {graph.id=} {expected=!r}"
    )
    repository_integrity(
        Path(connection.spec.data_session.get_root()), destination,
    )


@pytest.mark.parametrize("skip_dependencies", (False, True))
def test_graph_invoke_fieldset_setter_persistence(
    graph_connection, skip_dependencies,
    repository_integrity,
):
    connection, destination = graph_connection
    graph = connection.graph_ops.create_graph(name="FieldSetSetterPersistence")
    source = connection.graph_ops.create_node(
        graph_id=graph.id, node_type="FieldSet", name="Source",
        method="set_data", arguments={"value": "Alice"},
    )
    target = connection.graph_ops.create_node(
        graph_id=graph.id, node_type="FieldSet", name="Target",
        method="set_data", arguments={"value": None},
    )
    connection.graph_ops.connect(
        graph_id=graph.id, source_id=source.id, source_slot="value",
        destination_id=target.id, argument="value",
    )
    before = connection.graph_ops.get_graph(graph_id=graph.id)
    reference = ["__ref", source.id, "set_data", "value"]
    assert before[target.id]["dependencies"]["set_data"]["value"] == reference
    cache_paths = {
        node.id: before[node.id]["settings"]["cache_path"]
        for node in (source, target)
    }
    assert all("output" not in before[node.id] for node in (source, target))

    connection.bind_graph(graph.id)
    bound = connection.FieldSet_v2(target.id)
    fields = bound.set_fields({
        "query": {"value": {"type": "str"}},
    })
    assert fields["value"]["type"] == "str"
    assert bound.set_data({"value": "Bob"})["value"] == "Bob"
    assert bound.get_data({})["value"] == "Bob"
    inspected = connection.graph_ops.get_node(
        graph_id=graph.id, node_id=target.id,
    )
    assert inspected.local_values is None
    assert connection.graph_ops.get_graph(graph_id=graph.id)[
        target.id
    ]["dependencies"]["set_data"]["value"] == reference

    result = connection.graph_ops.graph_invoke(
        graph_id=graph.id, node_id=target.id,
        skip_dependencies=skip_dependencies,
    )
    expected = None if skip_dependencies else "Alice"
    assert result["set_data"]["value"] == expected
    assert type(result["set_data"]["value"]) is type(expected)
    persisted = connection.graph_ops.get_graph(graph_id=graph.id)
    assert persisted[target.id]["output"]["set_data"]["value"] == expected
    assert type(persisted[target.id]["output"]["set_data"]["value"]) is type(expected)
    local_data = bound.get_data({})
    assert local_data["value"] == expected
    assert type(local_data["value"]) is type(expected)
    assert persisted[target.id]["dependencies"] == before[target.id]["dependencies"]
    assert persisted[target.id]["dependencies"]["set_data"]["value"] == reference
    assert all(
        persisted[node.id]["settings"]["cache_path"] == cache_paths[node.id]
        for node in (source, target)
    )
    if skip_dependencies:
        assert "output" not in persisted[source.id]
    else:
        assert persisted[source.id]["output"]["set_data"]["value"] == "Alice"
    dprint(
        f"PROOF FieldSet graph setter persistence: {destination=} "
        f"{skip_dependencies=} {expected=!r}"
    )
    repository_integrity(
        Path(connection.spec.data_session.get_root()), destination,
        bound=destination == "remote",
    )


@pytest.mark.parametrize(
    "execution_mode",
    ("whole", "selected", "evaluate_missing", "skip_missing", "skip_existing"),
)
def test_graph_invoke_mergelist_generic_execution(
    graph_connection, host, test_account, execution_mode, repository_integrity,
):
    connection, destination = graph_connection
    graph = connection.graph_ops.create_graph(name="MergeListGraphInvoke")
    a = connection.graph_ops.create_node(
        graph_id=graph.id, node_type="MergeList", name="A",
        method="collect",
        arguments={"query": ["red", "blue"], "merge": True},
    )
    b = connection.graph_ops.create_node(
        graph_id=graph.id, node_type="MergeList", name="B",
        method="collect", arguments={"query": None, "merge": True},
    )
    c = connection.graph_ops.create_node(
        graph_id=graph.id, node_type="MergeList", name="C",
        method="collect", arguments={"query": None, "merge": True},
    )
    connection.graph_ops.connect(
        graph_id=graph.id, source_id=a.id, source_slot="list",
        destination_id=b.id, argument="query",
    )
    connection.graph_ops.connect(
        graph_id=graph.id, source_id=b.id, source_slot="list",
        destination_id=c.id, argument="query",
    )
    before = connection.graph_ops.get_graph(graph_id=graph.id)
    assert all("output" not in before[node.id] for node in (a, b, c))

    if execution_mode == "skip_existing":
        seeded = connection.graph_ops.graph_invoke(
            graph_id=graph.id, node_id=b.id,
        )
        assert seeded["collect"]["list"] == ["red", "blue"]
        seeded_graph = connection.graph_ops.get_graph(graph_id=graph.id)
        assert seeded_graph[b.id]["output"]["collect"]["list"] == [
            "red", "blue",
        ]
        connection.bind_graph(graph.id)
        marker = connection.MergeList_v2(b.id).collect({
            "query": ["marker"], "merge": True,
        })
        assert marker["list"] == ["marker"]
        graph_path = _graph_file(
            connection, graph.id, graph.name, destination, host, test_account,
        )
        state_file = (
            graph_path.parent.parent / before[b.id]["settings"]["cache_path"]
            / f"{hashlib.md5(b'merge_list.state').hexdigest()}.json"
        )
        state_before = json.loads(state_file.read_text(encoding="utf-8"))
        assert state_before["latest"] == ["marker"]

    result = connection.graph_ops.graph_invoke(
        graph_id=graph.id,
        **({} if execution_mode == "whole" else {"node_id": c.id}),
        skip_dependencies=execution_mode in ("skip_missing", "skip_existing"),
    )
    executed_c = result[c.id] if execution_mode == "whole" else result
    expected = [None] if execution_mode == "skip_missing" else [
        "red", "blue",
    ]
    assert executed_c["collect"]["list"] == expected

    persisted = connection.graph_ops.get_graph(graph_id=graph.id)
    assert persisted[c.id]["output"]["collect"]["list"] == expected
    assert all(
        persisted[node.id]["dependencies"] == before[node.id]["dependencies"]
        for node in (a, b, c)
    )
    assert persisted[b.id]["dependencies"]["collect"]["query"] == [
        "__ref", a.id, "collect", "list",
    ]
    assert persisted[c.id]["dependencies"]["collect"]["query"] == [
        "__ref", b.id, "collect", "list",
    ]
    if execution_mode == "skip_missing":
        assert "output" not in persisted[a.id]
        assert "output" not in persisted[b.id]
    else:
        assert persisted[a.id]["output"]["collect"]["list"] == [
            "red", "blue",
        ]
        assert persisted[b.id]["output"]["collect"]["list"] == [
            "red", "blue",
        ]
    if execution_mode == "skip_existing":
        assert persisted[b.id]["output"] == seeded_graph[b.id]["output"]
        assert json.loads(state_file.read_text(encoding="utf-8")) == state_before

    dprint(
        f"PROOF generic MergeList GraphInvoke: {destination=} "
        f"{execution_mode=} {graph.id=} {expected=!r}"
    )
    repository_integrity(
        Path(connection.spec.data_session.get_root()), destination,
        bound=destination == "remote" and execution_mode == "skip_existing",
    )


def test_graph_invoke_mergelist_changed_literal_input(
    graph_connection, repository_integrity,
):
    connection, destination = graph_connection
    graph = connection.graph_ops.create_graph(name="MergeListChangedInput")
    a = connection.graph_ops.create_node(
        graph_id=graph.id, node_type="MergeList", name="A",
        method="collect",
        arguments={"query": ["red", "blue"], "merge": True},
    )
    b = connection.graph_ops.create_node(
        graph_id=graph.id, node_type="MergeList", name="B",
        method="collect", arguments={"query": None, "merge": True},
    )
    c = connection.graph_ops.create_node(
        graph_id=graph.id, node_type="MergeList", name="C",
        method="collect", arguments={"query": None, "merge": True},
    )
    connection.graph_ops.connect(
        graph_id=graph.id, source_id=a.id, source_slot="list",
        destination_id=b.id, argument="query",
    )
    connection.graph_ops.connect(
        graph_id=graph.id, source_id=b.id, source_slot="list",
        destination_id=c.id, argument="query",
    )
    before = connection.graph_ops.get_graph(graph_id=graph.id)
    initial = connection.graph_ops.graph_invoke(graph_id=graph.id)
    assert all(
        initial[node.id]["collect"]["list"] == ["red", "blue"]
        for node in (a, b, c)
    )
    initial_persisted = connection.graph_ops.get_graph(graph_id=graph.id)
    assert all(
        initial_persisted[node.id]["output"]["collect"]["list"]
        == ["red", "blue"]
        for node in (a, b, c)
    )

    connection.graph_ops.set_port_value(
        graph_id=graph.id, node_id=a.id,
        argument="query", value=["green"],
    )
    changed = connection.graph_ops.get_graph(graph_id=graph.id)
    assert changed[a.id]["dependencies"]["collect"]["query"] == ["green"]
    assert all(
        changed[node.id]["dependencies"] == before[node.id]["dependencies"]
        for node in (b, c)
    )

    skipped = connection.graph_ops.graph_invoke(
        graph_id=graph.id, node_id=c.id, skip_dependencies=True,
    )
    assert skipped["collect"]["list"] == ["red", "blue"]
    skipped_persisted = connection.graph_ops.get_graph(graph_id=graph.id)
    for node in (a, b):
        assert skipped_persisted[node.id]["output"] == (
            initial_persisted[node.id]["output"]
        )
    assert skipped_persisted[c.id]["output"]["collect"]["list"] == [
        "red", "blue",
    ]
    assert all(
        skipped_persisted[node.id]["dependencies"]
        == changed[node.id]["dependencies"]
        for node in (a, b, c)
    )

    result = connection.graph_ops.graph_invoke(
        graph_id=graph.id, node_id=c.id,
    )
    assert result["collect"]["list"] == ["green"]
    persisted = connection.graph_ops.get_graph(graph_id=graph.id)
    assert all(
        persisted[node.id]["output"]["collect"]["list"] == ["green"]
        for node in (a, b, c)
    )
    assert persisted[a.id]["dependencies"]["collect"]["query"] == ["green"]
    assert persisted[b.id]["dependencies"]["collect"]["query"] == [
        "__ref", a.id, "collect", "list",
    ]
    assert persisted[c.id]["dependencies"]["collect"]["query"] == [
        "__ref", b.id, "collect", "list",
    ]
    assert all(
        persisted[node.id]["dependencies"] == before[node.id]["dependencies"]
        for node in (b, c)
    )
    assert result["collect"]["v1"] == "green"
    whole = connection.graph_ops.graph_invoke(graph_id=graph.id)
    whole_persisted = connection.graph_ops.get_graph(graph_id=graph.id)
    for node in (a, b, c):
        selected_output = persisted[node.id]["output"]["collect"]
        assert selected_output["list"] == ["green"]
        assert selected_output["v1"] == "green"
        assert whole[node.id]["collect"] == selected_output
        assert whole_persisted[node.id]["output"]["collect"] == selected_output
    assert all(
        whole_persisted[node.id]["dependencies"]
        == persisted[node.id]["dependencies"]
        for node in (a, b, c)
    )
    dprint(
        f"PROOF MergeList changed graph input: {destination=} {graph.id=} "
        f"initial={initial[c.id]['collect']['list']!r} "
        f"skipped={skipped['collect']['list']!r} "
        f"changed={result['collect']['list']!r}"
    )
    repository_integrity(
        Path(connection.spec.data_session.get_root()), destination,
    )


def test_graph_invoke_nested_mergelist_child(
    graph_connection, host, test_account, repository_integrity,
):
    connection, destination = graph_connection
    child = connection.graph_ops.create_graph(name="MergeListChild")
    child_a = connection.graph_ops.create_node(
        graph_id=child.id, node_type="MergeList", name="ChildA",
        method="collect", arguments={"query": None, "merge": True},
    )
    child_b = connection.graph_ops.create_node(
        graph_id=child.id, node_type="MergeList", name="ChildB",
        method="collect", arguments={"query": None, "merge": True},
    )
    connection.graph_ops.connect(
        graph_id=child.id, source_id=child_a.id, source_slot="list",
        destination_id=child_b.id, argument="query",
    )
    published = connection.graph_ops.publish_output(
        graph_id=child.id, node_id=child_b.id,
        slot="list", alias="published",
    )
    assert published["reference"] == [
        "__ref", child_b.id, "collect", "list",
    ]
    child_before = connection.graph_ops.get_graph(graph_id=child.id)
    assert child_before["__outputs"]["published"] == published["reference"]
    assert child_before[child_b.id]["dependencies"]["collect"]["query"] == [
        "__ref", child_a.id, "collect", "list",
    ]
    assert all("output" not in child_before[node.id] for node in (child_a, child_b))

    parent = connection.graph_ops.create_graph(name="MergeListNestedParent")
    child_values = {
        f"{child_a.id}.collect.query": ["red", "blue"],
    }
    source = connection.graph_ops.create_node(
        graph_id=parent.id, node_type="MergeList", name="ParentSource",
        method="collect",
        arguments={"query": [child_values], "merge": True},
    )
    nested = connection.graph_ops.create_node(
        graph_id=parent.id, node_type="GraphExecutionNode", name="Nested",
        method="execute",
        arguments={
            "graph": _child_graph_reference(
                connection, child, destination, host, test_account,
            ),
            "values": None,
            "overwrite": True,
        },
    )
    sink = connection.graph_ops.create_node(
        graph_id=parent.id, node_type="MergeList", name="ParentSink",
        method="collect", arguments={"query": None, "merge": True},
    )
    connection.graph_ops.connect(
        graph_id=parent.id, source_id=source.id, source_slot="v1",
        destination_id=nested.id, argument="values",
    )
    connection.graph_ops.connect(
        graph_id=parent.id, source_id=nested.id, source_slot="published",
        destination_id=sink.id, argument="query",
    )
    before = connection.graph_ops.get_graph(graph_id=parent.id)
    assert all(
        "output" not in before[node.id] for node in (source, nested, sink)
    )

    result = connection.graph_ops.graph_invoke(
        graph_id=parent.id, node_id=sink.id,
    )
    assert result["collect"]["list"] == ["red", "blue"]
    persisted = connection.graph_ops.get_graph(graph_id=parent.id)
    assert persisted[source.id]["output"]["collect"]["v1"] == child_values
    nested_output = persisted[nested.id]["output"]["execute"]
    assert nested_output[child_a.id]["collect"]["list"] == ["red", "blue"]
    assert nested_output[child_b.id]["collect"]["list"] == ["red", "blue"]
    assert nested_output["published"] == ["red", "blue"]
    assert persisted[sink.id]["output"]["collect"]["list"] == [
        "red", "blue",
    ]
    assert all(
        persisted[node.id]["dependencies"] == before[node.id]["dependencies"]
        for node in (source, nested, sink)
    )
    assert persisted[nested.id]["dependencies"]["execute"]["values"] == [
        "__ref", source.id, "collect", "v1",
    ]
    assert persisted[sink.id]["dependencies"]["collect"]["query"] == [
        "__ref", nested.id, "execute", "published",
    ]
    assert connection.graph_ops.get_graph(graph_id=child.id)[
        child_b.id
    ]["dependencies"] == child_before[child_b.id]["dependencies"]
    dprint(
        f"PROOF nested MergeList GraphInvoke: {destination=} "
        f"{parent.id=} {child.id=} "
        f"published={nested_output['published']!r}"
    )
    repository_integrity(
        Path(connection.spec.data_session.get_root()), destination,
    )


def test_graph_invoke_nested_child_only_mergelist(
    graph_connection, host, test_account, repository_integrity,
):
    connection, destination = graph_connection
    child = connection.graph_ops.create_graph(name="ChildOnlyMergeList")
    child_a = connection.graph_ops.create_node(
        graph_id=child.id, node_type="MergeList", name="ChildA",
        method="collect", arguments={"query": None, "merge": True},
    )
    child_b = connection.graph_ops.create_node(
        graph_id=child.id, node_type="MergeList", name="ChildB",
        method="collect", arguments={"query": None, "merge": True},
    )
    connection.graph_ops.connect(
        graph_id=child.id, source_id=child_a.id, source_slot="list",
        destination_id=child_b.id, argument="query",
    )
    published = connection.graph_ops.publish_output(
        graph_id=child.id, node_id=child_b.id,
        slot="list", alias="published",
    )
    child_before = connection.graph_ops.get_graph(graph_id=child.id)
    assert published["reference"] == [
        "__ref", child_b.id, "collect", "list",
    ]
    assert child_before["__outputs"]["published"] == published["reference"]
    assert child_before[child_b.id]["dependencies"]["collect"]["query"] == [
        "__ref", child_a.id, "collect", "list",
    ]
    assert all("output" not in child_before[node.id] for node in (child_a, child_b))

    parent = connection.graph_ops.create_graph(name="ChildOnlyMergeListParent")
    child_values = {f"{child_a.id}.collect.query": ["red", "blue"]}
    source = connection.graph_ops.create_node(
        graph_id=parent.id, node_type="FieldSet", name="ParentSource",
        method="set_data", arguments={"payload": child_values},
    )
    nested = connection.graph_ops.create_node(
        graph_id=parent.id, node_type="GraphExecutionNode", name="Nested",
        method="execute",
        arguments={
            "graph": _child_graph_reference(
                connection, child, destination, host, test_account,
            ),
            "values": None,
            "overwrite": True,
        },
    )
    sink = connection.graph_ops.create_node(
        graph_id=parent.id, node_type="FieldSet", name="ParentSink",
        method="set_data", arguments={"published": None},
    )
    connection.graph_ops.connect(
        graph_id=parent.id, source_id=source.id, source_slot="payload",
        destination_id=nested.id, argument="values",
    )
    connection.graph_ops.connect(
        graph_id=parent.id, source_id=nested.id, source_slot="published",
        destination_id=sink.id, argument="published",
    )
    before = connection.graph_ops.get_graph(graph_id=parent.id)
    assert {entry["clas"] for entry in before.values() if "clas" in entry} == {
        "FieldSet", "GraphExecutionNode",
    }
    assert all("output" not in before[node.id] for node in (source, nested, sink))

    result = connection.graph_ops.graph_invoke(
        graph_id=parent.id, node_id=sink.id,
    )
    assert result["set_data"]["published"] == ["red", "blue"]
    persisted = connection.graph_ops.get_graph(graph_id=parent.id)
    assert persisted[source.id]["output"]["set_data"]["payload"] == child_values
    nested_output = persisted[nested.id]["output"]["execute"]
    assert nested_output[child_a.id]["collect"]["list"] == ["red", "blue"]
    assert nested_output[child_b.id]["collect"]["list"] == ["red", "blue"]
    assert nested_output["published"] == ["red", "blue"]
    assert persisted[sink.id]["output"]["set_data"]["published"] == [
        "red", "blue",
    ]
    assert all(
        persisted[node.id]["dependencies"] == before[node.id]["dependencies"]
        for node in (source, nested, sink)
    )
    assert persisted[nested.id]["dependencies"]["execute"]["values"] == [
        "__ref", source.id, "set_data", "payload",
    ]
    assert persisted[sink.id]["dependencies"]["set_data"]["published"] == [
        "__ref", nested.id, "execute", "published",
    ]
    assert connection.graph_ops.get_graph(graph_id=child.id)[
        child_b.id
    ]["dependencies"] == child_before[child_b.id]["dependencies"]
    dprint(
        f"PROOF child-only MergeList resolver: {destination=} "
        f"{parent.id=} {child.id=} published={nested_output['published']!r}"
    )
    repository_integrity(
        Path(connection.spec.data_session.get_root()), destination,
    )


def test_graph_bound_distinct_state(graph_connection):
    connection, destination = graph_connection
    graph = connection.graph_ops.create_graph(name="DistinctState")
    node = connection.graph_ops.create_node(
        graph_id=graph.id, node_type="FieldSet", name="FieldState",
        method="set_data", arguments={"name": None},
    )
    connection.bind_graph(graph.id)
    bound = connection.FieldSet_v2(node.id)
    assert bound.set_fields({"query": {"name": {"type": "str"}}})["name"]["type"] == "str"
    assert bound.set_data({"name": None})["name"] is None
    assert bound.get_data({})["name"] is None
    state = connection.graph_ops.get_node(graph_id=graph.id, node_id=node.id)
    assert state.inputs["name"] == {"connected": False, "available": True, "value": None}
    assert state.outputs == {}
    assert connection.graph_ops.get_graph(graph_id=graph.id)[node.id]["dependencies"] == {
        "set_data": {"name": None},
    }
    dprint(f"PROOF separate states: {destination=} {node.id=} {state.inputs=}")


def test_graph_bound_registered_methods(graph_connection):
    connection, destination = graph_connection
    graph = connection.graph_ops.create_graph(name="RegisteredMethods")
    field = connection.graph_ops.create_node(
        graph_id=graph.id, node_type="FieldSet", name="Field", method="set_data"
    )
    nested = connection.graph_ops.create_node(
        graph_id=graph.id, node_type="GraphExecutionNode", name="Nested", method="execute"
    )
    assert connection.graph_ops.get_node(graph_id=graph.id, node_id=field.id).method == "set_data"
    assert connection.graph_ops.get_node(graph_id=graph.id, node_id=nested.id).method == "execute"
    dprint(f"PROOF registered methods: {destination=} {field.id=} {nested.id=}")


def test_graph_bound_port_sequence(graph_connection):
    connection, destination = graph_connection
    graph = connection.graph_ops.create_graph(name="PortSequence")
    source = connection.graph_ops.create_node(
        graph_id=graph.id, node_type="FieldSet", name="Source", method="set_data"
    )
    target = connection.graph_ops.create_node(
        graph_id=graph.id, node_type="FieldSet", name="Target", method="set_data"
    )
    connection.graph_ops.set_port_value(
        graph_id=graph.id, node_id=target.id, argument="name", value="literal"
    )
    assert connection.graph_ops.get_port_value(
        graph_id=graph.id, node_id=target.id, argument="name"
    )["value"] == "literal"
    connection.graph_ops.connect(
        graph_id=graph.id, source_id=source.id, source_slot="name",
        destination_id=target.id, argument="name",
    )
    port = connection.graph_ops.get_port_value(
        graph_id=graph.id, node_id=target.id, argument="name"
    )
    assert port["connected"] and not port["available"]
    assert port["source"]["node_id"] == source.id
    with pytest.raises(Exception):
        connection.graph_ops.set_port_value(
            graph_id=graph.id, node_id=target.id, argument="name", value="overwrite"
        )
    connection.graph_ops.disconnect(
        graph_id=graph.id, node_id=target.id, argument="name"
    )
    assert connection.graph_ops.get_port_value(
        graph_id=graph.id, node_id=target.id, argument="name"
    ) == {"connected": False, "available": True, "value": None}
    dprint(f"PROOF port sequence: {destination=} {source.id=} {target.id=}")


def test_graph_bound_local_save_preserves_connection(graph_connection):
    connection, destination = graph_connection
    graph = connection.graph_ops.create_graph(name="LocalSave")
    source = connection.graph_ops.create_node(
        graph_id=graph.id, node_type="FieldSet", name="Source", method="set_data"
    )
    target = connection.graph_ops.create_node(
        graph_id=graph.id, node_type="FieldSet", name="Target", method="set_data"
    )
    connection.graph_ops.connect(
        graph_id=graph.id, source_id=source.id, source_slot="name",
        destination_id=target.id, argument="name",
    )
    before = connection.graph_ops.get_port_value(
        graph_id=graph.id, node_id=target.id, argument="name"
    )
    connection.bind_graph(graph.id)
    bound = connection.FieldSet_v2(target.id)
    bound.set_fields({"query": {"name": {"type": "str"}}})
    assert bound.set_data({"name": "Bob"})["name"] == "Bob"
    assert bound.set_data({"name": None})["name"] is None
    assert bound.get_data({})["name"] is None
    assert connection.graph_ops.get_port_value(
        graph_id=graph.id, node_id=target.id, argument="name"
    ) == before
    assert connection.graph_ops.get_node(graph_id=graph.id, node_id=target.id).outputs == {}
    dprint(f"PROOF save preserves wiring: {destination=} {target.id=} {before=}")


def test_graph_bound_named_creation(graph_connection):
    connection, destination = graph_connection
    graph = connection.graph_ops.create_graph(name="NamedCreation")
    nodes = [
        connection.graph_ops.create_node(
            graph_id=graph.id, node_type=node_type, name=node_type,
            method=method,
        )
        for node_type, method in (
            ("FieldSet", "set_data"), ("GraphExecutionNode", "execute"),
        )
    ]
    assert {node.id for node in nodes} == {
        node.id for node in connection.graph_ops.list_nodes(graph_id=graph.id)
    }
    assert [
        connection.graph_ops.get_node(graph_id=graph.id, node_id=node.id).method
        for node in nodes
    ] == ["set_data", "execute"]
    dprint(f"PROOF named creation: {destination=} {graph.id=} {nodes=}")


def test_graph_bound_declarative_entries(graph_connection, repository_integrity):
    connection, destination = graph_connection
    graph = connection.graph_ops.create_graph(name="DeclarativeEntries")
    source = connection.graph_ops.create_node(
        graph_id=graph.id, node_type="FieldSet", name="Source",
    )
    target = connection.graph_ops.create_node(
        graph_id=graph.id, node_type="SomeOtherNode", name="Target",
        method="some_operation", arguments={"input": None},
    )
    entries = connection.graph_ops.get_graph(graph_id=graph.id)
    assert entries[source.id]["dependencies"] == {}
    assert entries[target.id]["dependencies"] == {
        "some_operation": {"input": None},
    }
    incomplete = connection.graph_ops.get_node(graph_id=graph.id, node_id=source.id)
    assert incomplete.method is None and incomplete.inputs == {}
    connection.graph_ops.configure_method(
        graph_id=graph.id, node_id=source.id, method="set_data",
        arguments={"name": None},
    )
    assert connection.graph_ops.get_node(
        graph_id=graph.id, node_id=source.id
    ).method == "set_data"
    generic = connection.graph_ops.get_node(graph_id=graph.id, node_id=target.id)
    assert generic.method == "some_operation"
    assert generic.inputs["input"] == {
        "connected": False, "available": True, "value": None,
    }
    connection.graph_ops.connect(
        graph_id=graph.id, source_id=source.id,
        source_slot="name", destination_id=target.id, argument="input",
    )
    entries = connection.graph_ops.get_graph(graph_id=graph.id)
    assert entries[source.id]["dependencies"] == {"set_data": {"name": None}}
    assert entries[target.id]["dependencies"]["some_operation"]["input"] == [
        "__ref", source.id, "set_data", "name",
    ]
    assert {node.id for node in connection.graph_ops.list_nodes(graph_id=graph.id)} == {
        source.id, target.id,
    }
    dprint(f"PROOF declarative graph: {destination=} {graph.id=} {entries=}")
    repository_integrity(
        Path(connection.spec.data_session.get_root()), destination,
    )


def test_named_graph_bound_fieldset_invoke(graph_connection):
    connection, destination = graph_connection
    graph = connection.graph_ops.create_graph(name="NamedConfiguration")
    target = connection.graph_ops.create_node(
        graph_id=graph.id, node_type="FieldSet", name="NamedFieldSet",
        method="set_data", arguments={"name": None},
    )
    connection.bind_graph(graph.id)
    node = connection.FieldSet_v2(target.id)
    fields = node.set_fields({"query": {"name": {"type": "str"}}})
    dprint(f"PROOF named Invoke fields: {destination=} {fields=}")
    assert fields["name"]["type"] == "str"
    assert node.set_data({"name": "Bob"})["name"] == "Bob"
    assert node.set_data({"name": None})["name"] is None
    assert connection.graph_ops.get_graph(graph_id=graph.id)[target.id][
        "dependencies"
    ] == {"set_data": {"name": None}}
    dprint(f"PROOF named Invoke configuration: {destination=} {target.id=}")


def _child_graph_reference(connection, child, destination, host, account):
    if destination == "remote":
        return f"<gid-{child.id}->/executions/{child.name}.json"
    return str(_graph_file(
        connection, child.id, child.name, destination, host, account,
    ))


def _graph_file(connection, graph_id, graph_name, destination, host, account):
    if destination == "local":
        graph_root, _ = LocalGraphRegistry.select(
            Path(host.root) / "fragmint_root",
            connection.spec.data_session.get_root(), graph_id, account.email,
        )
    else:
        graph_root = Path(UserData.user_root_abs(
            public_root_abs=str(host.root), auth_email=account.email,
        )) / "graphs" / graph_id
    return graph_root / "executions" / f"{graph_name}.json"


def test_graph_bound_persisted_reference_inspection(
    graph_connection, host, test_account, repository_integrity,
):
    connection, destination = graph_connection
    graph = connection.graph_ops.create_graph(name="PersistedReferences")
    source = connection.graph_ops.create_node(
        graph_id=graph.id, node_type="UnloadedSource", name="Source",
        method="produce", arguments={"unused": None},
    )
    target = connection.graph_ops.create_node(
        graph_id=graph.id, node_type="UnloadedTarget", name="Target",
        method="accept", arguments={
            "nested": ["__ref", source.id, "produce", "nested", "a.b"],
            "list": ["__ref", source.id, "produce", "items", 1],
            "null": ["__ref", source.id, "produce", "empty"],
            "missing": ["__ref", source.id, "produce", "absent"],
            "invalid": ["__ref", "absent_node", "produce", "empty"],
            "structured": {"found": ["__ref", source.id, "produce", "empty"]},
            "unresolved": {"missing": ["__ref", source.id, "produce", "absent"]},
        },
    )
    before = connection.graph_ops.get_node(graph_id=graph.id, node_id=target.id)
    assert not before.inputs["null"]["available"]
    graph_path = _graph_file(
        connection, graph.id, graph.name, destination, host, test_account,
    )
    persisted = json.loads(graph_path.read_text(encoding="utf-8"))
    persisted[source.id]["output"] = {"produce": {
        "nested": {"a.b": "literal dotted key"},
        "items": ["first", "second"], "empty": None,
    }}
    persisted["__outputs"] = {
        "published": ["__ref", source.id, "produce", "nested"],
    }
    graph_path.write_text(json.dumps(persisted, indent=2) + "\n", encoding="utf-8")
    inspected = connection.graph_ops.get_node(graph_id=graph.id, node_id=target.id)
    assert inspected.inputs["nested"]["value"] == "literal dotted key"
    assert inspected.inputs["list"]["value"] == "second"
    assert inspected.inputs["null"] == {
        "connected": True,
        "source": {"node_id": source.id, "method": "produce", "slot": "empty", "path": ["empty"]},
        "available": True, "value": None,
    }
    assert not inspected.inputs["missing"]["available"]
    assert not inspected.inputs["invalid"]["available"]
    assert inspected.inputs["structured"]["value"] == {"found": None}
    assert not inspected.inputs["unresolved"]["available"]
    produced = connection.graph_ops.get_node(graph_id=graph.id, node_id=source.id)
    assert produced.outputs["empty"] == {"available": True, "value": None}
    assert "published" not in produced.outputs
    assert produced.published_outputs["published"] == [
        "__ref", source.id, "produce", "nested",
    ]
    assert connection.graph_ops.get_graph(graph_id=graph.id) == persisted
    dprint(f"PROOF persisted references: {destination=} {graph.id=} {inspected.inputs=}")
    repository_integrity(Path(connection.spec.data_session.get_root()), destination)


def test_graph_bound_rejects_symlink_escape(
    graph_connection, host, test_account, repository_integrity,
):
    connection, destination = graph_connection
    graph = connection.graph_ops.create_graph(name="ScopedGraph")
    graph_path = _graph_file(
        connection, graph.id, graph.name, destination, host, test_account,
    )
    outside = Path(host.root) / f"outside-{destination}.json"
    outside.write_text(graph_path.read_text(encoding="utf-8"), encoding="utf-8")
    original = graph_path.read_bytes()
    graph_path.unlink()
    graph_path.symlink_to(outside)
    try:
        with pytest.raises(Exception):
            connection.graph_ops.get_graph(graph_id=graph.id)
        with pytest.raises(Exception):
            connection.graph_ops.get_node(graph_id=graph.id, node_id="absent")
    finally:
        graph_path.unlink()
        graph_path.write_bytes(original)
    assert connection.graph_ops.get_graph(graph_id=graph.id) == {}
    dprint(f"PROOF scoped graph symlink rejected: {destination=} {graph.id=}")
    repository_integrity(Path(connection.spec.data_session.get_root()), destination)


def test_named_fieldset_definition_lifecycle(graph_connection, repository_integrity):
    connection, destination = graph_connection
    graph = connection.graph_ops.create_graph(name="FieldLifecycle")
    created = connection.graph_ops.create_node(
        graph_id=graph.id, node_type="FieldSet", name="Configured",
        method="set_data", arguments={"name": None},
    )
    connection.bind_graph(graph.id)
    fieldset = connection.FieldSet_v2(created.id)
    before = connection.graph_ops.get_graph(graph_id=graph.id)
    fieldset.set_fields({"query": {
        "name": {"type": "str"}, "age": {"type": "int"},
    }})
    assert fieldset.set_data({"name": "Alice", "age": 30})["age"] == 30
    fieldset.set_fields({"query": {"name": {"type": "str"}}})
    assert "age" not in fieldset.get_fields({})
    fieldset.set_data({"name": "Alice"})
    values = fieldset.get_data({})
    assert "age" not in values
    assert "age" not in values["_as_json"]
    assert values["name"] == "Alice"
    assert connection.graph_ops.get_graph(graph_id=graph.id) == before
    dprint(f"PROOF FieldSet lifecycle: {destination=} {created.id=} {values=}")
    repository_integrity(
        Path(connection.spec.data_session.get_root()), destination,
        bound=destination == "remote",
    )


def _assert_saved_value(host, root, destination, account, created, value):
    if Path(destination).is_dir():
        graph_path = LocalGraphRegistry.default_graph_path(
            root / "fragmint_root", destination, account.email
        )
        saved = json.loads(graph_path.read_text(encoding="utf-8"))
        assert saved[created.id]["dependencies"]["set_data"]["value"] == value
        return
    graphs = Fragmint.list_graphs(ListGraphsRequest({
        ListGraphsRequest.host: str(destination),
        ListGraphsRequest.account: account,
    }))
    matching = [graph for graph in graphs if graph.name == "Default"]
    assert len(matching) == 1
    values_files = list(
        (Path(host.root) / ".node_mcp_server" / "user_data").glob(
            f"*/graphs/{matching[0].id}/{created.id}/*.json"
        )
    )
    assert len(values_files) == 1, values_files
    assert json.loads(values_files[0].read_text())["value"] == value


@pytest.mark.parametrize("destination_kind", ("local", "remote"))
def test_bound_fieldset_set_data_persists(
    host, test_account, monkeypatch, destination_kind, repository_integrity
):
    root = Path(host.root)
    monkeypatch.setenv("FRAGMINT_ROOT", str(root / "fragmint_root"))
    project = root / "ergonomic-project"
    if destination_kind == "local":
        project.mkdir()
    destination = project if destination_kind == "local" else host.url

    connection = (
        Fragmint.connect_v2(
            root_path=project,
            email=test_account.email,
            token=test_account.token,
            execute_class_map={"FieldSet": str(Path(field_set.__file__).resolve())},
        )
        if destination_kind == "local"
        else Fragmint.connect_v2(
            root_path=root,
            host=host.url,
            email=test_account.email,
            token=test_account.token,
        )
    )
    created = connection.create_node_v2(
        "FieldSet", name="profile", fields={"title": "Initial", "count": 1}
    )
    default = next(graph for graph in connection.graph_ops.list_graphs()
                   if graph.name == "Default")
    named = connection.graph_ops.create_graph(name="EmptyInventory")
    populated = connection.graph_ops.list_nodes(graph_id=default.id)
    empty = connection.graph_ops.list_nodes(graph_id=named.id)
    assert [(node.id, node.name, node.type) for node in populated] == [
        (created.id, "profile", "FieldSet")
    ]
    assert empty == []
    assert connection.graph_ops.list_nodes(graph_id=default.id) == populated
    dprint(f"PROOF graph isolation: destination={destination_kind!r} "
           f"default={default.id!r} nodes={populated!r} "
           f"named={named.id!r} nodes={empty!r}")
    profile = connection.FieldSet_v2("profile")
    result = profile.set_data({"value": "hello"})
    assert result["value"] == "hello"

    _assert_saved_value(
        host, root, destination, test_account.credentials, created, "hello"
    )
    dprint(
        f"PROOF ergonomic V2 FieldSet persisted: destination={destination_kind!r} "
        f"node_id={created.id!r} value={result['value']!r}"
    )
    repository_integrity(
        Path(connection.spec.data_session.get_root()),
        destination_kind, bound=destination_kind == "remote",
    )


@pytest.mark.parametrize("destination_kind", ("local", "remote"))
def test_static_bound_fieldset_set_data_persists(
    host, test_account, monkeypatch, destination_kind, repository_integrity
):
    root = Path(host.root)
    monkeypatch.setenv("FRAGMINT_ROOT", str(root / "fragmint_root"))
    project = root / "static-ergonomic-project"
    if destination_kind == "local":
        project.mkdir()
    destination = project if destination_kind == "local" else host.url

    connection = (
        Fragmint.connect_v2(
            root_path=project,
            email=test_account.email,
            token=test_account.token,
            execute_class_map={"FieldSet": str(Path(field_set.__file__).resolve())},
        )
        if destination_kind == "local"
        else Fragmint.connect_v2(
            root_path=root,
            host=host.url,
            email=test_account.email,
            token=test_account.token,
        )
    )
    created = connection.create_node_v2(
        "FieldSet", name="profile", fields={"title": "Initial", "count": 1}
    )
    profile = Fragmint.FieldSet_v2("profile", connection=connection)
    result = profile.set_data({"value": "hello"})
    assert result["value"] == "hello"

    _assert_saved_value(
        host, root, destination, test_account.credentials, created, "hello"
    )
    dprint(
        f"PROOF static ergonomic V2 FieldSet persisted: destination={destination_kind!r} "
        f"node_id={created.id!r} value={result['value']!r}"
    )
    repository_integrity(
        Path(connection.spec.data_session.get_root()),
        destination_kind, bound=destination_kind == "remote",
    )


if __name__ == "__main__":
    dotenv.load_dotenv()
    raise SystemExit(pytest.main([__file__]))
