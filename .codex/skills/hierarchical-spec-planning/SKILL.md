---
name: hierarchical-spec-planning
description: Use when Codex needs to create, update, or read lightweight hierarchical specs with token-aware reading, vertical spec boundaries, goal specs, implementation specs, spike specs, and a machine-readable spec tree index.
---

# Hierarchical Spec Planning

## Summary
Plan and maintain short hierarchical specs. Read the spec tree and summaries first, then load full specs only when needed.

## Rules
1. Keep this skill short; prefer summaries, indexes, and targeted reads.
2. Maintain a spec tree index for machine-readable parent/child relationships.
3. Specs are vertically layered: describe this layer's purpose, contract, and decisions, not lower-layer details.
4. Add spec types only when the user asks for them.
5. Goal specs define stable goals and non-goals without fixing implementation.
6. Implementation specs describe expected behavior, inputs, outputs, and boundaries, not current code details.
7. Spike specs hold unknowns, investigations, important decisions, and remaining risk.
8. For this repository, author specs in Traditional Chinese prose with English technical terms, identifiers, and API names unless the user or surrounding spec convention says otherwise.

## Resources
- Use `assets/spec-tree-template.md` for the index.
- Use `assets/goal-spec-template.md` for fixed goals.
- Use `assets/implementation-spec-template.md` for expected contracts and behavior.
- Use `assets/spike-spec-template.md` for uncertainty and investigation.
- Read `references/spec-layering-rules.md` when splitting or reviewing hierarchy.
- Read `references/quality-checks.md` before finalizing specs.
