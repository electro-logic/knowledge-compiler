---
node_id: 4
name: Newton's Second Law
node_type: pattern
pillar: 02_natural_sciences
layer: physics
domain: classical_mechanics
functional_role: null
aliases:
  - F=ma
  - Newton's second law
  - second law of motion
sources:
  - type: primary
    citation: "Newton, I. (1687). Philosophiae Naturalis Principia Mathematica. Lex II."
schema_version: "7.0"
relations:
  - target_node_id: 1
    relation: implements
    confidence: 1.0
    reasoning: "Newton's Second Law is the governing equation relating force, mass, and acceleration."
    context_scope: Classical Mechanics
    causality_type: hard
  - target_node_id: 2
    relation: implements
    confidence: 1.0
    reasoning: "Mass is a required operand in F=ma."
    context_scope: Classical Mechanics
    causality_type: hard
  - target_node_id: 3
    relation: implements
    confidence: 1.0
    reasoning: "Acceleration is the output quantity computed by the law."
    context_scope: Classical Mechanics
    causality_type: hard
  - target_node_id: 10
    relation: prevents
    confidence: 0.88
    reasoning: "Correctly applying F=ma with consistent SI units prevents unit-consistency failures."
    context_scope: Classical Mechanics
    causality_type: soft
---

# Newton's Second Law

Newton's Second Law of Motion states that the net force acting on a body equals the product of the body's mass and its acceleration:

> **F = m · a**

Where:
- **F** is the net force (Newtons, N)
- **m** is the mass of the body (kilograms, kg)
- **a** is the resulting acceleration (m/s²)

**Application as a problem-solving pattern**: Given any two of the three quantities, the third can be computed directly:
- To find acceleration: a = F / m
- To find required force: F = m · a
- To find mass from force and acceleration: m = F / a

**Unit consistency requirement**: All quantities must be expressed in SI units. Mixing ft/s² with kilograms, for example, produces a numerically incorrect result — the Newton (kg·m/s²) is defined in SI only.
