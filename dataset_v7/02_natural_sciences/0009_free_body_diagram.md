---
node_id: 9
name: Free Body Diagram
node_type: pattern
pillar: 02_natural_sciences
layer: physics
domain: classical_mechanics
functional_role: null
aliases:
  - FBD
  - force diagram
  - free-body diagram
sources:
  - type: primary
    citation: "Serway, R.A. & Jewett, J.W. (2014). Physics for Scientists and Engineers. Chapter 5."
schema_version: "7.0"
relations:
  - target_node_id: 4
    relation: enables
    confidence: 0.90
    reasoning: "A correctly drawn FBD identifies all forces on the body, making it possible to sum them as vectors and apply Newton's Second Law (F_net = ma)."
    context_scope: Classical Mechanics
    causality_type: soft
---

# Free Body Diagram

A Free Body Diagram (FBD) is a graphical problem-solving tool that represents an object in isolation and shows all external forces acting on it as labelled vector arrows.

**Construction procedure:**
1. Isolate the body of interest (draw it as a simple shape or point).
2. Identify every force acting on it: gravity (mg downward), normal force (perpendicular to surface), friction (opposing motion), tension, applied forces.
3. Draw each force as an arrow from the body in the correct direction, labelled with its symbol and magnitude if known.
4. Choose a coordinate system aligned with the dominant direction of motion.

**Why it enables Newton's Second Law**: The FBD makes the vector sum of forces explicit. Once all arrows are drawn and decomposed into components, Newton's Second Law (ΣF = ma) is applied independently along each axis to find the unknown acceleration or required force.

Omitting a force from the FBD is the most common source of error in mechanics problems and leads directly to incorrect acceleration predictions.
