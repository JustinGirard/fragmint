# Fragmint graph connection — multi-stage implementation plan

Source: `/home/justin/projects/fragmint/docs/fragmint_plan.md`.
Fragmint runtime changes and the requested NodeJobs cache warning have
separate implementation scopes. Stage patches remain drafts for separate
Code Proposal review; this plan does not apply them.

## Start Situation

`Fragmint` selects `LocalDestination` when `Path(host).is_dir()` and otherwise
uses `HttpDestination` for `/cmd`. Local graph rows reside in `.fragmint-index`;
HTTP graph IDs come from `list_graphs`. Dynamic local execution is not
implemented, and HTTP `execute` currently sends a client filesystem root.

## Final Goal

The client retains a generic `GraphRegistry` with `LocalGraphRegistry` and
`HttpGraphRegistry` implementations. Their `select` and `bind` methods are
stateless: every call receives its operating context and they also work
outside a connection. `FragmintConnection` chooses local or HTTP using the
existing directory-host test and decorates registry calls with its context;
neither it nor a registry stores a current graph selection. An indexed,
account-owned graph is required before accepting a local project path.
Project index metadata lives at `./fragmint/graph_index/graphs.json` and
graph files at `./fragmint/graphs/<ID>/` within the project. HTTP association
metadata lives under `./fragmint/remote_graph_associations/`. The user-root
`./fragmint_root` inventories all known registrations; `FRAGMINT_ROOT`
supplies its absolute location on run. A local project must appear in that
inventory and have the requested account-owned ID in its project-local index;
neither check substitutes for the other. HTTP execution
maps the effective call-level root to a verified remote ID and sends
`<gid-ID->/`. The pinned journey verifies real persistence and read-back.

## Stage 1 — Contract inventory

Proposal Finalization Standard (MANDATORY)
A. Treat stage patches as drafts.
B. Final edits require a complete proposal following
   `/home/justin/projects/product_manager/agent_skills/one_shot/code_proposal.md`.
C. Reuse existing Fragmint and NodeJobs call paths.
D. Correct patches that conflict with current source before implementation.

Action
A. Use the completed crosswalk in `docs/fragmint_plan.md`, Stage 1.
B. Fix registry routing to the current `Path(host).is_dir()` distinction in
   `client.py::Fragmint.list_graphs,create_node` and
   `destinations.py::HttpDestination.invoke,LocalDestination`.

Observable Output
A. Ownership is fixed: Fragmint owns adapter selection and the new client
   registry; Node MCP owns authoritative HTTP registration and token ingress.

Verification Check
A. Existing `/cmd`, `list_graphs`, local index, and transfer call sites are
   identified without claiming a passing connector test.

Stage Test Candidates
A. Source-contract gate, not a unit test: record the exact local/HTTP
   routing, index readers/writers, graph paths, and `/cmd` envelope in the
   progress file. Do not count this review as runtime acceptance.

Dependencies
A. None.

References
A. `docs/fragmint_plan.md`, Stage 1.
B. `python/src/fragmint/client/client.py::Fragmint.list_graphs,create_node`.
C. `python/src/fragmint/client/destinations.py::HttpDestination.invoke,
   LocalDestination.list_graphs`.

## Stage 2 — Generic registry and destination implementations

Proposal Finalization Standard (MANDATORY)
A. Treat stage patches as drafts.
B. Final edits require a complete proposal following
   `/home/justin/projects/product_manager/agent_skills/one_shot/code_proposal.md`.
C. Reuse `CachingComponent.load_cache_path/save_cache_path` for named
   registration files.
D. Correct patches that conflict with current source before implementation.

Review Process
A. Review `CachingComponent`, `ConnectionSpec`, both destination adapters,
   existing `.fragmint-index` reads, and `LocalGraphRow`'s actual fields.
B. Reconcile the stage proposal with current source.
C. Apply only a separately approved implementation diff.

Action
A. Retain `GraphRegistry` and its local/HTTP subclasses. Make `select`
   and `bind` stateless operations receiving their operating context as
   arguments; no registry field holds a selected graph.
B. `LocalGraphRegistry` reads `fragmint/graph_index/graphs.json` beneath
   the supplied project root by `load_cache_path`. Accept the supplied
   project path only if it is known to `fragmint_root`, the requested ID
   has an account-owned indexed row, and its
   `fragmint/graphs/<ID>/` directory exists. `LocalGraphRow` has `name`
   and `owner`;
   do not invent a `root_path` field. Local `bind` performs no index write.
C. `HttpGraphRegistry` uses caller-chosen JSON filenames beneath
   `fragmint/remote_graph_associations/` and receives a graph ID already
   verified through `Fragmint.list_graphs`. Its typed association records
   host, account, project root, and remote ID, excluding credentials.
D. Resolve the user-root `fragmint_root` location from `FRAGMINT_ROOT`
   on run and inventory all known Fragmint registrations there; missing
   configuration fails explicitly. Project-local graph identity stays
   independent of a machine-specific inventory path. The inventory must
   record registered project roots and their graph IDs, with an authoritative
   read-back after registration; a missing inventory entry rejects selection.
E. `FragmintConnection` dispatches local/HTTP calls with the existing
   directory-host test and supplies context to registry methods. Do not
   store `connection.registry` or a current selection.
F. Move existing local index reads/writes and graph-file reads/writes in
   `LocalDestination` together from legacy `.fragmint-index` and `graphs/`
   paths to the proposed `fragmint/` layout. Handle existing registered
   projects explicitly in the final runtime proposal; changing only the
   registry path would orphan their current index.
G. Propose `CachingComponent` documentation and impending-deprecation
   warnings for `load_cache` and `save_cache`; keep path-specific methods
   warning-free and preserve existing generated-filename behavior.

Observable Output
A. `FragmintConnection` exposes operations backed by the same registry
   methods that callers can invoke directly without an active connection.

Verification Check
A. A local indexed row and an HTTP association coexist in distinct named
   locations. Reconnecting or calling either registry directly reads the
   corresponding record; a directory missing from the user-root inventory
   or the account-owned project index is rejected.

Stage Unit-Test Candidates
A. `test_local_registry_requires_both_indexes`: in real temporary
   directories, omit the user-root inventory entry and then the project
   index row; each direct `LocalGraphRegistry.select` call fails without
   creating an entry. Add both and select the account-owned graph.
B. `test_registry_named_files_survive_reopen`: bind an HTTP graph, inspect
   its chosen JSON filename, and select it with a fresh direct registry
   call. A different account or project root does not select it.
C. `test_registry_calls_have_no_current_selection`: alternate calls for
   two projects and hosts, directly and through connections; every result
   depends on the current arguments, not the preceding call.
D. Once the separate `CachingComponent` edit is approved, test named
   `load_cache_path/save_cache_path` round-trip and assert that
   `load_cache/save_cache` warn while preserving their existing behavior.
   Do not mark this check passed before that code change exists.

Draft Calls and Assertions
```python
# Stage 2: signatures are drafts until the runtime stage is approved.
with pytest.raises(ValueError, match="local_project_not_registered"):
    LocalGraphRegistry.select(registration_root, project_root, graph_id, email)
graph_root, row = LocalGraphRegistry.select(
    registration_root, project_root, graph_id, email
)
assert row.owner == email
assert graph_root.is_dir()

bound = HttpGraphRegistry.bind(
    registration_root, host_url, email, project_root, remote_graph_id
)
selected = HttpGraphRegistry.select(
    registration_root, host_url, email, project_root
)
assert selected.graph_id == bound.graph_id == remote_graph_id
with pytest.raises(ValueError, match="remote_graph_binding_missing"):
    HttpGraphRegistry.select(
        registration_root, host_url, other_email, project_root
    )
```

Dependencies
A. Stage 1.

References
A. `docs/fragmint_plan.md`, Stages 2–3.
B. `python/src/fragmint/client/client.py::Fragmint.connect,list_graphs`.
C. `python/src/fragmint/client/destinations.py::LocalDestination.list_graphs`.
D. `nodejobs/nodejobs/dependencies/CachingComponent.py::load_cache_path,
   save_cache_path`.

CODE PROPOSAL INJECTION:
A. Source item: the existing generic/local/HTTP registry draft, upgraded
   to explicit-context methods and named storage.
B. Code interpretation: the connection decorates stateless registry calls;
   adapter selection still follows host routing.
C. Target files: `models.py`, `registries.py`, `client.py` under
   `python/src/fragmint/client/`.
D. Target identifiers: `GraphAssociation`, `GraphRegistry`,
   `LocalGraphRegistry`, `HttpGraphRegistry`, `FragmintConnection`.
E. Edit instructions: retain the three registry classes and typed
   association; change methods to receive explicit context and call
   path-specific cache methods. Connection dispatches calls rather than
   storing a registry instance or selected graph.
F. Call-site expansion: `Path(d_request.host).is_dir()` occurs in
   `client.py::list_graphs,get_node,download_graph,upload_graph,
   upload_graph_file,create_node`; `".fragmint-index"` occurs in
   `destinations.py::upload_graph_file,upload_graph,download_graph,get_node,
   list_graphs,create_node`; `".fragmint-client"` occurs in
   `client.py::connect`. The separate runtime proposal must also replace
   existing adapter index and graph-file reads/writes; the directory-host
   test alone is not registration evidence. Search `"graphs" /` and
   `.fragmint-index` in `LocalDestination` before that runtime proposal.
G. Patch:

```diff
*** Begin Patch
*** Update File: /home/justin/projects/fragmint/python/src/fragmint/client/models.py
@@
 class ConnectionSpec(BaseData):
     host: str
     account: AccountCredentials
     data_session: DataSession
 
 
+class GraphAssociation(BaseData):
+    host: str
+    account_email: str
+    local_root: str
+    graph_id: str
+
+
 class GetNodeRequest(BaseData):
*** Add File: /home/justin/projects/fragmint/python/src/fragmint/client/registries.py
+"""Destination-specific implementations of Fragmint's graph registry."""
+
+import hashlib
+from pathlib import Path
+from urllib.parse import urlsplit
+
+from nodejobs.dependencies.BaseSession import DataSession
+from nodejobs.dependencies.CachingComponent import CachingComponent
+
+from .models import GraphAssociation, LocalGraphIndex, LocalGraphRow
+
+
+class GraphRegistry:
+    @staticmethod
+    def select(*args):
+        raise NotImplementedError("graph_registry_select")
+
+    @staticmethod
+    def bind(*args):
+        raise NotImplementedError("graph_registry_bind")
+
+    @staticmethod
+    def cache(root, cache_path):
+        return CachingComponent({
+            CachingComponent.data_session: DataSession({
+                DataSession.f_root: str(root),
+                DataSession.f_unlocked: True,
+            }),
+            CachingComponent.cache_path: cache_path,
+        })
+
+
+class LocalGraphRegistry(GraphRegistry):
+    @staticmethod
+    def select(registration_root, project_root, graph_id, account_email):
+        inventory = GraphRegistry.cache(
+            registration_root, "registrations"
+        ).load_cache_path("projects.json")
+        if inventory is None or str(Path(project_root).resolve()) not in inventory:
+            raise ValueError("local_project_not_registered")
+        cache = GraphRegistry.cache(project_root, "fragmint/graph_index")
+        rows = cache.load_cache_path("graphs.json")
+        if rows is None or graph_id not in rows:
+            raise KeyError(graph_id)
+        row = LocalGraphRow(rows[graph_id])
+        if row.owner != account_email.strip().lower():
+            raise PermissionError(graph_id)
+        graph_root = Path(project_root).resolve() / "fragmint" / "graphs" / graph_id
+        if not graph_root.is_dir():
+            raise FileNotFoundError(graph_root)
+        return graph_root, row
+
+    @staticmethod
+    def bind(registration_root, project_root, graph_id, account_email):
+        return LocalGraphRegistry.select(
+            registration_root, project_root, graph_id, account_email
+        )
+
+
+class HttpGraphRegistry(GraphRegistry):
+    @staticmethod
+    def _filename(host, email, local_root):
+        parsed = urlsplit(host)
+        if parsed.scheme != "http" or not parsed.hostname or parsed.port is None:
+            raise ValueError("invalid_http_host")
+        identity = (
+            f"http://{parsed.hostname.lower()}:{parsed.port}:"
+            f"{email.strip().lower()}:{Path(local_root).resolve()}"
+        )
+        return f"association-{hashlib.sha256(identity.encode()).hexdigest()}.json"
+
+    @staticmethod
+    def select(registration_root, host, email, local_root):
+        cache = GraphRegistry.cache(
+            registration_root, "fragmint/remote_graph_associations"
+        )
+        stored = cache.load_cache_path(
+            HttpGraphRegistry._filename(host, email, local_root)
+        )
+        if stored is None:
+            raise ValueError("remote_graph_binding_missing")
+        return GraphAssociation(stored)
+
+    @staticmethod
+    def bind(registration_root, host, email, local_root, graph_id):
+        parsed = urlsplit(host)
+        cache = GraphRegistry.cache(
+            registration_root, "fragmint/remote_graph_associations"
+        )
+        filename = HttpGraphRegistry._filename(host, email, local_root)
+        record = GraphAssociation({
+            GraphAssociation.host:
+                f"http://{parsed.hostname.lower()}:{parsed.port}",
+            GraphAssociation.account_email: email.strip().lower(),
+            GraphAssociation.local_root: str(Path(local_root).resolve()),
+            GraphAssociation.graph_id: graph_id,
+        })
+        previous = cache.load_cache_path(filename)
+        if previous is not None and GraphAssociation(previous) != record:
+            raise ValueError("remote_graph_binding_conflict")
+        cache.save_cache_path(filename, record)
+        if GraphAssociation(cache.load_cache_path(filename)) != record:
+            raise RuntimeError("remote_graph_binding_readback_failed")
+        return record
*** Update File: /home/justin/projects/fragmint/python/src/fragmint/client/client.py
@@
 from .destinations import HttpDestination, LocalDestination
+from .registries import HttpGraphRegistry, LocalGraphRegistry
@@
         d_connection.awake()
+        # Connection methods supply context to stateless registry calls;
+        # they do not store a current graph selection.
         return d_connection
*** End Patch
```

H. Copy-paste snippet:

```python
graph_root, row = LocalGraphRegistry.select(
    registration_root, project_root, graph_id, account_email
)
```

I. Guard/null/error policy: atomic/fail-fast. Missing indexed row,
   missing inventory entry, wrong owner, absent association, and conflicting
   binding remain distinct errors. Do not infer a path field from
   `LocalGraphRow`; do not create a default inventory on absence.
J. Manual verification: call both registry classes directly and through
   connections; inspect named cache files and the configured inventory;
   reconnect and reject an unindexed existing directory.

### Complete Diff Appendix

Item G retains the original three classes and upgrades their method
signatures and file operations. Its final runtime proposal must define
typed inventory records and their write/read-back, migrate the adapter's
existing index and graph-file readers/writers, and supply a complete
implementation patch before execution. No Stage 2 draft is applied here.

The separately approvable NodeJobs cache-method draft is:

```diff
*** Begin Patch
*** Update File: /home/justin/projects/nodejobs/nodejobs/dependencies/CachingComponent.py
@@
 import uuid
+import warnings
@@
     def load_cache(self, key: str, prefix: str = None, raw_mode: bool = False) -> Any:
+        """Load a generated hash-named file; prefer load_cache_path."""
+        warnings.warn(
+            "load_cache is pending deprecation; use load_cache_path for named files",
+            DeprecationWarning,
+            stacklevel=2,
+        )
         rel_path = self._generate_cache_filepath(key, prefix)
@@
     def load_cache_path(self, rel_path: str, raw_mode: bool = False) -> Any:
+        """Load a caller-named JSON file relative to cache_path."""
         session = DataSession(self.data_session)
@@
     def save_cache(self, key: str, data: Dict[str, Any], prefix: str = None) -> None:
+        """Save a generated hash-named file; prefer save_cache_path."""
+        warnings.warn(
+            "save_cache is pending deprecation; use save_cache_path for named files",
+            DeprecationWarning,
+            stacklevel=2,
+        )
         # session = DataSession(self.data_session)
@@
     def save_cache_path(self, rel_path: str, data: Dict[str, Any]) -> None:
+        """Save a caller-named JSON file relative to cache_path."""
         session = DataSession(self.data_session)
*** End Patch
```

## Stage 3 — Resolve existing local graph files

Proposal Finalization Standard (MANDATORY)
A. Treat stage patches as drafts.
B. Final edits require a complete proposal following
   `/home/justin/projects/product_manager/agent_skills/one_shot/code_proposal.md`.
C. Reuse existing local index and graph files.
D. Correct patches that conflict with current source before implementation.

Review Process
A. Review `LocalDestination.list_graphs,create_node` and the local
   connection root in the pinned test.
B. Reconcile root and index access against the adapter.
C. Apply only a separately approved implementation diff.

Action
A. For the existing account-default journey, derive its existing
   `default-<account-hash>` ID and select it through
   `LocalGraphRegistry.select`.
B. Require `graphs/<ID>/executions/<indexed-name>.json`; do not create
   files or register graphs during selection.
C. Preserve the pinned connection session and pass the intended local
   project root to registry calls. Index membership, not host/session-root
   equality, determines whether the path is accepted.

Observable Output
A. A reopened local connection resolves the same ID and execution file.

Verification Check
A. Missing index, wrong owner, missing graph file, or an unindexed local
   project path fails without index repair.

Stage Unit-Test Candidates
A. `test_default_graph_path_requires_registration`: an existing graph
   directory without an inventory entry fails; an inventory entry without
   the project index row fails; a row owned by another account fails.
B. `test_default_graph_path_reopens_indexed_file`: with both registrations,
   a fresh caller resolves the same indexed execution JSON. Removing that
   file raises a missing-file error without recreating it.

Draft Calls and Assertions
```python
# Stage 3: both inventory and project index have been written to real files.
graph_path = LocalGraphRegistry.default_graph_path(
    registration_root, project_root, email
)
assert graph_path.is_file()
assert LocalGraphRegistry.default_graph_path(
    registration_root, project_root, email
) == graph_path
graph_path.unlink()
with pytest.raises(FileNotFoundError):
    LocalGraphRegistry.default_graph_path(registration_root, project_root, email)
```

Dependencies
A. Stage 2.

References
A. `docs/fragmint_plan.md`, Stage 3.
B. `destinations.py::LocalDestination.list_graphs,create_node`.
C. `test_node_graph_e2e.py::run_node_graph_journey`.

CODE PROPOSAL INJECTION:
A. Source item: existing indexed local graph selection.
B. Code interpretation: local registry selects the graph; no HTTP mapping.
C. Target files: `registries.py`, `client.py`, and
   `python/tests/test_node_graph_e2e.py`.
D. Target identifiers: `LocalGraphRegistry.default_graph_path`,
   `Fragmint.connect`, `run_node_graph_journey`.
E. Edit instructions: add an explicit-context path method; require the
   indexed graph; keep the test's connection data-session root independent.
F. Call-site expansion: `DataSession.f_root` in
   `test_node_graph_e2e.py::run_node_graph_journey`; directory selection
   in `client.py::connect,list_graphs,_invoke_node`; local index access
   in `destinations.py::list_graphs,create_node`.
G. Patch:

```diff
*** Begin Patch
*** Update File: /home/justin/projects/fragmint/python/src/fragmint/client/registries.py
@@
 """Destination-specific implementations of Fragmint's graph registry."""
 
+import hashlib
 from pathlib import Path
@@
 class LocalGraphRegistry(GraphRegistry):
+    @staticmethod
+    def default_graph_path(registration_root, project_root, account_email):
+        graph_id = "default-" + hashlib.sha256(
+            account_email.strip().lower().encode()
+        ).hexdigest()[:24]
+        graph_root, row = LocalGraphRegistry.select(
+            registration_root, project_root, graph_id, account_email
+        )
+        graph_path = graph_root / "executions" / f"{row.name}.json"
+        if not graph_path.is_file():
+            raise FileNotFoundError(graph_path)
+        return graph_path
+
     def select(registration_root, project_root, graph_id, account_email):
*** Update File: /home/justin/projects/fragmint/python/src/fragmint/client/client.py
@@
     def connect(d_spec):
         d_spec = ConnectionSpec(d_spec)
         d_connection = FragmintConnection({
*** Update File: /home/justin/projects/fragmint/python/tests/test_node_graph_e2e.py
@@
         ConnectionSpec.data_session: DataSession({
             DataSession.f_root: str(d_artifacts),
             DataSession.f_unlocked: True,
*** End Patch
```

H. Copy-paste snippet:

```python
graph_root, row = LocalGraphRegistry.select(
    registration_root, project_root, graph_id, account_email
)
graph_path = graph_root / "executions" / f"{row.name}.json"
if not graph_path.is_file():
    raise FileNotFoundError(graph_path)
return graph_path
```

I. Guard/null/error policy: atomic/fail-fast. Lookup performs no
   creation or implicit index repair.
J. Manual verification: reconnect to the created local graph; inspect
   the same execution file; exercise missing-row and wrong-root failures.

### Complete Diff Appendix

The full Stage 3 implementation draft is item G's single patch.

## Stage 4 — Local node invocation

Proposal Finalization Standard (MANDATORY)
A. Treat stage patches as drafts.
B. Final edits require a complete proposal following
   `/home/justin/projects/product_manager/agent_skills/one_shot/code_proposal.md`.
C. Reuse the local adapter, registry selection, and `FieldSet`.
D. Correct patches that conflict with current source before implementation.

Review Process
A. Review `_NodeMethods.call`, `FieldSet.set_data`, `LocalNodeEntry`,
   and the selected execution JSON.
B. Reconcile node selection and persisted result shape.
C. Apply only a separately approved implementation diff.

Action
A. Replace the local unsupported branch with a call to
   `LocalDestination.execute_node`, using the selected local registry's
   execution path. Keep `GraphRegistry` responsible for selection, not
   method execution.
B. For the first slice, accept `FieldSet.set_data` only when exactly one
   matching graph node exists. Persist its user fields and read back the
   selected graph file. Reject unsupported methods and incompatible
   call-level roots.

Observable Output
A. `connection.FieldSet.set_data(value="hello")` returns the real method
   result and the selected local graph contains the persisted value.

Verification Check
A. Reconnect and read the execution JSON; test zero/multiple matching
   nodes and an unsupported method.

Stage Unit-Test Candidates
A. `test_local_set_data_persists_and_reopens`: invoke through
   `FragmintConnection` on a registered graph using real temporary
   filesystem storage; independently reopen execution JSON and assert
   the saved node value.
B. `test_local_node_method_rejects_ambiguous_or_unsupported`: zero or
   multiple matching nodes, an unsupported method, and an incompatible
   call-level root fail without writing a different graph file.

Draft Calls and Assertions
```python
# Stage 4: graph_path refers to the registered, real execution JSON.
result = connection.FieldSet.set_data(value="hello")
assert result["value"] == "hello"
saved = json.loads(graph_path.read_text(encoding="utf-8"))
assert saved[node_id]["dependencies"]["set_data"]["value"] == "hello"
with pytest.raises(ValueError, match="local_node_method_unsupported"):
    connection.FieldSet.unsupported_method(value="hello")
```

Dependencies
A. Stage 3.

References
A. `docs/fragmint_plan.md`, Stage 4.
B. `nodejobs/nodejobs/dependencies/field_set.py::FieldSet.set_data`.
C. `client.py::_NodeMethods.call,_invoke_node`.
D. `destinations.py::LocalDestination`.

CODE PROPOSAL INJECTION:
A. Source item: generic local node-method surface.
B. Code interpretation: registry selects; local destination executes.
C. Target files: `destinations.py`, `client.py`.
D. Target identifiers: `LocalDestination.execute_node`,
   `FragmintConnection._invoke_node`.
E. Edit instructions: insert local execution before
   `LocalDestination.get_node`; replace only the local unsupported branch.
F. Call-site expansion: `_NodeMethods.call` and `_invoke_node` in
   `client.py`; `LocalNodeEntry` use in `destinations.py::create_node,
   get_node`; final dynamic call in the pinned test. No HTTP adapter edit.
G. Patch:

```diff
*** Begin Patch
*** Update File: /home/justin/projects/fragmint/python/src/fragmint/client/destinations.py
@@
-    @staticmethod
-    def get_node(d_request):
+    @staticmethod
+    def execute_node(graph_path, node_type, method, kwargs):
+        if node_type != "FieldSet" or method != "set_data":
+            raise ValueError("local_node_method_unsupported")
+        graph = json.loads(graph_path.read_text(encoding="utf-8"))
+        matches = [
+            (node_id, LocalNodeEntry(node))
+            for node_id, node in graph.items()
+            if LocalNodeEntry(node).clas == node_type
+        ]
+        if len(matches) != 1:
+            raise ValueError("local_node_selection_ambiguous_or_missing")
+        node_id, node = matches[0]
+        fields = FieldSet({
+            FieldSet.data_session: DataSession({
+                DataSession.f_root: str(graph_path.parent.parent),
+                DataSession.f_unlocked: True,
+            }),
+            FieldSet.cache_path: node.settings.cache_path,
+        })
+        result = fields.set_data(**kwargs)
+        if "error" in result:
+            raise RuntimeError(result["error"])
+        node.dependencies.set_data = {
+            key: value for key, value in result.items() if key != "_as_json"
+        }
+        graph[node_id] = node
+        graph_path.write_text(json.dumps(graph, indent=2) + "\n", encoding="utf-8")
+        saved = LocalNodeEntry(json.loads(
+            graph_path.read_text(encoding="utf-8")
+        )[node_id])
+        if saved.dependencies.set_data != node.dependencies.set_data:
+            raise RuntimeError("local_node_readback_failed")
+        return result
+
+    @staticmethod
+    def get_node(d_request):
*** Update File: /home/justin/projects/fragmint/python/src/fragmint/client/client.py
@@
     def _invoke_node(self, method, *, node_type, data_session, **kwargs):
         if Path(self.spec.host).is_dir():
-            raise ValueError("local_node_execute_not_implemented")
+            if (data_session is not None
+                    and Path(NodeTarget(data_session).root_path).resolve()
+                    != Path(self.spec.host).resolve()):
+                raise ValueError("local_node_override_root_mismatch")
+            registration_root = BaseData({}).do_env_mapping("<<FRAGMINT_ROOT>>")
+            graph_path = LocalGraphRegistry.default_graph_path(
+                registration_root, self.spec.host, self.spec.account.email
+            )
+            return LocalDestination.execute_node(
+                graph_path, node_type, method, kwargs
+            )
*** End Patch
```

H. Copy-paste snippet:

```python
registration_root = BaseData({}).do_env_mapping("<<FRAGMINT_ROOT>>")
graph_path = LocalGraphRegistry.default_graph_path(
    registration_root, self.spec.host, self.spec.account.email
)
return LocalDestination.execute_node(graph_path, node_type, method, kwargs)
```

I. Guard/null/error policy: atomic/fail-fast. No automatic graph creation,
   arbitrary class loading, or HTTP fallback.
J. Manual verification: real FieldSet write; reconnect and inspect
   the same graph node; exercise ambiguity and unsupported-method errors.

### Complete Diff Appendix

The full Stage 4 implementation draft is item G's single patch.

## Stage 5 — HTTP registration and execute boundary

Proposal Finalization Standard (MANDATORY)
A. Treat stage patches as drafts.
B. Final edits require a complete proposal following
   `/home/justin/projects/product_manager/agent_skills/one_shot/code_proposal.md`.
C. Reuse the HTTP adapter and server graph-token contract.
D. Correct patches that conflict with current source before implementation.

Review Process
A. Review `HttpDestination.invoke`, `NodeTarget`, `ExecuteArgs`,
   `_NodeMethods.call`, and `Fragmint.list_graphs`.
B. Reconcile the outbound target against the existing `/cmd` envelope.
C. Apply only a separately approved implementation diff.

Action
A. `FragmintConnection.bind_graph` verifies exactly one remote ID through
   `list_graphs`, then decorates stateless `HttpGraphRegistry.bind` with
   host, account, project root, graph ID, and configured registration root.
B. For HTTP `execute`, select the effective local root's association through
   `HttpGraphRegistry.select`, verify current registration, and build a
   separate `NodeTarget(root_path="<gid-ID->/")`. Preserve the connection
   session and call-level override.

Observable Output
A. Real HTTP `execute` sends a graph token, never a client absolute root.

Verification Check
A. Real `set_data` reaches the registered graph and receives authoritative
   read-back. An absent association fails before HTTP `execute`.

Stage Unit-Test Candidates
A. `test_http_binding_rejects_missing_or_conflicting_association`: use
   real named association files; assert missing and conflicting bindings
   fail distinctly and a reopened record contains no credential token.
B. `test_http_execute_target_uses_selected_override`: a registered
   association produces `<gid-ID->/`; the connection's local session and
   supplied call-level override remain unchanged. An unmapped override
   fails before outbound execute. This unit result does not prove an
   HTTP server write; Stage 8 checks that boundary.

Draft Calls and Assertions
```python
# Stage 5: inspect the association on disk; no fabricated server response.
selected = HttpGraphRegistry.select(
    registration_root, host_url, email, mapped_project_root
)
assert selected.graph_id == remote_graph_id
assert selected.local_root == str(Path(mapped_project_root).resolve())
with pytest.raises(ValueError, match="remote_graph_binding_missing"):
    HttpGraphRegistry.select(
        registration_root, host_url, email, unmapped_project_root
    )
# The connection test must also assert its outbound NodeTarget.root_path
# equals f"<gid-{remote_graph_id}->/" without mutating either local session.
```

Dependencies
A. Stage 2.

References
A. `docs/fragmint_plan.md`, Stage 5.
B. `client.py::Fragmint.list_graphs,FragmintConnection._invoke_node`.
C. `destinations.py::HttpDestination.invoke`.

CODE PROPOSAL INJECTION:
A. Source item: outbound root translation using a server-listed graph ID.
B. Code interpretation: HTTP registry binds/selects; HTTP adapter still
   transports the existing `execute` command.
C. Target file: `client.py`.
D. Target identifiers: `FragmintConnection.bind_graph,_invoke_node`,
   `HttpGraphRegistry.select,bind`.
E. Edit instructions: insert `bind_graph`; replace the HTTP target block
   following the local branch.
F. Call-site expansion: `ExecuteArgs.data_session`, `NodeTarget.root_path`,
   `data_session=` in `client.py::_NodeMethods.call,_invoke_node`; static
   `create_node` already uses a graph token and is not replaced.
G. Patch:

```diff
*** Begin Patch
*** Update File: /home/justin/projects/fragmint/python/src/fragmint/client/client.py
@@
 class FragmintConnection(CachingComponent):
@@
     spec: ConnectionSpec
 
+    def bind_graph(self, graph_id):
+        if Path(self.spec.host).is_dir():
+            raise ValueError("http_graph_binding_requires_http_host")
+        matches = [
+            graph for graph in Fragmint.list_graphs(
+                ListGraphsRequest(self.spec)
+            ) if graph.id == graph_id
+        ]
+        if len(matches) != 1:
+            raise ValueError("remote_graph_not_registered_for_account")
+        registration_root = BaseData({}).do_env_mapping("<<FRAGMINT_ROOT>>")
+        return HttpGraphRegistry.bind(
+            registration_root, self.spec.host, self.spec.account.email,
+            self.data_session.get_root(), graph_id,
+        )
+
     def __getattr__(self, name):
@@
-        if data_session is None:
-            data_session = NodeTarget({
+        if data_session is None:
+            target = NodeTarget({
                 NodeTarget.root_path: self.data_session.get_root(),
                 NodeTarget.cache_path: self.cache_path,
                 NodeTarget.class_path: "",
                 NodeTarget.class_name: node_type,
             })
+        else:
+            target = NodeTarget(data_session)
+        registration_root = BaseData({}).do_env_mapping("<<FRAGMINT_ROOT>>")
+        selected = HttpGraphRegistry.select(
+            registration_root, self.spec.host,
+            self.spec.account.email, target.root_path
+        )
+        if len([
+            graph for graph in Fragmint.list_graphs(
+                ListGraphsRequest(self.spec)
+            ) if graph.id == selected.graph_id
+        ]) != 1:
+            raise ValueError("remote_graph_not_registered_for_account")
+        outbound = NodeTarget({
+            NodeTarget.root_path: f"<gid-{selected.graph_id}->/",
+            NodeTarget.cache_path: target.cache_path,
+            NodeTarget.class_path: target.class_path,
+            NodeTarget.class_name: node_type,
+        })
         return Fragmint.invoke(self.spec, "execute", ExecuteArgs({
-            ExecuteArgs.data_session: data_session,
+            ExecuteArgs.data_session: outbound,
             ExecuteArgs.name: method,
             ExecuteArgs.args: kwargs,
         }))
*** End Patch
```

H. Copy-paste snippet:

```python
registration_root = BaseData({}).do_env_mapping("<<FRAGMINT_ROOT>>")
selected = HttpGraphRegistry.select(
    registration_root, self.spec.host,
    self.spec.account.email, target.root_path
)
outbound = NodeTarget({
    NodeTarget.root_path: f"<gid-{selected.graph_id}->/",
    NodeTarget.cache_path: target.cache_path,
    NodeTarget.class_path: target.class_path,
    NodeTarget.class_name: node_type,
})
```

I. Guard/null/error policy: atomic/fail-fast. Missing binding or server
   registration fails before `execute`; `list_graphs` may itself use HTTP.
J. Manual verification: bind a listed ID; execute real HTTP `set_data`;
   read back server data; use an unmapped override and confirm failure
   before `execute`.

### Complete Diff Appendix

The full Stage 5 implementation draft is item G's single patch.

## Stage 6 — Transfer and explicit destination selection

Proposal Finalization Standard (MANDATORY)
A. Treat stage patches as drafts.
B. Final edits require a complete proposal following
   `/home/justin/projects/product_manager/agent_skills/one_shot/code_proposal.md`.
C. Reuse existing transfers and registration read-back.
D. Correct patches that conflict with current source before implementation.

Review Process
A. Review `upload_graph`, `download_graph`, package provenance, and
   `HttpGraphRegistry.bind`.
B. Reconcile returned IDs with the selected destination.
C. Apply only a separately approved implementation diff.

Action
A. Keep transfer, integrity, and byte-read-back behavior unchanged.
B. Preserve downloaded `source_graph_id` as package provenance; do not
   add an indexed local row or HTTP binding during download.
C. After successful upload and `list_graphs` read-back, explicitly bind
   the new ID when the caller chooses that HTTP destination; binding
   does not set a current registry selection.

Observable Output
A. Upload's new remote ID remains distinct from package provenance.
   Neither cache is implicitly overwritten by transfer.

Verification Check
A. Real upload → download → graph and asset byte comparison; reconnect
   and read the explicitly selected HTTP association.

Stage Unit-Test Candidates
A. `test_download_provenance_does_not_bind`: after writing a downloaded
   package to temporary storage, assert `source_graph_id` remains
   provenance and no local index row or HTTP binding appears implicitly.
B. `test_post_upload_selection_uses_new_id`: explicit binding uses the
   newly returned, verified destination ID rather than the package
   source ID. Failed installation or registration read-back leaves the
   prior association unchanged. Stage 8 checks real transfer bytes.

Draft Calls and Assertions
```python
# Stage 6: d_restored is the actual upload result, not package provenance.
assert d_restored.id != source_graph_id
assert any(graph.id == d_restored.id for graph in listed_graphs)
bound = connection.bind_graph(d_restored.id)
assert bound.graph_id == d_restored.id
assert bound.graph_id != source_graph_id
```

Dependencies
A. Stages 2 and 5.

References
A. `docs/fragmint_plan.md`, Stage 6.
B. `client.py::upload_graph,download_graph,upload_graph_file`.
C. `test_node_graph_e2e.py::run_node_graph_journey`.

CODE PROPOSAL INJECTION:
A. Source item: transfer result and destination association.
B. Code interpretation: keep transfer code; explicitly bind its verified
   returned ID for the HTTP journey.
C. Target file: `python/tests/test_node_graph_e2e.py`.
D. Target identifier: `run_node_graph_journey`.
E. Edit instructions: add the HTTP-only selection after successful upload.
F. Call-site expansion: `upload_graph`, `download_graph`, and
   `source_graph_id` in `client.py`, `destinations.py`, and the pinned test;
   no Node MCP call site changes.
G. Patch:

```diff
*** Begin Patch
*** Update File: /home/justin/projects/fragmint/python/tests/test_node_graph_e2e.py
@@
     assert d_restored.id != d_graph_id
+    if not Path(destination).is_dir():
+        d_binding = d_connection.bind_graph(d_restored.id)
+        assert d_binding.graph_id == d_restored.id
     d_restored_download = d_connection.run(__command=["download_graph"], payload={
*** End Patch
```

H. Copy-paste snippet:

```python
if not Path(destination).is_dir():
    d_binding = d_connection.bind_graph(d_restored.id)
    assert d_binding.graph_id == d_restored.id
```

I. Guard/null/error policy: atomic/fail-fast. Failed installation or
   read-back does not reach binding; conflict is surfaced.
J. Manual verification: compare real downloaded bytes, then reconnect
   and inspect the selected HTTP association and unchanged local index.

### Complete Diff Appendix

The full Stage 6 implementation draft is item G's single patch.

## Stage 7 — (DOCS) Document the registry interface

Proposal Finalization Standard (MANDATORY)
A. Treat stage proposals as drafts.
B. Final edits require a complete proposal following
   `/home/justin/projects/product_manager/agent_skills/one_shot/code_proposal.md`.
C. Describe implemented behavior only.
D. Correct claims that conflict with runtime evidence.

Action
A. Update `docs/python/client.md` with stateless `select`/`bind`,
   connection-decorated context, project-local `fragmint/graph_index` and
   `fragmint/graphs`, user-root inventory and HTTP associations, required
   `FRAGMINT_ROOT`, call-level overrides, and HTTP graph-token transport.

Observable Output
A. The documented API matches the implemented Fragmint connection.

Verification Check
A. Compare each example and error condition with applied source and
   the pinned test. Do not describe Node MCP server changes.

Stage Test Candidates
A. Documentation gate, not a new runtime unit test: compare documented
   registry signatures, `FRAGMINT_ROOT`, named paths, call-level override,
   and error examples with applied source and Stage 2–6 test results.
   Record mismatches before marking Stage 7 complete.

Dependencies
A. Stages 2–6.

References
A. `docs/python/client.md`.
B. `python/src/fragmint/client/registries.py`.
C. `docs/fragmint_plan.md`.

## Stage 8 — (TEST) Real local and HTTP acceptance

Proposal Finalization Standard (MANDATORY)
A. Treat stage proposals as drafts.
B. Final edits require a complete proposal following
   `/home/justin/projects/product_manager/agent_skills/one_shot/code_proposal.md`.
C. Use the pinned real-system fixture and test.
D. Correct expected results against observed service and disk data.

Action
A. Finish the test proposal in `python/tests/test_node_graph_e2e.py`:
   rejection when either inventory or project index lacks the graph;
   local indexed resolution and reconnect;
   standalone registry calls; HTTP binding isolation;
   local and HTTP `set_data`; call-level override; transfer byte read-back.
B. Do not import or construct `FieldSet` in the test or infer graph ID
   from a node result. Run only with separate test authorization.

Observable Output
A. Actual local filesystem and server read-back demonstrate persisted
   values and distinct graph IDs.

Verification Check
A. Real `/cmd`, authentication, stored data, and downloads are exercised;
   no substituted response or identity counts as acceptance.

Stage Acceptance-Test Candidates
A. In `python/tests/test_node_graph_e2e.py`, verify an inventory-known,
   project-indexed local graph writes a value and a reopened connection
   reads it from the persisted execution file.
B. Verify real HTTP `set_data` uses the selected graph token and
   authoritative server read-back shows the value. Repeat with a mapped
   call-level `data_session` override and reject an unmapped one.
C. Verify upload returns a new remote ID distinct from package
   `source_graph_id`; download it and compare graph and asset bytes.
   Obtain graph IDs from `list_graphs`, not node results. Do not import
   or construct `FieldSet` in this pinned test.
D. Record the actual backend, authentication boundary, filesystem files,
   server read-back, and test output. Fabricated responses or identities
   do not count as acceptance evidence.

Draft Calls and Assertions
```python
# Stage 8: extend the existing pytest journey and DEBUG-gated PROOF style.
d_default_graphs = [
    graph for graph in d_connection.run(__command=["list_graphs"])
    if graph.name == "Default"
]
assert len(d_default_graphs) == 1
d_graph_id = d_default_graphs[0].id
d_output = d_connection.FieldSet.set_data(value="hello")
assert d_output["value"] == "hello"
dprint(f"PROOF FieldSet result: graph_id={d_graph_id!r} value={d_output['value']!r}")
# Next: independently read back the persisted value from the selected
# local execution file or the real server. The return value alone is
# not authoritative read-back.
```

Dependencies
A. Stages 2–7.

References
A. `python/tests/test_node_graph_e2e.py`.
B. `docs/fragmint_plan.md`, pinned journey.

## Completion

The task completes when the approved runtime stages and pinned real-system
test demonstrate local and HTTP graph selection, persistence, and read-back.
