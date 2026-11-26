# Contributing

Start with `README.md`, `docs/architecture.md`, and `AGENTS.md`. This repository is a home for **future** Fragmint logic, not an invitation to implement the graph API speculatively.

Review gate: new or changed destination-dependent Python tests must cover
both real local and real remote behavior. Flag one-sided coverage as critical;
see `docs/development.md`.

1. Update `contracts/fixtures/hello_world.json` only when the wire behavior changes intentionally.
2. Implement the agreed domain method in each supported client, or document why unavailable.
3. Update exports, language tests, browser/Node examples, compatibility docs, and changelog.
4. Run the commands in `docs/development.md`; inspect **published package contents**, not just source.
5. Request review for any public-contract or dependency changes. Never commit credentials.

Release permissions, copyright, package registry ownership, and legal owner values are intentionally unconfigured.
