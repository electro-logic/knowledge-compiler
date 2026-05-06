---
node_id: 138
name: Distributed RAM
node_type: concept
pillar: 03_applied_sciences
layer: architecture
domain: fpga_fabric
functional_role: null
aliases:
  - LUT RAM
  - LUTRAM
  - distributed memory
  - SRL
  - shift register LUT
sources:
  - type: primary
    citation: "Xilinx UG473 (2021) 7 Series FPGAs Memory Resources User Guide. Xilinx Inc."
schema_version: "7.0"
relations:
  - target_node_id: 137
    relation: similar_to
    confidence: 0.72
    reasoning: "Distributed RAM and Block RAM both provide on-chip memory storage, but using different physical resources (LUTs vs. dedicated SRAM arrays) with different capacity, performance, and port count trade-offs."
    context_scope: FPGA Memory Resource Selection
    causality_type: soft
  - target_node_id: 137
    relation: trades_off
    confidence: 0.85
    reasoning: "Distributed RAM trades smaller, more flexible memories (no minimum size, synchronous or asynchronous read) against Block RAM's larger capacity, dedicated routing, and true dual-port support. Choosing one consumes different FPGA resources."
    context_scope: Memory Resource Trade-off
    causality_type: soft
---

# Distributed RAM

Distributed RAM (also called LUT RAM or LUTRAM) is a memory implementation that uses the FPGA's LUT fabric as configurable SRAM cells. On Xilinx devices, each 6-input LUT can be configured as a 64-deep × 1-bit synchronous RAM, or as a Shift Register LUT (SRL) for shift register or delay line functions.

The key advantage of distributed RAM over Block RAM is granularity. A small FIFO or register file of 16 or 32 entries can be efficiently implemented in a few LUTs, without wasting a full 18K-bit Block RAM on a tiny memory requirement. This makes distributed RAM ideal for shallow FIFOs, small lookup tables, coefficient storage, and delay-line implementations.

Distributed RAM provides synchronous writes (registered on the clock edge) but can provide asynchronous reads — the read output changes combinatorially with the address, without requiring a clock edge. This asynchronous read capability enables single-clock-cycle memory access without pipeline stages, which is useful in timing-critical paths where Block RAM's one-cycle read latency would be a bottleneck.

Limitations: distributed RAM lacks the true dual-port support of Block RAM. Simple dual-port distributed RAM allows one write port and one read port, but both must share the same clock for the write operation. This makes distributed RAM unsuitable for Asynchronous FIFO implementations, where independent clocks are required for read and write ports. Block RAM's TDP mode handles this requirement.

SRL (Shift Register LUT) mode configures a LUT chain as a programmable-depth shift register, enabling efficient delay matching and pipeline depth adjustment without consuming flip-flop resources for the intermediate stages.
