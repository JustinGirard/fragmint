# Fragmint Connect — Graph development and execution

**Developer guide · first draft for source reconciliation**

This guide describes the Python Connect/V2 interface and the graph-management and GraphInvoke capabilities verified through Stage 3 of the graph generalization work. It is intended for application developers, node authors, integration engineers and coding agents. The primary subject is Fragmint's public programming model, not the task-management process that produced it.

**Baseline:** 101/101 Connect integration cases passed in the reported complementary regression runs (97 non-paid and 4 paid). This is the pre-source-synchronization baseline; it is not evidence that a subsequently merged revision or the planned generic web interface has passed acceptance.

**Editorial status:** The examples are reconstructed from accepted proposals, integration-test excerpts and reported results. The live repository was not independently checked or executed while preparing this draft. The final editor must reconcile import paths, exact signatures, typed return models, permissions, repository initialization, and example execution against the current local-first source tree. Where an exact interface is not established, this guide explicitly marks it for source verification rather than inventing one. The architecture and behavioral decisions below supersede earlier contradictory task notes, especially the withdrawn FieldSet precedence model.

## Contents

1. [The computational canvas paradigm](#1-the-computational-canvas-paradigm)
2. [System architecture and ownership](#2-system-architecture-and-ownership)
3. [Projects, graphs, nodes and identity](#3-projects-graphs-nodes-and-identity)
4. [Connect to a destination](#4-connect-to-a-destination)
5. [Three independent layers of node state](#5-three-independent-layers-of-node-state)
6. [Graph configuration and inspection](#6-graph-configuration-and-inspection)
7. [Ordinary Invoke and GraphInvoke](#7-ordinary-invoke-and-graphinvoke)
8. [Quickstart: a connected MergeList graph](#8-quickstart-a-connected-mergelist-graph)
9. [Dependency evaluation, persistence and freshness](#9-dependency-evaluation-persistence-and-freshness)
10. [Published outputs and nested graphs](#10-published-outputs-and-nested-graphs)
11. [FieldSet: node-local configuration and setter semantics](#11-fieldset-node-local-configuration-and-setter-semantics)
12. [Designing and integrating new node types](#12-designing-and-integrating-new-node-types)
13. [Application and web UI integration](#13-application-and-web-ui-integration)
14. [Authorization, errors and operational boundaries](#14-authorization-errors-and-operational-boundaries)
15. [Testing and troubleshooting](#15-testing-and-troubleshooting)
16. [Compatibility and future execution runs](#16-compatibility-and-future-execution-runs)
17. [Repository documentation integration and source map](#17-repository-documentation-integration-and-source-map)

---

## 1. The computational canvas paradigm

Fragmint is an **interactive, persistent computational graph system**. Think of a graph as a canvas containing computational objects, not as a transactional workflow in which pressing Run necessarily creates a fresh, immutable job.

A graph is a durable executable specification. Users can create nodes, configure their functional methods and input values, connect outputs to inputs, execute individual nodes in graph context, execute the entire graph, inspect results, revise their work and run again. Node objects may have their own persistent data, caches, assets and generated files. An execution is allowed to mutate those objects.

```mermaid
flowchart LR
    Edit[Configure the canvas] --> Run[Run selected root or graph]
    Run --> Result[Inspect graph outputs]
    Result --> Edit
    Run --> State[Persistent node state and assets]
    State --> Run
    Result --> Reuse[Reuse available upstream outputs]
    Reuse --> Run
```

This distinction has concrete consequences:

| Canvas model | Do not assume |
|---|---|
| A graph and its configured connections survive multiple runs. | Every invocation creates a new graph or run identity. |
| A node may write private state when its method executes. | Every method is pure, stateless or reversible. |
| A graph output is a recorded method result. | A graph output is always fresh relative to the latest edit. |
| Upstream values can be reused deliberately. | All dependencies must always recompute. |
| Direct node calls are useful for configuration, inspection and computation. | All operations must be expressed as graph execution. |
| Graphs can themselves be used as computational components. | Subgraphs are just filesystem subdirectories. |

**Persistence is not transactionality.** Do not infer rollback, all-or-nothing execution, concurrency isolation, cancellation semantics or automatic undo from the existence of a graph run. An execution error may occur after a node has performed a side effect. Use the guarantees of the actual node and storage implementations.

For expensive computations and assets, this model is especially important: a node's cache may contain hundreds of megabytes or more. Reusing the existing run and its storage is intentional. Do not copy caches into temporary directories simply to make an interactive computation appear immutable.

## 2. System architecture and ownership

Fragmint Connect is an ergonomic Python interface to existing graph and node infrastructure. It is a proxy and binding layer, not a second execution engine or a rigid catalog of every node class and method.

```mermaid
flowchart TD
    App[Application / agent / UI] --> Connect[Fragmint Connect / V2]
    Connect --> Ops[Graph management and inspection]
    Connect --> Invoke[Dynamic ordinary Invoke]
    Connect --> Run[GraphInvoke]
    Ops --> Dest{Destination}
    Invoke --> Dest
    Run --> Dest
    Dest --> Local[LocalDestination]
    Dest --> HTTP[Authenticated HTTP destination]
    HTTP --> MCP[Canonical Node MCP server]
    Local --> Graph[Registered canonical graph]
    MCP --> Graph
    Local --> Engine[Processing Graph / BaseProcessor]
    MCP --> Engine
    Local --> Node[Node implementation]
    MCP --> Node
    Graph --> Engine
    Engine --> Node
    Engine --> Outputs[Canonical graph output records]
    Node --> Cache[Node-owned cache / assets]
    Outputs --> Graph
```

| Layer | Responsibility |
|---|---|
| Application | Express the user's intent, use public APIs, render returned graph state and node-specific controls. |
| Connect | Bind identities, expose ergonomic operations, select the destination, submit requests and return responses. |
| NodeJobs client infrastructure | Public client data/authentication and service abstractions; existing request and environment standards. |
| Local destination / Node MCP server | Authorized graph selection, graph mutations, component loading, execution integration and canonical persistence. |
| GraphNodeManagement | Shared structural graph operations; no requirement to instantiate a node to edit graph data. |
| Processing Graph / BaseProcessor | Resolve configured method inputs, evaluate the requested graph context and invoke the configured operations. |
| Node class | Interpret its supplied arguments, validate where applicable, perform computation, read/write private state, return values. |

The public NodeJobs `ClientData`, `ClientAuth` and `ClientService` infrastructure underpins the client architecture. Do not recreate its transport, credentials or server selection inside an application-specific connector. Specialized lower-level request interfaces can still exist; they are not the default onboarding path for a normal Connect consumer. **Source verification:** confirm the exact current constructor and ownership relationships for these client objects in the existing NodeJobs and Fragmint guides before publishing a low-level initialization example.

### Core architectural invariants

- Graph management is declarative and class-agnostic. Creating a graph entry does not import its Python class or prove its callable signature.
- Ordinary Invoke remains dynamic: the caller chooses an accessible method and supplies arguments.
- GraphInvoke is additive and graph-aware: the graph supplies the configured method and argument assignments.
- **The graph engine does not enforce how a node handles its port values.** It resolves references and supplies arguments. Node internals are not its concern.
- Do not add a parallel graph database, class/method registry, cache store, traversal engine or consumer-side reference resolver.
- Local and HTTP destinations expose the same graph-level behavioral contract, while their authentication, storage and class loading remain destination-specific.

## 3. Projects, graphs, nodes and identity

A project repository contains registered graphs. Each graph contains node entries. A node is not a graph, and a nested directory is not intrinsically a subgraph.

```mermaid
flowchart TD
    P[Project context and registration] --> Default[Default graph]
    P --> Named[Named graph: My Workflow]
    P --> Child[Named graph: Child]
    Default --> N0[Node]
    Named --> A[Node A]
    Named --> B[Node B]
    Named --> G[GraphExecutionNode]
    Child --> C[Child node C]
    Child --> D[Child node D]
    A --> B
    B --> G
    G -. authorized graph reference .-> Child
```

Use returned graph IDs and node IDs. A graph-specific operation takes an explicit `graph_id`; do not substitute a graph name, a local root path or an export filename for the ID. Use names as human-readable labels, not as assumed globally unique identities. The account, project and destination also matter to identity and access.

### Default versus named graphs

- The existing `create_node_v2(node_type, name=..., fields=...)` convenience journey is retained for Default. It is not the named-graph creation interface.
- `connection.graph_ops.create_graph(name=...)` registers an empty named graph. It does not automatically clone a graph, import a package, add a node or execute anything.
- `connection.graph_ops.create_node(graph_id=..., ...)` creates a node in an explicitly identified graph.
- `list_graphs()` lists the relevant registered graphs. `list_nodes(graph_id=...)` inventories nodes within the selected graph, including nodes without FieldSet configuration or computed output.
- `bind_graph(graph.id)` associates a graph with the connection for graph-bound node method calls. This is distinct from passing an explicit graph ID to graph-management operations. Do not silently fall back to Default when binding a named graph.

`select_graph` has historical lookup/selection semantics that differ by destination. Do not describe it as a universal mutable graph switch that redirects every subsequent operation. Reconcile exact current `select_graph` and `bind_graph` behavior with the existing guide and named-graph tests.

### Storage and authority

The current named graph execution record is selected through the registered graph root and `executions/<graph-name>.json`. That is an implementation detail, not a path that consumers should construct to access graph data. Historical Unity `_save.json` files are editor artifacts and are not the canonical backend execution record.

The server owns authoritative managed storage for HTTP graphs. A local client project directory is not the server's graph filesystem. Exported/downloaded graph packages are copies, not necessarily current live state. Use public graph operations for live read-back and edits. A test fixture may independently inspect managed files to prove integrity; application code should not use that as its integration path.

Existing registration configuration uses `FRAGMINT_ROOT` or its documented default, historically `~/.fragmint`. Confirm current layout and bootstrap behavior in the storage guide before changing it. Do not invent a new hidden registry directory or infer a universal filesystem layout from historical Unity saves.

## 4. Connect to a destination

The preferred Python entry point is `Fragmint.connect_v2(...)`. The following examples assume an existing project context, appropriate credentials and supported classes. They are alternatives, not two connections required for an ordinary application.

### Local

```python
from fragmint import Fragmint

connection = Fragmint.connect_v2(
    root_path=project_root,
    email=email,
    token=token,
    execute_class_map=local_class_map,
)
```

For local execution, `local_class_map` is the existing configured mapping from allowed class names to their Python module files. For example, a MergeList workflow needs its actual MergeList binding from the installed AI Services module; a nested workflow needs the appropriate GraphExecutionNode binding as well. Do not hardcode workstation-specific source paths into portable application examples.

### HTTP

```python
from fragmint import Fragmint

connection = Fragmint.connect_v2(
    host_url,
    root_path=client_project_root,
    email=email,
    token=token,
)
```

Use the actual Node MCP HTTP origin and port, and credentials issued for that destination. Remote execution uses server-authorized installed classes, not Python files uploaded by an arbitrary client. An existing account object or `data_session` may be supplied using the documented alternative constructor parameters; do not combine mutually exclusive initialization alternatives.

### Bootstrap and graph creation

Earlier Connect/V2 documentation establishes that connecting itself does not provision an account or persist Default. For an uninitialized local project, the documented bootstrap is a first `create_node_v2` call. Verify this against current source and retain the existing bootstrap recipe rather than assuming `create_graph` alone initializes every repository.

```python
# Only for a new local project that needs Default initialization:
first = connection.create_node_v2(
    "FieldSet", name="Initial node", fields={}
)

# For an initialized project, local or remote:
ops = connection.graph_ops
graph = ops.create_graph(name="My Workflow")
assert graph.id in {g.id for g in ops.list_graphs()}
```

Use a unique or fresh graph name for repeatable examples; do not assume creation is idempotent or overwrites an existing graph. Follow the documented connection lifecycle when finished. The snippets below assume an open connection and an initialized project; they deliberately do not invent credentials or URLs.

**Source verification before publication:** confirm the bootstrap example, currently accepted name constraints, connection closing interface, exact class-map construction, and complete Connect/V2 import path. The later incoming lifecycle API and explicit-path changes must not be described as accepted solely because they exist in another branch.

## 5. Three independent layers of node state

This is the most important distinction in the programming model. The graph engine is concerned with graph port assignments and graph outputs. A node's private cache is a separate domain.

```mermaid
flowchart LR
    subgraph Graph[Graph-owned state and execution]
        Config[Configured input port\nLiteral or reference] --> Resolve[Resolve input value]
        Resolve --> Call[Call configured method]
        Call --> Return[Returned output slots]
        Return --> Persist[Persist graph output]
    end
    subgraph Private[Node-owned state]
        Cache[Private data, schema, cache and assets]
    end
    Call <-->|Node-defined reads and writes| Cache
    Persist -->|Connected reference| Other[Downstream input port]
```

| State | Where it belongs | What it means |
|---|---|---|
| Configured input port | `dependencies[method][argument]` | Literal value or a reference to another node's output. |
| Resolved input value | Engine execution context | Runtime argument resolved from the configured assignment. It is not necessarily a new stored port assignment. |
| Graph output | `output[method][slot]` | A returned value recorded by graph execution. |
| Published graph output alias | `__outputs[alias]` | A named reference to a source slot in the graph. Not a separate computation or cache. |
| Internal node state | Node-specific cache/assets | Arbitrary private data owned by the implementation; e.g. FieldSet definitions and values. |
| Unsaved application draft | Application UI/session | A proposed edit, not authoritative graph or node state. |

### Canonical graph representation

This excerpt illustrates the actual method-keyed graph data format, omitting registration/settings details. It is for understanding and diagnostics, **not a graph creation recipe or a file to write manually**.

```json
{
  "nd_a": {
    "name": "A",
    "clas": "MergeList",
    "dependencies": {"collect": {"query": ["red", "blue"], "merge": true}},
    "output": {"collect": {"list": ["red", "blue"], "v1": "red"}}
  },
  "nd_b": {
    "name": "B",
    "clas": "MergeList",
    "dependencies": {"collect": {"query": ["__ref", "nd_a", "collect", "list"], "merge": true}},
    "output": {"collect": {"list": ["red", "blue"]}}
  },
  "__outputs": {
    "published": ["__ref", "nd_b", "collect", "list"]
  }
}
```

The example abbreviates method outputs to the slots relevant here. Real results can contain additional slots; `v1` represents an input-derived MergeList result and must not be treated as an alias for the full list.

A connection is represented as `["__ref", source_node_id, method, slot, ...]`. Additional elements can represent a nested access path; preserve the actual path components rather than joining/splitting arbitrary dotted strings. Nested references can occur within data structures. A reference is not a string interpolation instruction and it is not an opaque literal once the engine resolves it.

Before a method has executed, its graph output may not exist at all. A known output whose value is JSON null differs from an unavailable output. Preserve that distinction in inspection and presentation. At runtime an unresolved reference can yield `None` under the existing engine rules.

Node schemas and graph ports are not interchangeable. A FieldSet field definition is a node-owned configuration item; the generic graph representation does not guarantee a universal typed schema for every node or output. Do not manufacture FieldSet definitions in order to render a generic node.

## 6. Graph configuration and inspection

### Public API overview

The following table lists the primary public operations. `ops` abbreviates `connection.graph_ops`. Keyword names in executable examples follow the accepted test excerpts; operations without a recovered complete signature are intentionally described by capability.

| Operation | Purpose |
|---|---|
| `ops.list_graphs()` | Enumerate relevant registered graphs. |
| `ops.create_graph(name=...)` | Register an empty named graph. |
| `ops.list_nodes(graph_id=...)` | Read graph node identities, names and classes. |
| `ops.create_node(graph_id=..., node_type=..., name=..., method=..., arguments=...)` | Create a graph entry with an explicitly configured functional method and initial arguments. |
| `ops.create_node(graph_id=..., node_type=..., name=...)` | Create an incomplete entry without a functional method. |
| `ops.get_node(graph_id=..., node_id=...)` | Inspect a graph entry and its graph-bound context without running the node. |
| `ops.get_graph(graph_id=...)` | Read the canonical graph representation without executing it. |
| `ops.set_port_value(graph_id=..., node_id=..., argument=..., value=...)` | Assign a literal to a configured input port. |
| `ops.connect(graph_id=..., source_id=..., source_slot=..., destination_id=..., argument=...)` | Establish a graph reference between a source output and target input. |
| Disconnect / remove connection | Remove a connection using the existing public graph-management operation. |
| Delete node | Remove a graph node using the existing public operation. |
| `ops.publish_output(graph_id=..., node_id=..., slot=..., alias=...)` | Publish a graph-level alias for a node output. |
| `ops.graph_invoke(graph_id=..., node_id=None, skip_dependencies=False)` | Run the graph or selected root through the existing graph engine. |

**Source verification:** the final API reference must extract the exact disconnection, deletion, method-configuration and any nested-path parameters from `_GraphOps`, plus typed return models and operation errors. Do not invent `delete_node_v2` or an explicit-path convenience signature during this documentation pass. Preserve the existing positional request dispatch for `graph_ops.create_node(request)` alongside the additive keyword graph-specific interface where supported. Existing lower-level graph commands and `execute_graph` are not removed by this guide.

### Incomplete entries and explicit methods

A node may initially have no method configured, represented by `dependencies: {}`. This is useful when constructing a graph interactively.

```python
node = ops.create_node(
    graph_id=graph.id,
    node_type="MergeList",
    name="Unconfigured node",
)
# Establish an explicit method and initial port assignment.
ops.set_port_value(
    graph_id=graph.id, node_id=node.id,
    method="collect", argument="query", value=["red", "blue"],
)
```

The explicit `method=` configuration form was identified in the graph-management research; **verify its final signature against the accepted Stage 2 implementation before publishing this snippet as runnable**. The one-step creation form shown in §8 is directly grounded in passing Stage 3 test reports.

No class-to-method mapping should be inferred from the name of a node class. `FieldSet.set_data`, `MergeList.collect` and `GraphExecutionNode.execute` are choices made by the caller in their graph entries. A graph entry can exist before a class is loadable or a callable can execute. Structural validation and authorization still apply. Missing methods and invalid arguments must be surfaced at the appropriate invocation boundary, not hidden by invented defaults.

The ergonomic graph-management model currently centers on a single configured functional method per node. The lower-level engine can represent more than one method key. Do not describe that interface limitation as an engine-wide restriction. An incomplete or ambiguous method registration must be represented accurately rather than choosing a method arbitrarily.

### Editing and connecting ports

Use `connect` to establish wiring; the backend constructs the appropriate reference. A source output need not have been computed before connecting it. Use `set_port_value` for an intentional literal assignment. Replacing a connected assignment with a literal is a graph edit, not a node-cache save. Do not silently perform it when the user edits private node data.

The graph-level `set_fields` command configures graph method arguments. It is not `FieldSet.set_fields`, which configures that node's private schema. These similarly named operations have different effects and must be documented separately.

### Inspection is not execution

```python
nodes = ops.list_nodes(graph_id=graph.id)
view = ops.get_node(graph_id=graph.id, node_id=node.id)
canonical = ops.get_graph(graph_id=graph.id)
```

A generic inspection view describes graph identity, class, name, configured method, configured arguments, connection sources, available referenced values and actual persisted output slots. It should work for incomplete, unexecuted and non-FieldSet entries. It does not evaluate an upstream node or invoke a component to obtain private data. In the verified generic inspection path, `local_values` can be `None` because no node component is provided. That does not prove a node has no private data. Use its actual public methods to inspect its private state.

Prefer structured inspection for applications. `get_graph` is a public canonical read-back and diagnostic interface, useful for assertions and tools that genuinely need the graph representation. Do not turn it into an excuse to recreate backend reference resolution, write managed files, or maintain an application-side source of truth.

## 7. Ordinary Invoke and GraphInvoke

There are two complementary invocation paradigms, not competing generations of the same interface.

| | Ordinary Invoke | GraphInvoke |
|---|---|---|
| Method selection | Caller selects accessible method dynamically. | Graph entry configures functional method. |
| Input selection | Caller supplies explicit arguments. | Engine resolves graph assignments and references. |
| Graph ancestry | Does not traverse upstream dependencies. | Evaluates required graph context by default. |
| Target | Bound node and selected method. | Whole graph or selected root in identified graph. |
| Private node effects | Whatever the method does. | Whatever the same configured method does. |
| Graph outputs | Do not assume a direct method call publishes a GraphInvoke output. | Returned results are persisted in canonical graph output records. |
| Typical use | Configuration, telemetry, diagnostics, direct computation. | Run a canvas or a connected computational operation. |

Ordinary Invoke is not deprecated, nor is it restricted to the graph-configured method. The connector binds a node and dispatches accessible operations. A specialized binding such as `FieldSet_v2` is a convenience, not a requirement that all nodes implement FieldSet. Do not reach inside the connector to manually reproduce the binding and transport machinery. If a general dynamic invocation example is added, take its exact public call form from the current implementation and tests, rather than inventing a new `invoke` signature.

```mermaid
sequenceDiagram
    participant App
    participant Connect
    participant Backend
    participant Node
    App->>Connect: Ordinary Invoke, method + explicit arguments
    Connect->>Backend: Existing bound-node dispatch
    Backend->>Node: Invoke selected method
    Node-->>Backend: Return / node-owned effects
    Backend-->>App: Result through Connect
```

GraphInvoke instead receives graph identity and optional selected-node identity. There is no need to assemble a method's connected arguments in the client.

```mermaid
sequenceDiagram
    participant App
    participant Connect
    participant Backend as Destination / Node MCP
    participant Engine as BaseProcessor
    participant Node
    participant Graph as Canonical graph
    App->>Connect: graph_invoke(graph_id, node_id?, skip_dependencies?)
    Connect->>Backend: Authorized graph operation
    Backend->>Graph: Read registered execution graph
    Backend->>Engine: Graph + authorized class context
    Engine->>Engine: Resolve configured inputs and required ancestry
    Engine->>Node: Call configured method with resolved arguments
    Node-->>Engine: Returned values; node-owned effects
    Engine-->>Backend: Execution results
    Backend->>Graph: Persist returned method outputs
    Backend-->>App: Whole or selected result via Connect
    App->>Connect: get_graph / get_node for independent read-back
```

### Result shapes

```python
whole = ops.graph_invoke(graph_id=graph.id)
selected = ops.graph_invoke(graph_id=graph.id, node_id=node.id)
```

Whole execution returns the engine's node-ID-keyed result. Selected execution returns the selected node's result (`result[node_id]`), normally method-keyed. The selected result is not an entire graph, a graph ID, a path or a run ID. Evaluated upstream outputs can be persisted even though they are not present in the selected return value. Read them through graph inspection.

`skip_dependencies` is an optional parameter of this same operation; selecting a root is not a third invocation mechanism. Omit it or pass `False` for normal evaluation. See §9 for its precise behavior.

## 8. Quickstart: a connected MergeList graph

MergeList is the reference node for generic graph construction and execution because it is deterministic and does not require FieldSet definitions. Its existing functional operation is `collect(query, merge=False, as_string=False, accumulate=False)`. With the values used here and `merge=True`, a chain of MergeList nodes forwards the flattened list.

The following example follows the accepted paired integration-test pattern. Use the connection initialized in §4 and a fresh graph name. No paid inference is required.

```python
ops = connection.graph_ops
graph = ops.create_graph(name="MergeListDemo")

a = ops.create_node(
    graph_id=graph.id, node_type="MergeList", name="A",
    method="collect", arguments={"query": ["red", "blue"], "merge": True},
)
b = ops.create_node(
    graph_id=graph.id, node_type="MergeList", name="B",
    method="collect", arguments={"query": None, "merge": True},
)
c = ops.create_node(
    graph_id=graph.id, node_type="MergeList", name="C",
    method="collect", arguments={"query": None, "merge": True},
)

ops.connect(
    graph_id=graph.id, source_id=a.id, source_slot="list",
    destination_id=b.id, argument="query",
)
ops.connect(
    graph_id=graph.id, source_id=b.id, source_slot="list",
    destination_id=c.id, argument="query",
)

# A graph can be inspected before any node has executed.
before = ops.get_graph(graph_id=graph.id)
assert before[b.id]["dependencies"]["collect"]["query"] == [
    "__ref", a.id, "collect", "list",
]
assert all("output" not in before[n.id] for n in (a, b, c))

# Run C in graph context, with normal dependency evaluation.
selected = ops.graph_invoke(graph_id=graph.id, node_id=c.id)
assert selected["collect"]["list"] == ["red", "blue"]

# Independently read canonical outputs of all evaluated nodes.
state = ops.get_graph(graph_id=graph.id)
for n in (a, b, c):
    assert state[n.id]["output"]["collect"]["list"] == ["red", "blue"]
assert state[b.id]["dependencies"] == before[b.id]["dependencies"]
assert state[c.id]["dependencies"] == before[c.id]["dependencies"]
```

```mermaid
flowchart LR
    Literal[Literal query: red, blue] --> A["A · collect"]
    A -->|list to query| B["B · collect"]
    B -->|list to query| C["C · collect"]
    C --> Out["Result: red, blue"]
```

The graph's nodes are independent computational instances, and their input assignments and returned output records are distinct. The wires remain connected after execution. No application-level reference resolution, FieldSet schema or cache manipulation is needed.

## 9. Dependency evaluation, persistence and freshness

### What skipping dependencies means

```mermaid
flowchart TD
    Start[Run selected root] --> Skip{skip_dependencies?}
    Skip -->|False| Eval[Evaluate required upstream context under engine rules]
    Skip -->|True| Existing[Use available persisted upstream output]
    Existing --> Found{Referenced output available?}
    Found -->|Yes| Value[Resolve existing value]
    Found -->|No| Null[Resolve to None]
    Eval --> Invoke[Invoke selected configured method]
    Value --> Invoke
    Null --> Invoke
    Invoke --> Persist[Persist returned graph output]
```

| Selected-root execution mode | Required upstream evaluation | Port resolution | Target execution |
|---|---|---|---|
| `skip_dependencies=False` | Normal engine dependency evaluation. | From execution context and existing engine semantics. | Yes. |
| `skip_dependencies=True`, prior output available | Skipped ancestors are not rerun. | From available prior output. | Yes. |
| `skip_dependencies=True`, prior output unavailable | Skipped ancestors are not rerun. | Missing source/path resolves to `None`. | Yes. |

Skipping dependencies does not disable reference resolution, remove a connection, convert GraphInvoke to Invoke, or request that the selected target be skipped. It does not guarantee that a target accepts a `None` argument. That is a property of the node method. MergeList's tested missing-query behavior includes `[None]`; other classes may return an error or interpret null differently.

### Reuse is not a stale-cache bug

Continue the A→B→C example after the initial execution:

```python
ops.set_port_value(
    graph_id=graph.id, node_id=a.id,
    argument="query", value=["green"],
)
changed = ops.get_graph(graph_id=graph.id)
assert changed[a.id]["dependencies"]["collect"]["query"] == ["green"]

# Deliberately reuse B's previous output. A's new input is not evaluated.
skipped = ops.graph_invoke(
    graph_id=graph.id, node_id=c.id, skip_dependencies=True,
)
assert skipped["collect"]["list"] == ["red", "blue"]
reused = ops.get_graph(graph_id=graph.id)
for n in (a, b):
    assert reused[n.id]["output"] == state[n.id]["output"]

# Now use normal dependency evaluation.
fresh = ops.graph_invoke(graph_id=graph.id, node_id=c.id)
assert fresh["collect"]["list"] == ["green"]
assert fresh["collect"]["v1"] == "green"
selected_state = ops.get_graph(graph_id=graph.id)

# Whole-graph execution under equivalent context gives equivalent outputs.
whole = ops.graph_invoke(graph_id=graph.id)
whole_state = ops.get_graph(graph_id=graph.id)
for n in (a, b, c):
    expected = selected_state[n.id]["output"]["collect"]
    assert expected["list"] == ["green"]
    assert whole[n.id]["collect"] == expected
    assert whole_state[n.id]["output"]["collect"] == expected
    assert whole_state[n.id]["dependencies"] == changed[n.id]["dependencies"]
```

| Step | A configured query | A graph output | B graph output | C graph output |
|---|---|---|---|---|
| Before any run | red, blue | Unavailable | Unavailable | Unavailable |
| Initial normal run | red, blue | red, blue | red, blue | red, blue |
| Edit A only | green | Prior red, blue | Prior red, blue | Prior red, blue |
| Run C, skip dependencies | green | Prior red, blue | Prior red, blue | red, blue |
| Run C normally | green | green | green | green |

These are the verified behavior patterns from the deterministic MergeList integration cases. Do not extrapolate them into a universal promise of forced recomputation, automatic cache invalidation or freshness for every node implementation. A node may use its own memoization or state. Normal engine evaluation must produce the appropriate result under its existing rules; execution of every possible ancestor is not an independent requirement.

### Persistence implementation boundary

GraphInvoke uses an execution-only graph representation with an appropriately resolved node data-session root, rather than changing the process working directory for the outer execution path. This is not a second execution run or a clone of its caches. The current registered graph and original dependencies remain authoritative. Evaluated method results are written back to the existing output representation, while skipped nodes' existing outputs are retained. Empty synthetic records for skipped nodes should not be mistaken for computed output.

For diagnostics, independent read-back is stronger evidence than the immediate response alone. If a test needs proof that a skipped node did not rerun, use observable execution evidence (the accepted MergeList test used its existing cache-state marker), not just an equal output value. Private cache filenames and locations are not an application API.

## 10. Published outputs and nested graphs

### Publish a graph-level output

A published output is a named alias for an actual node output, represented in the existing graph-level `__outputs` map. It is not a node, a separate cache, a copied value, or a declaration that the source has already executed.

```python
published = ops.publish_output(
    graph_id=graph.id,
    node_id=c.id,
    slot="list",
    alias="published",
)
assert published["reference"] == ["__ref", c.id, "collect", "list"]
assert ops.get_graph(graph_id=graph.id)["__outputs"]["published"] == published["reference"]
```

The operation requires an existing source entry, a usable configured method, a nonempty slot and alias, and a noncolliding alias. It need not infer or validate a universal output schema before the source executes. The operation creates the `__outputs` map if absent. Do not assume that publication overwrites an existing alias; the accepted implementation rejects an existing alias. Verify and document any rename, remove or replace capability separately if one exists.

### GraphExecutionNode is a node, not the graph engine

`nodejobs.dependencies.graph_executor.GraphExecutionNode` is a particular computational class whose configured functional operation can be `execute`. It runs a child graph and exposes its results to a containing graph. It is not synonymous with GraphInvoke. GraphInvoke can run a graph containing only ordinary computational nodes; it does not require a GraphExecutionNode.

```mermaid
flowchart LR
    subgraph Parent[Parent graph]
        S[Source: MergeList] -->|v1 to values| N[GraphExecutionNode: execute]
        N -->|published to query| T[Sink: MergeList]
    end
    subgraph Child[Child graph]
        I[External input assignment] --> A[Child A: collect]
        A -->|list to query| B[Child B: collect]
        B --> P[Published alias]
    end
    N -. graph reference and values .-> I
    P -. Child result .-> N
```

The child has its own identity and executable specification. A parent node refers to that graph using the existing `execute(graph=..., values=..., overwrite=...)` contract. The `values` mapping supplies child input assignments. The published aliases belong to the child specification itself. The resulting nested method output can include internal child results as well as published output values.

### Create and run a real nested graph

This example follows the accepted Stage 3B integration pattern. It deliberately separates one unresolved portability detail: the authorized child graph reference. Supply `child_reference` through the destination's supported reference convention, as described immediately below. The final documentation editor should replace that setup placeholder with the exact supported public recipe for each destination, or clearly retain it as a required application input if there is not yet a destination-independent public helper.

```python
ops = connection.graph_ops
child = ops.create_graph(name="NestedChild")
child_a = ops.create_node(
    graph_id=child.id, node_type="MergeList", name="ChildA",
    method="collect", arguments={"query": None, "merge": True},
)
child_b = ops.create_node(
    graph_id=child.id, node_type="MergeList", name="ChildB",
    method="collect", arguments={"query": None, "merge": True},
)
ops.connect(
    graph_id=child.id, source_id=child_a.id, source_slot="list",
    destination_id=child_b.id, argument="query",
)
ops.publish_output(
    graph_id=child.id, node_id=child_b.id, slot="list", alias="published",
)

# Required setup: obtain an authorized child_reference for this destination.
# See the graph-reference boundary below. Do not invent a local server path.

parent = ops.create_graph(name="NestedParent")
child_values = {f"{child_a.id}.collect.query": ["red", "blue"]}
source = ops.create_node(
    graph_id=parent.id, node_type="MergeList", name="ParentSource",
    method="collect", arguments={"query": [child_values], "merge": True},
)
nested = ops.create_node(
    graph_id=parent.id, node_type="GraphExecutionNode", name="Nested",
    method="execute", arguments={
        "graph": child_reference, "values": None, "overwrite": True,
    },
)
sink = ops.create_node(
    graph_id=parent.id, node_type="MergeList", name="ParentSink",
    method="collect", arguments={"query": None, "merge": True},
)
ops.connect(
    graph_id=parent.id, source_id=source.id, source_slot="v1",
    destination_id=nested.id, argument="values",
)
ops.connect(
    graph_id=parent.id, source_id=nested.id, source_slot="published",
    destination_id=sink.id, argument="query",
)
before = ops.get_graph(graph_id=parent.id)
result = ops.graph_invoke(graph_id=parent.id, node_id=sink.id)
assert result["collect"]["list"] == ["red", "blue"]

persisted = ops.get_graph(graph_id=parent.id)
nested_output = persisted[nested.id]["output"]["execute"]
assert nested_output[child_a.id]["collect"]["list"] == ["red", "blue"]
assert nested_output[child_b.id]["collect"]["list"] == ["red", "blue"]
assert nested_output["published"] == ["red", "blue"]
assert persisted[sink.id]["output"]["collect"]["list"] == ["red", "blue"]
for n in (source, nested, sink):
    assert persisted[n.id]["dependencies"] == before[n.id]["dependencies"]
```

**Graph-reference boundary.** The passing integration test used an actual registered child graph file path locally, resolved by a fixture helper, and the registered HTTP reference `f"<gid-{child.id}->/executions/{child.name}.json"` remotely. An absolute server-managed path supplied from the HTTP client was rejected by path authorization. Do not bypass that protection. Do not elevate the test helper `_graph_file` into a supported consumer API. The current examples establish nested execution, not a new portable graph-reference construction API. The editor must check how an application should obtain the local authorized reference without reading/writing managed files directly, and document that limitation if needed.

**Why publish on the child?** A literal mapping passed through the parent containing a child's `__ref` can be interpreted by the parent engine before GraphExecutionNode receives it. The original attempted `outputs_map` inside the parent source resolved a child reference to `None`. Configuring canonical `__outputs` on the child graph avoids this ambiguity and leaves the parent passing actual input assignments, not unprotected references meant for another engine context.

The assertions above check the child results returned through the parent node and persisted in the parent graph. They do not establish that child input overrides permanently rewrite the child's canonical graph specification or that the child has a distinct new execution run. Avoid promising either.

### Authorized class resolution across nested graphs

The outer execution loader resolves classes required by the parent. A child may contain classes that do not appear anywhere in the parent. GraphExecutionNode resolves its child bindings when it loads the actual child graph. Its instance-scoped context and optional missing-class callback connect it to the existing authorized destination loader. Existing built-in lookup behavior is retained; a missing configured child binding can be resolved through the callback.

```mermaid
sequenceDiagram
    participant D as Destination
    participant P as Parent BaseProcessor
    participant N as GraphExecutionNode
    participant L as Existing authorized loader
    participant C as Child BaseProcessor
    D->>P: Instantiate with parent class bindings
    D->>N: Supply instance context and resolver
    P->>N: execute(graph, values, ...)
    N->>N: Load actual child and inspect needed classes
    alt Missing binding not supplied by existing lookup
        N->>L: Resolve child class name
        L-->>N: Authorized class or failure
    end
    N->>C: Process child with resolved bindings
    C-->>N: Child results
    N-->>P: Results and published aliases
```

Do not eagerly import the entire configured class map, dynamically create subclasses to hold global class context, or pre-scan `execute.graph` in generic GraphInvoke. The generic engine should not know which functional argument happens to hold a child graph. The accepted implementation extends the existing child class resolver; it does not add a new class registry or loader. Its local/HTTP child-only MergeList test used FieldSet source and sink nodes in the parent, proving that MergeList could be resolved even when absent from the loaded parent context. Multi-level nesting, arbitrary dynamic graph references, and authorization beyond the tested scope must not be advertised as newly verified guarantees without evidence.

## 11. FieldSet: node-local configuration and setter semantics

The canonical class is `nodejobs.dependencies.field_set.FieldSet`. The historical AI Services FieldSet location is not a second canonical implementation. Generic graph management does not require FieldSet inheritance or the presence of its methods.

FieldSet exposes two distinct private-state domains:

| Methods | Responsibility |
|---|---|
| `get_fields` / `set_fields` | Read and configure field definitions and schema. |
| `get_data` / `set_data` | Read and write actual node-local values. |

For a bound node, the existing public Connect wrapper exposes these calls through ordinary Invoke. In the tested V2 wrapper, arguments are passed as a mapping, e.g. `bound.set_data({"value": "Bob"})` rather than treating the wrapper as the Python method itself.

### Example: configure a connected FieldSet

```python
ops = connection.graph_ops
graph = ops.create_graph(name="FieldSetSetterDemo")
source = ops.create_node(
    graph_id=graph.id, node_type="FieldSet", name="Source",
    method="set_data", arguments={"value": "Alice"},
)
target = ops.create_node(
    graph_id=graph.id, node_type="FieldSet", name="Target",
    method="set_data", arguments={"value": None},
)
ops.connect(
    graph_id=graph.id, source_id=source.id, source_slot="value",
    destination_id=target.id, argument="value",
)

# Bind explicitly for ordinary Invoke on this named graph.
connection.bind_graph(graph.id)
bound = connection.FieldSet_v2(target.id)
fields = bound.set_fields({"query": {"value": {"type": "str"}}})
assert fields["value"]["type"] == "str"
assert bound.set_data({"value": "Bob"})["value"] == "Bob"
assert bound.get_data({})["value"] == "Bob"

before = ops.get_graph(graph_id=graph.id)
ref = ["__ref", source.id, "set_data", "value"]
assert before[target.id]["dependencies"]["set_data"]["value"] == ref

# Execute the configured set_data method with the resolved graph argument.
result = ops.graph_invoke(graph_id=graph.id, node_id=target.id)
assert result["set_data"]["value"] == "Alice"
assert bound.get_data({})["value"] == "Alice"
state = ops.get_graph(graph_id=graph.id)
assert state[target.id]["output"]["set_data"]["value"] == "Alice"
assert state[target.id]["dependencies"]["set_data"]["value"] == ref
assert state[target.id]["settings"]["cache_path"] == before[target.id]["settings"]["cache_path"]
```

```mermaid
flowchart LR
    subgraph Engine[Graph engine]
        A[Source graph output: Alice] -->|Resolve reference| B[Target resolved port: Alice]
        B --> M[Call set_data with Alice]
        M --> R[Target graph output: Alice]
    end
    subgraph Node[Target FieldSet private state]
        Old[Previous cache: Bob] --> New[Updated cache: Alice]
    end
    M -->|Validate and write| New
```

The distinction is essential: `set_data(value="Alice")` must validate and save the supplied value, regardless of whether its caller is BaseProcessor or ordinary Invoke. A previous cache value of `"Bob"` is **not an override** of the supplied argument. The graph engine should never inspect the FieldSet cache to decide how to invoke this method.

### Port, output and cache state over time

| Step | A configured input | B configured input | B resolved port argument | B graph output | B private value |
|---|---|---|---|---|---|
| Create/connect | Alice | Reference to A | Not evaluated | Unavailable | Absent or initial |
| Save Bob directly | Alice | Same reference | Not evaluated | Unavailable | Bob |
| Execute graph normally | Alice | Same reference | Alice | Alice | Alice |
| Save Bob directly again | Alice | Same reference | No graph execution | Prior Alice | Bob |
| Change A to Charlie | Charlie | Same reference | Not evaluated | Prior Alice | Bob |
| Execute graph normally | Charlie | Same reference | Charlie | Charlie | Charlie |

The table describes the approved setter contract and intended repeated-run behavior; the focused corrected Stage 3C test directly verified replacement of `Bob` with `Alice` or `None`, not every row as a single newly executed scenario. It is legal for private state and a previously recorded graph output to disagree after a direct state change. They are different domains, and both can be valid observations.

For a fresh equivalent graph with no source output, executing B with `skip_dependencies=True` resolves its input to `None`. The tested string field accepted that value and B's prior `Bob` became `None` in both its graph result and local cache. Do not assume that every schema or node method accepts null.

False, zero, empty strings and empty lists are ordinary values, subject to the node's own schema. Do not introduce implicit truthiness-based override or fallback semantics. Any node may implement its own behavior if its functional contract requires it, but that behavior belongs to the node itself.

### Save Fields versus Save Graph Inputs versus Run

- **Save Fields:** call the node's actual public schema and data operations through ordinary Invoke. Do not change graph wiring or publish new graph results. Schema and data saves are separate operations; do not claim a combined transaction unless one is actually implemented.
- **Save Graph Inputs:** edit the graph's configured method arguments through graph management. A connected port is a reference, not a text field containing its latest upstream value.
- **Run:** execute the configured graph operation through GraphInvoke. This can have legitimate persistent node-state effects, including replacing a value saved earlier by Save Fields.

Do not reintroduce the withdrawn null-only local-value precedence specification, the rejected `enable_graph_input_precedence` hook, cache-copying workarounds or reference rewriting. The failed precedence test was corrected to match the intended setter semantics, and the corrected four-case test passed without a FieldSet production change.

## 12. Designing and integrating new node types

A computational node exposes accessible operations that consume arguments and return values. Those operations can be composed in a graph by configuring their method names and assigning literal or connected inputs. Node classes may expose additional operations for configuration and telemetry, or maintain persistent state; none of that is mandatory for a generic graph entry.

A useful conceptual node interface is:

```python
# Illustrative contract only; not a claim that this bare class implements
# the existing node lifecycle or can be registered without adaptation.
class ExampleTransform:
    def transform(self, text, uppercase=False):
        value = text.upper() if uppercase else text
        return {"result": value}
```

A graph consumer would configure `method="transform"`, graph arguments `text` and `uppercase`, and connect the output slot `result` to another node. The class must be installed and mapped through the existing authorized component-loading conventions. The exact constructor, settings, lifecycle and caching interface for authoring executable nodes must come from the existing node developer guide and a real installed class, not this pseudocode.

### Guidance for node authors

- Document functional method names, accepted input arguments, return slots, validation behavior and stateful side effects.
- Use existing NodeJobs and node implementation standards for lifecycle, types, data sessions, caches and assets. Python request models use the existing `BaseData` conventions (including `nodejobs/clients/BaseDataDeveloperGuide.md`); do not create ad hoc transport schemas or duplicate typed models.
- Define cache behavior at the node boundary. Explicitly describe any input-dependent reuse or invalidation. Do not depend on generic execution to interpret private cache values.
- Use the supported public node methods for node-specific configuration. Do not require a graph editor to know the internal cache file layout.
- Only expose methods allowed by the destination's authorization policy; dynamic dispatch is not unrestricted execution of arbitrary code.

### Guidance for connector consumers

Reach through the public binding interface to the node ecosystem as intended; arbitrary accessible methods and dynamically configured graph functions are part of the design. Do not reach inside Connect to recreate its graph registry, transport, authentication, node discovery or path handling. Distinguish legitimate low-level graph diagnostics from circumventing the connector's responsibilities.

For deterministic examples, prefer MergeList. For graph composition, use a real GraphExecutionNode child. For schema/data configuration, use FieldSet. Replicate and paid model inference are separate capabilities; adding general graph support does not imply that all existing node classes have received new UI, metadata or configuration interfaces.

## 13. Application and web UI integration

**Status:** This section describes the agreed Stage 4 design and acceptance target. The new generic web implementation is not verified complete by the Stage 3 backend regression. Existing standalone FieldSet work is a separate accepted baseline to preserve.

Applications should render the graph's actual configured operation, input assignments and available output values, without assuming that every node has a private FieldSet schema. Generic graph controls and node-specific configuration should be separate capabilities of the same shared components.

```mermaid
flowchart TD
    UI[Shared node card / editor] --> GI[Graph Inputs]
    UI --> GO[Graph Outputs]
    UI --> RUN[Run configured method]
    UI --> Optional[Optional node-specific controls]
    GI --> Literal[Edit literal assignments]
    GI --> Connected[Show connection and available value]
    Literal --> Manage[Public graph management]
    Connected --> Manage
    GO --> Inspect[Public inspection / read-back]
    RUN --> GraphRun[GraphInvoke with optional dependency skip]
    Optional --> FS[FieldSet definitions and local data]
    FS --> Direct[Ordinary Invoke]
    GraphRun --> Inspect
    Direct --> Private[Node-specific read-back]
```

### Required presentation behavior

| UI concern | Intended behavior |
|---|---|
| Configured method | Display the actual graph-configured method. Do not infer one from the class. |
| Literal input | Edit and save through graph-management operations. |
| Connected input | Show the source node, method and slot, and the currently available value; read-only until an explicit wiring/assignment edit. |
| Missing output | Clearly show unavailable/uncomputed, distinct from an actual null value. |
| Graph output | Display authoritative persisted results separately from graph inputs and local data. |
| Run control | Execute GraphInvoke on the selected node/root, with the existing `skip_dependencies` option. |
| Optional private state | Expose actual supported node methods; FieldSet configuration is not the generic schema. |
| Drafts | Retain independent unsaved edits across unrelated refreshes and node actions. Never present drafts as persisted output. |
| Errors | Report real backend failures; do not synthesize successful or stale results. |

The frontend should use existing shared `NodeFieldEditor`/Shadboard component architecture, compact node-grid presentation and genuine shared controls, rather than introduce parallel MergeList-only rendering or a second graph grid. Where callable metadata is available and appropriate, use it; otherwise use an existing generic typed value editor. Do not manufacture metadata merely to make the generic form look like a FieldSet form.

### Interaction sequence

```mermaid
sequenceDiagram
    participant U as User
    participant UI as Shared editor
    participant F as Backend / Connect
    U->>UI: Open node
    UI->>F: Read graph inspection
    F-->>UI: Configured ports, provenance and outputs
    U->>UI: Edit literal input
    UI->>F: Save graph assignment
    F-->>UI: Authoritative edit result
    U->>UI: Run selected root, evaluate or skip ancestry
    UI->>F: GraphInvoke
    F-->>UI: Result
    UI->>F: Read affected graph outputs and context
    F-->>UI: Persisted values
    Note over UI: Preserve unrelated unsaved drafts
```

For FieldSet, Save Fields follows a separate direct-call sequence. It does not implicitly run a graph, and it can change private values without changing graph outputs. A later Run may mutate the same private state; re-read it where appropriate, without silently replacing unrelated drafts.

### Stage 4 implementation and acceptance order

1. Standalone generic MergeList node: actual graph arguments, Run, authoritative outputs, no FieldSet assumptions.
2. Connected MergeList grid: A→B→C, connection provenance, missing outputs, changed-input execution and deliberate prior-output reuse, compact shared controls and independent drafts.
3. GraphExecutionNode: same components rendering actual nested input/output behavior, published child values and persisted parent results.
4. Optional FieldSet configuration: definitions and private data, Save Fields through ordinary Invoke, separate graph arguments, valid setter behavior and preserved connections; maintain accepted standalone example.
5. Real Playwright acceptance against the actual backend, including reload/read-back and applicable creation, deletion, connection and disconnection interactions. Preserve existing UI regressions and demonstrate that unsaved values are not confused with graph outputs.

No named-run management UI, Replicate-specific redesign, new schema service or new execution API is part of this design unless approved separately.

## 14. Authorization, errors and operational boundaries

The local and HTTP paths are equivalent in the tested graph behavior, not identical in all security and storage details.

- Use graph identities registered to the intended project/account and actual destination. An email used for a local owner check is not remote authentication.
- Keep the existing authorized path preprocessing, graph selection, cache-root containment and per-operation permissions. `publish_output` is a graph mutation, not an unprotected read.
- Local execution uses the configured class map; HTTP execution uses the server's existing allowed class-loading and authentication machinery. A node type string does not itself grant permission to load arbitrary Python code.
- Class existence and callable validity are resolved at execution, not at graph construction. Structural operations still validate identity, method/assignment shape and authorization.
- Use the existing registered graph-reference convention for remote child references. Do not send an absolute server filesystem path or disable validation to make a test pass.
- Preserve the real error payload and context. Do not report success if a node returns an error, an expected slot is absent, or canonical read-back fails. Error transport and exceptions depend on the operation; the final reference should describe the actual supported error model.

Graph execution has not been specified here as a concurrency-control or transaction API. Use deployment-level controls and the actual component's guarantees for concurrent writes and side effects. Do not promise an isolation model not established by the code and tests.

## 15. Testing and troubleshooting

### Verification model

Test the same public interface and behavioral assertions on real local and HTTP destinations. A mock implementation of reference resolution does not establish destination parity. The accepted pattern uses the shared `graph_connection` fixture and real repository-integrity checks. Destination-specific fixture setup (such as authorized graph references) is appropriate; separate application behavior for each destination is not the intended contract.

| Verified scope | Reported evidence |
|---|---|
| Stage 2 graph management / existing Invoke | 71/71 regression cases at that milestone. |
| Stage 3A generic MergeList graph execution | 12/12 focused cases; whole/selected, normal/skipped, missing/available prior outputs, changed inputs, canonical output read-back and equivalence. |
| Stage 3B nested execution | 2/2 context propagation cases, plus 2/2 child-only MergeList binding cases. |
| Stage 3C FieldSet setter semantics | 4/4 corrected cases; prior Bob replaced by supplied Alice or None with exact types, cache and graph output read-back. |
| Full Stage 3 Connect suite | 101 collected; 97 non-paid passed, 4 paid passed, no failures or skips across complementary runs. |

These focused counts overlap with the full suite; do not add them to the 101 total. The results are reported historical acceptance evidence, not a new run executed while writing this guide. Post-merge status must be taken from the later actual regression report, not inferred from this table.

### Regression commands

The following commands reproduce the reported complementary selection in the existing Fragmint Python test environment. Use the repository's documented virtual environment and dotenv setup, with AI Services on the Python path where required by the test host. Verify current command-line paths and credentials before executing. The second command incurs paid inference and should only be run with explicit authorization.

```bash
python -m pytest -q tests \
  -k 'not test_both_destinations_replicate_node_generates_image and not test_class_based_fieldset_python_and_image and not test_manual_graph_creation_and_execution' \
  --disable-warnings --tb=short
```

```bash
# Paid-inference complement; authorize separately.
python -m pytest -q tests \
  -k 'test_both_destinations_replicate_node_generates_image or test_class_based_fieldset_python_and_image or test_manual_graph_creation_and_execution' \
  --disable-warnings --tb=short
```

The historical run used `PYTHONPATH=/home/justin/projects/ai_services`, the shared venv and the project dotenv. That is a workstation setup, not a portable installation command. Avoid embedding a particular developer's home directory in public tutorials.

### Troubleshooting by state boundary

| Symptom | First check |
|---|---|
| Node exists but has no executable method | Inspect its configured dependency method; incomplete creation is permitted. |
| Connected input shows no value | Check whether the source has a persisted output for the specified method/slot/path. Inspection does not execute the source. |
| Selected node uses a previous value | Check `skip_dependencies`, configured assignment, prior source output and the node's own cache semantics. |
| Newly edited literal does not appear in output | Distinguish an unsaved draft, persisted input edit, old recorded output and a new normal execution. |
| `local_values` is `None` in generic inspection | Query the component's actual node-specific API. Generic inspection may deliberately not instantiate it. |
| FieldSet writes over a previous cached value | This is expected for valid supplied `set_data` arguments, not a graph defect. |
| Result lacks an expected slot | Inspect the actual result/error and callable contract before assuming output persistence or reference resolution failed. |
| Named graph method call targets Default | Check graph binding and graph/node identity; do not compensate by supplying a private cache path. |
| Child class binding missing | Verify installed class/authorized map and nested resolution path. Do not import every configured class or bypass authorization. |
| HTTP child graph path rejected | Use an authorized registered graph reference, not an absolute server path. |
| Child publication resolves to null prematurely | Check whether a child reference was embedded in parent-resolved literal arguments instead of declared on the child graph. |

For a failure, separate the first failing assertion from unexecuted later assertions. Inspect the actual supplied argument and returned payload before modifying core classes. A failing test can express an incorrect contract. The withdrawn FieldSet precedence case is an example of why graph ports, graph outputs and private node state must remain distinct.

## 16. Compatibility and future execution runs

### Existing interfaces remain available

GraphInvoke is additive. Preserve the established dynamic ordinary Invoke interface, existing `execute_graph` operations, low-level typed requests, and original Default-node creation journey. They can have different invocation/result/caching contracts; do not silently replace their behavior or call them aliases of GraphInvoke without checking the implementation.

Existing source history includes graph-package export/download/import and lower-level graph execution. Those operations remain useful for their own purposes, but package download is not required for ordinary live graph inspection. Do not present earlier statements that local `get_graph` or named-graph node creation are unavailable as current facts: those capabilities were added and verified in this work.

### Fresh independently named runs — future capability, not a current API

The current GraphInvoke operates on an existing persistent execution graph. A future facility could create a fresh, independently identified run from an existing graph's executable specification. It would retain node definitions/classes, configured functional methods, graph defaults, connections and published input/output specifications. It would not copy previous computed graph outputs, cached results or generated media. It would have its own initially uncomputed cache namespace and explicit or generated run identity.

```mermaid
flowchart LR
    Existing[Existing executable graph] --> Copy[Copy executable specification only]
    Existing -. do not copy .-> Old[Prior outputs and node caches]
    Copy --> New[New run identity]
    New --> Empty[Initially uncomputed state]
    Empty --> Engine[Existing graph execution machinery]
```

This is a design direction, not an implemented create-run method, path layout or UI. Handling of node-local configuration and externally referenced assets in a fresh run requires its own specification. Do not promise a new named run, automatic clone, transaction, or cache isolation from a normal GraphInvoke call.

## 17. Repository documentation integration and source map

The following is an editorial integration plan. The actual repository documentation structure takes precedence; avoid duplicating or deleting useful guides. Prefer a focused new guide or a coherent addition linked from the canonical Python Connect guide, with surgical corrections to existing outdated guidance. Maintain earlier CLI/static, typed request, graph storage, and architecture references as appropriate.

| Existing document / source | Integration purpose |
|---|---|
| `fragmint/docs/python/client.md` | Canonical Connect/V2 entry point; link to this graph development guide and update operation descriptions and examples. |
| `fragmint/docs/python/graph_connection_guide.md` | Reconcile graph/project identity, registration, authority, export versus live storage, and graph-file terminology. Verify actual current path. |
| `fragmint/docs/development.md` | Describe local/HTTP test parity and regression commands with portable setup instructions. |
| `fragmint/python/src/fragmint/client/client.py` | Public connector, `_GraphOps` methods, binding and retained dynamic dispatch. |
| `fragmint/python/src/fragmint/client/destinations.py` | Local destination graph operations, class loading, graph execution and persistence. |
| `fragmint/python/src/fragmint/client/models.py` | Typed client models and structured inspection; use current source for exact names. |
| `fragmint/python/src/fragmint/client/registries.py` | Local graph identity and registration; do not reproduce this logic in consumer examples. |
| `ai_services/ai_services/graph_node_management.py` | Shared graph entry inspection, structural mutation, connection and publication logic. |
| `ai_services/ai_services/node_mcp.py` | Authenticated graph-op routes, graph selection, class authorization and HTTP execution. |
| `ai_services/ai_services/nodes/merge_list.py` | Generic reference node and real `collect` input/output contract. |
| `nodejobs/nodejobs/dependencies/field_set.py` | Canonical FieldSet definitions/data and validation behavior. |
| `nodejobs/nodejobs/dependencies/graph_executor.py` | GraphExecutionNode child graph resolution, input mapping, output aliases and nested class context. |
| `processing_graph/processing_graph/BaseProcessor.py` | Graph execution, selected roots and dependency evaluation. |
| `processing_graph/processing_graph/ProcessingNode.py` | Reference resolution, method invocation and nested path handling. |
| `fragmint/python/tests/test_ergonomic_usage.py` | Source of the primary executable graph examples and accepted paired integration assertions. |
| `fragmint/python/tests/node_mcp_test_host.py` | Actual HTTP test configuration, authorized operations and classes; fixture setup is not a public API. |
| Existing client, security, graph execution and repository tests | Preserve previous contracts, check exact current setup and identify existing reusable example scaffolds. |
| `nodejobs/clients/BaseDataDeveloperGuide.md` | Existing typed request/model and environment-mapping standards. |

### Final documentation verification checklist

- Confirm exact signatures for all public operations and typed model fields, especially method-less creation/configuration, inspection output/provenance, disconnection, deletion, named graph binding, publication errors and direct dynamic invocation.
- Confirm connection initialization, local class-map setup, remote authorized classes, client lifecycle and graph-reference recipes; make examples portable and do not expose test-only helpers as public APIs.
- Use actual existing supported APIs in runnable examples. Independently run deterministic examples or map each one to the actual passing integration cases. Clearly mark examples that have not been run or are illustrative only.
- Check all Mermaid blocks in the repository's actual documentation renderer and use working relative links.
- Remove obsolete statements that graph management requires FieldSet, ordinary Invoke has been replaced, all runs are transactional, or FieldSet cached values override supplied `set_data` arguments. Preserve historical records if needed, but not as competing instructions.
- Distinguish current backend acceptance from unfinished Stage 4 UI and future independently named runs. Do not claim post-integration test results until available.
- Keep the user-facing guide as a guide, not a chronological transcript of failed proposals. Retain the important lessons as contracts and examples.
- No implementation changes are implied by this documentation work. Missing public capabilities or inconsistencies discovered in source verification should be recorded explicitly for separate review.

---

**Summary:** Configure graphs through graph management. Inspect persisted graph state without executing it. Use ordinary Invoke when calling a specific operation with explicit arguments, and GraphInvoke when executing a graph-configured operation with resolved ports. Treat graph outputs and private node state as independent. Compose child graphs with the existing GraphExecutionNode and published-output mechanism. Let nodes own their own behavior. Preserve the interactive computational canvas and its persistent state rather than turning it into an unrelated transactional execution system.
