# Fragmint TypeScript (`fragmint` on npm)

Independent, TypeScript-authored **Node-oriented** package. Its *outbound client import* stays browser-safe; a **real** local HTTP host is exported only from `fragmint/server` (never imported by package root). This client adapter follows NodeJobs' invocation vocabulary, but upstream has no published TypeScript `ClientService` yet.

```sh
cd typescript
npm install
npm run build
npm test
npm pack --dry-run --json
node examples/hello-server.mjs  # leave running in a terminal
node examples/hello-client.mjs  # another terminal; Hello, Fragmint!
python -m http.server 8001     # open http://localhost:8001/examples/
```

Example Node server is loopback-only and unauthenticated. It demonstrates a **real** Node listener, not an approved production graph/API server. Browser example exercises compiled client against a stub `fetch` callback and shows `Hello, Fragmint!`.

Published import boundaries: `import { FragmintClient } from 'fragmint'` and `import { FragmintHost } from 'fragmint/server'`. Real graph commands, authentication, MCP, and cross-peer availability are not part of this archive.
