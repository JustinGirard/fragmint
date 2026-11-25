// Run `npm run build && node examples/hello-server.mjs` from typescript/.
import { FragmintHost } from '../dist/server/index.js';
const host = new FragmintHost();
const port = await host.listen(8765);
console.log(`Fragmint demo HTTP host listening on http://127.0.0.1:${port}/cmd`);
process.on('SIGINT', async () => { await host.close(); process.exit(0); });
