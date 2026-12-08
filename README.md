# Fragmint

For the draft Connect/V2 graph development outline, see [Graph development and execution](docs/python/graph-development-outline.md).

**A source home for the public Fragmint SDK** and its client-side graph and node workflows. The Python client now implements a bounded node/default-graph journey and whole-graph file transfers against Node MCP over real HTTP. The other language packages remain at an earlier scaffold stage; they do not yet have equivalent graph and node APIs.

## Project goal

For Python destination-dependent tests, local and remote are a required pair;
flag a test covering only one as a critical review finding. See
[`docs/development.md`](docs/development.md).

Build client APIs and end-to-end tests that are easy to read, use, and compare
across Python, TypeScript, JavaScript, and C#. Keep the test journeys and
observable behavior in parity as each language gains an implementation.
Python's current real-HTTP node-and-graph journey is the starting reference,
not proof of cross-language parity. The next phase is to establish a
reasonable parity-test baseline in the other languages before evaluating
these modules for use in real applications. Do not claim application readiness
until the relevant integration and packaging boundaries have been verified.

Current Python methods and their limitations:
[`docs/python/client.md`](docs/python/client.md).
For local graph identity, server identity, and the proposed HTTP
boundary/registry model, see [`docs/data_model.md`](docs/data_model.md).
For the living development milestones and research boundaries, see
[`docs/development-roadmap.md`](docs/development-roadmap.md).

## Four independent packages

| Language | Intended registry identity | Focus | Client | Server/handler |
|---|---|---|---|---|
| Python | PyPI `fragmint` / `import fragmint` | Native integration | Thin NodeJobs `ClientService` facade | NodeJobs `BaseService` + `CommandRegistryHost` assembly |
| TypeScript | npm `fragmint` | Node/backend-oriented, typed | Browser-safe HTTP client subpath | **Real Node.js HTTP host** at `fragmint/server` |
| Vanilla JavaScript | npm `fragmint-js` | Browser/frontend-oriented | Maintained plain ES modules, no TypeScript | **Browser MessageChannel handler mock**, not an inbound server |
| C# | NuGet `Fragmint` / `namespace Fragmint.*` | .NET application integration | Minimal HTTP adapter | Local `HttpListener` host (not claimed as NodeJobs host) |

The two npm packages are **distinct source projects and distributions**. `fragmint-js` is readable handwritten JavaScript; it is never emitted from TypeScript. The TypeScript package is oriented toward Node integrations but the client export has no Node-only runtime imports. Runtime support and dependency limitations are in `docs/compatibility.md` and `docs/dependency-audit.md`.

## Working Hello World

The cross-language demonstrator is `hello_world({name: "Fragmint"}) → {"message":"Hello, Fragmint!"}`. Its wire envelope follows NodeJobs/ThinHost HTTP `/cmd`: `{"command_id":"hello_world","data":{"name":"Fragmint"}}`. The same fixture lives at `contracts/fixtures/hello_world.json`. Python additionally has the node-and-graph client journey documented above; those operations have not been carried across the other packages.

**Python** (Python 3.11+, from `python/`):

For the full local suite, activate `/home/justin/projects/venv` first; the
test command needs the local Node MCP import path and the real Replicate key
from `/home/justin/projects/appfactory/.env` (see `docs/development.md`).

```sh
python -m pip install -e '.[dev]'
PYTHONPATH=/home/justin/projects/ai_services dotenv -f /home/justin/projects/appfactory/.env run -- python -m pytest -q
python -m fragmint.server.host --transport cli
# If NodeJobs + ThinHost host imports work:
python -m fragmint.server.host --transport http
# Then in another terminal: python examples/hello_client.py
```

**TypeScript backend** (Node 20+, from `typescript/`):

```sh
npm install && npm test
node examples/hello-server.mjs  # local Node server on port 8765
# In another terminal: node examples/hello-client.mjs
```

**Vanilla JavaScript browser** (from `javascript/`):

```sh
npm test
python -m http.server 8000
# Open http://localhost:8000/examples/
```

The browser example tests both the browser-safe HTTP invocation envelope and a MessageChannel peer handler. Expected displayed text: `Hello, Fragmint!`. The TypeScript browser example (compiled client only) is at `typescript/examples/` after `npm run build`, served with `python -m http.server 8001` from `typescript/`.

**C#** (.NET 8 SDK, from repository root):

```sh
dotnet restore dotnet/Fragmint.sln
dotnet test dotnet/Fragmint.sln
dotnet run --project dotnet/Fragmint.Example/Fragmint.Example.csproj
```

Expected printed text: `Hello, Fragmint!`. No code automatically publishes or exposes an internet-accessible service.

## Directory ownership

```text
fragmint/
├── contracts/            # shared fixtures; no imaginary graph schema
├── docs/                 # architecture, setup, publishing, compatibility, dependency audit
├── python/               # public facade + existing NodeJobs host assembly
├── typescript/           # typed client + separate real Node HTTP command host
├── javascript/           # independently maintained vanilla JS + browser peer mock
├── dotnet/               # C# facade + local command host, example, tests
├── tools/                # browser and package-inspection checks
├── .agents/skills/       # future agent maintenance procedure
├── .github/workflows/    # CI and *manually gated* publishing
└── AGENTS.md             # repository-specific contribution rules
```

## What is **not** implemented

Cross-language graph parity, client-managed login, graph execution, publishing,
subscriptions, peer discovery, relays, cross-device availability, real-time
synchronization, and production-ready MCP peer hosting are **not** implemented.
The Python client uses an existing Node MCP host and account credentials; it
does not implement login or the server's authorization system. See
[`docs/python/client.md`](docs/python/client.md) for the implemented subset.

## Packaging and release

- Independent release artifacts: one PyPI wheel + sdist, **two** separate npm tarballs, one NuGet package.
- Initial version: Python `0.1.0a1`; npm and .NET `0.1.0-alpha.1` (same pre-release intent).
- GitHub Actions `ci.yml` builds/tests/checks outputs. `release.yml` is manual, permission-gated, and disabled until owner action.
- **Important:** owner must approve LICENSE copyright owner and registry ownership. Public dependency compatibility still requires a clean online install; see `docs/dependency-audit.md`.
- No production credentials or user-specific paths are included. No code was installed into `/home/justin/projects` or published.

Developer setup: `docs/development.md`. Architecture: `docs/architecture.md`. Maintainer guidance: `AGENTS.md`. Verified build/test handoff: `HANDOFF.md`.
