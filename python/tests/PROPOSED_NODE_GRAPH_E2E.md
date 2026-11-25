# Proposed real-HTTP node and graph end-to-end test

Approved TDD target. This is an interface sketch, not an executable or passing test: the host fixture, data contracts, utility factories, and node/graph operations are not implemented in the current Fragmint scaffold. Keep the real, isolated HTTP boundary when implementing it.

```python
def test_developer_can_take_a_node_and_graph_full_circle(host, test_account):
    # host is a real, isolated HTTP server; test_account is an authorized test user.
    client = Fragmint.connect(
        host=host.url,
        account=Fragmint.account(
            email=test_account.email,
            token=test_account.token,
        ),
    )

    # 1. No graph setup required for the first node.
    d_profile = client.nodes.create(
        client.nodes.args.create(type="FieldSet", name="Profile")
    )
    d_default_graph = client.graphs.default(client.graphs.args.default())
    assert d_profile.graph_id == d_default_graph.id
    assert client.graphs.list(client.graphs.args.list()) == [d_default_graph]

    # 2. Edit, then read through a fresh client to prove persistence.
    client.nodes.edit(client.nodes.args.edit(
        id=d_profile.id,
        data=client.nodes.args.profile_fields(title="Hello", count=2),
    ))
    reopened = Fragmint.connect(host=host.url, account=test_account.credentials)
    assert reopened.nodes.get(
        reopened.nodes.args.get(id=d_profile.id)
    ).data == client.nodes.args.profile_fields(title="Hello", count=2)

    # 3. Export one node as portable data; import a copy into another graph.
    d_node_export = reopened.nodes.export(
        reopened.nodes.args.export(id=d_profile.id)
    )
    d_project = reopened.graphs.create(
        reopened.graphs.args.create(name="My Project")
    )
    d_imported_node = reopened.nodes.import_(reopened.nodes.args.import_(
        source=d_node_export, graph=d_project.id
    ))
    assert d_imported_node.id != d_profile.id
    assert d_imported_node.graph_id == d_project.id
    assert d_imported_node.data == reopened.nodes.get(
        reopened.nodes.args.get(id=d_profile.id)
    ).data

    # 4. Build and edit a graph, explicitly selecting it.
    d_second = reopened.nodes.create(reopened.nodes.args.create(
        type="FieldSet", name="Settings", graph=d_project.id
    ))
    reopened.nodes.edit(reopened.nodes.args.edit(
        id=d_second.id,
        data=reopened.nodes.args.settings_fields(theme="dark"),
    ))
    assert {d_n.name for d_n in reopened.graphs.get(
        reopened.graphs.args.get(id=d_project.id)
    ).nodes} == {"Profile", "Settings"}
    assert {d_n.id for d_n in reopened.graphs.get(
        reopened.graphs.args.get(id=d_default_graph.id)
    ).nodes} == {d_profile.id}

    # 5. Export the complete graph; import it under a new identity.
    d_graph_export = reopened.graphs.export(
        reopened.graphs.args.export(id=d_project.id)
    )
    d_restored = reopened.graphs.import_(reopened.graphs.args.import_(
        source=d_graph_export, name="Restored Project"
    ))
    assert d_restored.id != d_project.id
    assert equivalent_graph(
        d_restored,
        reopened.graphs.get(reopened.graphs.args.get(id=d_project.id)),
    )

    # 6. Upload real local bytes into that graph.
    d_receipt = reopened.graphs.upload(reopened.graphs.args.upload(
        id=d_restored.id, source=test_file, path="assets/example.bin"
    ))
    assert d_receipt.size == len(test_bytes)
    assert d_receipt.sha256 == sha256(test_bytes)
    assert server_file_bytes(d_restored.id, "assets/example.bin") == test_bytes

    # 7. Download the graph, including its uploaded file.
    d_archive = reopened.graphs.download(
        reopened.graphs.args.download(id=d_restored.id)
    )
    assert archive_contents(d_archive)["assets/example.bin"] == test_bytes

    # 8. Re-import the downloaded graph and check the whole round trip.
    d_round_trip = reopened.graphs.import_(reopened.graphs.args.import_(
        source=d_archive, name="Round Trip"
    ))
    assert equivalent_graph(d_round_trip, d_restored)
    assert server_file_bytes(d_round_trip.id, "assets/example.bin") == test_bytes
```

`args.create/get/edit/export/import_/upload/download` construct named `BaseData` requests; `profile_fields` and `settings_fields` construct typed application-defined node data. Results, receipts, exports, and archives are data contracts. Python behavior is canonical; use `nodejobs/clients/BaseDataDeveloperGuide.md` when specifying and implementing these contracts.
