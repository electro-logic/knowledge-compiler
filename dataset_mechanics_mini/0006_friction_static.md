---
node_id: 6
name: Static Friction
node_type: concept
pillar: 02_natural_sciences
layer: physics
domain: classical_mechanics
functional_role: null
aliases:
  - static friction force
  - F_s
  - stiction
sources:
  - type: primary
    citation: "Halliday, Resnick & Krane (2001). Physics. Chapter 6: Force and Motion II."
schema_version: "7.0"
relations:
  - target_node_id: 7
    relation: depends_on
    confidence: 0.97
    reasoning: "Static friction is F_s <= mu_s * N; normal force is required."
    context_scope: Classical Mechanics
    causality_type: hard
  - target_node_id: 5
    relation: contradicts
    confidence: 0.85
    reasoning: "Static and kinetic friction operate in mutually exclusive regimes: static when surfaces are at rest relative to each other, kinetic when sliding. The two coefficients and governing equations differ."
    context_scope: Classical Mechanics
    causality_type: hard
---

# Static Friction

Static friction is the resistive force that **prevents relative motion** between two surfaces that are at rest with respect to each other. It acts in response to an applied force and can take any value up to its maximum:

> **F_s ≤ μ_s · N**

Where:
- **μ_s** is the coefficient of static friction (dimensionless; μ_s ≥ μ_k for the same surface pair)
- **N** is the normal force (N)

Static friction is self-adjusting: it matches the applied force exactly until the applied force exceeds μ_s · N, at which point the surfaces begin to slide and kinetic friction takes over.

**Regime distinction**: Static friction applies when v_relative = 0. The instant sliding begins, the governing equation switches to F_k = μ_k · N (kinetic regime). These two regimes are mutually exclusive and use different coefficients, which is why they are modelled as contradicting formulations rather than a single unified rule.
