# Fragmint — Repository Design Specification

For the draft Connect/V2 graph development outline, see [Graph development and execution](python/graph-development-outline.md).

## 1. Design intention

Fragmint is a logical, hierarchical graph filesystem with a dynamically bound execution interface.

Its purpose is to harmonize the user's ordinary filesystem organization with a structured, executable graph representation, without requiring the user to understand or manage the underlying storage architecture.

The client experience is conceptually similar to Git:

- The user controls their working directory.
- Fragmint maintains a managed internal representation.
- The user's directory structure remains meaningful.
- Internal database organization does not dictate how the user organizes their files.
- Repository housekeeping is the responsibility of the engine.

## 2. The user-managed filesystem

A user may organize their graphs, nodes, assets and ordinary files however they choose.

The following directory mapping is **conceptual design**, not automatic
Connect/V2 registration: naming a directory `GraphOne` does not create a
graph. Use `connection.graph_ops.create_graph(name=...)` for an explicit
empty graph; see [the current Python guide](python/client.md).

For example:

```text
Projects/
├── documents/
├── images/
├── Gallery/
│   ├── image1.png
│   └── image2.png
├── GraphOne/
│   ├── NodeA/
│   └── NodeB/
└── .fragmint-client/
```

In this example:

- `Projects/` establishes the project context.
- `Gallery/` represents a node within the default graph.
- `GraphOne/` is a separately registered graph.
- `NodeA/` and `NodeB/` represent nodes within that graph.
- `.fragmint-client/` contains the managed internal representation.
- Other directories and files may exist without being registered as graph resources.

The user's physical directory organization is their own.

Fragmint must not require the user to arrange their working directories according to its internal graph database format.

## 3. The logical graph representation

The filesystem above may be represented logically as:

```mermaid
flowchart TD
    P["Project repository"]
    P --> D["Default graph"]
    P --> G["GraphOne — separate graph identity"]
    D --> A["Gallery node"]
    G --> B["NodeA"]
    G --> C["NodeB"]
```

Each graph has its own managed identity.

Each node belongs to a graph and has an appropriate resource identity.

The default graph provides a conventional context for resources that do not belong to a separately selected graph.

Graphs and nodes may participate in recursive hierarchies. A node may itself contain or represent another graph.

The logical graph structure does not require the user's directory names to match internally generated graph or node identifiers.

## 4. The managed repository

The hidden client repository maintains the information necessary to represent, resolve and execute registered resources.

Conceptually:

```text
.fragmint-client/
├── Graph indexes and registration metadata
├── Graph representations
│   ├── <default-graph-id>/
│   │   ├── Graph schema
│   │   ├── Execution information
│   │   └── Node representations
│   └── <graph-one-id>/
│       ├── Graph schema
│       ├── Execution information
│       └── Node representations
└── Other managed metadata
```

This tree illustrates organizational responsibilities rather than prescribing exact filenames or directory names.

The managed repository may contain copies, indexes, schemas, execution records, assets and other representations necessary for the engine.

However, it must preserve the meaningful relationship between those representations and the user's logical resource locations.

As with Git, the managed representation must not unnecessarily spill internal database files into the user's working directories.

## 5. Two complementary representations

```mermaid
flowchart LR
    subgraph User["User-managed filesystem"]
        U1["Gallery/"]
        U2["GraphOne/"]
        U3["GraphOne/NodeA/"]
    end

    subgraph Managed["Fragmint-managed representation"]
        M1["Default graph / Gallery node"]
        M2["Graph ID"]
        M3["Graph ID / Node ID"]
    end

    U1 <-->|"Resource mapping"| M1
    U2 <-->|"Resource mapping"| M2
    U3 <-->|"Resource mapping"| M3
```

| User-managed structure | Fragmint-managed structure |
|---|---|
| Human-readable directory names | Canonical graph and node identities |
| Arbitrary directory organization | Consistent internal database hierarchy |
| User files and assets | Schema, metadata and execution information |
| Logical resource locations | Internal mappings and representations |

The engine is responsible for maintaining the relationship between these structures.

Neither representation should become disconnected from the other.

## 6. Canonical resource references

The canonical structured resource reference consists of:

- `DataSession`: a root context containing session, sandbox, permission and related configuration.
- `cache_path`: a resource path within that context.

These are complementary components of one resource reference.

```mermaid
flowchart LR
    S["DataSession<br/>Root and session configuration"]
    C["cache_path<br/>Contained resource path"]
    S --> R["Resource resolution"]
    C --> R
    R --> T["Effective logical resource"]
```

Conceptually:

```text
DataSession.root + cache_path → effective resource
```

A resource may be the session root itself or a contained directory or file.

By convention, the session may establish a graph context while the cache path identifies a node within it. The effective resource and its actual type determine whether an operation is valid.

The backend is responsible for resolving the resource, enforcing the applicable containment and permissions, and validating that the requested operation is appropriate for the resolved resource.

## 7. Ergonomic resource addressing

The structured resource-reference model remains a fundamental system interface.

It is particularly useful for:

- JSON and BaseData requests.
- HTTP and programmatic consumers.
- Static message passing.
- Reusable session configuration.
- Bulk operations.
- Backend execution.

The ergonomic interface provides a simpler alternative representation.

Conceptually:

```python
operation(data_session=session, cache_path="Gallery")
```

And:

```python
operation("/Projects/Gallery")
```

Should be capable of expressing the same resource intention.

The ergonomic interface constructs the canonical internal resource reference using the engine's existing resolution mechanisms.

It must not replace the structured interface.

A developer should express each targeting intention once. An established outer connection and an inner contained-resource target are legitimate complementary concepts. Multiple competing representations of the same target are not.

## 8. Local and remote execution

The same logical resource model applies to local and remote execution.

```mermaid
flowchart TD
    U["Developer's logical resource reference"]
    R["Fragmint resource resolution"]
    U --> R
    R --> L["Local execution"]
    R --> H["Remote execution"]
    L --> LC["Client-managed graph representation"]
    H --> G["Remote graph identity"]
    G --> RS["Server-managed graph representation"]
```

The developer addresses logical resources rather than physical server storage locations.

Fragmint is responsible for:

- Resolving graph and node identities.
- Maintaining registration information.
- Translating logical locations into internal storage references.
- Resolving remote graph associations.
- Constructing execution requests.

A remote host identifies an external access point. It is a transport concern, distinct from the user's logical resource location.

Local and remote storage roots may differ, but their managed representations should follow coherent logical organizational conventions wherever applicable.

The client should not require knowledge of the server's physical storage layout.

## 9. Repository discovery and initialization

Fragmint should establish and discover repository contexts using conventions analogous to Git.

Connecting to an ordinary uninitialized project directory should establish its managed repository and default graph through the appropriate initialization mechanisms.

That sentence is a design goal, not current Connect/V2 behavior:
`connect_v2` alone does not persist Default. The first local
`create_node_v2` initializes it; local named-graph creation requires an
initialized project index.

Connecting within an existing repository must respect that repository's identity.

Accidental creation of independent nested repositories should be prevented.

Separately registered graphs within a repository must remain distinguishable from accidental nested repository initialization.

Registration, discovery and identity resolution are engine responsibilities rather than repetitive developer-facing setup.

## 10. Dynamic execution interface

Fragmint intentionally uses dynamic class and method binding.

Conceptually (not a current invocation recipe):

```python
connection = Fragmint.connect_v2(
    root_path=project_root, email=email, token=token,
)

node = connection.create_node_v2(
    "FieldSet", name="Gallery", fields={"title": "Example", "count": 1},
)

# For supported node-method calls, see the Connect/V2 developer guide.
```

The interface resolves the appropriate execution class and target through the existing registration and dispatch machinery.

It must remain capable of interacting with a large number of dynamically registered classes without requiring handwritten wrappers for every executable class or method.

The interface should expose the logical graph and its resources, not the mechanics of the underlying database.

## 11. Architectural invariants

The implementation should be evaluated against the following design invariants:

| Invariant | Required behavior |
|---|---|
| User-owned directory structure | Users retain control over how their files, graphs and nodes are organized. |
| Managed repository isolation | Internal database organization remains within the appropriate managed storage boundaries. |
| Meaningful resource mapping | Registered resources retain a meaningful relationship to their logical user locations. |
| Stable identity | Repeated operations do not accidentally duplicate repository or graph identities. |
| Canonical structured reference | DataSession and cache_path remain supported complementary resource-addressing components. |
| Ergonomic addressing | Simple logical paths can be translated into canonical internal references. |
| Unambiguous targeting | Competing representations of the same targeting intention are not silently reconciled. |
| Hierarchical addressing | Connections may establish outer contexts from which contained resources are selected. |
| Local and remote parity | Equivalent logical operations behave consistently across local and remote execution. |
| Dynamic execution | Generic class and method resolution remains an integral feature of the engine. |

## 12. Implementation verification

The implementation should be verified against actual filesystem artifacts, registration records, graph identities and persisted data.

Successful API responses alone are insufficient to establish repository correctness.

Integration tests should establish that:

- The intended user directory remains meaningful.
- Managed repository data is stored within the appropriate boundaries.
- Graph and node identities resolve consistently.
- Subsequent operations target the intended resources.
- No unintended duplicate directories or registrations appear.
- Local and remote operations preserve the same logical resource contract.

Both client and server artifacts should be inspectable as evidence of correct behavior.

---

**Design principle**

The user organizes their resources. Fragmint organizes their representation.

The engine exists to maintain the relationship between those two structures, while providing a simple, consistent and dynamically executable interface over them.

---

End of specification.
