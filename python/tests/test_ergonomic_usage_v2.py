"""V2 side-by-side ergonomic replica using the real local and HTTP destinations."""

from pathlib import Path

import dotenv
import pytest

from ai_services.nodes import field_set
from nodejobs.dependencies.BaseSession import DataSession

from fragmint import Fragmint
from test_ergonomic_usage import _assert_saved_value


DEBUG = True


def dprint(*args, **kwargs):
    if DEBUG:
        print(*args, **kwargs)


@pytest.mark.parametrize("destination_kind", ("local", "remote"))
def test_bound_fieldset_set_data_persists_v2(
    host, test_account, monkeypatch, destination_kind
):
    root = Path(host.root)
    monkeypatch.setenv("FRAGMINT_ROOT", str(root / "fragmint_root"))
    project = root / "ergonomic-project"
    if destination_kind == "local":
        project.mkdir()
    destination = project if destination_kind == "local" else host.url
    account = test_account.credentials
    connection = Fragmint.connect_v2(
        destination,
        account=account,
        data_session=DataSession({
            DataSession.f_root: str(root / "ergonomic-session"),
            DataSession.f_unlocked: True,
        }),
        execute_class_map=(
            {"FieldSet": str(Path(field_set.__file__).resolve())}
            if destination_kind == "local" else None
        ),
    )
    created = connection.create_node_v2(
        "FieldSet", name="Profile", fields={"title": "Initial", "count": 1},
    )
    if destination_kind == "remote":
        connection.bind_default_graph_v2()
    fs = connection.FieldSet_v2(created.id)
    result = fs.set_data({"value": "hello"})
    assert result["value"] == "hello"
    _assert_saved_value(host, root, destination, account, created, "hello")
    dprint(
        f"PROOF ergonomic V2 FieldSet persisted: destination={destination_kind!r} "
        f"node_id={created.id!r} value={result['value']!r}"
    )


@pytest.mark.parametrize("destination_kind", ("local", "remote"))
def test_static_bound_fieldset_set_data_persists_v2(
    host, test_account, monkeypatch, destination_kind
):
    root = Path(host.root)
    monkeypatch.setenv("FRAGMINT_ROOT", str(root / "fragmint_root"))
    project = root / "static-ergonomic-project"
    if destination_kind == "local":
        project.mkdir()
    destination = project if destination_kind == "local" else host.url
    account = test_account.credentials
    connection = Fragmint.connect_v2(
        destination,
        account=account,
        data_session=DataSession({
            DataSession.f_root: str(root / "static-ergonomic-session"),
            DataSession.f_unlocked: True,
        }),
        execute_class_map=(
            {"FieldSet": str(Path(field_set.__file__).resolve())}
            if destination_kind == "local" else None
        ),
    )
    created = connection.create_node_v2(
        "FieldSet", name="Profile", fields={"title": "Initial", "count": 1},
    )
    if destination_kind == "remote":
        connection.bind_default_graph_v2()
    fs = Fragmint.FieldSet_v2(created.id, connection=connection)
    result = fs.set_data({"value": "hello"})
    assert result["value"] == "hello"
    _assert_saved_value(host, root, destination, account, created, "hello")
    dprint(
        f"PROOF static ergonomic V2 FieldSet persisted: destination={destination_kind!r} "
        f"node_id={created.id!r} value={result['value']!r}"
    )


if __name__ == "__main__":
    dotenv.load_dotenv()
    raise SystemExit(pytest.main([__file__]))
