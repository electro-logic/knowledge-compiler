---
node_id: 8
name: Inclined Plane Analysis
node_type: pattern
pillar: 02_natural_sciences
layer: physics
domain: classical_mechanics
functional_role: null
aliases:
  - inclined plane
  - ramp decomposition
  - gravity decomposition on slope
sources:
  - type: primary
    citation: "Serway, R.A. & Jewett, J.W. (2014). Physics for Scientists and Engineers. Chapter 5."
schema_version: "7.0"
relations:
  - target_node_id: 1
    relation: implements
    confidence: 0.95
    reasoning: "Inclined plane analysis decomposes the gravitational force vector into parallel and perpendicular components relative to the surface."
    context_scope: Classical Mechanics
    causality_type: hard
  - target_node_id: 7
    relation: implements
    confidence: 0.95
    reasoning: "The perpendicular component of gravity (m*g*cos(theta)) directly gives the normal force on the inclined surface."
    context_scope: Classical Mechanics
    causality_type: hard
---

# Inclined Plane Analysis

The inclined plane is a canonical problem-solving pattern for decomposing gravity into components parallel and perpendicular to a sloped surface at angle **θ** from horizontal.

**Force decomposition** (taking axes parallel and perpendicular to the surface):

| Component | Formula | Direction |
|---|---|---|
| Parallel to surface | F_∥ = m · g · sin(θ) | Down the slope |
| Perpendicular to surface | F_⊥ = m · g · cos(θ) | Into the surface |

The perpendicular component is balanced by the **normal force**: N = m · g · cos(θ).

The parallel component F_∥ drives motion down the slope and must be overcome by friction or other applied forces to keep the object stationary.

**Application**: To find net acceleration along the slope, apply Newton's Second Law to the parallel axis: F_net_∥ = m · a, where F_net_∥ = F_applied - F_k - m·g·sin(θ) for a sliding body with kinetic friction.
