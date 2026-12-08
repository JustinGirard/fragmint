# Fragmint data model

For the draft Connect/V2 graph development outline, see [Graph development and execution](python/graph-development-outline.md).

## Status

This document records the intended local/HTTP graph identity model. The
durable `.fragmint` graph registry, graph-specific connection, and HTTP
request boundary processor described below are **design requirements, not
implemented features**. The registry format is currently being designed.
Do not treat the illustrative paths below as an approved JSON schema.

## Two data models, one graph identity

The **local data model** organizes a developer's graph files, nodes, and
assets in local directories. A connection's `DataSession` root is a real
local directory so local operations can find, save, and move those files.
A local graph registry associates graph IDs with those directories. Local
graph identity is not the directory name or its absolute path: a graph
can move while keeping its ID when its registry mapping is updated.

The **server data model** has its own graph registry and server-local
storage paths. The server uses an authenticated graph ID to resolve the
corresponding server graph root and applies command and resource access
checks. A client path does not name a server path or establish ownership.
The client's local directory and the server's directory may differ; their
shared identity is the registered graph ID.

A **graph ID** is a stable, opaque identity for a graph, not a path. Do
not derive a replacement ID from a moved directory, infer it from a node
result, or regenerate it simply because a connection is reopened. Preserve
the local registry mapping and reconcile it with the selected server's
graph registration. A missing or conflicting identity requires an
explicit resolution; silently creating a different ID risks disconnecting
the local graph from its remote counterpart.

## Workspace and connections (design requirements)

A Fragmint workspace has a `.fragmint` metadata directory. Its proposed
durable graph registry is a JSON file beneath that directory, managed by
one `GraphRegistry` `CachingComponent` with a configured cache path. The
registry must retain the default graph's ID and the mappings from graph
IDs to local graph roots. Keep the identity records across process exits
and reconnects; do not treat them as disposable request caches.

An ordinary connection uses the workspace's canonical default graph
when no graph is selected. Establish that default graph and its durable
local mapping, then reconcile its ID with the selected server before
issuing graph-scoped HTTP work. A graph-specific connection accepts a
relative or absolute local graph path, walks upward to the enclosing
`.fragmint` directory, and resolves the selected graph using that
workspace's registry. A path outside the workspace or an ambiguous
mapping is an error. The precise API name, creation rules for a new
graph, JSON fields, and update procedure for moved graphs remain to be
specified before implementation.

The local registry and the server registry are **separate records**.
Local registration does not register or authorize a server graph. Server
`list_graphs` establishes what the selected account can see there; it
does not reveal where a developer's local directory lives.

## HTTP boundary: paths here, graph identity on the wire

The connection retains its local `DataSession` root. Before sending a
root-bearing request through HTTP `/cmd`, the connector must run boundary
processing: resolve the local root through the selected workspace's
graph registry, verify the selected server graph identity, and rewrite
the outbound root-bearing fields to the graph-ID transport form
(`<gid-...->/`). An explicit call-level `data_session` override must
follow the same boundary rules. The server resolves that transport
identity to its own authorized graph root. Neither side should use a
transport token as a local filesystem path.

Do not put a token into the connection's local `DataSession` as a
substitute for boundary processing. Do not send a raw client absolute
path to the server. If no unambiguous registered mapping exists, reject
the request before transport rather than guessing an ID or a root.
Download destinations and other artifact directories are not
automatically graph execution roots.

## Current implementation and decisions still needed

Python currently has `ConnectionSpec.data_session` and a command-backed
`FragmintConnection`. Its dynamic HTTP execute path copies the
connection root directly into `NodeTarget.root_path`; it does not perform
the proposed boundary rewrite. Its local adapter uses `.fragmint-index`
and files under `graphs/<graph-id>/`; this is **not yet** the proposed
workspace-level `.fragmint` graph registry. Default graph creation
currently occurs during node creation, not connection establishment.
Local dynamic node execution remains unimplemented.

Before a code change, specify the durable registry JSON fields and
versioning; whether and how existing `.fragmint-index` records migrate;
how a moved graph's path is updated without changing its ID; how
workspace and server/account identity affect mappings; and which
operation creates a previously unregistered graph. Then implement
registry lookup and persistence, connection selection, and boundary
processing as distinct steps. Verify them with the real HTTP/local
journey in `python/tests/test_node_graph_e2e.py`.

Boundary reference: the legacy editor's
`GraphBoundaryMapStore.TryResolveForRequest` supplies runtime graph-root
mapping to `GraphBoundaryRequestProcessor.ProcessRootFieldsInPlace`
before dispatch. See the ProcessingGraphManager
`graph_id_convergence_onboarding_guide.md` and
`path_error_debugging_guide.md`. This is an architectural reference,
not a claim that those C# classes are present in the Fragmint SDK.
