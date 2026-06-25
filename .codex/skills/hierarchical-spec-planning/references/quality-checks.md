# Summary
Use this reference before finalizing specs.

# Checks
- Every spec has a short `# Summary`.
- The spec tree records `id`, `path`, `type`, `parent`, `layer`, `purpose`, and `status`.
- Goal specs avoid implementation choices.
- Implementation specs define inputs, outputs, and boundaries.
- Spike specs separate unknowns, findings, decisions, and remaining risks.
- No spec describes details that belong to a lower layer.
- Callable units with clear input/output have a spec or an explicit reason not to split.
- Data contracts, execution flow, capabilities/rules, orchestration, and utility functions are not blurred together.
- Config describes adjustable policy, not unavailable code capabilities.
- Cross-module ownership gaps are marked as open sync questions.
- Finalized discussion decisions are written back into the relevant spec.
