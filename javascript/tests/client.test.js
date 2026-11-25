import test from 'node:test';
import assert from 'node:assert/strict';
import { FragmintClient, FragmintError } from '../src/index.js';

const config = { local: { baseUrl: 'http://127.0.0.1:8765', commands: {
  hello_world: { requiredParams: ['name'] },
} } };

test('browser-safe client builds NodeJobs HTTP envelope and reads result', async () => {
  let seen;
  const client = new FragmintClient({ servers: config, fetchFn: async (url, options) => {
    seen = { url, options };
    return { status: 201, json: async () => ({ message: 'Hello, Fragmint!' }) };
  } });
  assert.deepEqual(await client.helloWorld('Fragmint'), { message: 'Hello, Fragmint!' });
  assert.equal(seen.url, 'http://127.0.0.1:8765/cmd');
  assert.deepEqual(JSON.parse(seen.options.body), {
    command_id: 'hello_world', data: { name: 'Fragmint' },
  });
});

test('required parameters validated before transport', async () => {
  const client = new FragmintClient({ servers: config, fetchFn: () => { throw new Error('should not fetch'); } });
  await assert.rejects(client.invoke({ serverAlias: 'local', commandId: 'hello_world', data: {} }),
    /missing_required_param:name/);
});
