# hello_world

Scaffold-only command for proving package import, handler registration and transport dispatch.

- Stable demo ID: `hello_world`
- Required input: `name` (nonempty string)
- Handler output: JSON-compatible `{ "message": "Hello, <name>!" }`
- HTTP request body: `{ "command_id": "hello_world", "data": { "name": "Fragmint" } }`
- Transport status: NodeJobs ThinHost historically uses HTTP 201 on `/cmd`; consumers accept 200 or 201.
- Auth, peer discovery and persistence: not implemented.
