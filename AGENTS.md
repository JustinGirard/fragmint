# AGENTS.md — Fragmint SDK

For the draft Connect/V2 graph development outline, see [`docs/python/graph-development-outline.md`](docs/python/graph-development-outline.md); its historical regression baseline is not post-merge verification.

For Python commands, activate `/home/justin/projects/venv` by default;
see `docs/development.md` for the Python test commands.
For the normal editable Python install, use `python -m pip install -e .`;
do not add the `[dev]` extra by default. Install individual missing test
tools only when needed and authorized.

Never use `from __future__ import annotations` in Fragmint Python code.
BaseData inspects evaluated annotations for its field contracts; postponed
annotations are incompatible. Resolve annotation name collisions without
postponing annotation evaluation.

## Purpose and boundaries

This repository owns Fragmint SDK domain logic. For ordinary Python
application work start with the ergonomic Connect/V2 journey in
`docs/python/client.md`; keep the specialized static, CLI and typed
interfaces documented for their own use cases. Do not recreate graph
management in applications. The other languages are not yet at parity. The goal is
clear, comparable client APIs and end-to-end tests across languages, starting
from the verified Python journey. Do not describe planned cross-language
methods or production integrations as implemented. Do not design or implement
additional graph commands, login, publication, or peer availability without a
separate specification. Do not move domain behavior back into NodeJobs. Reuse
NodeJobs infrastructure where distributed and technically compatible; do not
copy upstream frameworks without a provenance/licensing review.

For local/remote graph file taxonomy and specialized typed examples,
see [`docs/python/graph_connection_guide.md`](docs/python/graph_connection_guide.md).
Its retained test-run tree is not the current local Connect/V2 layout.

## Source code ownership by language

| Responsibility | Python | TypeScript (Node focus) | Vanilla JavaScript (browser focus) | C# |
|---|---|---|---|---|
| Public client methods | `python/src/fragmint/client/client.py` | `typescript/src/client/client.ts` | `javascript/src/client/client.js` | `dotnet/Fragmint/Client/FragmintClient.cs` |
| Data shapes / errors | `client/models.py`, `client/errors.py` | `client/models.ts`, `client/errors.ts` | `client/models.js`, `client/errors.js` | `Client/Models.cs`, `Client/FragmintException.cs` |
| Command core | `server/commands.py` | `server/commands.ts` | `server/commands.js` | `Server/FragmintCommands.cs` |
| Host / transport boundary | `server/host.py` | `server/host.ts` (Node.js) | `server/host.js` (MessageChannel mock) | `Server/FragmintHost.cs` |
| Public exports | `fragmint/__init__.py`, `client/__init__.py`, `server/__init__.py` | `client/index.ts`, `server/index.ts`, `package.json` exports | `src/index.js`, both `index.js`, `package.json` exports | public C# namespace/classes and csproj |
| Tests and examples | `python/tests`, `python/examples` | `typescript/tests`, `typescript/examples` | `javascript/tests`, `javascript/examples` | `dotnet/Fragmint.Tests`, `dotnet/Fragmint.Example` |

**Never** create a Node-only import path in `javascript/src/client/` or `typescript/src/client/`. The TS `./server` subpath intentionally uses Node HTTP APIs. Plain JS is hand-maintained, separately packaged, and **never** emitted/derived from TypeScript. JS browser `server` means peer request handler, not a TCP listener.

## Mandatory change procedure

**Local/remote parity gate:** Every new or changed destination-dependent test
case must exercise both real local and real remote behavior. Flag one-sided
coverage as a critical review finding; see `docs/development.md`.

1. Propose public API shape and inspect actual backend contracts before writing *new* domain methods. Maintain an honest **implemented / planned** distinction.
2. Update the shared fixture/command definition under `contracts/` only after protocol decisions are approved. Preserve existing NodeJobs `/cmd` envelope and language-specific spellings (`server_alias`, `command_id` in Python/C#; `serverAlias`, `commandId` in JS/TS).
3. Implement in the intended language home, update exports, examples, unit/integration tests, and README. Avoid unrelated infrastructure rewrites.
4. Add conformance fixtures/tests where a behavior exists in multiple languages. Existing JavaScript upstream is private and process-dependent, and TypeScript ClientService does not exist upstream; avoid false reuse claims.
5. Run `docs/development.md` build, test, browser smoke, and archive inspection procedures. Test from an **installed artifact**, not only from the source checkout.
6. Update all package versions only when releasing; keep compatibility versions documented. Never release on a normal push.

## Repository constraints

- No secrets or client data in source, fixtures, CI logs, or packaged files.
- No authentication or public networking is implemented; default listeners bind to loopback.
- NodeJobs host registration is class-scoped: assemble once per process, and do not register the same command twice on a shared host class.
- If a dependency is unavailable at public registries, make the gap explicit; no invented package names, silent vendoring, or transport-framework rewrites.
- Installation to `/home/justin/projects/fragmint`, publishing credentials, legal ownership, and production integration are owner-controlled steps outside this scaffold.
