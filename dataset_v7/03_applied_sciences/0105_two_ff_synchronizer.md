---
node_id: 105
name: Two-Flip-Flop Synchronizer
node_type: pattern
pillar: 03_applied_sciences
layer: architecture
domain: fpga_fabric
functional_role: cdc
aliases:
  - 2FF synchronizer
  - double flip-flop synchronizer
  - two-stage synchronizer
  - dual-flop synchronizer
  - 2-flop synchronizer
sources:
  - type: primary
    citation: "Cummings, C.E. (2008) CDC Design & Verification Techniques Using SystemVerilog. SNUG San Jose 2008."
schema_version: "7.0"
relations:
  - target_node_id: 101
    relation: fixes
    confidence: 0.97
    reasoning: "The Two-Flip-Flop Synchronizer chains two flip-flops in the destination clock domain, giving the first (potentially metastable) flip-flop a full destination clock period to resolve before its output is sampled by the second stage, effectively fixing single-bit metastability."
    context_scope: Single-Bit CDC
    causality_type: hard
  - target_node_id: 104
    relation: depends_on
    confidence: 0.95
    reasoning: "The Two-Flip-Flop Synchronizer pattern exists specifically to address Clock Domain Crossing — it is only needed and applicable in CDC contexts."
    context_scope: CDC Design Pattern
    causality_type: hard
---

# Two-Flip-Flop Synchronizer

The Two-Flip-Flop (2FF) Synchronizer is the canonical design pattern for safely crossing a single-bit signal between two asynchronous clock domains. It chains two D-type flip-flops in series, both driven by the destination clock, with the first flip-flop receiving the asynchronous input signal.

The principle exploits the exponential decay of metastability resolution time. When the first flip-flop captures a metastable event, it is given one full destination clock period to resolve before the second flip-flop captures its output. For typical FPGA flip-flop technologies, this single clock period provides many orders of magnitude of metastability resolution time, making the probability of the second flip-flop capturing an unresolved voltage vanishingly small.

The pattern is only valid for single-bit signals. For multi-bit buses — counters, data words, or control vectors — the Two-Flip-Flop Synchronizer is fundamentally insufficient. Applying a 2FF synchronizer to a multi-bit bus causes multi-bit CDC data corruption because different bits of the bus can be captured by the destination domain on different clock edges (the write-side data changes while the read-side is mid-sampling). This corruption is the reason Asynchronous FIFOs and Gray-code encoding exist.

FPGA synthesis tools identify 2FF synchronizer instantiations and automatically constrain the path between the input register and first synchronizer flip-flop using a max_delay or datapath_only constraint. Designers must use ASYNC_REG attributes on Xilinx devices or equivalent attributes on other vendor platforms to ensure the two flip-flops are placed in the same logic slice, minimizing inter-stage routing delay and maximizing MTBF.
