# Fragmint JS (`fragmint-js`)

**Independently maintained, readable vanilla JavaScript** (no TypeScript source, transpilation, or Node-only imports). Browser-first HTTP client supports NodeJobs-style `serverAlias` / `commandId` / `data`, validates declared `requiredParams`, and sends the existing `command_id` / `data` HTTP envelope.

The server-side module is an explicit **MessageChannel peer-handler demonstration**. It does not listen on a TCP socket or make your page reachable to remote peers. No auth or graph commands are implemented.

```sh
cd javascript
npm test
npm run check
npm pack --dry-run --json
python -m http.server 8000
# Open http://localhost:8000/examples/ in a browser
```

Browser expected text: `Hello, Fragmint!`. Use `import { FragmintClient } from 'fragmint-js'` after npm installation. The maintained source is directly exported from `src/`, not rebuilt from TypeScript.

NodeJobs upstream's JavaScript `ClientService.js` is currently private and imports `node:child_process`. This project **does not claim to reuse it as an npm dependency**; the minimal browser-compatible HTTP adapter preserves its wire contract pending a separately reviewed extraction, see `docs/dependency-audit.md`.
