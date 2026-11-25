import { FragmintPeerHandler, requestPeer, FragmintClient } from '../src/index.js';

const channel = new MessageChannel();
const stop = new FragmintPeerHandler().attach(channel.port1);
try {
  const peer = await requestPeer(channel.port2, { command_id: 'hello_world', data: { name: 'Fragmint' } });
  // Exercise the outbound HTTP envelope as well, without requiring a remote server.
  const client = new FragmintClient({
    servers: { demo: { baseUrl: location.origin, commands: { hello_world: { requiredParams: ['name'] } } } },
    fetchFn: async (_url, request) => {
      const { command_id, data } = JSON.parse(request.body);
      const result = await new FragmintPeerHandler().handle({ command_id, data });
      return { status: 201, json: async () => result };
    },
  });
  const outbound = await client.helloWorld('Fragmint', { serverAlias: 'demo' });
  if (peer.message !== 'Hello, Fragmint!' || outbound.message !== peer.message) throw new Error('unexpected_result');
  document.getElementById('result').textContent = peer.message;
} catch (error) {
  document.getElementById('result').textContent = `ERROR: ${error.message}`;
} finally {
  stop(); channel.port1.close(); channel.port2.close();
}
