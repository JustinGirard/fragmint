import test from 'node:test';
import assert from 'node:assert/strict';
import { FragmintClient } from '../src/client/index.js';

const servers = { local: { baseUrl: 'http://127.0.0.1:8765', commands: {
  hello_world: { requiredParams: ['name'] },
} } };

test('TypeScript outbound client uses NodeJobs envelope and public exports', async () => {
  let body: unknown;
  const client = new FragmintClient({ servers, fetchFn: (async (_input, init) => {
    body = JSON.parse(String(init?.body));
    return { status: 201, json: async () => ({ message: 'Hello, Fragmint!' }) } as Response;
  }) as typeof fetch });
  const result = await client.helloWorld('Fragmint');
  assert.deepEqual(result, { message: 'Hello, Fragmint!' });
  assert.deepEqual(body, { command_id: 'hello_world', data: { name: 'Fragmint' } });
});

test('TypeScript contract validates required parameters', async () => {
  const client = new FragmintClient({ servers });
  await assert.rejects(client.invoke({ serverAlias: 'local', commandId: 'hello_world', data: {} }),
    /missing_required_param:name/);
});
