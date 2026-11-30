# Fragmint — NodeJobs Client Connection

## Status

Planning task. Creating or selecting this task does not authorize implementation,
tests, server startup, or publication. Approve source-grounded code proposals
separately before edits.

## Objective

Make the NodeJobs client the retained connection and broker for Fragmint's
remote operations. Fragmint is the client-side library: applications use
Fragmint to talk to a server, and Fragmint uses its NodeJobs client connection
to do so. Do not introduce a second, Fragmint-owned HTTP transport.

## Core architecture

1. A Fragmint connection retains the actual NodeJobs client connection object
   for its lifetime and closes it according to an explicit ownership contract.
   It does not construct and close a new client for each request.
2. Every remote operation, including programmatic and V2 graph, node, upload,
   download, and execution operations, goes through that retained client.
3. The programmatic interface accepts primary NodeJobs connection and
   authentication artifacts from the caller and brokers them through without
   unpacking, repacking, casting, interpreting keys, or reducing them to an
   HTTP host URL. Preserve BaseData contracts and the supported existing
   interface during migration.
4. V2 is the ergonomic translation layer. It may build the required artifacts
   from convenient inputs, but it ultimately uses the same connection and
   broker path. Do not duplicate transport or authentication logic in V2.
5. Let the configured NodeJobs client determine supported connection modes,
   including CLI, HTTP, and other modes actually provided by the installed
   client. Do not hardcode HTTP as the only remote transport or promise an
   unverified mode.
6. Keep client-supplied authentication distinct from server-owned authorization.
   Do not assume that a client auth artifact automatically adds an HTTP header
   or replaces command-payload credentials; verify the actual NodeJobs and
   selected server contracts before changing credential behavior.

## Intended interface and legacy send-side adapter

The intended remote connection accepts the caller's `ClientData`,
`ClientAuth`, explicit server alias, and Fragmint resource context. `ClientData`
is the authoritative server configuration; `ClientAuth` is the authoritative
credential representation. The caller does not supply a separate HTTP host,
`AccountCredentials`, or `ClientService` to this interface. Fragmint passes
the supplied artifacts unchanged to its internally retained `ClientService`.
The generic path does not choose a transport, endpoint, or authentication
policy.

Maintain a small, isolated legacy send-side adapter throughout development.
Only this adapter may inspect and translate the supplied artifacts into the
server configuration, authorization fields, and command payloads required by
the existing Node MCP server. It must select the caller's explicit server
alias, reject unsupported legacy translations without fallback, and preserve
the authenticated subject used for existing graph ownership and identity.
Translation must not add duplicate fields to the public connection interface
or move into graph operations and resource resolution.

The direct invocation path is the client-facing contract for the independently
developed backend. Its unfinished integration behavior is a recorded
dependency, not a prerequisite for proposing the client changes. Verify the
legacy adapter against the existing real server while that dependency remains
open; do not count a legacy-adapter pass as verification of the direct path.

## Independent server example

Fragmint clients must not require the AI Services server to be distributed
with them. Provide a small, runnable example showing how an application
creates a NodeJobs-compliant command server with CommandRegistryHost, installs
its own authorization policy, and connects to it through Fragmint's retained
NodeJobs client. Keep example credentials out of source and bind the example
to loopback. The example is a toolkit for users who choose to host a server;
Fragmint remains a client-side library. The example must exercise compatible
graph proxy operations through Fragmint; an unrelated login or profile command
alone does not establish graph compatibility.

## Source boundaries to inspect before a code proposal

- `python/src/fragmint/client/client.py`: Fragmint.connect,
  Fragmint.connect_v2, Fragmint.invoke, FragmintConnection, all remote call
  sites, and connection ownership/close behavior.
- `python/src/fragmint/client/destinations.py`: HttpDestination.invoke,
  including its current per-request ClientService construction and
  execute-target translation.
- `python/src/fragmint/client/models.py`: connection and invocation contracts.
- `nodejobs/clients/python/client_service.py`,
  `nodejobs/clients/python/client_data.py`,
  `nodejobs/clients/python/client_auth.py`, and the network-service modules:
  actual client artifacts, supported transports, invocation, lifecycle,
  authentication behavior, and close semantics.
- `nodejobs/nodejobs/dependencies/command_registry_host.py` and its
  authenticated example: server assembly and custom authorization.
- `nodejobs/clients/BaseDataDeveloperGuide.md` and
  `fragmint/docs/development.md`: contract and real-test gates.

## Implementation sequence for separately approved proposals

1. Establish the source-grounded ownership and public connection contract.
   Identify all remote invocation call sites and specify exactly which
   primary NodeJobs artifacts enter the programmatic API. Keep resource
   identity distinct from credential representation.
2. Retain a NodeJobs client on the Fragmint connection; route every remote
   operation through it; remove redundant per-request client construction
   and HTTP-only configuration assumptions from the generic path. Preserve
   existing local operations and existing programmatic/V2 behavior where
   compatible. Keep existing-server translation in the legacy send-side
   adapter and verify each intervention independently.
3. Add the independent loopback server and custom-auth connection example.
   Exercise graph operations through Fragmint; do not present AI Services as
   a required server for Fragmint clients. Record any unfinished direct-path
   backend behavior as an integration dependency.
4. Update public examples and documentation to describe the actual connection,
   transport, ownership, authentication, and legacy-adapter boundaries.
5. Verify real local and remote behavior together, including persistence and
   read-back, the example's successful and rejected authenticated commands,
   graph proxy operations, and each advertised NodeJobs connection mode
   against a real supported endpoint. Verify the direct path separately when
   its integration dependency is met. Run installed-artifact checks as
   required by the repository.

## Acceptance criteria

- A Fragmint connection demonstrably retains and reuses its NodeJobs client.
- Every remote Fragmint operation uses that client; no parallel hand-rolled
  HTTP request path or per-call ClientService construction remains.
- Programmatic NodeJobs connection/authentication artifacts reach the
  broker unchanged in the intended interface; only the isolated legacy
  send-side adapter translates them for the existing Node MCP server.
- The documented self-hosted example runs graph operations against a real
  server with application-owned authorization and both permitted and
  rejected requests.
- Existing ergonomic and programmatic local/remote cases remain supported,
  with real local and remote test coverage and authoritative read-back.
  Existing graph IDs, ownership checks, remote associations, and repository
  containment remain intact during legacy translation.

## Scope boundary

This task does not approve code edits, invent a new NodeJobs client contract,
publish a server, change production authentication, or claim unimplemented
TypeScript, JavaScript, or C# parity. Obtain separate approval for each
implementation diff and for requested runtime operations.

# **Fragmint × NodeJobs — Static Binding Architecture -stratefic and architecture goal and draft**

## **1. Purpose**

This document defines the target architecture, consumer onboarding model, implementation stages and testing strategy for integrating Fragmint with NodeJobs.

The architectural direction is approved. This is a design and implementation guide, not a complete implementation or an approval of specific source diffs.

Reconcile illustrative interfaces with the actual Fragmint and public NodeJobs source before modifying code.

**Core principle: Fragmint is a consumer of NodeJobs, not an alternative implementation of NodeJobs.**

## **2. Target system architecture**

The following diagram uses standard Mermaid syntax, which can be embedded directly in repository Markdown documentation.

```mermaid
flowchart LR
    App[Consumer Application] --> Data[NodeJobs ClientData]
    App --> Auth[NodeJobs ClientAuth]
    App --> Alias[Explicit server_alias]
    App --> Context[Fragmint Resource Context]
    Data --> Connection[FragmintConnection]
    Auth --> Connection
    Alias --> Connection
    Context --> Connection
    Connection --> Invocation[Fragmint Invocation]
    Connection --> Service[Retained ClientService]
    Invocation --> Spec[InvokeSpec]
    Spec --> Service
    Service --> Registry[NodeJobs Network Registry]
    Registry --> Native[Native NodeJobs Server]
    Registry --> Adapter[Legacy Send-Side Adapter]
    Adapter --> Legacy[Legacy Node MCP Server]
```

### **2.1. Ownership boundaries**

| Component | Owner | Responsibility |
| --- | --- | --- |
| `ClientData` | NodeJobs | Client and network configuration |
| `ClientAuth` | NodeJobs | Authentication context |
| `ClientService` | NodeJobs | Authenticated invocation and transport |
| `InvokeSpec` | NodeJobs | Invocation specification |
| Network registry | NodeJobs | Server resolution |
| `server_alias` | Consumer | Explicit target selection |
| `FragmintConnection` | Fragmint | Resource context and retained client lifecycle |
| Fragmint invocation | Fragmint | Resource and operation resolution |
| `HttpDestination` | Fragmint | Delegation to NodeJobs |
| Legacy adapter | Compatibility layer | Send-side protocol translation |
| Backend server | Independent service | Authentication, dispatch and execution |

NodeJobs owns and publishes its client abstractions. Fragmint must import and use them directly rather than recreate them.

## **3. Consumer onboarding**

The consumer supplies:

- The original NodeJobs `ClientData` object.
- The original NodeJobs `ClientAuth` object.
- An explicit `server_alias`.
- The existing Fragmint resource context.

Fragmint constructs and retains the NodeJobs client.

No redundant HTTP host or Fragmint-specific credentials are required on this new connection path.

### **3.1. Illustrative consumer interface**

```python
from nodejobs import ClientData, ClientAuth  # Illustrative; verify public imports.

client_data = ...
client_auth = ...
connection = Fragmint.connect(
    client_data=client_data,
    client_auth=client_auth,
    server_alias="my_server",
    # Existing Fragmint resource context.
)
try:
    result = connection.invoke(...)
finally:
    connection.close()
```

This example represents the intended consumer experience. Exact import paths and method signatures must be reconciled against the existing public interfaces.

### **3.2. Consumer responsibilities**

The consumer configures NodeJobs and identifies the target server. It does not need to manage a separate Fragmint networking configuration.

Fragmint is responsible for constructing, retaining and releasing the client associated with its connection.

NodeJobs remains responsible for interpreting its own configuration and authentication objects.

## **4. Connection lifecycle**

```mermaid
sequenceDiagram
    participant Consumer
    participant FragmintConnection
    participant ClientService as NodeJobs ClientService
    Consumer->>FragmintConnection: Connect with ClientData, ClientAuth, server_alias
    FragmintConnection->>ClientService: Construct once using original objects
    loop Repeated resource operations
        Consumer->>FragmintConnection: invoke(operation, arguments)
        FragmintConnection->>FragmintConnection: Resolve resource and operation
        FragmintConnection->>ClientService: invoke(InvokeSpec)
        ClientService-->>FragmintConnection: Result
        FragmintConnection-->>Consumer: Result
    end
    Consumer->>FragmintConnection: close()
    FragmintConnection->>ClientService: close()
```

### **4.1. Key interface design**

```python
class FragmintConnection:
    def __init__(
        self,
        client_data: ClientData,
        client_auth: ClientAuth,
        server_alias: str,
        **resource_context,
    ):
        self.server_alias = server_alias
        self.client_service = ClientService(client_data, client_auth)
        # Preserve existing resource-context initialization.

    def close(self):
        self.client_service.close()
```

This snippet illustrates ownership only. It is not a replacement class or a verified constructor signature.

### **4.2. Lifecycle requirements**

- Construct exactly one retained `ClientService` per connection.
- Pass the exact consumer-supplied configuration and authentication objects unchanged.
- Reuse the retained client across invocations.
- Close the owned client with the connection.
- Do not create a new authenticated client for each operation.
- Do not introduce another authentication lifecycle.

## **5. Static binding and invocation**

```mermaid
flowchart LR
    Resource[Fragmint Resource] --> Binding[Graph and Resource Binding]
    Binding --> Operation[Operation Resolution]
    Operation --> Spec[Construct NodeJobs InvokeSpec]
    Alias[Explicit server_alias] --> Spec
    Spec --> Client[Retained ClientService]
    Client --> Registry[NodeJobs Network Registry]
    Registry --> Transport[Authentication and Transport]
    Transport --> Server[Remote Execution]
    Server --> Result[Return Result]
```

The important separation is between **resource binding and network binding**.

| Binding | Responsible system |
| --- | --- |
| Graph identity | Fragmint |
| Resource identity | Fragmint |
| Operation identity | Fragmint |
| Invocation arguments | Fragmint |
| Target server alias | Consumer configuration |
| Server address resolution | NodeJobs |
| Authentication | NodeJobs |
| Transport protocol | NodeJobs |
| Remote execution | Backend server |

The configured alias supplies `InvokeSpec.server_alias`.

Fragmint must not invent an alias, extract a `ServerSpec` from `ClientData`, or implement a parallel network registry.

## **6. Legacy compatibility**

```mermaid
flowchart LR
    Fragmint --> Service[NodeJobs ClientService]
    Service --> Dispatch[Protocol Dispatch]
    Dispatch --> Native[Native NodeJobs Server]
    Dispatch --> Adapter[Legacy Send-Side Adapter]
    Adapter --> Legacy[Existing Node MCP Server]
```

The existing Node MCP backend must remain operational throughout the migration.

Legacy request translation is a compatibility concern, not a defining feature of the new Fragmint client interface.

### **6.1. Architectural requirements**

- Keep legacy request translation isolated at the send-side protocol boundary.
- Preserve existing host-only static invocation paths.
- Do not introduce legacy credentials into the new connection contract.
- Do not require simultaneous client and backend migration.
- Maintain independent operation of native and legacy backends.
- Do not impose unnecessary implementation prerequisites on the independently developed backend.

The exact adapter placement must be confirmed against the existing protocol implementation. The diagram expresses the logical boundary, not a verified module location.

# **7. Multi-stage implementation plan**

Each stage must be independently reviewable and testable.

Preserve existing public behavior unless an approved change explicitly requires otherwise.

## **Stage 1 — Establish the public NodeJobs contract**

**Objective:** Confirm and directly consume the existing public NodeJobs interfaces.

Inspect the relevant source for:

```text
NodeJobs
├── ClientData
├── ClientAuth
├── ClientService
├── InvokeSpec
└── Network Registry
```

Establish the exact imports, constructor signatures, invocation semantics, server selection, authentication and lifecycle behavior.

Inspect corresponding Fragmint call paths. Do not introduce duplicate client abstractions.

### **Test design**

| Test | Expected result |
| --- | --- |
| Public interface imports | Actual NodeJobs classes imported |
| Configuration acceptance | Original objects accepted |
| Object identity | Consumer objects passed through unchanged |
| Server selection | Explicit alias supported |
| Authentication ownership | Authentication remains within NodeJobs |

## **Stage 2 — Retain ClientService**

**Objective:** Establish persistent client ownership within `FragmintConnection`.

```mermaid
flowchart LR
    subgraph Before
        A[Invocation A] --> TA[Temporary Client A]
        B[Invocation B] --> TB[Temporary Client B]
        C[Invocation C] --> TC[Temporary Client C]
    end
    subgraph After
        D[Invocation A] --> R[Retained ClientService]
        E[Invocation B] --> R
        F[Invocation C] --> R
    end
```

Extend `FragmintConnection` to own a single `ClientService` constructed with the exact `ClientData` and `ClientAuth` supplied by the consumer.

Preserve existing graph and resource resolution.

### **Test design**

| Test | Expected result |
| --- | --- |
| Connection initialization | Exactly one client constructed |
| Repeated invocation | Same client instance reused |
| Configuration identity | Original data and auth instances retained |
| Connection close | Owned client closed |
| Invocation failure | No unnecessary client recreation |
| Multiple connections | Independent client lifecycles |

## **Stage 3 — Propagate the retained client**

**Objective:** Route the existing Fragmint invocation pipeline through the retained NodeJobs client.

```mermaid
flowchart LR
    Connection[FragmintConnection.invoke] --> Resource[Existing Resource Resolution]
    Resource --> Invoke[Fragmint.invoke]
    Invoke --> Destination[HttpDestination.invoke]
    Destination --> Client[Retained ClientService.invoke]
    Client --> Result[result]
```

Pass the retained client through the existing invocation pipeline to `HttpDestination`.

Preserve the host-only static invocation path and distinguish borrowed clients from temporary owned clients.

### **Key destination logic**

```python
client = injected_client
owned = client is None
if owned:
    client = HttpDestination.create_client(d_request)
try:
    return client.invoke(invocation).result()
finally:
    if owned:
        client.close()
```

Reconcile this sketch with the existing destination API.

A borrowed client must not be closed by the destination. A temporary client created by the destination remains its responsibility.

### **Test design**

| Test | Expected result |
| --- | --- |
| Connection invocation | Retained client reaches destination |
| Static invocation | Existing invocation remains functional |
| Borrowed client ownership | Destination leaves client open |
| Temporary client ownership | Destination closes client |
| Successful invocation | Original result returned |
| Failed invocation | Error remains observable |
| Failed temporary invocation | Temporary client still closes |
| Resource resolution | Existing binding behavior unchanged |

## **Stage 4 — Explicit server selection**

**Objective:** Remove implicit server-selection behavior from the new connection-based invocation path.

```mermaid
flowchart LR
    Consumer[Consumer Configuration] --> Alias[Explicit server_alias]
    Alias --> Connection[FragmintConnection]
    Connection --> Spec[InvokeSpec.server_alias]
    Spec --> Registry[NodeJobs Network Registry]
    Registry --> Server[Resolved Server]
```

Propagate the configured `server_alias` into `InvokeSpec.server_alias`.

Delegate resolution to NodeJobs. Do not infer target server configuration from `ClientData`.

### **Test design**

| Test | Expected result |
| --- | --- |
| Server A selected | Invocation reaches Server A |
| Server B selected | Invocation reaches Server B |
| Unknown alias | Explicit resolution failure |
| Missing required alias | Invalid configuration rejected |
| Multiple registered servers | No ambiguous implicit selection |
| Existing static calls | Legacy behavior preserved |

## **Stage 5 — Isolate legacy compatibility**

**Objective:** Preserve support for the existing Node MCP backend through an isolated compatibility boundary.

```mermaid
flowchart LR
    Standard[Standard Invocation] --> Client[NodeJobs ClientService]
    Client --> Selection[Protocol Selection]
    Selection --> Native[Native Server]
    Selection --> Adapter[Legacy Adapter]
    Adapter --> Legacy[Legacy Server]
```

Keep Fragmint's new interface independent of the backend protocol.

Coordinate with the independently developed backend without imposing unnecessary implementation changes.

### **Test design**

| Test | Expected result |
| --- | --- |
| Native invocation | Native server executes operation |
| Legacy invocation | Existing server executes operation |
| Argument translation | Correct legacy request generated |
| Authentication translation | Legacy authentication works |
| Return-value compatibility | Equivalent operation results |
| Error compatibility | Backend failures remain observable |
| Protocol isolation | Fragmint core contains no legacy translation |

## **Stage 6 — End-to-end static binding validation**

**Objective:** Demonstrate the complete architecture using real resource resolution, authentication, invocation and backend execution.

```mermaid
flowchart LR
    Test[Integration Test] --> Data[Real ClientData]
    Test --> Auth[Real ClientAuth]
    Test --> Alias[Explicit server_alias]
    Data --> Connection[FragmintConnection]
    Auth --> Connection
    Alias --> Connection
    Connection --> Binding[Real Graph and Resource Binding]
    Binding --> Client[Real NodeJobs ClientService]
    Client --> Server[Real Authenticated Server]
    Server --> Operation[Execute Test Operation]
    Operation --> Result[Verify Returned Result]
    Result --> State[Independently Verify Backend State]
```

Use a real graph, resource binding, NodeJobs client configuration, authentication, explicit server alias and real backend.

Execute a test-owned operation and independently verify the authoritative backend state.

Do not substitute mocked responses for end-to-end evidence.

### **Primary integration test cases**

| ID | Scenario | Verification |
| --- | --- | --- |
| SB-01 | Static resource resolution | Correct resource resolved |
| SB-02 | Authenticated connection | Server accepts valid authentication |
| SB-03 | Remote invocation | Correct operation executes |
| SB-04 | Repeated invocations | Retained client reused |
| SB-05 | Explicit server selection | Correct server receives request |
| SB-06 | Persistent mutation | Authoritative state matches operation result |
| SB-07 | Invalid authentication | Server rejects invocation |
| SB-08 | Invalid alias | Explicit resolution failure |
| SB-09 | Invalid resource | Correct resolution failure |
| SB-10 | Connection teardown | Owned resources released |
| SB-11 | Legacy compatibility | Existing backend remains functional |
| SB-12 | Static API regression | Existing host-only invocation remains functional |

# **8. Testing strategy**

```mermaid
flowchart TD
    Unit[Unit Tests] --> Ownership[Client Ownership]
    Unit --> Construction[Invocation Construction]
    Contract[Contract Tests] --> Interfaces[Public NodeJobs Interfaces]
    Contract --> Auth[Authentication Contract]
    Integration[Integration Tests] --> Graph[Real Fragmint Graph]
    Graph --> Binding[Real Resource Binding]
    Binding --> Client[Real NodeJobs Client]
    Client --> Server[Real Authenticated Server]
    Server --> Result[Verify Returned Value]
    Result --> State[Verify Authoritative State]
    Integration --> Lifecycle[Verify Lifecycle]
```

## **8.1. Unit tests**

Use mocks and spies for narrow ownership and delegation assertions.

Specifically verify constructor calls, object identity, client reuse, invocation construction, result propagation and teardown behavior.

## **8.2. Contract tests**

Use the actual public NodeJobs classes wherever applicable.

Validate that Fragmint's consumption of NodeJobs conforms to its public interfaces without depending on private implementation details.

## **8.3. Integration tests**

Exercise the real invocation stack.

An integration test must not replace the NodeJobs invocation with a mocked successful response and then claim that remote static binding works.

## **8.4. Authoritative state reconciliation**

For operations that mutate persistent state, the test should follow this sequence:

```text
Create test-owned resource
          |
          v
Read initial authoritative state
          |
          v
Invoke operation through Fragmint
          |
          v
Verify returned operation result
          |
          v
Independently read backend state
          |
          v
Assert expected persistent mutation
          |
          v
Release connection and test resources
```

Verify the actual storage or authoritative backend state independently of the invocation response.

A successful response alone is insufficient evidence that the intended operation executed correctly.

Record commands, results and any failing or unexecuted tests. Clean up test-owned data.

# **9. Acceptance criteria**

- Fragmint consumes public NodeJobs interfaces directly.
- Original consumer configuration objects pass through unchanged.
- One retained `ClientService` exists per connection.
- Repeated invocations reuse the retained client.
- Connection teardown releases owned resources.
- Borrowed clients are not closed by destinations.
- Temporary clients are closed on success and failure.
- Server selection is explicit.
- Fragmint does not duplicate network resolution.
- Fragmint does not duplicate authentication.
- Existing graph and resource resolution remains intact.
- Legacy protocol translation is isolated.
- Existing host-only static invocation paths remain supported.
- Native and legacy servers remain independently operable.
- Real integration tests verify authoritative backend state.

# **10. Final architectural objective**

```mermaid
flowchart LR
    Consumer[Consumer Application] --> Fragmint[Fragmint]
    Fragmint --> NodeJobs[NodeJobs]
    NodeJobs --> Native[Native NodeJobs]
    NodeJobs --> Legacy[Legacy Node MCP]
    NodeJobs --> Future[Future Protocols]
```

The resulting architecture should allow an application to connect to a Fragmint resource, invoke its operations through an authenticated NodeJobs client, and remain independent of the underlying server implementation.

Each layer has a distinct responsibility.

| Layer | Responsibility |
| --- | --- |
| Consumer | Configuration and explicit server selection |
| Fragmint | What resource and operation to invoke |
| NodeJobs | Where and how to invoke the operation |
| Backend | Execute the operation |

# **11. Agent handoff**

The architectural direction described in this document is approved.

Before implementation:

1. Inspect both repositories and reconcile this guide with the actual public NodeJobs and existing Fragmint interfaces.
2. Identify relevant source files, exact signatures, existing tests and compatibility paths.
3. Produce stage-specific, source-grounded proposed changes and test cases.
4. Preserve the approved ownership and lifecycle boundaries.
5. Report discrepancies explicitly rather than silently changing the architecture.
6. Keep the independently developed backend free of unnecessary client-side prerequisites.
7. Evaluate each implementation stage independently against its acceptance criteria.

The immediate deliverable is the source-grounded, multi-stage implementation plan, including key interface designs and test strategy—not an unsolicited complete rewrite of the system.

This document establishes the target architecture. It does not establish that code has been implemented or that tests have passed. The illustrative signatures remain subject to source verification.

## **12. Documentation**

Recommended repository location:

```text
docs/
└── architecture/
    └── fragmint-nodejobs-static-binding.md
```

All architecture diagrams use standard Mermaid Markdown fences.

They can be rendered using GitHub's native Markdown renderer, Mermaid-enabled documentation tools, or the [Mermaid Live Editor](https://mermaid.live/?utm_source=chatgpt.com).

No custom JavaScript or additional application infrastructure is required in the document itself.

**End of guide.**
