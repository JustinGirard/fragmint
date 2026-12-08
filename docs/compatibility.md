# Compatibility and release policy

For the draft Connect/V2 graph development outline, see [Graph development and execution](python/graph-development-outline.md).

| Package | Minimum specified runtime | Import strategy | Hosting |
|---|---|---|---|
| Python `fragmint` | CPython 3.11+ | `import fragmint`, `fragmint.server.host` | NodeJobs `CommandRegistryHost`, dependent on actual NodeJobs/ThinHost wheels |
| npm `fragmint` | Node.js 20+; supported modern browser for client | ESM, `fragmint` / `fragmint/client` / `fragmint/server`, `.d.ts` in `dist` | `fragmint/server` uses Node.js HTTP only |
| npm `fragmint-js` | modern ES module browsers with `fetch` and `MessageChannel`; Node.js 20+ for tests | Native readable ES modules, `fragmint-js` / subpaths | Browser in-process peer handler only |
| NuGet `Fragmint` | .NET 8.0+ | `Fragmint.Client`, `Fragmint.Server` | Loopback `HttpListener`; platform restrictions may apply |

The browser client transport assumes an existing HTTP endpoint supporting CORS where necessary; no credential management is provided. Browsers cannot open arbitrary inbound TCP listening sockets. `MessageChannel` proves local request dispatch only, not remote discovery or reachability.

## Versioning

Initial common prerelease intent is `0.1.0-alpha.1` (npm + NuGet) and its PEP 440 spelling `0.1.0a1` (Python). Increment and review all package manifests, documentation, and changelog together while prototyping. Future independent package release cadences are allowed; compatibility should eventually use explicit protocol versions instead of assuming SDK version equality.

Do not claim feature parity between language servers merely because each has a `server` directory. Authentication, stable errors, cancellation, streaming, peer authorization, subscriptions and publication are not standardized by this scaffold.
