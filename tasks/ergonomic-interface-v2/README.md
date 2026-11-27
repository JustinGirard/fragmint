# Fragmint — Ergonomic Interface

## Primary objective

The motivating developer experience for this project is:

```python
connection = Fragmint.connect_v2(path)

profile = connection.FieldSet_v2("profile")

profile.set_data({"value": "hello"})
```

Every investigation, implementation change and test associated with this task ultimately serves this objective.

There may be practical reasons to make small concessions to this interface. Remote connections, for example, require a remote URL and account credentials. Backward compatibility with the existing programmatic interface must also be maintained.

Subject to these considerations, we should pursue every reasonable opportunity to simplify the developer experience.

The ergonomic interface uses V2 entrypoints. The existing unversioned programmatic interface must remain supported.

## Test-driven development

The ergonomic acceptance test must express the interface we want to use, not the interface the framework currently happens to support.

We are now entering the third revision of the ergonomic test, which continues to target the V2 interface. The previous revisions exposed several legitimate architectural and interface problems, many of which have now been corrected.

For this revision, we will use a test-driven development approach:

1. Write the complete desired ergonomic usage sequence using the V2 interface.
2. Include the configuration parameters genuinely required to accomplish the operation.
3. Run the test, accepting that it may initially fail.
4. Incrementally correct the framework to support the desired interface.
5. Verify that the new ergonomic test and existing regression tests pass.

An initially failing ergonomic test is an expected and useful outcome. It identifies the difference between the desired developer experience and the current implementation.

We must not compromise the intended interface simply to make the initial test pass.

## Ergonomic versus programmatic interfaces

The existing unversioned programmatic interface remains valuable and must be preserved for backward compatibility, structured execution, serialization and advanced integrations.

The V2 ergonomic interface serves a different purpose.

Developers should not be required to construct DataSession, BaseData, ConnectionSpec, NodeTarget or other programmatic request objects when performing ordinary ergonomic operations.

The framework should construct these objects internally wherever necessary.

The ergonomic interface must not become a hybrid of the existing programmatic interface and the desired convenience interface. Doing so risks reintroducing duplicated concerns, redundant configuration and ambiguous arguments that the earlier stages of this task were specifically intended to eliminate.

Both interfaces should use the same underlying implementation.

## Implementation approach

Start by expressing the desired developer experience in its entirety using the V2 interface.

Consider each argument and operation from the developer's perspective:

- Is this information genuinely required?
- Has it already been supplied?
- Can the framework derive it from established context?
- Does the developer need to understand this internal implementation detail?
- Is there a practical reason why a simpler interface cannot be supported?

Make small, justified concessions where necessary, but do not introduce complexity merely because it reflects the current implementation.

The ergonomic interface uses entrypoints such as:

```python
Fragmint.connect_v2(...)
connection.create_node_v2(...)
connection.FieldSet_v2(...)
Fragmint.FieldSet_v2(...)
```

Dynamically resolved node methods retain their natural names:

```python
profile.set_data({"value": "hello"})
```

The third revision of the ergonomic test does not introduce a V3 interface. It specifies the desired behavior of the V2 interface.

Preserve existing test scenarios and backward compatibility. Implement the desired interface incrementally, using test failures to identify the required framework changes.

## Definition of success

Success is not simply a green test suite.

Success is a green test suite that includes the developer experience we originally intended to deliver, with real local and remote execution, correct persisted data and repository integrity.

The motivating example at the top of this document must remain the reference point throughout implementation.

## Task documentation

All documents associated with this task must be maintained within its canonical task directory and indexed here.

| Document | Purpose |
|---|---|
| README.md | Primary objective and development approach |
| interface_design.md | Desired ergonomic interface and usage examples |
| research.md | Original research and interface design inspiration |
| investigation.md | Discovered problems and completed corrections |
| roadmap.md | Implementation stages and current progress |
| verification.md | Test results and physical verification evidence |

Architectural reference: `docs/repository_design.md`.

Existing historical documents should be retained wherever available. Reconstructed documents should be identified as such.

Every agent working on this task must begin by reviewing this README and the current roadmap. Intermediate implementation milestones must not displace the original objective.
