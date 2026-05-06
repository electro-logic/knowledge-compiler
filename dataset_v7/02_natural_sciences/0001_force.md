---
node_id: 1
name: Force
node_type: concept
pillar: 02_natural_sciences
layer: physics
domain: classical_mechanics
functional_role: null
aliases:
  - F
  - applied force
  - net force
sources:
  - type: primary
    citation: "Newton, I. (1687). Philosophiae Naturalis Principia Mathematica. Law II."
schema_version: "7.0"
relations:
  - target_node_id: 3
    relation: causes
    confidence: 0.98
    reasoning: "Newton's Second Law: a net force directly causes acceleration (F=ma)."
    context_scope: Classical Mechanics
    causality_type: hard
  - target_node_id: 4
    relation: part_of
    confidence: 0.99
    reasoning: "Force is one of the three quantities in Newton's Second Law."
    context_scope: Classical Mechanics
    causality_type: hard
---

# Force

Force is an interaction that, when applied to a free body, changes its velocity. In classical mechanics, a force is a vector quantity with both magnitude and direction.

The SI unit of force is the **Newton (N)**, defined as:

> 1 N = 1 kg · m/s²

This follows directly from Newton's Second Law: F = m · a. A force of 1 Newton accelerates a mass of 1 kilogram at 1 m/s².

Forces may be contact forces (friction, normal force, tension) or field forces (gravity, electromagnetism). In any problem, the **net force** is the vector sum of all forces acting on the body.
