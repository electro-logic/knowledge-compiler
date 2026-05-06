---
node_id: 3
name: Acceleration
node_type: concept
pillar: 02_natural_sciences
layer: physics
domain: classical_mechanics
functional_role: null
aliases:
  - a
  - rate of velocity change
sources:
  - type: primary
    citation: "Newton, I. (1687). Principia Mathematica. Law II."
schema_version: "7.0"
relations:
  - target_node_id: 1
    relation: depends_on
    confidence: 0.98
    reasoning: "Acceleration is proportional to net force (a = F/m). No net force → no acceleration."
    context_scope: Classical Mechanics
    causality_type: hard
  - target_node_id: 2
    relation: depends_on
    confidence: 0.98
    reasoning: "Acceleration is inversely proportional to mass (a = F/m). Greater mass → less acceleration."
    context_scope: Classical Mechanics
    causality_type: hard
---

# Acceleration

Acceleration is the rate of change of velocity with respect to time:

> a = dV / dt

The SI unit is **metres per second squared (m/s²)**.

Acceleration is a vector quantity — it has both magnitude and direction. In Newton's Second Law, the acceleration of an object is determined by the net force acting on it divided by its mass:

> a = F_net / m

A positive acceleration in the direction of motion speeds the object up; a negative acceleration (deceleration) slows it down or reverses its direction.
