---
node_id: 108
name: Clock Skew
node_type: concept
pillar: 03_applied_sciences
layer: timing
domain: fpga_fabric
functional_role: timing
aliases:
  - clock uncertainty
  - skew
  - clock arrival time difference
  - inter-register skew
sources:
  - type: primary
    citation: "Xilinx UG949 (2023) UltraFast Design Methodology Guide for FPGAs and SoCs. Section: Clock Network Analysis."
schema_version: "7.0"
relations:
  - target_node_id: 101
    relation: increases
    confidence: 0.90
    reasoning: "Excessive clock skew increases the probability of metastability by consuming timing budget from setup and hold margins, narrowing the safe sampling window."
    context_scope: FPGA Timing Closure
    causality_type: hard
  - target_node_id: 111
    relation: causes
    confidence: 0.88
    reasoning: "When clock skew between the launching and capturing flip-flops is large enough to consume all available timing margin, it causes negative slack (a timing violation) on that path."
    context_scope: Setup Timing Path
    causality_type: hard
---

# Clock Skew

Clock skew is the difference in arrival time of the clock signal at two different flip-flops in the same clock domain, measured at the clock pins after all routing and buffering. Positive skew occurs when the destination flip-flop receives the clock later than the source flip-flop; negative skew is the reverse. Both cases affect timing, but in opposite ways.

In the setup timing equation, skew adds or subtracts from the available timing budget:

  Slack = T_period + T_skew_beneficial − T_data_path − T_setup

Positive skew can improve setup timing but worsens hold timing. Negative skew hurts setup and helps hold. This opposing relationship means that large absolute skew values create timing vulnerabilities in one direction or the other.

On FPGAs, the global clock network (BUFG on Xilinx, GCLK on Intel) is specifically designed to minimize skew across the entire device — typically achieving skew values under 200 ps within a clock region and under 500 ps across the full device. Using routing (non-clock) resources to distribute a clock signal dramatically increases skew and is prohibited by timing closure best practices.

Phase-Locked Loops reduce skew between generated clock domains by phase-aligning output clocks with tight precision. Clock skew is distinct from clock jitter (cycle-to-cycle variation) but both degrade effective timing margin, and Static Timing Analysis tools report both as part of the clock uncertainty budget.
