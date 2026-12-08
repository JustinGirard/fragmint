# Public packaging and publishing (not authorized by this scaffold)

For the draft Connect/V2 graph development outline, see [Graph development and execution](python/graph-development-outline.md).

There are **four** independent registry packages in one source repository. Ordinary pushes and pull requests do **not** publish anything. `.github/workflows/release.yml` runs only via `workflow_dispatch` after explicit confirmation, repository variable enablement, and protected release environments.

## Owner prerequisites

1. Approve actual `LICENSE` copyright owner and MIT license choice; replace `[Copyright owner to be approved before publication]` in **both** root and `python/LICENSE`. These placeholders intentionally block public release.
2. Verify ownership/availability for npm `fragmint` (typed backend SDK), npm `fragmint-js` (vanilla frontend SDK), PyPI `fragmint`, and NuGet `Fragmint`. Availability is **not established** just because a registry search returns no indexed hits. Choose approved names/scopes if conflicts exist and update all docs/exports.
3. Resolve and test Python runtime dependencies in a clean environment, especially published `nodejobs` and `thinhost` import paths. Verify the upstream C# Nodejobs.Client packaging strategy separately.
4. Set a canonical source repository URL, legal ownership/contact and private vulnerability reporting route; this archive deliberately does not guess owner-specific publication metadata.
5. Configure GitHub repository variable `FRAGMINT_RELEASES_ENABLED=true`, protected `release-pypi`, `release-npm` and `release-nuget` environments with approvals, and required secrets/identity bindings.
6. Run all CI jobs against packaged artifacts and approved environments before any upload.

## Build artifacts

```sh
(cd python && python -m build)
(cd typescript && npm install && npm pack)
(cd javascript && npm pack)
dotnet pack dotnet/Fragmint/Fragmint.csproj -c Release -o artifacts/dotnet
```

Inspect tarballs/wheels/packages with `tools/inspect_packages.py`, see `docs/development.md`.

## Registry authentication and manual releases

- **PyPI**: Use GitHub Actions trusted publishing via an owner-configured PyPI trusted publisher bound to workflow `release.yml` and its `release-pypi` environment. CI builds a wheel + sdist; the workflow uses `pypa/gh-action-pypi-publish` and OIDC.
- **npm TypeScript**: Build `typescript/dist`, verify `.d.ts` and `exports`, then `npm publish --access public --provenance` from `typescript/`; npm `NODE_AUTH_TOKEN` comes from owner-configured `NPM_TOKEN`, not repository text.
- **npm vanilla JS**: Independently publish `javascript/src` under `fragmint-js` with the same gated release flow. It never builds or imports TS output.
- **NuGet**: `dotnet pack`, then `dotnet nuget push` using owner-configured `NUGET_API_KEY` secret. SDK-style package metadata is in `dotnet/Fragmint/Fragmint.csproj`.

The workflow does not fabricate npm ownership, NuGet identity, legal copyright, package reservation, signing identity or credentials. Set repository/environment protections before enabling publication. Consider publishing a test prerelease to staging registries before production.

## Sources used

- [Python `pyproject.toml` standard](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/)
- [Python package formats](https://packaging.python.org/en/latest/discussions/package-formats/)
- [npm `pack` and `--dry-run`](https://docs.npmjs.com/cli/commands/npm-pack)
- [npm package registry](https://docs.npmjs.com/misc/registry/)
- [Microsoft `dotnet pack`](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-pack)
- [NodeJobs upstream source](https://github.com/JustinGirard/nodejobs)
