# Python package (`fragmint`)

The public `FragmintClient` is a thin facade over existing NodeJobs `ClientService`, `ClientData`, transports, and validation. The Python server uses the established `CommandRegistryHost` + `BaseService` registration pattern. New Fragmint graph/domain logic belongs in this package, not NodeJobs.

`Fragmint.create_account(email=..., token=...)` constructs a typed credential holder;
`Fragmint.connect(host=..., account=...)` binds that holder and an HTTP origin to
a client. The current NodeJobs HTTP transport does not send the holder to the
server, so this connection alone does not authenticate requests.

```sh
python -m pip install -e '.[dev]'
python -m pytest -q
python -m fragmint.server.host --transport cli
python -m fragmint.server.host --transport http  # separate terminal
python examples/hello_client.py
python -m build
```

CLI demonstration prints `{'message': 'Hello, Fragmint!'}`. HTTP server uses `/cmd` (loopback only) and delegates to the same command. Authentication is not implemented.

**Upstream caveat:** NodeJobs `0.6.2` source imports `thinhost.simple_web_server`, while the published ThinHost package documents `decelium_simple_host.simple_web_server`. Confirm actual wheel import paths and resolve in NodeJobs before claiming clean-install host support. This scaffold intentionally does not vendor/patch NodeJobs or ThinHost. See `docs/dependency-audit.md`.
