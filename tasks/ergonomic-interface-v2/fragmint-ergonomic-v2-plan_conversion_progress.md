# Conversion progress — Fragmint ergonomic V2 (separate from execution)

Supervisor goal: [ergonomic interface guide](task.md). Remaining gaps: [ergonomic review](remaining%20ergonomic%20ideas.md). This record tracks plan conversion, not execution or ergonomic acceptance.

Source: `/home/justin/projects/fragmint/tasks/ergonomic-interface-v2/task.md`.
Output: `/home/justin/projects/fragmint/tasks/ergonomic-interface-v2/fragmint-ergonomic-v2-plan.md`.

<Stage 1 — Gather required references>
- Status: in progress
- Last action taken: Created complete v0 plan with seven stages, source-grounded research and explicit unfulfilled code-diff gates for review.
- Notes:
  - `client.py:114-123`: `connect` requires `ConnectionSpec` with account and session (`models.py:37-43`).
  - `client.py:405-492`, `destinations.py:359-419`: creation is default-graph-only.
  - `client.py:579-601`, `registries.py:127-180`: HTTP execution requires persisted root association; static typed reconnection can reuse this association.
  - `client.py:54-56`: `_NodeMethods` already wraps dictionary input in `BaseData`.
  - Exact local no-credential identity, registration-root fallback, class registry and per-connection remote routing are not established; reject speculative implementation patches.
- References:
  - `/home/justin/projects/fragmint/tasks/ergonomic-interface-v2/task.md`
  - `/home/justin/projects/fragmint/python/src/fragmint/client/client.py`
  - `/home/justin/projects/fragmint/python/src/fragmint/client/registries.py`
- What remains: Verify exact remote account path and readback, resolve identity/security/class/graph contracts, draft complete apply_patch-ready diffs for **every** code stage, then obtain approval before advancing the conversion to Stage 2. Factory Stage 1's execution-grade gate is not complete.

<Conversion Stages 2-7>
- Status: not started
- Last action taken: None.
- Notes: Preserve source draft unchanged; revise complete plan in place at each approved factory stage; separate execution progress from conversion progress.
- References: `/home/justin/projects/product_manager/agent_skills/step_skills/convert_draft_to_plan_skill.md`.
- What remains: Raw-verbatim stage mapping, architecture review, reinforcement, task-by-task stages, DOCS/TEST hardening, compliance and final kickoff.
