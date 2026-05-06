---
node_id: 120
name: Removal Time
node_type: concept
pillar: 03_applied_sciences
layer: timing
domain: fpga_fabric
functional_role: reset
aliases:
  - reset removal time
  - Trem
  - asynchronous removal constraint
sources:
  - type: primary
    citation: "Xilinx UG949 (2023) UltraFast Design Methodology Guide. Section: Asynchronous Reset Timing Constraints."
schema_version: "7.0"
relations:
  - target_node_id: 119
    relation: similar_to
    confidence: 0.85
    reasoning: "Removal time is the hold-time analog of recovery time (setup-time analog) for asynchronous reset signals. Both govern the safe timing window around clock edges during which asynchronous reset transitions must not occur."
    context_scope: Asynchronous Reset Timing
    causality_type: hard
  - target_node_id: 118
    relation: depends_on
    confidence: 0.88
    reasoning: "Reset Synchronizer design must satisfy both recovery and removal time constraints. Removal time specifies how long after the clock edge the reset must remain asserted to reliably maintain reset state."
    context_scope: Reset Synchronizer Design
    causality_type: hard
---

# Removal Time

Removal time is the timing parameter that governs the de-assertion of asynchronous reset signals during the hold phase — specifically, the minimum time that an asynchronous reset must remain asserted after the active clock edge before de-asserting (being removed). It is the hold-time equivalent for asynchronous reset paths.

While recovery time (the setup-time analog) constrains when reset must be released before a clock edge, removal time constrains how long reset must persist after a clock edge. A removal violation occurs when reset de-asserts too soon after the clock edge, again creating a metastable condition during the transition from reset to normal operation.

In STA reporting, removal analysis appears alongside recovery analysis in the asynchronous path check section. Both must pass with non-negative slack for all active asynchronous reset interfaces in the design.

Removal time violations, like hold violations, cannot be corrected by reducing clock frequency. They require physical circuit-level changes: adding buffering delay in the reset de-assertion path, or — preferably — using a Reset Synchronizer that guarantees the de-assertion event is clock-aligned and thus cannot violate removal time constraints by design.

The combination of recovery and removal time requirements creates a "forbidden zone" around each clock edge where asynchronous reset must not transition. The Reset Synchronizer eliminates this hazard by ensuring transitions only occur outside this zone, at a well-defined clock-aligned moment with full timing margin.
