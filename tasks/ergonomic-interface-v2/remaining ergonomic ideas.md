# Remaining ergonomic ideas — V2 interface review

**Status:** Review of remaining developer-facing gaps; not a selected loop task, implementation approval, or assertion that an untested design works.

**Goal:** [Supervisor ergonomic interface guide](task.md). Its [acceptance checklist](task.md#remaining-ergonomic-acceptance-checklist) is reproduced here for a focused review.

**Selected experiment:** [V2 loop task](fragmint-ergonomic-v2-plan.md) · [execution progress](fragmint-ergonomic-v2-plan_progress.md) · [conversion progress](fragmint-ergonomic-v2-plan_conversion_progress.md) · [narrow experiment revision](experiment-revision.md).

**Evidence:** [`test_ergonomic_usage_v2.py`](../../python/tests/test_ergonomic_usage_v2.py). Passing functional and persistence checks does not establish ergonomic acceptance.

Test-review gate: every new or changed destination-dependent case must
exercise real local and real remote behavior; a one-sided case is critical.
See [`docs/development.md`](../../docs/development.md).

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

The [supervisor guide](task.md) governs the ergonomic goal. The [experiment revision](experiment-revision.md) deliberately retained required account, session, class map, and binding setup for a narrower functional experiment. This review does not select a remedy for those gaps.
