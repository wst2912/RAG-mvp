# Summary
Use this reference when deciding whether a spec belongs at the current layer or should move into a child spec.

# Rules
- Parent specs may name child specs through the spec tree, but should not expand child details.
- A spec may describe its own purpose, contract, constraints, and decisions.
- A spec should not describe lower-layer algorithms, private data structures, or implementation steps.
- If a detail is needed to preserve a boundary, keep the boundary in the parent and move the detail to a child spec.
- Spike decisions should be copied into the relevant goal or implementation spec once they become stable.
- When refining implementation specs, consider whether schema, pipeline, capabilities/rules, orchestration, or callable utilities are needed; create only the ones the user agrees to or implementation clearly requires.
