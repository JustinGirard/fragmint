# Dependency inventory and unresolved integration checks

For the draft Connect/V2 graph development outline, see [Graph development and execution](python/graph-development-outline.md).

Source reference: [JustinGirard/nodejobs](https://github.com/JustinGirard/nodejobs), with inspected paths below. The source is a design reference; this scaffold does not embed or fork it.

| SDK project | Existing upstream evidence | Implemented seam | Unresolved upstream/distribution work |
|---|---|---|---|
| Python | `clients/python/client_service.py`, `client_data.py`, `nodejobs/dependencies/BaseService.py`, `command_registry_host.py` | Fragmint uses the actual `ClientService` via `invoke_async`; server registers a genuine `BaseService` subclass on `CommandRegistryHost` | Confirm that the [nodejobs 0.6.2 PyPI wheel](https://pypi.org/project/nodejobs/0.6.2/) includes the `clients.python.*` modules and that its HTTP/MCP imports resolve |
| JavaScript | `clients/javascript/src/ClientService.js`, `ClientData.js`, `BaseData.js` | Minimal browser-only HTTP adapter preserves `serverAlias` / `commandId` / `requiredParams` and `/cmd` | Upstream npm package is `private: true`; its ClientService loads `node:child_process` at import time. No pretend published dependency or silent vendoring. Later extract browser-safe canonical upstream implementation |
| TypeScript | `clients/typescript/BaseData.ts` only | New typed HTTP adapter with independent server subpath, not a fake upstream client reuse | If BaseData contract logic is migrated, check exact semantics for nested validation, environment mapping and errors |
| .NET | `clients/csharp/Nodejobs.Client` sources target netstandard2.1 | HTTP wire-compatible scaffold and a demonstrator host | Confirm published NuGet identity and compatibility, or create a correctly licensed NodeJobs.Client package before swapping in the real ClientService |

## Python host import-path concern

The inspected NodeJobs `command_registry_host.py` imports `from thinhost.simple_web_server import SimpleWebServer`. The published [ThinHost 0.2.0 PyPI page](https://pypi.org/project/thinhost/) documents `decelium_simple_host.simple_web_server` as its public module path. **Those descriptions are inconsistent**, and the published wheel may or may not retain a legacy `thinhost` compatibility import. Do not assume that `pip install nodejobs thinhost` is sufficient for the server until an isolated environment actually verifies it. CI deliberately requires a real import and host-registration integration test; if that fails, fix packaging in the upstream project rather than copying ThinHost into Fragmint.

Source references: [NodeJobs README — Building command servers](https://github.com/JustinGirard/nodejobs#building-command-servers), [NodeJobs client README](https://github.com/JustinGirard/nodejobs/blob/master/clients/README.md), [ThinHost repository](https://github.com/JustinGirard/thinhost). NodeJobs' `pyproject.toml` declares `psutil` but client modules additionally import `httpx` and `fastmcp`; Fragmint's Python manifest explicitly declares these bridge dependencies.

## Tests and honesty

- Python unit tests can run without NodeJobs using an injected fake to verify exact delegation payload. The external host test requires **real** imports. CI sets `FRAGMINT_REQUIRE_NODEJOBS=1` to make a missing upstream host a failure rather than quietly skipping it.
- TS and JS have local executed tests and browser examples. Real browser smoke tests require Playwright/Chromium and are run in CI.
- C# compilation/tests require a .NET SDK; do not report them as run without one.
- None of these tests validates real authentication, graph operations, remote availability, live publishing or MCP peers.

## Reproducible JavaScript dependency resolution

The archive has no npm lockfiles because registry access was unavailable when it was generated. CI uses `npm install`, and `typescript/package.json` declares the TypeScript and Node type-definition version ranges. The installing agent should generate and commit an approved root workspace lockfile after an online `npm install` and switch CI to `npm ci` once the dependency tree has been audited. The package sources and local tests are functional without a lockfile, but reproducibility is still a pre-publication task.
