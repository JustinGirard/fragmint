// The browser imports the BUILT TypeScript client, not any Node.js server code.
import { FragmintClient } from '../dist/client/index.js';

const client = new FragmintClient({
  servers: { demo: { baseUrl: location.origin, commands: { hello_world: { requiredParams: ['name'] } } } },
  fetchFn: async (_url, init) => {
    const body = JSON.parse(init.body);
    if (body.command_id !== 'hello_world') throw new Error('unexpected_command');
    return { status: 201, json: async () => ({ message: `Hello, ${body.data.name}!` }) };
  },
});
try {
  const result = await client.helloWorld('Fragmint', 'demo');
  document.getElementById('result').textContent = result.message;
} catch (err) {
  document.getElementById('result').textContent = `ERROR: ${err.message}`;
}
