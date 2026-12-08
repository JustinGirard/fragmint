# Development, testing and packaging

For the draft Connect/V2 graph development outline and its historical regression commands, see [Graph development and execution](python/graph-development-outline.md). Its baseline is not a post-merge test result.

Use commands relative to **repository root** unless a directory is shown. Install dependencies in isolated developer environments; do not install into production systems while bootstrapping the SDK.

## Python (>=3.11)

**Local/remote testing standard:** Every new or changed destination-dependent
Python test case must exercise the same scenario against both real local and
real remote destinations. Use parameterization or an explicit paired loop;
assert the outcome for each. A local-only or remote-only case is a **critical
review finding**, not parity evidence. Do not use a mock as either side.

**Repository integrity:** Repository integration tests must reconcile declared
graphs and nodes against authoritative persisted storage. Successful API
responses and individual value assertions are insufficient; see
[`repository_design.md`](repository_design.md). At a completed or restored
test boundary, call `LocalDestination.validate_repository(project_root,
registration_root)` for local storage, or
`LocalDestination.validate_repository(server_account_root, registration_root,
server=True, association=(host_url, account_email, client_root))` when a remote
client association was established. Omit `association` for remote scenarios
that did not bind one. The check is read-only and is not run automatically by
production connection or execution.

**Full local Python suite requires the real Node MCP import path and Replicate credentials.**
The Replicate image test makes a real API call; its `REPLICATE_API_KEY` is in
`/home/justin/projects/appfactory/.env`. Run from `fragmint/python` with the
shared virtual environment and load that file into the test process using
`dotenv run`. Plain `python -m pytest -q` does not load this file and will fail
at collection without `PYTHONPATH`, or at the Replicate test without the key.
Do not print the key, copy it into this repository, or replace the API call with
a mock.

```sh
source /home/justin/projects/venv/bin/activate
cd python
python -m pip install -e .
PYTHONPATH=/home/justin/projects/ai_services dotenv -f /home/justin/projects/appfactory/.env run -- python -m pytest -q
python -m fragmint.server.host --transport cli
python -m build
python -m twine check dist/*
```

For HTTP, `python -m fragmint.server.host --transport http` then in another terminal `python examples/hello_client.py`. If the host fails to import, check `docs/dependency-audit.md`. The clean environment test with `FRAGMINT_REQUIRE_NODEJOBS=1` is intentionally stricter than the offline demonstration test.

## Separate vanilla JavaScript package (Node >=20, ES-module-capable browser)

```sh
cd javascript
npm test
npm run check
npm pack --dry-run --json
npm pack --pack-destination /tmp  # verify actual tarball
python -m http.server 8000
# Open http://localhost:8000/examples/ in a browser
```

Expected browser text: `Hello, Fragmint!`. This project has **no TypeScript build step or dependency**.

## TypeScript backend package (Node >=20)

```sh
cd typescript
npm install
npm test
npm pack --dry-run --json
node examples/hello-server.mjs
# another terminal: node examples/hello-client.mjs
python -m http.server 8001
# Open http://localhost:8001/examples/ after npm run build
```

Expected Node client: `{ message: 'Hello, Fragmint!' }`; expected browser text: `Hello, Fragmint!`. `npm pack` runs `prepack`, so it automatically compiles the `dist/` output; package consumers never need TypeScript at runtime. `fragmint/server` is Node-only.

## .NET (SDK 8)

```sh
dotnet restore dotnet/Fragmint.sln
dotnet build dotnet/Fragmint.sln -c Release
dotnet test dotnet/Fragmint.sln -c Release --no-build
dotnet run --project dotnet/Fragmint.Example/Fragmint.Example.csproj
dotnet pack dotnet/Fragmint/Fragmint.csproj -c Release -o artifacts/dotnet
```

Expected console output `Hello, Fragmint!`. No real NodeJobs.Client NuGet dependency is assumed.

## Cross-language fixture conformance

```sh
(cd typescript && npm run build)
python tools/verify_contract.py
```

This runs the *same* `contracts/fixtures/hello_world.json` result through the Python, compiled TypeScript and handwritten-JavaScript handlers. C# has equivalent assertions in its .NET test project.

## Browser smoke (real Chromium, optional locally, mandatory in CI)

After `npm run build` from `typescript/`:

```sh
python -m pip install playwright
python -m playwright install chromium
python tools/browser_smoke.py
```

This starts temporary local HTTP servers for the TS and JS browser examples and asserts actual DOM text in Chromium. **Node tests are not a substitute for browser tests.**

## Inspect packed contents

After generating archives, run:

```sh
python tools/inspect_packages.py python path/to/fragmint-*.whl
python tools/inspect_packages.py typescript path/to/fragmint-*.tgz
python tools/inspect_packages.py javascript path/to/fragmint-js-*.tgz
python tools/inspect_packages.py dotnet path/to/Fragmint.*.nupkg
```

For a real consumer test, create a temp project (not the monorepo), install the built wheel/tarball/NuGet package, then run examples using only public imports. The CI jobs enforce basic package entry checks and separate build/test paths. No public release occurs in CI.
