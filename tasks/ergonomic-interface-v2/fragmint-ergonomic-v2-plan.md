# Fragmint — Ergonomic Interface V2 Experiment (selected loop task)

Supervisor goal: [ergonomic interface guide](task.md). Remaining developer-facing gaps: [ergonomic review](remaining%20ergonomic%20ideas.md). This selected experiment and its [execution progress](fragmint-ergonomic-v2-plan_progress.md) remain the bounded loop record, not acceptance of the broader goal.

Test-review gate: each new or changed destination-dependent case must run
against real local and real remote targets; flag one-sided coverage as
critical. See [`docs/development.md`](../../docs/development.md).

## Active scope and authority

The owner's later **Fragmint — Ergonomic Interface V2 Experiment**
instruction supersedes the broader draft at
`/home/justin/projects/fragmint/tasks/ergonomic-interface-v2/task.md`.
The complete source-grounded proposed edit for this experiment is at
`/home/justin/projects/fragmint/tasks/ergonomic-interface-v2/experiment-revision.md`.
That document is a review artifact, not a second loop task or edit approval.
This file is the **one selected loop task**; its peer
`fragmint-ergonomic-v2-plan_progress.md` is its execution record.

## Start situation

`python/tests/test_ergonomic_usage.py` contains two scenarios, each
parametrized over local and remote destinations. It uses real fixtures,
node creation, instance/static FieldSet execution, returned-value assertions,
and physical persistence verification. The original test is unchanged.
The separately approved Stage 1 replica has been added at
`python/tests/test_ergonomic_usage_v2.py`. The replacement Stage 2 SDK
wrappers were approved and added at `python/src/fragmint/client/client.py`.
Stage 3 real-fixture verification passed: four V2 cases, four unchanged
original cases, and 22 tests in the full Python suite.

## Final goal

Add `python/tests/test_ergonomic_usage_v2.py` as a materially simpler,
functionally equivalent replica. Add only thin, versioned convenience
wrappers to existing Fragmint Python classes. Preserve the original test,
typed methods, request contracts, authentication, session and graph semantics,
class mapping, local/remote routing, persistence, and security policy.
Do not promote V2 names during this experiment.

## Stage 1 — Review the bounded V2 replica proposal

Proposal Finalization Standard (MANDATORY)
A. Treat the proposed code as a draft, not implementation authority.
B. Before any code edit, present a complete final stage proposal compliant
   with `/home/justin/projects/product_manager/agent_skills/one_shot/code_proposal.md`.
C. Prefer existing call paths over new architecture.
D. Reconcile any draft/source mismatch before requesting edit approval.

Action
A. Review both existing scenarios in `python/tests/test_ergonomic_usage.py`.
B. Review the full proposed new test in
   `tasks/ergonomic-interface-v2/experiment-revision.md`.
C. Keep the same fixtures, local/remote parameterization, node creation,
   instance/static execution, returned-value checks and physical proof.
D. Propose an exact **new-file-only** test diff for owner approval.

Observable output
A. A complete proposed `python/tests/test_ergonomic_usage_v2.py` containing
   the two equivalent scenarios; no change to the original test.

Verification check
A. Side-by-side review shows no added scenario, overwrite, reconnection,
   graph-isolation or identity-management acceptance requirement.

Dependencies
A. Owner approval of the exact test-file diff before writing it.

References
A. `python/tests/test_ergonomic_usage.py`.
B. `tasks/ergonomic-interface-v2/experiment-revision.md`.

Stage 1 approved code record — the new test file below was applied exactly
as separately approved. This embedded patch is retained as the stage record,
not a request to apply it again:

```diff
*** Begin Patch
*** Add File: /home/justin/projects/fragmint/python/tests/test_ergonomic_usage_v2.py
"""V2 side-by-side ergonomic replica using the real local and HTTP destinations."""

from pathlib import Path

import dotenv
import pytest

from ai_services.nodes import field_set
from nodejobs.dependencies.BaseSession import DataSession

from fragmint import Fragmint
from test_ergonomic_usage import _assert_saved_value


DEBUG = True


def dprint(*args, **kwargs):
    if DEBUG:
        print(*args, **kwargs)


@pytest.mark.parametrize("destination_kind", ("local", "remote"))
def test_bound_fieldset_set_data_persists_v2(
    host, test_account, monkeypatch, destination_kind
):
    root = Path(host.root)
    monkeypatch.setenv("FRAGMINT_ROOT", str(root / "fragmint_root"))
    project = root / "ergonomic-project"
    if destination_kind == "local":
        project.mkdir()
    destination = project if destination_kind == "local" else host.url
    account = test_account.credentials
    connection = Fragmint.connect_v2(
        destination,
        account=account,
        data_session=DataSession({
            DataSession.f_root: str(root / "ergonomic-session"),
            DataSession.f_unlocked: True,
        }),
        execute_class_map=(
            {"FieldSet": str(Path(field_set.__file__).resolve())}
            if destination_kind == "local" else None
        ),
    )
    created = connection.create_node_v2(
        "FieldSet", name="Profile", fields={"title": "Initial", "count": 1},
    )
    if destination_kind == "remote":
        connection.bind_default_graph_v2()
    fs = connection.FieldSet_v2(created.id)
    result = fs.set_data({"value": "hello"})
    assert result["value"] == "hello"
    _assert_saved_value(host, root, destination, account, created, "hello")
    dprint(
        f"PROOF ergonomic V2 FieldSet persisted: destination={destination_kind!r} "
        f"node_id={created.id!r} value={result['value']!r}"
    )


@pytest.mark.parametrize("destination_kind", ("local", "remote"))
def test_static_bound_fieldset_set_data_persists_v2(
    host, test_account, monkeypatch, destination_kind
):
    root = Path(host.root)
    monkeypatch.setenv("FRAGMINT_ROOT", str(root / "fragmint_root"))
    project = root / "static-ergonomic-project"
    if destination_kind == "local":
        project.mkdir()
    destination = project if destination_kind == "local" else host.url
    account = test_account.credentials
    connection = Fragmint.connect_v2(
        destination,
        account=account,
        data_session=DataSession({
            DataSession.f_root: str(root / "static-ergonomic-session"),
            DataSession.f_unlocked: True,
        }),
        execute_class_map=(
            {"FieldSet": str(Path(field_set.__file__).resolve())}
            if destination_kind == "local" else None
        ),
    )
    created = connection.create_node_v2(
        "FieldSet", name="Profile", fields={"title": "Initial", "count": 1},
    )
    if destination_kind == "remote":
        connection.bind_default_graph_v2()
    fs = Fragmint.FieldSet_v2(created.id, connection=connection)
    result = fs.set_data({"value": "hello"})
    assert result["value"] == "hello"
    _assert_saved_value(host, root, destination, account, created, "hello")
    dprint(
        f"PROOF static ergonomic V2 FieldSet persisted: destination={destination_kind!r} "
        f"node_id={created.id!r} value={result['value']!r}"
    )


if __name__ == "__main__":
    dotenv.load_dotenv()
    raise SystemExit(pytest.main([__file__]))
*** End Patch
```

## Stage 2 — Review and add thin V2 wrappers

Proposal Finalization Standard (MANDATORY)
A. Treat the proposed code as a draft, not implementation authority.
B. Before any code edit, present a complete final stage proposal compliant
   with `/home/justin/projects/product_manager/agent_skills/one_shot/code_proposal.md`.
C. Prefer existing call paths over new architecture.
D. Reconcile any draft/source mismatch before requesting edit approval.

Review Process
A. Recheck `Fragmint`, `FragmintMeta`, `FragmintConnection`, `_NodeMethods`,
   `ConnectionSpec`, `NodeDefinition`, and existing graph binding.
B. Present one complete additive wrapper diff for owner approval.
C. Apply only the approved diff; preserve all original methods.

Action
A. Use existing typed models to normalize connection and node-creation
   arguments; retain required account, session and local class-map inputs.
B. Delegate `connection.FieldSet_v2(node.id)` and
   `Fragmint.FieldSet_v2(node.id, connection=db)` to existing bound execution.
C. Use existing remote default-graph binding rather than changing graph
   associations or routing. Do not add a dictionary-payload converter if
   `_NodeMethods` already supplies the required conversion.

Observable output
A. Only additive wrappers in `python/src/fragmint/client/client.py`;
   the original typed interface remains operational.

Verification check
A. V2 connection and graph binding use shared private implementations;
   V2 resource operations use existing `graph_ops` command dispatch, not
   legacy public method calls. Dynamic binding retains `_NodeMethods`
   and `_invoke_node` execution paths.

Dependencies
A. Separate approval of the exact wrapper diff. Approval of this task
   does not approve SDK edits.

References
A. `python/src/fragmint/client/client.py`.
B. `python/src/fragmint/client/models.py`.
C. `tasks/ergonomic-interface-v2/experiment-revision.md`.

Stage 2 approved code record: the replacement diff was applied to
`python/src/fragmint/client/client.py`. `Fragmint.connect` and
`connect_v2` share `_connect_spec`; `FragmintConnection.bind_graph` and
`bind_default_graph_v2` share `_bind_graph`. `create_node_v2` dispatches
through `graph_ops.create_node`, and `bind_default_graph_v2` lists via
`graph_ops.list_graphs` before binding. Generic `_v2` executable aliases
bind through `_bind_node_v2` and the existing execution path. The earlier
embedded patch delegating V2 to legacy public methods was withdrawn and
is not the implemented change. See the peer progress file for verification
results; this record is not an instruction to reapply the SDK edit.

## Stage 3 — Verify equivalence on the real system

Proposal Finalization Standard (MANDATORY)
A. Treat verification commands as proposed until authorized.
B. Preserve the approved code scope.
C. Use the existing real local and Node MCP HTTP fixtures.
D. Report observed results rather than presumed success.

Action
A. When separately authorized, run the V2 replica, unchanged original
   ergonomic tests, and existing Python regression tests.
B. Compare the two files' scenario results and actual persistence checks.
C. Diagnose a failure within the bounded wrapper/test scope; propose any
   correction separately rather than changing architecture or assertions.

Observable output
A. Recorded command outputs and a side-by-side equivalence finding, or
   an exact failure and next approval-ready correction.

Verification check
A. Both files' local/remote instance/static cases pass with physical
   persistence proof, and existing tests pass without modification.

Dependencies
A. Approved Stage 1 and Stage 2 edits; separate authorization to run tests.

References
A. `python/tests/test_ergonomic_usage.py`.
B. `python/tests/test_ergonomic_usage_v2.py` (added in Stage 1; verified in Stage 3).
C. `python/tests/conftest.py`.

Complete Stage 3 action proposal — commands only; separate authorization
required after approved Stage 1 and Stage 2 code edits. Run from
`/home/justin/projects/fragmint/python`, using the real fixtures and the
documented environment-loading path:

```sh
source /home/justin/projects/venv/bin/activate
PYTHONPATH=/home/justin/projects/ai_services dotenv -f /home/justin/projects/appfactory/.env run -- python -m pytest -q tests/test_ergonomic_usage_v2.py
PYTHONPATH=/home/justin/projects/ai_services dotenv -f /home/justin/projects/appfactory/.env run -- python -m pytest -q tests/test_ergonomic_usage.py
PYTHONPATH=/home/justin/projects/ai_services dotenv -f /home/justin/projects/appfactory/.env run -- python -m pytest -q
```

Record each actual exit result, the four parametrized cases in each ergonomic
file, and their returned-value and physical-persistence assertions. Compare
the full-suite result with the earlier 18-pass historical baseline without
treating that baseline as V2 evidence. Do not substitute credentials, host
responses, persistence records, or test assertions.

## Out of scope

No changes to authentication, account identity, session management, graph
identity or registration, filesystem layout, routing, class discovery,
persistence, security or existing request contracts. No new scenarios,
repeated writes, reconnection, graph isolation, procedural expansion,
non-default graph support, or canonical-name promotion.

## Historical plan — inactive

Everything below this heading is the superseded v0 planning record.
Its seven stages, proposed test target and acceptance matrix are **not**
instructions for this loop. The three stages above are the complete active
task. Preserve the history for review; do not execute it.

## Start situation

`Fragmint.connect(ConnectionSpec)` requires a typed account and `DataSession`; `FragmintConnection` dynamically exposes executable classes, while `FragmintMeta` dynamically creates static factories. `python/tests/test_ergonomic_usage.py` contains two real local/remote parametrized typed tests and an independent storage read, but no V2 test. No V2 implementation or acceptance result is approved.

## Goal

After independently approved, incremental changes, a minimal local or authenticated remote V2 connection creates a FieldSet node, binds it by ID, accepts a dictionary payload, persists twice, and reads the latest value after reconnection for each instance/static combination. Existing typed usage remains valid. Later approved stages add graph/name/procedural conveniences and eventually promote public names. The present plan is a planning artifact, **not** implementation authority.

## Evidence and boundary decisions (research completed for v0)

| Source | Verified mechanism | Consequence |
| --- | --- | --- |
| `python/src/fragmint/client/client.py:38-75` | `_NodeMethods` wraps arguments in `BaseData`; `FragmintMeta.__getattr__` extracts a `ConnectionSpec` from call data and reconnects. | V2 static aliases must construct their own independent connection; preserve the existing typed static path. |
| `client.py:114-123,508-619` | `connect` constructs `FragmintConnection`, whose `__getattr__` routes to `_invoke_node`; `_dispatch` delegates typed resource requests from the static command map. | Add versioned methods and dynamic aliases on existing classes; do not duplicate a transport or invent a global connection. |
| `client.py:559-601`; `registries.py:127-180` | Remote execute selects a disk-persisted `HttpGraphRegistry` association keyed by host, email and session root; binding on a discarded connection can affect a later connection sharing that root. | Replace that V2 coupling with per-connection context after an independently reviewed routing design; do not change the old typed binding silently. |
| `client.py:405-492`; `destinations.py:359-419` | Static local/remote `create_node` targets an account-derived **default** graph. | A wrapper cannot honestly promise selected non-default graph creation merely by adding a `graph` parameter; separate underlying graph-aware change is required. |
| `client.py:559-578`; `destinations.py:267-317` | Local execution demands `execute_class_map` and an existing graph; its class path is imported from the map. | Local auto-discovery must be registry-backed/approved, not a hardcoded `field_set.py` path. |
| `models.py:8-43`; `registries.py:16-29` | `ConnectionSpec` requires host/account/session; `GraphRegistry.registration_root()` requires `FRAGMINT_ROOT`. | Resolve identity, session security, and registration-root policy before constructing a minimal spec; do not silently set `f_unlocked=True` or derive a missing token. |
| `tests/conftest.py:13-43`; `tests/test_ergonomic_usage.py:31-169` | Fixtures provision an actual Node MCP host/account; the ergonomic tests themselves supply typed SDK setup and verify files. | Keep infrastructure fixtures but remove SDK initialization from the *new* test body only; retain old tests. |
| `docs/python/graph_connection_guide.md:45-80,125-132` | Project index, registration root, HTTP association and server cache are distinct; remote graph selection uses a root association. | Storage proof must use exact account/graph/node; no account-wide glob. |

BaseData standards: `/home/justin/projects/justin_skills/nodejobs/clients/BaseDataDeveloperGuide.md`; preserve typed model ownership and Python canonical behavior. The `docs/python/client.md` page describes an additional `FragmintClient` surface; it does not establish that the static `Fragmint` class has equivalent graph-aware operations.

## Stage 1 — Baseline and approval boundaries

Proposal Finalization Standard (MANDATORY)
A. Treat this stage's code proposal as a draft plan, not final truth.
B. Before implementation, publish a final stage proposal complying with `/home/justin/projects/product_manager/agent_skills/one_shot/code_proposal.md`.
C. Reuse existing helpers and call paths before adding an abstraction.
D. If assumptions conflict with current source, revise to the smallest correct diff.

Action
A. Retain the above evidence table, list the exact future method inventory below, and lock the initial write boundary to `python/tests/test_ergonomic_usage.py` only.
B. At each stage, request separate approval of its final complete diff and separate authorization for running tests. Do not run the execution loop just by approving this plan.

Observable output
A. Baseline test and source boundary are recorded here; no SDK edits or tests have run in this plan-creation pass.

Verification check
A. Review the table against `client.py`, `models.py`, `destinations.py`, `registries.py`, and existing tests.

Dependencies
A. None; owner review is the next gate.

References
A. Source draft sections 2, 6, 8 Phase 1.
B. `python/src/fragmint/client/client.py:38-123,405-619`.

## Stage 2 — (TEST) Add a V2 core acceptance matrix without weakening the typed baseline

Proposal Finalization Standard (MANDATORY)
A. Treat this stage's code proposal as a draft plan, not final truth.
B. Before implementation, publish a final stage proposal complying with `/home/justin/projects/product_manager/agent_skills/one_shot/code_proposal.md`.
C. Reuse existing helpers and call paths before adding an abstraction.
D. If assumptions conflict with current source, revise to the smallest correct diff.

Review Process
A. Recheck `tests/test_ergonomic_usage.py`, `tests/conftest.py`, and `tests/node_mcp_test_host.py` for account-to-storage mapping and fixture ownership.
B. Finalize a test-only diff with exact physical path and real readback mechanisms; show it in chat for separate approval.
C. Apply only the approved test file edit, then run the selected test command only on separate authorization.

Action
A. Keep both existing parametrized tests unchanged. Add the four destination/binding cases using `connect_v2`, `create_node_v2`, `FieldSet_v2`, dictionary `set_data`, two distinct values, physical verification and reconnection.
B. For remote physical proof, derive the account directory from the test host's actual account registration contract and selected graph ID, not `glob('*/graphs/...')`; require exactly one node cache JSON and verify its content. For local proof, select the account-owned graph through the existing registry and read the graph JSON.

Observable output
A. New V2 cases are collected alongside the old tests. They may initially fail because V2 methods do not exist; a red test is not a persistence success.

Verification check
A. Four collected test IDs; no mock or fixture-created SDK connection; each case explicitly checks first write, overwrite and durable readback independently.

Dependencies
A. Stage 1 approval. Runtime pass depends on Stages 3-6 and their independent approvals.

References
A. Source draft sections 6-7 and 8 Phase 3.
B. `python/tests/test_ergonomic_usage.py:31-169`; `python/tests/conftest.py:13-43`.

CODE PROPOSAL INJECTION:
A. Source item: Draft section 6 first-draft integration test and section 7 acceptance matrix.
B. Code interpretation: test-only additive matrix; do not replace old tests.
C. Target files: `python/tests/test_ergonomic_usage.py`.
D. Target identifiers: `test_ergonomic_usage_v2`, `_assert_saved_value_v2`, `_assert_readback_v2`.
E. Edit instructions: insert after `test_static_bound_fieldset_set_data_persists` and before the existing direct-run block; preserve the block. Resolve the precise independent remote account path before finalizing the diff.
F. Call-site expansion: `test_ergonomic_usage.py::test_bound_fieldset_set_data_persists` and `::test_static_bound_fieldset_set_data_persists` stay unchanged; new V2 references are additive.
G. Complete Diff Appendix: **not yet apply-ready**. The exact account-directory mapping and durable read method must be grounded in `node_mcp_test_host.py` / `test_node_graph_e2e.py` before authoring; this stage is not approved or executable.
H. Copy-paste sketch (not a patch):

```python
@pytest.mark.parametrize("destination_kind", ("local", "remote"))
@pytest.mark.parametrize("binding_kind", ("instance", "static"))
def test_ergonomic_usage_v2(host, test_account, monkeypatch, destination_kind, binding_kind):
    # Final proposal must include exact real storage proof and durable readback.
    # No placeholder assertions may enter the test file.
    ...
```

I. Guard/null/error policy: (A) atomic integration test; missing node, account, graph, value or physical record fails loudly; no skip or mock.
J. Manual verification: collect four IDs; run only on separately approved command; inspect persisted first and second values and fresh-connection readback.

## Stage 3 — Minimal V2 connection and resource methods

Proposal Finalization Standard (MANDATORY)
A. Treat this stage's code proposal as a draft plan, not final truth.
B. Before implementation, publish a final stage proposal complying with `/home/justin/projects/product_manager/agent_skills/one_shot/code_proposal.md`.
C. Reuse existing helpers and call paths before adding an abstraction.
D. If assumptions conflict with current source, revise to the smallest correct diff.

Review Process
A. Recheck `ConnectionSpec`, local registration root and `DataSession` security before specifying defaults.
B. Present one complete, source-grounded versioned connection/resource diff for owner approval.
C. Apply only that approved diff.

Action
A. Add `Fragmint.connect_v2(host, *, email=None, token=None, account=None, graph=None)` and `_normalize_account_v2` to the existing `Fragmint` class. Add `FragmintConnection.list_graphs_v2()` and `create_node_v2(node, **definition)` as delegations to existing typed operations. Preserve `Fragmint.connect`, `list_graphs` and `create_node`.
B. Set the default graph through the existing authenticated path, not by changing shared specs. Resolve local default identity/session/class discovery from existing mechanisms or present a specific policy decision; do not fabricate identity or unlock a session.

Observable output
A. Independent connections retain their own host/account/graph values, and simple node definitions construct `NodeDefinition` with existing validation.

Verification check
A. Path/string, email/token/dictionary account, local no-credential and typed-spec cases; old typed tests remain valid. Explicit non-default graph requests raise an honest unsupported-path error until Stage 7 routes them.

Dependencies
A. Stage 2 test approval; separate owner decisions for local identity, session policy, class discovery and registry-root defaults if source does not already provide them.

References
A. Source draft sections 2, 4.1-4.8 and 8 Phases 1-3.
B. `client.py:114-123,186-207,405-492,603-619`; `models.py:8-43`; `registries.py:16-29`.

CODE PROPOSAL INJECTION:
A. Source item: Draft sections 4.2-4.8.
B. Code interpretation: additive V2 normalizers and connection-bound delegation only.
C. Target files: `python/src/fragmint/client/client.py`; possibly `models.py` only if justified by actual typed contract.
D. Target identifiers: `Fragmint.connect_v2`, `_normalize_account_v2`; `FragmintConnection.list_graphs_v2`, `create_node_v2`.
E. Edit instructions: add versioned methods adjacent to `connect` and to `_dispatch`; never rename existing methods in this stage.
F. Call-site expansion: `Fragmint.connect(` in `test_ergonomic_usage.py` and `test_class_based_example.py` remains typed; `_v2` test is new only.
G. Complete Diff Appendix: **pending actual resolver/policy decisions**, not apply-ready; constructing `ConnectionSpec` with absent account/session currently violates `models.py:37-43`.
H. Draft method shape from source draft (not an executable replacement): `connection = cls.connect(spec); connection._initialize_context_v2(spec, graph); return connection` — must first establish valid authenticated spec and isolated graph context.
I. Guard/null/error policy: (A) atomic connection and creation; reject contradictory credentials and unsupported non-default target rather than falling back to default.
J. Manual verification: independent local/remote connects, no implicit global state; compare typed baseline.

## Stage 4 — V2 instance and static executable binding

Proposal Finalization Standard (MANDATORY)
A. Treat this stage's code proposal as a draft plan, not final truth.
B. Before implementation, publish a final stage proposal complying with `/home/justin/projects/product_manager/agent_skills/one_shot/code_proposal.md`.
C. Reuse existing helpers and call paths before adding an abstraction.
D. If assumptions conflict with current source, revise to the smallest correct diff.

Review Process
A. Recheck `_NodeMethods`, `FragmintMeta`, `FragmintConnection.__getattr__`, `_invoke_node` and executable class registration.
B. Present a complete additive alias diff before editing.
C. Apply only the approved binding diff.

Action
A. Normalize node ID/record/unambiguous name in the selected graph, then delegate `connection.FieldSet_v2(id)` to the existing `connection.FieldSet(structured_target)` factory.
B. Make `Fragmint.FieldSet_v2(id, host=..., ...)` and `Fragmint.FieldSet_v2(id, connection=db)` use that same instance path. Reject unknown classes and conflicting connection/host configuration; do not depend on a discarded connection's persistent registry binding.

Observable output
A. Local/remote static and instance V2 bindings share execution behavior, but original typed static calls still work.

Verification check
A. A fresh process makes a remote static call without prior binding; two connections target different graphs without overwriting each other's routing.

Dependencies
A. Stage 3 context design and selected-graph lookup. Static graph routing must not bypass `HttpGraphRegistry.select` semantics or account authorization.

References
A. Source draft sections 4.9-4.11, Examples J-M, S.
B. `client.py:38-75,508-601`; `registries.py:127-180`.

CODE PROPOSAL INJECTION:
A. Source item: Draft sections 4.9-4.11.
B. Code interpretation: versioned alias on existing metaclass/connection; single shared binding path.
C. Target files: `python/src/fragmint/client/client.py`.
D. Target identifiers: `FragmintMeta.__getattr__`, `FragmintConnection.__getattr__`, `_invoke_node`, `_bind_class_v2`, `_bind_static_class_v2`.
E. Edit instructions: recognize registered `_v2` class names before generic fallback, without interpreting real class names as aliases.
F. Call-site expansion: original `Fragmint.FieldSet({...})` and `connection.FieldSet({...})` in the ergonomic tests remain untouched.
G. Complete Diff Appendix: **pending resolution of executable-class registry and per-connection remote graph target**, not apply-ready.
H. Draft source pattern (not patch): `return getattr(db, class_name)(normalized_target)`; `db` must retain the selected graph and authenticate every call.
I. Guard/null/error policy: (A) fail on missing/ambiguous node, graph, or class; no cross-account search.
J. Manual verification: static without earlier `bind_graph`, alternating connection writes and typed regression.

## Stage 5 — Dictionary method calls and physical readback

Proposal Finalization Standard (MANDATORY)
A. Treat this stage's code proposal as a draft plan, not final truth.
B. Before implementation, publish a final stage proposal complying with `/home/justin/projects/product_manager/agent_skills/one_shot/code_proposal.md`.
C. Reuse existing helpers and call paths before adding an abstraction.
D. If assumptions conflict with current source, revise to the smallest correct diff.

Review Process
A. Confirm request metadata and `BaseData` behavior in `_NodeMethods` and actual `FieldSet.set_data`.
B. Present the smallest shared invocation edit and test diff for separate approval.
C. Apply only approved edits.

Action
A. Verify whether `_NodeMethods.__getattr__` already accepts ordinary dictionaries (`BaseData(data)` at `client.py:54-56`); if so, do **not** add another converter. If method metadata demands a concrete request model, insert conversion only at that boundary.
B. Use the Stage 2 test's exact file reads to verify first write, second overwrite, and fresh-connection durable readback against real local and remote storage.

Observable output
A. Dictionary and typed `BaseData` calls are equivalent for FieldSet without a global conversion rule.

Verification check
A. Four-case matrix passes with real host and physically persisted values, or a concrete failure is reported with the next stage diff proposed.

Dependencies
A. Stages 2-4 separately approved; tests separately authorized.

References
A. Source draft sections 4.12, 6-7.
B. `client.py:38-57`; `destinations.py:267-318`.

CODE PROPOSAL INJECTION:
A. Source item: Draft section 4.12 and dictionary-payload matrix.
B. Code interpretation: existing `_NodeMethods` already converts a mapping through `BaseData(data)`; verify actual handler signature before changing it.
C. Target files: `python/src/fragmint/client/client.py` only if real typed metadata requires it; `python/tests/test_ergonomic_usage.py` for coverage.
D. Target identifiers: `_NodeMethods.__getattr__`, `FieldSet.set_data` invocation, Stage 2 V2 test.
E. Edit instructions: no redundant converter unless a failing real call proves one is needed; update test assertion only with verified storage path.
F. Call-site expansion: all `_NodeMethods` calls share the existing converter; changing it affects existing static and bound tests.
G. Complete Diff Appendix: **no runtime diff justified yet**; Stage 2 test diff pending exact physical path mapping.
H. Source snippet: `def call(data): return self.invoke(method, BaseData(data))` (`client.py:54-56`), so a blanket `BaseData` conversion would duplicate existing behavior.
I. Guard/null/error policy: (A) invalid payload and persistence failures raise; do not swallow errors.
J. Manual verification: compare dictionary with typed payload in both destinations.

## Stage 6 — Expanded graph and resource behavior

Proposal Finalization Standard (MANDATORY)
A. Treat this stage's code proposal as a draft plan, not final truth.
B. Before implementation, publish a final stage proposal complying with `/home/justin/projects/product_manager/agent_skills/one_shot/code_proposal.md`.
C. Reuse existing helpers and call paths before adding an abstraction.
D. If assumptions conflict with current source, revise to the smallest correct diff.

Review Process
A. Review `graph_ops`, account-scoped list, graph creation, node lookup, local registry and remote `graph_op` command contracts.
B. Present a dedicated complete graph-aware creation/routing diff for owner review; do not reuse the default-only creation as a false substitute.
C. Apply only the approved scoped diff.

Action
A. Add name/ID resolution, non-default graph targeting and connection-bound graph management using existing authenticated backend operations where available; preserve independence and authorization.
B. Add procedural `list_graphs_v2` and `create_node_v2` wrappers delegating to connection-bound methods; cover missing/ambiguous IDs/names and two simultaneous graph contexts.

Observable output
A. Explicitly selected non-default graph creation and execution persist in that graph alone, or unsupported backend operations are recorded as a specific approval decision, not represented as passing.

Verification check
A. Alternate writes across connections to different graphs and inspect each graph's exact persisted path. Run the existing typed tests only with authorization.

Dependencies
A. Stages 3-5 and concrete graph-aware protocol inspection. Do not add unsupported CRUD solely to satisfy example text.

References
A. Source draft sections 3 Examples E-F, N, Q, S; 4.4-4.9; 6 additional tests; 7.
B. `client.py:78-112,186-235,405-505,517-619`; `registries.py:40-180`.

CODE PROPOSAL INJECTION:
A. Source item: Draft graph-management and selected-graph requirements.
B. Code interpretation: default graph API is insufficient for non-default graph writes; underlying authenticated graph-aware routing needs a separately reviewed change.
C. Target files: `python/src/fragmint/client/client.py`, and `models.py` only if request graph identity must be explicit; `python/tests/test_ergonomic_usage.py`.
D. Target identifiers: `CreateNodeRequest`, `Fragmint.create_node`, `FragmintConnection._invoke_node`, `bind_graph_v2`, `create_graph_v2`.
E. Edit instructions: never send a selected graph to default-only `create_node`; add explicit graph identity at an approved boundary, reject an unresolvable graph.
F. Call-site expansion: `Fragmint.create_node(CreateNodeRequest(...))` existing typed call sites must retain default behavior; V2 selected graph calls must be isolated.
G. Complete Diff Appendix: **pending graph-aware Node MCP operation contract**, not apply-ready.
H. Source snippet: current `Fragmint.create_node` derives `graph_id = "default-" + hashlib.sha256(...)` (`client.py:411-413`); a V2 wrapper cannot change that by setting only connection state.
I. Guard/null/error policy: (A) fail on missing graph/name/authorization; never silently default.
J. Manual verification: inspect per-graph node records after alternating real writes, then connect again and read.

## Stage 7 — (DOCS) Promotion only after a separate decision

Proposal Finalization Standard (MANDATORY)
A. Treat this stage's code proposal as a draft plan, not final truth.
B. Before implementation, publish a final stage proposal complying with `/home/justin/projects/product_manager/agent_skills/one_shot/code_proposal.md`.
C. Reuse existing helpers and call paths before adding an abstraction.
D. If assumptions conflict with current source, revise to the smallest correct diff.

Action
A. After a reviewed successful V2 matrix and explicit promotion approval, update `docs/python/graph_connection_guide.md` and canonical method examples. Keep advanced typed usage documented; do not claim other languages have V2 parity.

Observable output
A. Documentation distinguishes tested V2 features, default-only legacy operations, and unresolved non-default graph behavior.

Verification check
A. Every documented example matches independently verified Python calls; no release or cross-language change is implied.

Dependencies
A. Verified Stage 5 and any approved Stage 6 behavior; separate promotion approval.

References
A. Source draft sections 8 Phase 5, 9.
B. `docs/python/client.md`; `docs/python/graph_connection_guide.md`.

## Completion and status

This v0 plan is a **review draft**. It records actual research and the complete work breakdown, but the factory's execution-grade gates are **not satisfied**: code-stage `Complete Diff Appendix` patches are withheld where a source-verified policy or protocol decision is still required, and Stage 2's physical account-path and durable read method need confirmation. No code-stage diff in this document is approved. The next authorized action is to review this breakdown and resolve the specific gates, then revise the same plan in place to complete all patches before treating it as runnable. The source draft remains authoritative.
