---
node_id: 10
name: Unit Consistency Failure
node_type: failure
pillar: 02_natural_sciences
layer: physics
domain: classical_mechanics
functional_role: null
aliases:
  - dimensional analysis failure
  - unit mismatch
  - mixed units error
sources:
  - type: primary
    citation: "Taylor, J.R. (1997). An Introduction to Error Analysis. Chapter 1."
schema_version: "7.0"
relations:
  - target_node_id: 4
    relation: used_in
    confidence: 0.90
    reasoning: "Unit consistency failures most commonly arise when applying Newton's Second Law with mixed unit systems (e.g., kg with ft/s² instead of m/s²)."
    context_scope: Classical Mechanics
    causality_type: correlative
---

# Unit Consistency Failure

A unit consistency failure occurs when quantities with incompatible units are combined in a physics calculation, producing a numerically incorrect result even when the algebraic form is correct.

**Symptom**: The calculation produces a value with the wrong unit or a numerically incorrect magnitude. The formula appears to be applied correctly, but the answer is wrong.

**Root cause**: Mixed unit systems. The Newton (N = kg·m/s²) is defined entirely in SI units. Substituting imperial units (lb, ft, slug) or other non-SI quantities without converting first produces a nonsensical result.

**Classic example**:
> F = 5 kg × 10 ft/s² = 50 "N"  ← WRONG

The number 50 has no valid unit here. 10 ft/s² ≈ 3.048 m/s², so the correct answer is:
> F = 5 kg × 3.048 m/s² = 15.24 N

**Prevention**: Always verify unit consistency (dimensional analysis) before accepting a numeric result. Every term in F = m · a must be in SI: mass in kg, acceleration in m/s², force in N.
