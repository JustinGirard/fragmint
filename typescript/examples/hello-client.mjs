import { FragmintClient } from '../dist/client/index.js';
const client = new FragmintClient({ servers: { local: {
  baseUrl: 'http://127.0.0.1:8765', commands: { hello_world: { requiredParams: ['name'] } },
} } });
console.log(await client.helloWorld('Fragmint'));
