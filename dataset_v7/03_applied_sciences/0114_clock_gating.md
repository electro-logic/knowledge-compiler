---
node_id: 114
name: Clock Gating
node_type: concept
pillar: 03_applied_sciences
layer: architecture
domain: asic_design
functional_role: power
aliases:
  - clock gating cell
  - integrated clock gating
  - ICG cell
  - gated clock
sources:
  - type: primary
    citation: "Synopsys (2022) Design Compiler User Guide: Power Optimization. Synopsys Inc. Chapter 7: Clock Gating."
  - type: secondary
    citation: "Chandrakasan, A.P. and Brodersen, R.W. (1995) Low Power Digital CMOS Design. Kluwer Academic."
schema_version: "7.0"
relations:
  - target_node_id: 115
    relation: contradicts
    confidence: 0.95
    reasoning: "Clock gating manipulates the physical clock tree — disabling the clock signal itself — causing clock distribution skew and potential glitches in FPGA fabric where the clock network is not designed for gating. Clock enable uses dedicated CE pins without affecting the clock distribution, making it the correct FPGA power-saving technique. The two approaches are architecturally contradictory for FPGA implementation."
    context_scope: FPGA Fabric
    causality_type: hard
  - target_node_id: 101
    relation: causes
    confidence: 0.80
    reasoning: "When clock gating is applied to a CDC source clock domain, the gating event can introduce a glitch or phase shift on that clock, creating a new metastability path on signals crossing from the gated domain. This path is not detected by Static Timing Analysis because the CDC crossing is already annotated with a false_path constraint."
    context_scope: CDC Source Clock Gating
    causality_type: soft
---

# Clock Gating

Clock gating is the primary dynamic power reduction technique in ASIC design. It works by inserting a logic gate — typically an integrated clock gating (ICG) cell composed of a latch and an AND gate — into the clock tree. When the gating enable signal is de-asserted, the ICG cell blocks the clock from reaching the downstream flip-flops, preventing them from toggling and eliminating dynamic switching power.

On ASICs, clock gating is architecturally sound. The clock tree is designed with explicit gating points, and EDA tools (Synopsys DC, Cadence Genus) automatically synthesize ICG cells from RTL enable conditions. The latch within the ICG cell prevents glitches by ensuring enable transitions only occur when the master clock is low, producing a clean gated-clock output.

On FPGAs, clock gating of the physical clock is architecturally contraindicated. FPGA clock networks (global clock buffers, regional clock buffers) are not designed to be gated — inserting logic into the clock path introduces clock skew, jitter, and potential glitches that degrade timing throughout the gated domain. The FPGA equivalent is the clock enable (CE) pin, which is a dedicated synchronous register input. All Xilinx and Intel FPGA flip-flops include a CE pin; when de-asserted, the flip-flop holds its state without consuming clock-edge switching power in the data path, while the clock tree continues to run normally.

When clock gating is incorrectly applied to an FPGA's CDC source clock domain, it creates a new metastability risk: the gating glitch can corrupt the CDC signal transition in a way that Static Timing Analysis cannot detect, because the CDC path is under a false_path or datapath_only constraint. This cross-domain interaction between power and CDC functional roles is among the most subtle failure modes in complex FPGA designs. ASIC manual CDC constraint methodology — with its reliance on explicit SDC annotations — makes missed constraints from gating interactions significantly more likely than on FPGAs, where automated synchronizer detection reduces this risk.
