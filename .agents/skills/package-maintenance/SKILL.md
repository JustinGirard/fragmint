---
name: package-maintenance
description: Maintain Fragmint SDK packages, exports, fixtures, and tests consistently across four distinct language projects.
---

# Package maintenance

1. **Classify** requested work: packaging, facade, domain method, command handler, transport, or protocol. If a real graph/publication contract is missing, propose the interface and mark implementation blocked; do not invent endpoints.
2. **Inspect upstream boundary**: Python NodeJobs uses `ClientService` and `CommandRegistryHost`; TypeScript adapter is new; browser JS upstream is Node-dependent and private; C# Nodejobs.Client source is not a verified NuGet dependency. Cite exact source and flag drift.
3. **Edit smallest owner**: Python `client/client.py` or `server/commands.py`, TS `src/client` or `src/server`, JS handwritten `src/client` or `src/server`, .NET `Client` or `Server`. Never generate vanilla JS by compiling TypeScript.
4. **Update public exports** and tests for any method added. Keep browser bundle safe (no process, filesystem or TCP-only imports); TS Node server belongs behind `fragmint/server`.
5. **Conformance**: update `contracts/` only with reviewed real protocol behavior; add positive, bad-input, and transport tests where applicable.
6. **Build and test** using `docs/development.md`; install from wheel/npm tarball/NuGet in a clean temp project and inspect artifact entries. Do not report browser execution without running an actual browser.
7. **Release discipline**: version/changelog/doc changes together; never publish until legal holder, registry namespace, credentials, and branch/environment protections are approved.

Output your observed commands/results, unverified checks, and remaining blockers succinctly. Do not claim that a mock demonstrates real remote reachability.
