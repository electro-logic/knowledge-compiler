---
node_id: 110
name: Static Timing Analysis
node_type: concept
pillar: 03_applied_sciences
layer: architecture
domain: fpga_fabric
functional_role: timing
aliases:
  - STA
  - timing analysis
  - timing closure
  - sign-off timing analysis
sources:
  - type: primary
    citation: "Xilinx UG949 (2023) UltraFast Design Methodology Guide for FPGAs and SoCs. Section 5: Static Timing Analysis."
  - type: secondary
    citation: "Bhasker, J. and Chadha, R. (2009) Static Timing Analysis for Nanometer Designs. Springer."
schema_version: "7.0"
relations:
  - target_node_id: 111
    relation: fixes
    confidence: 0.85
    reasoning: "STA identifies negative slack paths so engineers can target and fix them; without STA the violations remain invisible. STA is the diagnostic tool that drives timing closure."
    context_scope: Timing Closure Workflow
    causality_type: soft
---

# Static Timing Analysis

Static Timing Analysis (STA) is the primary verification methodology for ensuring that all flip-flop timing constraints — setup time and hold time — are met across all possible operating conditions, without requiring simulation of actual data patterns. STA performs an exhaustive graph-based analysis of every timing path in the design, computing the worst-case arrival time and required time at each endpoint.

STA operates on a timing graph derived from the netlist, where nodes are timing arcs (through logic gates, routing, and clock networks) and edges represent delays. The engine computes setup slack as (required time − arrival time), and reports the Worst Negative Slack (WNS) and Total Negative Slack (TNS). A fully timed-closed design has WNS ≥ 0 on all paths.

Critical limitation: STA checks timing on paths the tool can analyze. It cannot detect metastability induced by Clock Domain Crossing because CDC paths are — by convention — annotated with false_path or datapath_only constraints that remove them from the timing graph. This is correct behavior for CDC paths where timing is guaranteed by synchronizer design rather than cycle-to-cycle constraint satisfaction.

The dangerous consequence: when clock gating is applied to a CDC source clock, it can create a new metastability risk on the gated-clock domain that was not present before, but this risk is invisible to STA because the false_path constraint on the CDC crossing is still applied. The gating glitch-induced metastability bypasses the STA check entirely.

STA reports: WNS (setup), WHS (hold), WPWS (pulse width), TNS, THS, and pulse width violations. Timing closure requires all four categories to show non-negative slack.
