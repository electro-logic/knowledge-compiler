---
node_id: 7
name: Normal Force
node_type: concept
pillar: 02_natural_sciences
layer: physics
domain: classical_mechanics
functional_role: null
aliases:
  - normal reaction force
  - N
  - contact normal force
sources:
  - type: primary
    citation: "Newton, I. (1687). Principia Mathematica. Law III (action-reaction)."
schema_version: "7.0"
relations:
  - target_node_id: 5
    relation: enables
    confidence: 0.97
    reasoning: "Kinetic friction requires normal force as input: F_k = mu_k * N."
    context_scope: Classical Mechanics
    causality_type: hard
  - target_node_id: 6
    relation: enables
    confidence: 0.97
    reasoning: "Static friction requires normal force as input: F_s <= mu_s * N."
    context_scope: Classical Mechanics
    causality_type: hard
---

# Normal Force

The normal force is the **perpendicular contact force** exerted by a surface on an object resting on or pressing against it. It is a reaction force (Newton's Third Law) that prevents the object from passing through the surface.

**On a flat horizontal surface** with no vertical acceleration:

> **N = m · g**

where g ≈ 9.8 m/s² (standard gravitational acceleration at Earth's surface).

**On an inclined plane** at angle θ:

> **N = m · g · cos(θ)**

because only the component of gravity perpendicular to the surface must be balanced.

The normal force is critical for friction calculations: both static and kinetic friction forces are proportional to N. If the normal force is zero (e.g., object in free fall), there is no friction regardless of the surface coefficients.
