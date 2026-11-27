# Fragmint ergonomic interface — investigation roadmap

**Architectural reference:** [`docs/repository_design.md`](../../docs/repository_design.md).

| Stage | Objective | Status |
|---|---|---|
| 1 — Investigation | Enumerate duplicate semantic inputs and understand functionality. | Complete |
| 2A — Guards and verification | Install interface guards and repository integrity verification. | Applied; full suite reported: 10 passed, 28 failed, 2 warnings. |
| 2B — Host reconciliation and repository containment | Correct local repository-root semantics and managed artifact placement. | **Current** |
| 2C — Resource-reference disambiguation | Reconcile destination, DataSession and cache_path while preserving canonical structured usage. | Pending |
| 2D — Remaining interface reconciliation | Resolve account duplication, redundant binding and remaining acceptance/rejection issues. | Pending |
| 3 — Inappropriate interface usage tests | Incorrect call → expected error → correct call → successful operation. | Pending |
| 4 — Final ergonomic V3 interface | Demonstrate the clean developer experience. | Pending |

## Stage 2B — local host reconciliation and repository containment

Establish the local repository through the canonical `DataSession` context without requiring an independently supplied local `host` directory. Keep graph indexes, graph representations and related managed artifacts within `.fragmint-client`. A remote HTTP `host` remains an external transport endpoint.

1. **Completed:** The full suite (`/tmp/opencode/fragmint-stage2-repository-suite.log`) reported 10 passed, 28 failed, 2 warnings in 456.11 s. Twenty-five failures directly raised `local_host_not_allowed`; one local concurrency assertion failed because both workers raised that guard; two reached the remote E05 rejection. No repository-integrity, E03 or missing-configuration failures surfaced in this run. Distinguish remote scenarios blocked by preceding local steps from genuine remote failures.
2. Trace the existing shared local graph-index, graph-directory, registry and connection path construction from those results and source. Prefer correcting shared path construction over new abstractions.
3. Prepare the smallest concrete correction for review. Keep tests and their failure evidence unchanged. Do not apply the correction before approval; use the repository verifier and actual filesystem artifacts to evaluate it after authorization.

**Out of scope for Stage 2B:** resource-reference disambiguation (Stage 2C), structured interface removal, remote transport changes, graph identity redesign, repository migration, unrelated changes and premature advancement.
