import test from 'node:test';
import assert from 'node:assert/strict';
import { FragmintClient } from '../src/client/index.js';
import { FragmintHost } from '../src/server/index.js';

test('real local Node server invokes the registered handler through HTTP', async () => {
  const host = new FragmintHost();
  const port = await host.listen(0);
  try {
    const client = new FragmintClient({ servers: { local: {
      baseUrl: `http://127.0.0.1:${port}`,
      commands: { hello_world: { requiredParams: ['name'] } },
    } } });
    assert.deepEqual(await client.helloWorld('Fragmint'), { message: 'Hello, Fragmint!' });
    const wrong = await fetch(`http://127.0.0.1:${port}/cmd`, { method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ command_id: 'not_found', data: {} }) });
    assert.equal(wrong.status, 404);
  } finally { await host.close(); }
});
