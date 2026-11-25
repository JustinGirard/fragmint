import test from 'node:test';
import assert from 'node:assert/strict';
import { Fragmint } from '../src/index.js';
import { realHttpHostFixture } from './real-http-host-fixture.js';

// Approved Python journey translated to handwritten, browser-safe-client JavaScript.
// Fixture and domain API are TDD targets; the host must be real HTTP, not a peer mock.
const DEBUG = true;
const dprint = (...values) => { if (DEBUG) console.log('PROOF', ...values); };

test('developer can take a node and graph full circle over real HTTP', async () => {
  const { host, testAccount, testFile, testBytes } = await realHttpHostFixture();
  try {
    const client = Fragmint.connect({
      host: host.url,
      account: Fragmint.account({ email: testAccount.email, token: testAccount.token }),
    });

    // 1. No graph setup required for the first node.
    const d_profile = await client.nodes.create(
      client.nodes.args.create({ type: 'FieldSet', name: 'Profile' }),
    );
    const d_default_graph = await client.graphs.default(client.graphs.args.default());
    assert.equal(d_profile.graphId, d_default_graph.id);
    assert.deepEqual(await client.graphs.list(client.graphs.args.list()), [d_default_graph]);
    dprint('default graph:', d_default_graph.id, d_profile.id);

    // 2. Edit, then read through a fresh client to prove persistence.
    await client.nodes.edit(client.nodes.args.edit({
      id: d_profile.id,
      data: client.nodes.args.profileFields({ title: 'Hello', count: 2 }),
    }));
    const reopened = Fragmint.connect({ host: host.url, account: testAccount.credentials });
    assert.deepEqual(
      (await reopened.nodes.get(reopened.nodes.args.get({ id: d_profile.id }))).data,
      client.nodes.args.profileFields({ title: 'Hello', count: 2 }),
    );
    dprint('node edit persisted:', d_profile.id);

    // 3. Export one node as portable data; import a copy into another graph.
    const d_node_export = await reopened.nodes.export(
      reopened.nodes.args.export({ id: d_profile.id }),
    );
    const d_project = await reopened.graphs.create(
      reopened.graphs.args.create({ name: 'My Project' }),
    );
    const d_imported_node = await reopened.nodes.import(
      reopened.nodes.args.import({ source: d_node_export, graph: d_project.id }),
    );
    assert.notEqual(d_imported_node.id, d_profile.id);
    assert.equal(d_imported_node.graphId, d_project.id);
    assert.deepEqual(
      d_imported_node.data,
      (await reopened.nodes.get(reopened.nodes.args.get({ id: d_profile.id }))).data,
    );
    dprint('node import:', d_profile.id, d_imported_node.id);

    // 4. Build and edit a graph, explicitly selecting it.
    const d_second = await reopened.nodes.create(reopened.nodes.args.create({
      type: 'FieldSet', name: 'Settings', graph: d_project.id,
    }));
    await reopened.nodes.edit(reopened.nodes.args.edit({
      id: d_second.id,
      data: reopened.nodes.args.settingsFields({ theme: 'dark' }),
    }));
    assert.deepEqual(
      new Set((await reopened.graphs.get(reopened.graphs.args.get({ id: d_project.id })))
        .nodes.map(d_n => d_n.name)),
      new Set(['Profile', 'Settings']),
    );
    assert.deepEqual(
      new Set((await reopened.graphs.get(reopened.graphs.args.get({ id: d_default_graph.id })))
        .nodes.map(d_n => d_n.id)),
      new Set([d_profile.id]),
    );
    dprint('explicit graph isolated:', d_project.id);

    // 5. Export the complete graph; import it under a new identity.
    const d_graph_export = await reopened.graphs.export(
      reopened.graphs.args.export({ id: d_project.id }),
    );
    const d_restored = await reopened.graphs.import(
      reopened.graphs.args.import({ source: d_graph_export, name: 'Restored Project' }),
    );
    assert.notEqual(d_restored.id, d_project.id);
    assert.ok(host.equivalentGraph(
      d_restored,
      await reopened.graphs.get(reopened.graphs.args.get({ id: d_project.id })),
    ));
    dprint('graph import:', d_project.id, d_restored.id);

    // 6. Upload real local bytes into that graph.
    const d_receipt = await reopened.graphs.upload(reopened.graphs.args.upload({
      id: d_restored.id, source: testFile, path: 'assets/example.bin',
    }));
    assert.equal(d_receipt.size, testBytes.byteLength);
    assert.equal(d_receipt.sha256, await host.sha256(testBytes));
    assert.deepEqual(await host.serverFileBytes(d_restored.id, 'assets/example.bin'), testBytes);
    dprint('upload bytes:', d_receipt.size, d_receipt.sha256);

    // 7. Download the graph, including its uploaded file.
    const d_archive = await reopened.graphs.download(
      reopened.graphs.args.download({ id: d_restored.id }),
    );
    assert.deepEqual((await host.archiveContents(d_archive))['assets/example.bin'], testBytes);
    dprint('download archive:', d_restored.id);

    // 8. Re-import the downloaded graph and check the whole round trip.
    const d_round_trip = await reopened.graphs.import(
      reopened.graphs.args.import({ source: d_archive, name: 'Round Trip' }),
    );
    assert.ok(host.equivalentGraph(d_round_trip, d_restored));
    assert.deepEqual(await host.serverFileBytes(d_round_trip.id, 'assets/example.bin'), testBytes);
    dprint('graph round trip:', d_round_trip.id);
  } finally {
    await host.close();
  }
});
