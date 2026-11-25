import test from 'node:test';
import assert from 'node:assert/strict';
import { FragmintPeerHandler, requestPeer } from '../src/server/index.js';

test('browser-compatible MessageChannel peer receives registered command', async () => {
  const channel = new MessageChannel();
  const detach = new FragmintPeerHandler().attach(channel.port1);
  try {
    const reply = await requestPeer(channel.port2, {
      command_id: 'hello_world', data: { name: 'Fragmint' },
    });
    assert.deepEqual(reply, { message: 'Hello, Fragmint!' });
    await assert.rejects(requestPeer(channel.port2, {
      command_id: 'unknown', data: {},
    }), /unknown_command:unknown/);
  } finally {
    detach(); channel.port1.close(); channel.port2.close();
  }
});
