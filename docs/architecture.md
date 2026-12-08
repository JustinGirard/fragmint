# Architecture and boundaries

For the draft Connect/V2 graph development outline, see [Graph development and execution](python/graph-development-outline.md).

The repository is a **monorepo of independent SDK packages**, not a shared runtime. It centralizes ownership, fixtures, compatibility checks and agent guidance. Package consumers install only their own language artifact.

## Layering

1. **Fragmint domain layer (future):** graphs, nodes, sessions, peers and publication behaviors will belong in each language's `client/` and `server/`. Only `hello_world` exists today; no domain scaffolding is disguised as functionality.
2. **Command core:** one handler per command, separate from host adapters. Python uses NodeJobs `BaseService.get_command_map()` and registration on `CommandRegistryHost`. JS/TS and C# demonstration commands respond to the same `hello_world` input fixture.
3. **Validated invoke/client facade:** Python delegates actual `invoke_async` to NodeJobs `ClientService` / `ClientData`; other languages retain `/cmd` wire semantics and language-specific field names without claiming missing published upstream packages.
4. **Transport/host:** Python's HTTP/CLI/MCP entry points are provided by NodeJobs/ThinHost (subject to actual dependency resolution); TS provides a Node-only HTTP host under an explicit subpath; JS demonstrates a browser MessageChannel peer handler and browser-native fetch; C# has a deliberately minimal .NET loopback HTTP host.
5. **Availability/publication (future):** peer discovery, connection establishment, authorization, real-time events, local file mediation and cross-device execution require separate protocols. Handler registration does **not** imply remote availability.

## Existing NodeJobs interfaces

- `clients.python.client_service.ClientService`: `invoke_async` and optional lifecycle handling.
- `clients.python.client_data.ClientData`: NodeJobs server alias resolution and required parameter validation; Python invocation keys `server_alias`, `command_id`, `data`.
- `nodejobs.dependencies.BaseService`: `get_command_map()` + `run()` command core.
- `nodejobs.dependencies.command_registry_host.CommandRegistryHost`: assembly/registration; ThinHost HTTP endpoint `/cmd` and optional MCP/CLI entry points.
- `clients/javascript/src/ClientService.js`: **not** browser safe because of `node:child_process`; this source is also not a published npm dependency.
- `clients/typescript/BaseData.ts`: typed contract layer, **not** a TypeScript transport client.
- `Nodejobs.Client` (.NET): existing source project, not a verified NuGet artifact.

The Python server's `make_service_class()` returns a NodeJobs `BaseService` subclass. `create_host()` creates one dedicated `CommandRegistryHost` subclass to avoid class-level registry collisions across host instances. The demo handler stays pure and separately testable.

## Public runtime import graph

- `fragmint` (npm) → `typescript/dist/client/index.js`: browser-safe, no `node:*` imports.
- `fragmint/server` → `typescript/dist/server/index.js`: **Node-only**, uses `node:http`.
- `fragmint-js` → handwritten `javascript/src/index.js`: browser-safe; server subpath is a MessageChannel handler only.
- Python `fragmint` → lazily loads NodeJobs client when instantiated; the server entrypoint loads `CommandRegistryHost` only when needed.
- C# `Fragmint.Client` / `Fragmint.Server`: .NET 8 public namespace surfaces, no external Nodejobs.Client package dependency until its published API is verified.

## Contract fixtures and version policy

`contracts/fixtures/hello_world.json` supplies the only canonical cross-language sample. HTTP payload uses `{command_id, data}`, successful reply is a JSON-compatible object. NodeJobs ThinHost commonly returns HTTP 201; clients accept 200 or 201. Do **not** infer a general error or auth protocol from this demo.

Initially align releases at `0.1.0-alpha.1` (`0.1.0a1` in Python). SDK package versions and future server protocol versions need not remain coupled; compatibility will eventually be versioned explicitly when a real protocol exists.
