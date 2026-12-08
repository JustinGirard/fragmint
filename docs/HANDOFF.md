# Fragmint scaffold — observed verification and installation handoff

For the draft Connect/V2 graph development outline, see [Graph development and execution](python/graph-development-outline.md).

**Status: source ZIP complete for owner/agent review. No packages were published, no existing projects were modified, and nothing was installed into `/home/justin/projects`.**

Archive top-level directory: `fragmint/`. This is an intentionally sparse application/domain scaffold with a real Hello World probe, not a completed graph API.

## Exact checks executed here (2026-11-20)

| Check | Command (from repository root unless noted) | Observed result |
|---|---|---|
| Python unit tests | `PYTHONPATH=python/src python -m pytest -q python/tests` | **2 passed, 1 skipped** (real NodeJobs/ThinHost integration was not installed in this environment) |
| Python wheel build | `python -m pip wheel --no-deps --no-build-isolation ./python -w /mnt/data/fragmint_artifacts/python` | **PASS**, generated `fragmint-0.1.0a1-py3-none-any.whl` |
| Python wheel contents | `python tools/inspect_packages.py python /mnt/data/fragmint_artifacts/python/*.whl` | **PASS**, 14 entries; expected public modules present |
| Python wheel consumer | `pip install --no-deps --target /tmp/fragmint_consumer_py <wheel>` followed by importing `fragmint` and the `hello_world` command from outside the source checkout | **PASS** |
| Plain JavaScript tests | `cd javascript && npm test && npm run check` | **3 passed**, all JS syntax checks passed |
| JS tarball | `cd javascript && npm pack --pack-destination /mnt/data/fragmint_artifacts` | **PASS**, `fragmint-js-0.1.0-alpha.1.tgz`, 12 entries; inspection passed |
| JS installed consumer | Offline install of tarball into isolated temporary npm project; import `FragmintClient` and `FragmintPeerHandler` | **PASS** |
| TypeScript build/tests | `cd typescript && tsc -p tsconfig.json && tsc -p tsconfig.test.json && node --test .test-dist/tests/*.test.js` | **3 passed**, including a **real local Node HTTP round-trip** |
| TS tarball | `cd typescript && npm pack --pack-destination /mnt/data/fragmint_artifacts` | **PASS**, `fragmint-0.1.0-alpha.1.tgz`, 22 entries; declarations and server export present |
| TS installed consumer | Offline install tarball in independent npm project; import both `fragmint` and `fragmint/server` | **PASS** |
| Cross-language fixture | `python tools/verify_contract.py` | **PASS** Python, compiled TS, maintained JS all match shared fixture |
| CI workflow YAML | Python YAML parser on `.github/workflows/{ci,release}.yml` | **PASS** syntax parsing, jobs populated |
| .NET project files | Python XML parsing on all three `.csproj` files | **PASS** XML syntax parsing **only** |

These checks did **not** validate actual Python HTTP/MCP host startup, browser execution in a real Chromium, or .NET compilation; do not rephrase them as having passed. An npm lockfile was not generated in this network-isolated build environment; generate and review it after an authorized online install. Read `docs/dependency-audit.md`.

## Checks still required by the installing agent

1. **Python upstream integration**: In a clean online environment, `python -m pip install -e 'python[dev]'`, then `FRAGMINT_REQUIRE_NODEJOBS=1 python -m pytest -q python/tests`, then start the NodeJobs HTTP host and invoke from `python/examples/hello_client.py`. Investigate whether published ThinHost 0.2.0 exposes the `thinhost.simple_web_server` import path expected by NodeJobs; resolve in upstream NodeJobs/ThinHost if not.
2. **Actual browser runs**: `cd typescript && npm install && npm run build`; `python -m pip install playwright && python -m playwright install chromium`, then `python tools/browser_smoke.py` from repo root. Requires browser downloads not available in this sandbox.
3. **.NET**: `dotnet restore dotnet/Fragmint.sln`, `dotnet build ...`, `dotnet test ...`, `dotnet run --project dotnet/Fragmint.Example/Fragmint.Example.csproj`, and `dotnet pack ...`. The .NET SDK was unavailable locally here.
4. **Release readiness**: Confirm four registry names, repository/copyright owner, publication secrets and trusted-publisher settings; generate an audited npm lockfile from online package resolution; ensure all CI checks pass. Release workflow is disabled until explicit owner actions and approved copyright replacement.

## Install/extract handoff

```sh
unzip fragmint-scaffold.zip
# Inspect fragmint/HANDOFF.md, README.md, AGENTS.md, docs/dependency-audit.md.
# Move the reviewed fragmint/ directory into the owner's desired repository path.
```

**Do not copy entire NodeJobs or ThinHost sources into Fragmint.** They are separate frameworks. JS and TS are separate maintained packages; do not collapse them or transpile TypeScript into `javascript/src`. Public SDK domain operations will be added and migrated in later tasks.
