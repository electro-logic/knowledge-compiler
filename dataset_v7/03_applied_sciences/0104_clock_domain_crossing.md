---
node_id: 104
name: Clock Domain Crossing
node_type: concept
pillar: 03_applied_sciences
layer: architecture
domain: fpga_fabric
functional_role: cdc
aliases:
  - CDC
  - async domain crossing
  - clock crossing
  - asynchronous interface
sources:
  - type: primary
    citation: "Cummings, C.E. (2008) CDC Design & Verification Techniques Using SystemVerilog. SNUG San Jose 2008."
  - type: secondary
    citation: "Xilinx UG949 (2023) UltraFast Design Methodology Guide for FPGAs and SoCs. Section 4: Clock Domain Crossing."
schema_version: "7.0"
relations:
  - target_node_id: 101
    relation: causes
    confidence: 0.98
    reasoning: "Transferring a signal from one asynchronous clock domain to another guarantees that at some point the signal will violate setup or hold time on the destination flip-flop, directly causing metastability."
    context_scope: Asynchronous Signal Transfer
    causality_type: hard
  - target_node_id: 130
    relation: causes
    confidence: 0.92
    reasoning: "When multi-bit buses are transferred across asynchronous clock domains without proper synchronization, different bits can be captured on different clock cycles, causing multi-bit CDC data corruption."
    context_scope: Multi-Bit Bus Transfer
    causality_type: hard
---

# Clock Domain Crossing

A Clock Domain Crossing (CDC) occurs when a digital signal originates in logic driven by one clock and is received by logic driven by a different, asynchronous clock. The two clocks need not be the same frequency — even two clocks of identical frequency but with no phase relationship constitute an asynchronous crossing.

CDC is the primary architectural source of metastability in complex FPGA and ASIC designs. Because the two clocks drift arbitrarily relative to each other over time, the receiving flip-flop will, at some point, sample the incoming signal within its setup or hold time window, producing a metastable output.

On FPGAs, vendor tools (Vivado, Quartus) automatically detect flip-flop pairs that form synchronizer chains and apply multicycle timing constraints (ASYNC_REG, set_false_path, or set_max_delay -datapath_only). This automated detection makes missed CDC paths on FPGAs uncommon. On ASICs, engineers must manually identify every CDC interface and annotate it explicitly in the SDC constraint file — a manual process that is error-prone and a common source of missed CDC constraints in complex SoC designs. A missed CDC constraint in ASIC design passes timing sign-off but fails in silicon, producing silent data corruption. This fundamental difference between ASIC manual CDC constraint methodology and FPGA automated synchronizer insertion represents a key divergence in verification rigor between the two disciplines.

Single-bit CDC crossings are addressed by the Two-Flip-Flop Synchronizer pattern. Multi-bit bus crossings require more sophisticated techniques: Asynchronous FIFOs with Gray-coded pointers, or handshake protocols.
