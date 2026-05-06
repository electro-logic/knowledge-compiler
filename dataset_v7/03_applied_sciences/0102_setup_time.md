---
node_id: 102
name: Setup Time
node_type: concept
pillar: 03_applied_sciences
layer: timing
domain: fpga_fabric
functional_role: timing
aliases:
  - setup time requirement
  - Tsu
  - setup window
  - data setup time
sources:
  - type: primary
    citation: "Wakerly, J.F. (2017) Digital Design: Principles and Practices, 5th ed. Pearson. Chapter 8: Sequential Logic Design."
schema_version: "7.0"
relations:
  - target_node_id: 101
    relation: causes
    confidence: 0.99
    reasoning: "Violating the setup time requirement forces the flip-flop input into a prohibited region of operation, directly causing a metastable condition."
    context_scope: Flip-Flop Timing
    causality_type: hard
---

# Setup Time

Setup time (Tsu) is the minimum interval, measured in picoseconds or nanoseconds, during which the data signal at a flip-flop's D input must be stable and settled to a valid logic level before the active clock edge arrives. The setup time window is a fundamental physical constraint imposed by the internal cross-coupled latch topology of the flip-flop: the data must propagate through the master latch and reach a stable state before the latch closes.

If the data signal changes too close to the clock edge — violating the setup window — the flip-flop's internal nodes do not reach a valid rail voltage before clocking, and the device enters a metastable state. The outcome is indeterminate and probabilistic.

Setup time is reported by FPGA timing engines as part of Static Timing Analysis (STA). The path equation is:

  Slack = T_period − (T_clk-to-Q + T_logic + T_routing) − T_setup − T_skew

When this slack is negative, the flip-flop is timing-violated. Setup time is the primary parameter reported in the STA "required time" calculation. Tighter process nodes generally achieve smaller Tsu values, improving maximum operating frequency.

In Clock Domain Crossing scenarios, setup time violations are inevitable when a signal transferred from an asynchronous domain arrives at an arbitrary phase relative to the destination clock. The Two-Flip-Flop Synchronizer manages this by giving the metastable flip-flop a full clock period to resolve before the next stage samples it.
