---
node_id: 5
name: Kinetic Friction
node_type: concept
pillar: 02_natural_sciences
layer: physics
domain: classical_mechanics
functional_role: null
aliases:
  - kinetic friction force
  - sliding friction
  - F_k
sources:
  - type: primary
    citation: "Halliday, Resnick & Krane (2001). Physics. Chapter 6: Force and Motion II."
schema_version: "7.0"
relations:
  - target_node_id: 7
    relation: depends_on
    confidence: 0.97
    reasoning: "Kinetic friction force is F_k = μ_k · N; it requires normal force as input."
    context_scope: Classical Mechanics
    causality_type: hard
  - target_node_id: 3
    relation: decreases
    confidence: 0.92
    reasoning: "Kinetic friction opposes motion and therefore reduces net force, lowering acceleration."
    context_scope: Classical Mechanics
    causality_type: hard
---

# Kinetic Friction

Kinetic friction is the resistive force that acts between two surfaces that are in **relative motion** (sliding against each other). It always opposes the direction of sliding.

The kinetic friction force is given by:

> **F_k = μ_k · N**

Where:
- **μ_k** is the coefficient of kinetic friction (dimensionless, experimentally determined)
- **N** is the normal force (N)

Kinetic friction is approximately constant over a range of sliding speeds. It is always less than or equal to maximum static friction (μ_k ≤ μ_s), which is why more force is required to start sliding an object than to keep it moving.

**Net-force effect**: In a free-body diagram, kinetic friction appears as a force vector opposing velocity. Subtracting it from the applied force gives the net force, which via F=ma determines the object's actual acceleration.
