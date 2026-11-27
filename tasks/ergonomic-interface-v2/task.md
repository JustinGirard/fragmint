# Fragmint SDK — Ergonomic Interface V2 Development Proposal

## Current task — Stage 2B: local host reconciliation and repository containment

Follow the [revised investigation roadmap](roadmap.md) and the authoritative
[`repository_design.md`](../../docs/repository_design.md). Stage 2A's local-host
guards, removal of the blanket `host`/`DataSession` rejection, repository
integrity verifier, additional test postconditions and existing E03/E05 guards
have been applied. The complete Python suite finished with **10 passed, 28
failed, 2 warnings**; see `/tmp/opencode/fragmint-stage2-repository-suite.log`.

The suite failures comprise 25 direct local-host rejections, one local
concurrency assertion caused by two such rejections, and two remote E05
rejections. No repository-integrity or E03 rejection was observed; blocked
remote branches are not remote test failures. Prepare, **without applying**,
the smallest source-grounded correction that establishes the local repository
from `DataSession` and contains its managed graph indexes, graph representations
and internal artifacts inside `.fragmint-client`. Preserve remote HTTP `host`,
structured `DataSession`/`cache_path` targeting, existing test calls and failure
evidence. Do not begin Stage 2C resource-reference disambiguation or repair
unrelated failures. Subsequent historical proposals and examples below do not
supersede this current Stage 2B scope or the design reference.

**Supervisor ergonomic goal.** This guide defines the intended developer-facing interface; completion of the narrower V2 experiment does not establish completion of this goal.

**Testing gate:** Every new or changed destination-dependent ergonomic test
case must cover both real local and real remote behavior. Flag one-sided
coverage as critical; see [`docs/development.md`](../../docs/development.md).

Related task documents:
- [Remaining ergonomic ideas and review checklist](remaining%20ergonomic%20ideas.md)
- [Selected V2 experiment loop task](fragmint-ergonomic-v2-plan.md)
- [Selected task execution progress](fragmint-ergonomic-v2-plan_progress.md)
- [Plan conversion progress](fragmint-ergonomic-v2-plan_conversion_progress.md)
- [Narrow experiment revision](experiment-revision.md)
- Developer-facing evidence: [`test_ergonomic_usage_v2.py`](../../python/tests/test_ergonomic_usage_v2.py)

## Supervisor-led duplicate-input investigation — Stage 1 findings

These are confirmed inappropriate interface usages, not implementation decisions or permission to advance stages. An outer connection path and an inner contained-resource path are distinct, legitimate targets; this inventory concerns duplicate representations of the *same* target or identity.

| ID | Confirmed finding | Source evidence |
|---|---|---|
| E01 | `connect_v2` requires duplicate outer targeting through `destination` and `DataSession`. Supplying both representations is inappropriate even when their values match. | `python/src/fragmint/client/client.py` (`connect_v2`); `python/tests/test_ergonomic_usage_v2.py` (both connection calls). |
| E03 | Connection-bound `graph_ops` accepts another `account` even though the connection already establishes account identity. Supplying the same account twice or replacing it with a different account is inappropriate. | `python/src/fragmint/client/client.py` (`_GraphOps.__getattr__`, `FragmintConnection._dispatch`); `python/src/fragmint/client/models.py` (`ConnectionSpec`, `CreateNodeRequest`). |
| E05 | Remote V2 usage requires a subsequent public `bind_default_graph_v2()` call to complete connection targeting after the developer has already expressed the intended target. | `python/tests/test_ergonomic_usage_v2.py` (connection, creation, remote binding sequence); `python/src/fragmint/client/client.py` (`bind_default_graph_v2`, `_bind_graph`, `_invoke_node`). |

Stage 1 remains in progress: inspect only the remaining ergonomic wrappers for duplicate representations. Do not fix these findings or change tests until the supervisor directs the later stages.

## Remaining ergonomic acceptance checklist

The current V2 test passes functional execution and persistence checks, but it does not demonstrate this guide's compact beginner-facing interface. The linked [remaining-gap review](remaining%20ergonomic%20ideas.md) records the same checklist and its evidence.

| Guide requirement | Current V2 test | Review |
|---|---|---|
| Connect to a local project without session setup | Constructs `DataSession` with `f_root` and `f_unlocked` | Gap: exposes session and security configuration. |
| Use one clear destination concept | Passes `destination` and a separate session root | Gap: path provenance and precedence are unclear; equivalence is not established. |
| Resolve execution classes internally | Imports `field_set` and supplies a local `execute_class_map` pointing to its module file | Gap: exposes class-resolution machinery. |
| Local use needs no supplied credentials; remote use accepts ordinary credentials | Passes `test_account.credentials` as `account=` for both | Gap: the public call requires an account object even locally. |
| Hide default-graph selection for minimal execution | Calls `bind_default_graph_v2()` explicitly for remote execution | Gap: requires an extra graph-binding step; this does not prescribe automatic remote binding as the solution. |
| Support straightforward name or ID node addressing | Creates a node with explicit `fields`, retains its ID, then calls `FieldSet_v2(created.id)` | Partial: ID binding works, but the minimal name-based path is not shown. |
| Support lightweight static invocation without prior connection state | Creates a connection and passes `connection=connection` to static `FieldSet_v2` | Partial: covers the reusable-connection variant, not independent static invocation. |
| Prove overwrite, reconnection, and durable readback in the core matrix | Each case performs one write and one saved-value check | Gap: does not cover the guide's second write, overwrite verification, or independent reconnection. |

`FRAGMINT_ROOT` test isolation and the physical-persistence helper belong in test infrastructure; the developer-facing concern is the configuration and explicit binding in the public call path.

## 1. Objective

Introduce a lightweight, flexible, unopinionated Python interface over the existing Fragmint SDK.

Review the current `fragmint/python/tests/test_ergonomic_usage.py`. Although this test demonstrates working local and remote execution, it exposes substantial internal machinery that ordinary developers should not be required to understand or configure.

The desired developer experience should draw inspiration from:

- **Dask:** Minimal connection configuration.
- **PyMongo:** Connection-bound resource management.
- **fsspec:** Transparent local and remote destinations.
- **Ray:** Addressable executable class instances.
- **LangGraph:** Interchangeable graph execution interfaces.
- **SQLAlchemy:** Lightweight public interfaces over structured internal machinery.
- **Boto3:** Flexible procedural and connection-oriented usage.

Do not adopt these libraries or their execution architectures. Borrow their interface conventions.

The objective is to minimize the public interface, not redesign the system.

## 2. Implementation constraints

- Extend existing classes wherever possible.
- Ideally introduce no new classes.
- Preserve existing typed models, execution machinery, registries and storage architecture.
- Accept ordinary Python strings, dictionaries, paths and keyword arguments.
- Do not require users to instantiate internal request types.
- Do not require users to know internal filesystem locations.
- Do not require users to initialize execution sessions, class maps or registries.
- Do not require users to repeatedly provide information already held by a connection.
- Support both procedural and connection-oriented programming styles.
- Preserve advanced typed usage.
- Maintain local and remote interface parity.
- Do not introduce implicit global connection state.
- Do not weaken authentication, authorization or session security.

### Safe migration strategy

Where a proposed method conflicts with an existing method, introduce a `_v2` version first.

For example:

```python
Fragmint.connect_v2(...)
Fragmint.create_node_v2(...)
Fragmint.list_graphs_v2(...)
connection.bind_graph_v2(...)
```

For dynamically exposed executable classes, use a temporary versioned binding where necessary:

```python
connection.FieldSet_v2(...)
Fragmint.FieldSet_v2(...)
```

Where a method does not already exist, use the intended canonical name immediately.

Do not rename, remove or privatize existing implementations during the initial development spike.

Once the new wrappers have been independently tested and approved, promote them to the canonical method names and move the original implementations behind private methods as appropriate.

For example:

```python
connect()       # New ergonomic interface
_connect()      # Original typed implementation
```

The version suffixes are temporary development scaffolding, not intended permanent SDK terminology.

## 3. Target developer experience

The following examples describe the eventual canonical interface. Use the corresponding `_v2` methods during initial development wherever conflicts exist.

### Example A — Minimal local execution

```python
from fragmint import Fragmint

db = Fragmint.connect("./project")

fs = db.FieldSet("profile")
fs.set_data({"value": "hello"})
```

The user should not need to understand how the registry, graph, execution class or session is resolved.

### Example B — Minimal remote execution

```python
from fragmint import Fragmint

db = Fragmint.connect(
    "https://fragmint.example.com",
    email=email,
    token=token,
)

fs = db.FieldSet("profile")
fs.set_data({"value": "hello"})
```

Only the connection configuration changes.

### Example C — Current working directory

```python
db = Fragmint.connect(".")

fs = db.FieldSet("profile")
fs.set_data({"value": "hello"})
```

An ordinary directory should automatically initialize its local registry if required, according to existing Fragmint conventions.

### Example D — Path objects

```python
from pathlib import Path

db = Fragmint.connect(Path.home() / "projects" / "example")
```

Do not require explicit string conversion of ordinary filesystem paths.

### Example E — Explicit graph selection

```python
db = Fragmint.connect("./project", graph="MyGraph")

fs = db.FieldSet("profile")
fs.set_data({"value": "hello"})
```

Remote equivalent:

```python
db = Fragmint.connect(
    url,
    email=email,
    token=token,
    graph="MyGraph",
)
```

### Example F — Graph discovery and management

```python
db = Fragmint.connect("./project")

graphs = db.list_graphs()

graph = db.create_graph("MyGraph")

db.bind_graph(graph.id)
```

Alternatively:

```python
db.bind_graph("MyGraph")
```

Graph IDs remain the canonical identifiers. Unambiguous names are a convenience.

### Example G — Node creation using keyword arguments

```python
db = Fragmint.connect("./project")

node = db.create_node(
    "FieldSet",
    name="Profile",
    fields={
        "title": "Initial",
        "count": 1,
    },
)

fs = db.FieldSet(node.id)
fs.set_data({"value": "hello"})
```

### Example H — Node creation using a dictionary

```python
node = db.create_node({
    "type": "FieldSet",
    "name": "Profile",
    "fields": {
        "title": "Initial",
        "count": 1,
    },
})
```

Both forms should normalize into the same existing `NodeDefinition` and `CreateNodeRequest` machinery.

### Example I — Minimal node creation

```python
node = db.create_node("FieldSet", name="Profile")
```

Use existing node defaults.

Do not introduce additional required configuration merely to support this wrapper.

### Example J — Flexible node addressing

```python
fs = db.FieldSet(node.id)
```

Where the existing metadata supports it:

```python
fs = db.FieldSet("Profile")
```

Potentially also accept the returned node record directly:

```python
fs = db.FieldSet(node)
```

All forms must resolve to the same canonical node identity.

Do not expose `cache_path` as a required public concept.

### Example K — Lightweight static execution

```python
fs = Fragmint.FieldSet(
    "profile",
    host="./project",
)

fs.set_data({"value": "hello"})
```

### Example L — Remote static execution

```python
fs = Fragmint.FieldSet(
    "profile",
    host=url,
    email=email,
    token=token,
    graph="MyGraph",
)

fs.set_data({"value": "hello"})
```

Static execution must not depend on previously instantiated, discarded connections.

### Example M — Static invocation with a reusable connection

```python
db = Fragmint.connect("./project")

fs = Fragmint.FieldSet(
    "profile",
    connection=db,
)

fs.set_data({"value": "hello"})
```

Static invocation should be a convenience wrapper over the same binding mechanism used by instance-bound invocation.

### Example N — Procedural resource management

```python
graphs = Fragmint.list_graphs("./project")

node = Fragmint.create_node(
    "./project",
    "FieldSet",
    name="Profile",
)
```

Remote:

```python
node = Fragmint.create_node(
    url,
    "FieldSet",
    name="Profile",
    email=email,
    token=token,
)
```

These should internally delegate to connection-bound operations.

### Example O — Reusing account configuration

```python
account = {
    "email": email,
    "token": token,
}

db = Fragmint.connect(url, account=account)
```

Existing `AccountCredentials` instances should remain supported.

### Example P — Ordinary Python method arguments

```python
fs.set_data({"value": "hello"})
```

Preserve typed invocation:

```python
fs.set_data(BaseData({"value": "hello"}))
```

Both forms should produce equivalent execution and persistence.

### Example Q — Persistent resource operations

Where these operations already exist:

```python
db.list_graphs()
db.list_nodes()
db.get_node(node.id)
db.delete_node(node.id)
```

These operations should automatically inherit connection, account and graph context.

### Example R — Advanced typed usage

The existing interface should remain available during migration:

```python
db = Fragmint.connect(spec)

fs = db.FieldSet({
    NodeTarget.cache_path: node_id,
})

fs.set_data(BaseData({"value": "hello"}))
```

This is legitimate advanced usage, but it should not be the minimum required interface.

### Example S — Independent connections

```python
local = Fragmint.connect("./project")

remote = Fragmint.connect(
    url,
    email=email,
    token=token,
)

local.FieldSet("profile").set_data({"value": "local"})
remote.FieldSet("profile").set_data({"value": "remote"})
```

Connections must remain independent.

There should be no concept of a globally active Fragmint connection required for these operations.

## 4. First-draft implementation

The following code is an implementation starting point.

Integrate these methods into the existing classes. Do not create replacement versions of `Fragmint`, `FragmintConnection` or the executable classes.

The wrapper logic is deliberately explicit. Private integration methods referenced below represent narrow integration points that must be connected to the actual existing implementation after inspecting the source.

Do not create parallel implementations of registries, graph discovery or execution.

### 4.1 Imports

Reuse existing imports where available.

```python
from collections.abc import Mapping
from os import PathLike, fspath

from ai_services.node_mcp import NodeTarget

from fragmint.client.models import (
    AccountCredentials,
    ConnectionSpec,
    CreateNodeRequest,
    ListGraphsRequest,
    NodeDefinition,
)
```

Adapt import placement to avoid circular dependencies.

### 4.2 Extend the existing `Fragmint` class

Add centralized normalization of credentials and connection arguments.

```python
class Fragmint:

    @staticmethod
    def _normalize_account_v2(
        account=None,
        *,
        email=None,
        token=None,
    ):
        if account is not None:
            if email is not None or token is not None:
                raise ValueError(
                    "Provide account or email/token, not both."
                )

            if isinstance(account, AccountCredentials):
                return account

            if isinstance(account, Mapping):
                return AccountCredentials(dict(account))

            raise TypeError(
                "account must be credentials or a mapping"
            )

        if email is None and token is None:
            return None

        credentials = {}

        if email is not None:
            credentials[AccountCredentials.email] = email

        if token is not None:
            credentials[AccountCredentials.token] = token

        return AccountCredentials(credentials)


    @classmethod
    def connect_v2(
        cls,
        host,
        *,
        email=None,
        token=None,
        account=None,
        graph=None,
        **options,
    ):
        if isinstance(host, ConnectionSpec):
            if (
                account is not None
                or email is not None
                or token is not None
                or options
            ):
                raise ValueError(
                    "ConnectionSpec cannot be combined "
                    "with additional connection options."
                )

            spec = host

        else:
            if isinstance(host, PathLike):
                host = fspath(host)

            if not isinstance(host, str) or not host.strip():
                raise ValueError(
                    "A directory or remote host is required."
                )

            credentials = cls._normalize_account_v2(
                account,
                email=email,
                token=token,
            )

            values = {
                **options,
                ConnectionSpec.host: host,
            }

            if credentials is not None:
                values[ConnectionSpec.account] = credentials

            spec = ConnectionSpec(values)

        # Prepare the existing typed specification using
        # existing registry, session and class-resolution code.
        spec = cls._prepare_connection_spec_v2(spec)

        # Delegate to the existing implementation.
        connection = cls.connect(spec)

        # Keep context on this connection, never globally.
        connection._initialize_context_v2(spec, graph)

        return connection
```

### Connection preparation

Implement `_prepare_connection_spec_v2()` by locating and reusing the existing initialization logic.

Its responsibilities are:

- Validate and normalize supported connection options.
- Distinguish local destinations from remote URLs.
- Resolve the existing default local identity when credentials are omitted.
- Initialize the local registry when required.
- Resolve an appropriate data session.
- Resolve registered executable classes.
- Preserve explicitly supplied advanced configuration.
- Apply existing authentication and session policies.

Important:

Do not hardcode `DataSession.f_unlocked = True` as a convenience default.

Do not hardcode the location of `field_set.py` or any other individual executable class.

Do not require the developer to configure `FRAGMINT_ROOT`.

Do not classify a remote destination using filesystem existence checks alone. Reuse the existing destination-resolution logic.

If the existing typed specification requires fields before it can be constructed, perform the necessary default resolution before constructing it.

### 4.3 Centralized connection reuse

Add a helper to the existing `Fragmint` class.

```python
@classmethod
def _get_connection_v2(
    cls,
    host=None,
    *,
    connection=None,
    **options,
):
    if connection is not None:
        if host is not None or options:
            raise ValueError(
                "Provide a connection or connection "
                "configuration, not both."
            )

        return connection

    if host is None:
        raise ValueError(
            "A host or connection is required."
        )

    return cls.connect_v2(host, **options)
```

This helper allows procedural operations, static invocation and connection-oriented operations to share a single connection mechanism.

### 4.4 Static graph and node operations

Add lightweight wrappers over the existing static methods.

```python
@classmethod
def list_graphs_v2(
    cls,
    host=None,
    *,
    connection=None,
    **options,
):
    if isinstance(host, ListGraphsRequest):
        if connection is not None or options:
            raise ValueError("Conflicting request options")

        return cls.list_graphs(host)

    db = cls._get_connection_v2(
        host,
        connection=connection,
        **options,
    )

    return db.list_graphs_v2()


@classmethod
def create_node_v2(
    cls,
    host=None,
    node=None,
    *,
    connection=None,
    email=None,
    token=None,
    account=None,
    graph=None,
    **definition,
):
    if isinstance(host, CreateNodeRequest):
        if (
            connection is not None
            or node is not None
            or email is not None
            or token is not None
            or account is not None
            or graph is not None
            or definition
        ):
            raise ValueError("Conflicting request options")

        return cls.create_node(host)

    options = {
        key: value
        for key, value in {
            "email": email,
            "token": token,
            "account": account,
            "graph": graph,
        }.items()
        if value is not None
    }

    db = cls._get_connection_v2(
        host,
        connection=connection,
        **options,
    )

    return db.create_node_v2(node, **definition)
```

The static wrappers should contain minimal logic.

The connection-bound implementations should be the canonical location for contextual resource operations.

### 4.5 Extend the existing `FragmintConnection` class

Reuse its existing specification and graph state where possible. The private attributes below illustrate per-connection state, not an additional registry.

```python
class FragmintConnection:

    def _initialize_context_v2(self, spec, graph=None):
        self._v2_spec = spec

        if graph is None:
            graph = self._resolve_default_graph_v2()

        self.bind_graph_v2(graph)

        return self


    def list_graphs_v2(self):
        spec = self._v2_spec

        request = ListGraphsRequest({
            ListGraphsRequest.host:
                spec[ConnectionSpec.host],

            ListGraphsRequest.account:
                spec.get(ConnectionSpec.account),
        })

        return Fragmint.list_graphs(request)


    def bind_graph_v2(self, graph):
        graph_id = self._resolve_graph_id_v2(graph)

        # Existing graph binding implementation.
        self.bind_graph(graph_id)

        # Set connection state only after successful binding.
        self._v2_graph_id = graph_id

        return self


    def _resolve_graph_id_v2(self, graph):
        if hasattr(graph, "id"):
            graph = graph.id

        if not isinstance(graph, str) or not graph:
            raise ValueError("A graph ID or name is required")

        graphs = self.list_graphs_v2()

        by_id = [
            item for item in graphs
            if item.id == graph
        ]

        if len(by_id) == 1:
            return by_id[0].id

        by_name = [
            item for item in graphs
            if item.name == graph
        ]

        if len(by_name) == 1:
            return by_name[0].id

        if len(by_name) > 1:
            raise ValueError(
                f"Ambiguous graph name: {graph!r}"
            )

        raise LookupError(
            f"Graph not found: {graph!r}"
        )
```

Before implementing this literally, inspect whether local graph binding already has different semantics.

In particular:

- Use the existing default-graph initialization and resolution mechanisms.
- Do not introduce an additional registry.
- Do not repeatedly enumerate all graphs when an existing direct lookup is available.
- Do not force graph creation merely to list graphs. If an empty registry is valid, defer default graph initialization until a graph-scoped operation requires it.
- Do not mutate a shared `ConnectionSpec` in a way that changes another connection's graph selection.

Connection state must be independently owned or isolated appropriately.

### 4.6 Node definition normalization

Implement centrally within the existing connection class.

```python
@staticmethod
def _normalize_node_definition_v2(
    node=None,
    **kwargs,
):
    if isinstance(node, NodeDefinition):
        if kwargs:
            raise ValueError(
                "Cannot override a typed node definition"
            )

        return node

    if isinstance(node, Mapping):
        values = {
            **dict(node),
            **kwargs,
        }

    elif isinstance(node, str):
        values = {
            NodeDefinition.type: node,
            **kwargs,
        }

    elif node is None:
        values = dict(kwargs)

    else:
        raise TypeError(
            "Expected a node type, mapping "
            "or NodeDefinition"
        )

    return NodeDefinition(values)
```

This supports:

```python
db.create_node_v2("FieldSet", name="Profile")

db.create_node_v2(
    type="FieldSet",
    name="Profile",
)

db.create_node_v2({
    "type": "FieldSet",
    "name": "Profile",
})

db.create_node_v2(existing_definition)
```

Use the existing model validation rules rather than reimplementing schema validation.

### 4.7 Connection-bound node creation

```python
def create_node_v2(self, node=None, **kwargs):
    definition = self._normalize_node_definition_v2(
        node,
        **kwargs,
    )

    spec = self._v2_spec

    values = {
        CreateNodeRequest.host:
            spec[ConnectionSpec.host],

        CreateNodeRequest.account:
            spec.get(ConnectionSpec.account),

        CreateNodeRequest.node:
            definition,
    }

    # Add the connection's selected graph using the
    # existing graph-targeting mechanism.
    values = self._apply_graph_context_v2(
        values,
        CreateNodeRequest,
    )

    request = CreateNodeRequest(values)

    return Fragmint.create_node(request)
```

The `_apply_graph_context_v2()` integration point is particularly important.

Inspect how existing graph-scoped requests identify their graph.

If the current static creation API can only create nodes in the default graph, do not silently call it when a different graph is bound.

Instead, route through the existing graph-aware operation or minimally extend the request-routing mechanism to preserve the selected graph identity.

Apply this same pattern to other supported graph-scoped CRUD operations.

### 4.8 Graph and node resource wrappers

For operations that already exist, use this general pattern:

```python
def create_graph_v2(self, name, **kwargs):
    return self._graph_operation_v2(
        "create_graph",
        name=name,
        **kwargs,
    )


def list_nodes_v2(self, **kwargs):
    return self._graph_operation_v2(
        "list_nodes",
        **kwargs,
    )


def get_node_v2(self, node, **kwargs):
    node_id = self._resolve_node_id_v2(node)

    return self._graph_operation_v2(
        "get_node",
        node_id=node_id,
        **kwargs,
    )


def delete_node_v2(self, node, **kwargs):
    node_id = self._resolve_node_id_v2(node)

    return self._graph_operation_v2(
        "delete_node",
        node_id=node_id,
        **kwargs,
    )
```

`_graph_operation_v2()` illustrates delegation to existing typed operations with inherited context. It does not need to become a generic dispatcher if direct wrappers are simpler.

Prefer the smallest implementation that fits the existing source.

Do not implement unsupported CRUD functionality just to complete this list.

### 4.9 Node target normalization

Extend the existing shared class-binding mechanism.

```python
def _normalize_node_target_v2(self, target):
    if isinstance(target, Mapping):
        # Preserve existing advanced structured targets.
        return target

    if hasattr(target, "id"):
        target = target.id

    if not isinstance(target, str) or not target:
        raise TypeError(
            "Expected a node ID, name, "
            "record or structured target"
        )

    node_id = self._resolve_node_id_v2(target)

    return {
        NodeTarget.cache_path: node_id,
    }
```

Implement node resolution using the currently selected graph.

Resolution order:

1. Exact node ID.
2. Unambiguous node name.
3. Explicit not-found or ambiguous-name error.

Reuse existing lookup and graph metadata mechanisms.

Do not search across unrelated graphs or accounts.

Do not translate an ordinary node name into an arbitrary filesystem path.

### 4.10 Generic instance class binding

Do not create handwritten wrappers for every executable class.

The existing dynamic binding machinery should be extended centrally.

```python
def _bind_class_v2(self, class_name, target):
    normalized = self._normalize_node_target_v2(
        target
    )

    # Delegate to the existing class factory.
    factory = getattr(self, class_name)

    return factory(normalized)
```

The existing dynamic class resolver should recognize temporary `_v2` aliases for registered executable classes.

Conceptually:

```python
def _resolve_versioned_class_v2(self, name):
    suffix = "_v2"

    if not name.endswith(suffix):
        return None

    class_name = name[:-len(suffix)]

    if not self._is_registered_class(class_name):
        return None

    def bind(target):
        return self._bind_class_v2(
            class_name,
            target,
        )

    return bind
```

Integrate this into the existing dynamic resolution implementation.

Respect actual registered class names and existing real attributes before interpreting a version suffix.

This should automatically support registered classes:

```python
db.FieldSet_v2(node_id)
db.FieldGet_v2(node_id)
```

And any other registered executable class without adding class-specific wrapper methods.

The class registry remains the authority.

### 4.11 Static class binding

Extend the existing static binding machinery to use the same instance binding path.

```python
@classmethod
def _bind_static_class_v2(
    cls,
    class_name,
    target,
    *,
    host=None,
    connection=None,
    **options,
):
    db = cls._get_connection_v2(
        host,
        connection=connection,
        **options,
    )

    return db._bind_class_v2(
        class_name,
        target,
    )
```

Temporary static class aliases should ultimately delegate to this method:

```python
def static_factory(target, **options):
    return Fragmint._bind_static_class_v2(
        class_name,
        target,
        **options,
    )
```

Support:

```python
Fragmint.FieldSet_v2(
    node_id,
    host="./project",
)

Fragmint.FieldSet_v2(
    node_id,
    host=url,
    email=email,
    token=token,
    graph="MyGraph",
)

Fragmint.FieldSet_v2(
    node_id,
    connection=db,
)
```

Do not introduce a separate static execution engine.

Preserve existing static typed calls through the current implementation during migration.

The following pattern must no longer be required:

```python
Fragmint.connect(spec).bind_graph(graph_id)

fs = Fragmint.FieldSet({
    FragmintConnection.spec: spec,
    NodeTarget.cache_path: node_id,
})
```

Static invocation should establish its own valid context.

### 4.12 Method argument normalization

Extend the existing shared method invocation mechanism to accept ordinary dictionaries.

Do not implement individual wrappers for `set_data`, `get_data` or every other node method.

A minimal normalization helper might resemble:

```python
def _normalize_method_input_v2(
    payload,
    request_type,
):
    if request_type is None:
        return payload

    if isinstance(payload, request_type):
        return payload

    if isinstance(payload, Mapping):
        return request_type(dict(payload))

    return payload
```

Here, `request_type` must be the concrete request-model class resolved from existing method metadata.

Integrate this immediately before existing typed validation and dispatch.

Conceptually:

```python
request_type = resolve_existing_request_type(
    method_name
)

payload = _normalize_method_input_v2(
    payload,
    request_type,
)

return existing_dispatch(
    method_name,
    payload,
)
```

This should allow:

```python
fs.set_data({"value": "hello"})
```

To behave equivalently to:

```python
fs.set_data(BaseData({"value": "hello"}))
```

Do not indiscriminately convert all dictionaries into `BaseData`.

Different methods may require different request types, ordinary dictionaries or other argument structures.

Do not alter unrelated positional or keyword arguments.

If ordinary dictionary support cannot be added without changing existing invocation behavior, introduce a versioned invocation path temporarily and test it independently.

## 5. Machinery to hide from ordinary usage

| Existing machinery | Preferred developer-facing interface |
|---|---|
| `ConnectionSpec` | `connect(host, **options)` |
| `AccountCredentials` | Ordinary credentials or dictionary |
| `DataSession` | Automatically resolved |
| `DataSession.f_root` | Existing internal resolver |
| `DataSession.f_unlocked` | Existing security policy |
| `execute_class_map` | Existing class registry |
| `LocalGraphRegistry` | Automatically managed |
| `FRAGMINT_ROOT` | Optional advanced/environment configuration |
| `ListGraphsRequest` | `list_graphs()` |
| `CreateNodeRequest` | `create_node()` |
| `NodeDefinition` | Node type and dictionary |
| `NodeTarget.cache_path` | Node ID or unambiguous name |
| `FragmintConnection.spec` | Existing bound connection |
| `BaseData` | Ordinary dictionary |

None of these mechanisms necessarily need to be removed.

They should remain available as advanced interfaces and internal implementation structures where appropriate.

## 6. Prepare the ergonomic acceptance test update

Target:

`fragmint/python/tests/test_ergonomic_usage.py`

Do not confuse this with `test_class_based_example.py`.

Preserve the existing tests initially.

Add the new V2 acceptance tests alongside them. Once V2 is validated, the old ergonomic tests can become compatibility/regression tests or be reorganized as appropriate.

### First-draft integration test

The following uses the existing fixture conventions as a starting point.

```python
from pathlib import Path
from uuid import uuid4

import pytest

from fragmint import Fragmint


@pytest.mark.parametrize(
    "destination_kind",
    ["local", "remote"],
)
@pytest.mark.parametrize(
    "binding_kind",
    ["instance", "static"],
)
def test_ergonomic_usage_v2(
    host,
    test_account,
    monkeypatch,
    destination_kind,
    binding_kind,
):
    root = Path(host.root)

    # Test isolation only. Not an SDK requirement.
    monkeypatch.setenv(
        "FRAGMINT_ROOT",
        str(root / "fragmint_root"),
    )

    if destination_kind == "local":
        destination = root / (
            f"ergonomic-v2-{uuid4().hex}"
        )

        destination.mkdir()

        credentials = {}

    else:
        destination = host.url

        credentials = {
            "email": test_account.email,
            "token": test_account.token,
        }

    # Developer-facing connection.
    db = Fragmint.connect_v2(
        destination,
        **credentials,
    )

    node = db.create_node_v2(
        "FieldSet",
        name=f"Profile-{uuid4().hex}",
        fields={
            "title": "Initial",
            "count": 1,
        },
    )

    if binding_kind == "instance":
        fs = db.FieldSet_v2(node.id)

    else:
        fs = Fragmint.FieldSet_v2(
            node.id,
            host=destination,
            **credentials,
        )

    first = f"hello-{uuid4().hex}"
    second = f"world-{uuid4().hex}"

    result = fs.set_data({"value": first})

    assert result["value"] == first

    _assert_saved_value_v2(
        host,
        db,
        node,
        first,
    )

    result = fs.set_data({"value": second})

    assert result["value"] == second

    _assert_saved_value_v2(
        host,
        db,
        node,
        second,
    )

    # Independent connection with no inherited object state.
    fresh = Fragmint.connect_v2(
        destination,
        **credentials,
    )

    fresh_fs = fresh.FieldSet_v2(node.id)

    _assert_readback_v2(
        fresh,
        fresh_fs,
        node,
        second,
    )
```

Adapt the physical storage and readback helpers to the actual existing implementation.

Do not invent a new read method just for the test.

### Independent persistence verification

Preserve the excellent property of the original test: reconciliation against actual persisted storage, not merely trusting the execution response.

The revised `_assert_saved_value_v2()` should independently resolve the exact:

- Storage destination.
- Authenticated or local account.
- Graph identity.
- Node identity.
- Persisted operation or dependency.
- Saved value.

Read the actual persisted file or storage record.

Do not broadly glob across every account directory.

Do not rely on a graph display name when its canonical ID is available.

Do not use an API execution result as proof of physical persistence.

Use distinct generated values for successive writes to prevent stale data from producing false-positive results.

The storage-specific imports and path-resolution logic belong in test verification helpers, not the developer-facing test body.

### Additional acceptance tests

Prepare the following cases.

```python
def test_connection_accepts_path_object():
    ...


def test_local_connection_without_credentials():
    ...


def test_local_registry_auto_initialization():
    ...


def test_remote_connection_with_dictionary_account():
    ...


def test_create_node_with_dictionary():
    ...


def test_create_node_with_keyword_arguments():
    ...


def test_create_node_with_typed_definition():
    ...


def test_bind_node_by_id():
    ...


def test_bind_node_by_unambiguous_name():
    ...


def test_ambiguous_node_name_raises():
    ...


def test_missing_node_raises():
    ...


def test_explicit_graph_binding():
    ...


def test_ambiguous_graph_name_raises():
    ...


def test_static_invocation_without_prior_binding():
    ...


def test_static_invocation_with_existing_connection():
    ...


def test_static_resource_operations():
    ...


def test_dictionary_and_typed_payload_equivalence():
    ...


def test_independent_connection_graph_context():
    ...


def test_nondefault_graph_node_creation():
    ...


def test_existing_typed_interface_unchanged():
    ...
```

For independent connection testing, connect to different graphs simultaneously and alternate writes. Verify each write reaches the correct graph.

For static invocation testing, also exercise invocation in a fresh process where practical, proving that no earlier connection initialization or global state is required.

Use isolated test accounts/graphs or test-owned nodes for remote tests and clean them up using existing test conventions.

These tests do not all need to be implemented simultaneously. Prioritize the core execution matrix before expanding coverage.

## 7. Core acceptance matrix

The first milestone must validate:

| Destination | Binding | Payload |
|---|---|---|
| Local | Instance | Dictionary |
| Remote | Instance | Dictionary |
| Local | Static | Dictionary |
| Remote | Static | Dictionary |

Every case must demonstrate:

1. Minimal connection configuration.
2. Node creation.
3. Typed executable class binding without constructing a `NodeTarget`.
4. First successful write.
5. Independent physical persistence verification.
6. Second successful write.
7. Independent physical overwrite verification.
8. Reconnection.
9. Durable readback.

Repeat relevant tests using explicitly selected non-default graphs.

No mocks for the core integration matrix.

Fixtures may provision test infrastructure, accounts and isolation. They must not secretly perform SDK initialization that an ordinary developer would otherwise be required to perform.

## 8. Implementation sequence

### Phase 1 — Investigate

Inspect:

- Existing `Fragmint` methods.
- `FragmintConnection`.
- Connection specification models.
- Dynamic instance class binding.
- Dynamic static class binding.
- Method request metadata and dispatch.
- Graph registry and default graph resolution.
- Session initialization.
- Execution class discovery.
- Existing local and remote CRUD routing.
- `test_ergonomic_usage.py`.

Determine why the original remote static test requires binding a graph on a discarded connection.

Determine why local execution requires an explicitly provided class map.

Identify what initialization can already be reused.

### Phase 2 — Prepare the code proposal

Use the supplied implementation as the first draft.

Reconcile its proposed private integration points with actual existing source methods.

Identify precisely which existing classes and methods require modification.

Avoid speculative abstractions and unnecessary new files.

Prepare the updated ergonomic acceptance tests.

### Phase 3 — Introduce additive wrappers

Implement versioned wrappers for conflicting public methods.

Leave the original methods operational.

Reuse the original implementations rather than copying their internal logic.

Do not migrate unrelated applications or call sites yet.

### Phase 4 — Validate

Run the core local/remote and instance/static matrix.

Verify physical persistence, overwrite behavior and independent reconnection.

Run existing typed interface regression tests.

Report any missing underlying capabilities, especially non-default graph routing.

Do not conceal missing functionality by configuring the fixtures to compensate.

### Phase 5 — Review and promotion

After approval and successful testing:

- Promote V2 methods to the canonical public names.
- Move original implementations to private methods where appropriate.
- Preserve supported typed argument forms through the public wrappers.
- Remove temporary versioned aliases when migration is complete.
- Update the developer-facing examples and documentation.

## 9. Definition of success

The eventual SDK should be demonstrable using approximately the following:

```python
from fragmint import Fragmint

db = Fragmint.connect("./project")

node = db.create_node(
    "FieldSet",
    name="Profile",
)

fs = db.FieldSet(node.id)

fs.set_data({"value": "hello"})
```

And the remote equivalent:

```python
from fragmint import Fragmint

db = Fragmint.connect(
    url,
    email=email,
    token=token,
)

node = db.create_node(
    "FieldSet",
    name="Profile",
)

fs = db.FieldSet(node.id)

fs.set_data({"value": "hello"})
```

Everything beyond this should be optional configuration.

The SDK should feel like a lightweight Python library rather than an interface requiring knowledge of its internal execution infrastructure.

The implementation should primarily consist of small argument-normalization, contextual resource-operation and delegation methods inside existing classes.

Remain in proposal mode initially. Present the source-grounded implementation proposal and prepared test changes before modifying the existing SDK.
