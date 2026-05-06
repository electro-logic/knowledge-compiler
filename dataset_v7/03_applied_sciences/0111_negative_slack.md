---
node_id: 111
name: Negative Slack
node_type: failure
pillar: 03_applied_sciences
layer: timing
domain: fpga_fabric
functional_role: timing
aliases:
  - timing violation
  - setup violation
  - hold violation
  - negative WNS
  - timing failure
sources:
  - type: primary
    citation: "Xilinx UG949 (2023) UltraFast Design Methodology Guide for FPGAs and SoCs. Section: Timing Closure Techniques."
schema_version: "7.0"
relations:
  - target_node_id: 101
    relation: causes
    confidence: 0.90
    reasoning: "Negative setup slack means data arrives at a flip-flop within its setup window, forcing the flip-flop into a metastable state. Uncorrected timing violations directly manifest as metastability in silicon."
    context_scope: FPGA Timing Closure
    causality_type: hard
---

# Negative Slack

Negative slack is a timing failure condition reported by Static Timing Analysis in which a flip-flop path has insufficient margin to meet its setup or hold time requirement. Slack is computed as the difference between the required time and the actual data arrival time at a flip-flop endpoint:

  Slack = Required Time − Arrival Time

When this value is negative, the flip-flop input is violating its timing window, and the device will produce unreliable outputs in silicon. The magnitude of negative slack indicates the severity: a −20 ps violation may only manifest at extreme temperature/voltage corners, while a −500 ps violation will fail reliably under all conditions.

Setup slack violations (negative WNS) occur when the combinational path between two registers is too long — exceeding the available time budget between clock edges minus the destination flip-flop's setup requirement. These can be resolved by logic optimization, pipelining (inserting additional register stages to break the path), retiming, or floorplan changes to reduce routing delay.

Hold slack violations (negative WHS) occur when a data path is too short. The data arrives and changes before the flip-flop has held its previous value long enough. Hold violations must be corrected by adding deliberate delays (buffer insertion) and cannot be resolved by reducing frequency.

Negative slack from excessive clock skew is particularly insidious because it affects many paths simultaneously and the root cause is in the clock network rather than the data path. Phase-Locked Loops and proper global clock buffer usage are the primary mitigation.
