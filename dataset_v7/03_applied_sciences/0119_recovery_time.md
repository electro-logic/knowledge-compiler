---
node_id: 119
name: Recovery Time
node_type: concept
pillar: 03_applied_sciences
layer: timing
domain: fpga_fabric
functional_role: reset
aliases:
  - reset recovery time
  - Trec
  - asynchronous recovery constraint
sources:
  - type: primary
    citation: "Xilinx UG949 (2023) UltraFast Design Methodology Guide. Section: Asynchronous Reset Timing Constraints."
schema_version: "7.0"
relations:
  - target_node_id: 101
    relation: causes
    confidence: 0.91
    reasoning: "A recovery time violation occurs when an asynchronous reset de-asserts too close to a clock edge, placing the flip-flop in a metastable state at the exact moment it should be capturing the post-reset logic value."
    context_scope: Asynchronous Reset De-assertion
    causality_type: hard
  - target_node_id: 118
    relation: depends_on
    confidence: 0.90
    reasoning: "Recovery time is the critical timing parameter that Reset Synchronizer designs must satisfy. The synchronizer chain ensures de-assertion occurs with sufficient setup margin before the clock edge."
    context_scope: Reset Synchronizer Design
    causality_type: hard
---

# Recovery Time

Recovery time is the timing parameter that governs the de-assertion of asynchronous reset signals in sequential logic. It defines the minimum time that an asynchronous reset (active-low RSTB or RST) must be de-asserted (released) before the next active clock edge for the flip-flop to reliably exit the reset state.

Recovery time is the asynchronous-reset analog of setup time. Just as a data signal must meet its setup window before a clock edge, an asynchronous reset signal must meet its recovery window before the clock edge at which it is intended to release the flip-flop. If reset de-asserts within the recovery window, the flip-flop is uncertain whether to exit reset or remain in reset, producing a metastable output.

The STA report for recovery time appears under the "Recovery" analysis category. Recovery slack is computed as:

  Recovery_slack = T_edge − T_reset_deassert − T_recovery_requirement

Negative recovery slack means the reset signal released too close to the clock edge. This is the fundamental timing hazard that Reset Synchronizers are designed to prevent — by synchronizing de-assertion to the clock, the synchronizer ensures that the release always occurs with a full clock period of margin before the next clock edge reaches the target flip-flops.

Recovery time violations are tested at all PVT (Process, Voltage, Temperature) corners. In post-layout simulation, asynchronous reset de-assertion scenarios must be explicitly exercised with assertions checking for metastability-free operation.
