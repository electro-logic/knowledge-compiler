---
node_id: 129
name: Ionizing Radiation
node_type: concept
pillar: 03_applied_sciences
layer: physics
domain: aerospace_hardware
functional_role: radiation_hardening
aliases:
  - high-energy particle
  - cosmic ray
  - proton strike
  - heavy ion
  - ionizing particle
sources:
  - type: primary
    citation: "Petersen, E.L. (2011) Single Event Effects in Aerospace. Wiley-IEEE Press. Chapter 2: Space Radiation Environment."
schema_version: "7.0"
relations:
  - target_node_id: 126
    relation: causes
    confidence: 0.99
    reasoning: "Ionizing radiation particles (cosmic ray protons, heavy ions, solar energetic particles) pass through semiconductor material and deposit charge in storage node junctions, directly causing Single Event Upsets when the deposited charge exceeds the critical charge threshold of the cell."
    context_scope: Space Radiation Environment
    causality_type: hard
---

# Ionizing Radiation

Ionizing radiation is electromagnetic or particle radiation with sufficient energy to ionize atoms and molecules in the materials it passes through. In the context of digital electronics reliability, the primary concern is high-energy particle radiation: cosmic ray protons and heavy ions from galactic cosmic rays, solar energetic particles from solar flares and coronal mass ejections, and trapped protons and electrons in the Van Allen belts.

When a high-energy charged particle traverses semiconductor material, it deposits energy along its track by ionizing the silicon lattice. This creates electron-hole pairs in proportion to the particle's Linear Energy Transfer (LET), measured in MeV·cm²/mg. In the vicinity of a p-n junction connected to a storage node (a flip-flop latch or SRAM cell), the electric field sweeps this deposited charge into the node, generating a transient current pulse.

If the charge deposited (Q_dep) exceeds the critical charge threshold of the cell (Q_crit), the storage node's logic state is flipped. This is the Single Event Upset mechanism. The device-level parameter Q_crit is a function of the technology node, supply voltage, and cell design — smaller geometry nodes and lower supply voltages generally have lower Q_crit and thus higher SEU susceptibility.

The space radiation environment varies significantly with orbital altitude and inclination. Low-Earth Orbit (LEO) passes through the South Atlantic Anomaly, a region of elevated trapped proton flux. High-Earth Orbit and interplanetary missions experience the full galactic cosmic ray spectrum. Designers compute expected SEU rates for the target orbit using the device's measured cross-section and standard flux models (CREME96, AP8/AE8).
