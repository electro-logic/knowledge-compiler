---
node_id: 103
name: Hold Time
node_type: concept
pillar: 03_applied_sciences
layer: timing
domain: fpga_fabric
functional_role: timing
aliases:
  - hold time requirement
  - Th
  - hold window
  - data hold time
sources:
  - type: primary
    citation: "Wakerly, J.F. (2017) Digital Design: Principles and Practices, 5th ed. Pearson. Chapter 8: Sequential Logic Design."
schema_version: "7.0"
relations:
  - target_node_id: 101
    relation: causes
    confidence: 0.99
    reasoning: "Violating the hold time requirement allows the input data to change while the flip-flop's master latch is still in an undetermined state, directly causing metastability."
    context_scope: Flip-Flop Timing
    causality_type: hard
---

# Hold Time

Hold time (Th) is the minimum interval after the active clock edge during which the data input of a flip-flop must remain stable and unchanged. While setup time defines the window before the clock edge, hold time defines the window after it. Both constraints must be met simultaneously for reliable flip-flop operation.

Hold time violations occur when a data signal changes too quickly after the clock edge — typically due to very short combinational paths between registers, or due to clock skew that causes the capturing flip-flop's clock to arrive earlier than expected relative to the launching flip-flop. Unlike setup violations, hold violations cannot be resolved by lowering clock frequency; they require physical path delay insertion (buffer insertion) or layout changes.

The STA path equation for hold is:

  Hold_slack = T_data_path_min − (T_hold + T_skew_adverse)

Negative hold slack is dangerous because it represents a condition that exists regardless of operating speed. Hold violations are particularly treacherous in post-silicon bring-up because they often manifest as sporadic data corruption rather than clean timing failures.

In Clock Domain Crossing contexts, hold time violations occur when the source data changes within the hold window of the destination flip-flop. The asynchronous nature of CDC means neither the sending nor receiving domain can guarantee hold time compliance, making synchronizer design mandatory for any off-domain signal transfer.
