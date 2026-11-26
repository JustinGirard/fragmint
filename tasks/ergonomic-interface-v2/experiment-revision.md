# Fragmint — Ergonomic Interface V2 Experiment: complete proposed edit (review only)

Supervisor goal: [ergonomic interface guide](task.md). Selected loop task: [V2 experiment](fragmint-ergonomic-v2-plan.md). Remaining gaps: [ergonomic review](remaining%20ergonomic%20ideas.md).

Test-review gate: every new or changed destination-dependent case must
exercise both real local and real remote behavior; flag one-sided coverage
as critical. See [`docs/development.md`](../../docs/development.md).

This revision supersedes the *implementation scope* of `tasks/ergonomic-interface-v2/fragmint-ergonomic-v2-plan.md`; it does not alter the previously saved source draft. No SDK/test change has been applied and no test has run for this revision.

## Scope and source evidence

Only add `python/tests/test_ergonomic_usage_v2.py` and additive wrappers in `python/src/fragmint/client/client.py`. Leave `python/tests/test_ergonomic_usage.py` entirely unchanged. Preserve existing credentials, session creation, registration root, class map, graph binding, Node MCP commands, persistence and typed interfaces.

Actual source: `models.py:8-43` requires account and session for `ConnectionSpec`, and `NodeDefinition.fields` is required; therefore the V2 test still supplies a real account, `DataSession`, and `fields`. `client.py:114-123` constructs the connection; `client.py:405-492` and `destinations.py:359-419` create a node in the default graph. `client.py:531-548` binds a remote graph using existing registry rules; `client.py:550-601` binds and executes node methods. `_NodeMethods.__getattr__` at `client.py:50-57` already converts dictionary payloads via `BaseData(data)`: no method-input converter is needed. `client.py:60-75` currently makes typed static calls by reconnecting from the supplied spec; the proposed static V2 call instead reuses the explicitly supplied connection. The original test helper at `test_ergonomic_usage.py:31-51` already verifies the actual local/remote persisted data; reuse it unchanged in the replica.

## Proposed surface

```python
db = Fragmint.connect_v2(
    destination, account=test_account.credentials,
    data_session=DataSession({DataSession.f_root: str(session_root), DataSession.f_unlocked: True}),
    execute_class_map=class_map,  # local only; existing explicit class mapping
)
node = db.create_node_v2("FieldSet", name="Profile", fields={"title": "Initial", "count": 1})
fs = db.FieldSet_v2(node.id)
fs.set_data({"value": "hello"})
# Static variant: Fragmint.FieldSet_v2(node.id, connection=db)
```

The V2 `connect` signature requires the *existing* account and data session, with an optional existing class map. There is no `host=` static form in this experiment: without passing an existing session and local class map it would misleadingly suggest independent default resolution. `bind_default_graph_v2()` names a small authenticated convenience: after creation it reads the account's graphs and binds its unique `Default` record on the existing connection for remote execution; it does not change association semantics. The local branch relies on existing default-graph selection. The test retains `FRAGMINT_ROOT` as existing test isolation.

## Stage 1 — Test-only replica

Context: (A) atomic operation. Expected absence: none for the supplied real host/account/session. Failure policy: fail-fast. Add only the new test file from the appendix; keep the original file untouched. Initial red collection/execution is expected until Stage 2; running tests requires separate authorization. Verification: two parametrized scenarios × local/remote; same values, assertions, and physical helper as the original. The direct-run block uses the original pytest convention and gated `PROOF` output.

## Stage 2 — Additive convenience wrappers

Context: (A) atomic operation. Expected absence: no account or session default is inferred; missing default graph before node creation is not accepted. Failure policy: fail-fast. Add `Fragmint.connect_v2` next to `connect`; add the static `_v2` branch before legacy `FragmintMeta.__getattr__` dispatch; add `FragmintConnection.create_node_v2`, `bind_default_graph_v2`, `_bind_node_v2` and `_v2` alias handling adjacent to `bind_graph` / `__getattr__`. Do not replace existing methods. Verification: authorized original tests remain operational; authorized V2 test reaches real storage for the same four cases.

## Notes and rationale

- Explicit identity, session and local class map are retained because existing source requires them. This is a modest experiment, not the credential-free or auto-discovery interface suggested earlier.
- `FieldSet_v2` does not introduce a new execution engine: it delegates to the existing `_NodeMethods` factory and `_invoke_node` path. Dictionary arguments already work in that shared path.
- The static V2 variant requires `connection=db`. The test first binds the remote default graph on **that same connection**, rather than on a discarded one. No new remote graph association semantics or independent static host-only setup is implied.
- `bind_default_graph_v2` requires exactly one account-owned `Default` graph; it must fail if zero or multiple are returned. Existing node creation supplies that graph before the bind.
- Node ID is used as the existing `NodeTarget.cache_path` value; name resolution, non-default graph routing, procedural resource calls, implicit local identity, and promotion are outside scope.
- This test imports the original private persistence helper intentionally to keep physical proof **identical** and the original file unchanged. It does not strengthen the helper's account-wide glob; doing so would expand the requested acceptance scope.
- Standards anchor: `/home/justin/projects/justin_skills/nodejobs/clients/BaseDataDeveloperGuide.md`; existing typed request models retain validation ownership.

## Manual test checklist (proposed commands; do not run on document approval alone)

A. Run V2 file with existing real Node MCP host fixtures; expect local/remote × instance/static to pass and print the retained storage proof.
B. Run the original ergonomic test unchanged; expect its four parametrized cases to pass.
C. Run the existing Fragmint Python suite as separately authorized; compare with the earlier 18-pass baseline, without claiming that historical result verifies this proposal.

## On approval

Apply exactly the two-file patch below. Code edit approval does not approve tests, builds, or source-control operations. Review and authorize verification separately.

## On revision request

Revise this complete proposal and its full two-file patch together; do not apply partial changes.

## Complete Diff Appendix

The following is one proposed `apply_patch` payload, not an applied change:

```diff
*** Begin Patch
*** Update File: /home/justin/projects/fragmint/python/src/fragmint/client/client.py
@@
 class FragmintMeta(type):
     def __getattr__(cls, name):
         if name.startswith("_"):
             raise AttributeError(name)
+        if name.endswith("_v2"):
+            node_type = name[:-3]
+            def bind(node_id, *, connection):
+                if not isinstance(connection, FragmintConnection):
+                    raise TypeError("connection_must_be_fragmint_connection")
+                return connection._bind_node_v2(node_type, node_id)
+            return bind
         def invoke(method, data):
@@
     def connect(d_spec):
         d_spec = ConnectionSpec(d_spec)
         d_connection = FragmintConnection({
             CachingComponent.data_session: d_spec.data_session,
             CachingComponent.cache_path: ".fragmint-client",
             FragmintConnection.spec: d_spec,
         })
         d_connection.awake()
         return d_connection
 
+    @staticmethod
+    def connect_v2(host, *, account, data_session, execute_class_map=None):
+        return Fragmint.connect(ConnectionSpec({
+            ConnectionSpec.host: str(host),
+            ConnectionSpec.account: account,
+            ConnectionSpec.data_session: data_session,
+            ConnectionSpec.execute_class_map: execute_class_map,
+        }))
+
     @staticmethod
     def invoke(d_request, command_id, data):
@@
     def bind_graph(self, graph_id, *, project_root=None):
         registration_root = GraphRegistry.registration_root()
         root = project_root or self.data_session.get_root()
         if Path(self.spec.host).is_dir():
             return LocalGraphRegistry.bind(
                 registration_root, self.spec.host, graph_id,
                 self.spec.account.email,
             )
         matching = [
             graph for graph in Fragmint.list_graphs(ListGraphsRequest(self.spec))
             if graph.id == graph_id
         ]
         if len(matching) != 1:
             raise ValueError("remote_graph_not_registered_for_account")
         return HttpGraphRegistry.bind(
             registration_root, self.spec.host, self.spec.account.email,
             root, graph_id,
         )
 
+    def create_node_v2(self, node_type, *, name, fields):
+        return Fragmint.create_node(CreateNodeRequest({
+            CreateNodeRequest.host: self.spec.host,
+            CreateNodeRequest.account: self.spec.account,
+            CreateNodeRequest.node: {
+                NodeDefinition.type: node_type,
+                NodeDefinition.name: name,
+                NodeDefinition.fields: fields,
+            },
+        }))
+
+    def bind_default_graph_v2(self):
+        graphs = Fragmint.list_graphs(ListGraphsRequest(self.spec))
+        matching = [graph for graph in graphs if graph.name == "Default"]
+        if len(matching) != 1:
+            raise ValueError("default_graph_not_unique")
+        return self.bind_graph(matching[0].id)
+
+    def _bind_node_v2(self, node_type, node_id):
+        if not isinstance(node_id, str) or not node_id:
+            raise ValueError("node_id_required")
+        return getattr(self, node_type)(BaseData({NodeTarget.cache_path: node_id}))
+
     def __getattr__(self, name):
         if name.startswith("_"):
             raise AttributeError(name)
+        if name.endswith("_v2"):
+            return partial(self._bind_node_v2, name[:-3])
         return _NodeMethods(
*** Update File: /home/justin/projects/fragmint/python/src/fragmint/client/client.py
@@
 from .models import (
     ConnectionSpec, CreateNodeRequest, DownloadBytesResult, DownloadGraphRequest,
     DownloadTicketResult, GraphDownloadReceipt, GraphFileResult, GraphListResult,
     GraphNodeEntry, GraphOperationResult, GraphReadResult, GraphRecord,
     GraphRegistrationResult, GraphUploadReceipt, GetNodeRequest, HttpInvokeRequest,
     ListGraphsRequest, NodeDetail, NodeRecord, PreparedDownload, InstallResult,
-    UploadGraphFileRequest, UploadGraphRequest, UploadResult,
+    NodeDefinition, UploadGraphFileRequest, UploadGraphRequest, UploadResult,
 )
*** Add File: /home/justin/projects/fragmint/python/tests/test_ergonomic_usage_v2.py
+"""V2 side-by-side ergonomic replica using the real local and HTTP destinations."""
+
+from pathlib import Path
+
+import dotenv
+import pytest
+
+from ai_services.nodes import field_set
+from nodejobs.dependencies.BaseSession import DataSession
+
+from fragmint import Fragmint
+from test_ergonomic_usage import _assert_saved_value
+
+
+DEBUG = True
+
+
+def dprint(*args, **kwargs):
+    if DEBUG:
+        print(*args, **kwargs)
+
+
+@pytest.mark.parametrize("destination_kind", ("local", "remote"))
+def test_bound_fieldset_set_data_persists_v2(
+    host, test_account, monkeypatch, destination_kind
+):
+    root = Path(host.root)
+    monkeypatch.setenv("FRAGMINT_ROOT", str(root / "fragmint_root"))
+    project = root / "ergonomic-project"
+    if destination_kind == "local":
+        project.mkdir()
+    destination = project if destination_kind == "local" else host.url
+    account = test_account.credentials
+    connection = Fragmint.connect_v2(
+        destination,
+        account=account,
+        data_session=DataSession({
+            DataSession.f_root: str(root / "ergonomic-session"),
+            DataSession.f_unlocked: True,
+        }),
+        execute_class_map=(
+            {"FieldSet": str(Path(field_set.__file__).resolve())}
+            if destination_kind == "local" else None
+        ),
+    )
+    created = connection.create_node_v2(
+        "FieldSet", name="Profile", fields={"title": "Initial", "count": 1},
+    )
+    if destination_kind == "remote":
+        connection.bind_default_graph_v2()
+    fs = connection.FieldSet_v2(created.id)
+    result = fs.set_data({"value": "hello"})
+    assert result["value"] == "hello"
+    _assert_saved_value(host, root, destination, account, created, "hello")
+    dprint(
+        f"PROOF ergonomic V2 FieldSet persisted: destination={destination_kind!r} "
+        f"node_id={created.id!r} value={result['value']!r}"
+    )
+
+
+@pytest.mark.parametrize("destination_kind", ("local", "remote"))
+def test_static_bound_fieldset_set_data_persists_v2(
+    host, test_account, monkeypatch, destination_kind
+):
+    root = Path(host.root)
+    monkeypatch.setenv("FRAGMINT_ROOT", str(root / "fragmint_root"))
+    project = root / "static-ergonomic-project"
+    if destination_kind == "local":
+        project.mkdir()
+    destination = project if destination_kind == "local" else host.url
+    account = test_account.credentials
+    connection = Fragmint.connect_v2(
+        destination,
+        account=account,
+        data_session=DataSession({
+            DataSession.f_root: str(root / "static-ergonomic-session"),
+            DataSession.f_unlocked: True,
+        }),
+        execute_class_map=(
+            {"FieldSet": str(Path(field_set.__file__).resolve())}
+            if destination_kind == "local" else None
+        ),
+    )
+    created = connection.create_node_v2(
+        "FieldSet", name="Profile", fields={"title": "Initial", "count": 1},
+    )
+    if destination_kind == "remote":
+        connection.bind_default_graph_v2()
+    fs = Fragmint.FieldSet_v2(created.id, connection=connection)
+    result = fs.set_data({"value": "hello"})
+    assert result["value"] == "hello"
+    _assert_saved_value(host, root, destination, account, created, "hello")
+    dprint(
+        f"PROOF static ergonomic V2 FieldSet persisted: destination={destination_kind!r} "
+        f"node_id={created.id!r} value={result['value']!r}"
+    )
+
+
+if __name__ == "__main__":
+    dotenv.load_dotenv()
+    raise SystemExit(pytest.main([__file__]))
*** End Patch
```
