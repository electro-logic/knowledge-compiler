---
node_id: 106
name: Asynchronous FIFO
node_type: pattern
pillar: 03_applied_sciences
layer: architecture
domain: fpga_fabric
functional_role: cdc
aliases:
  - async FIFO
  - asynchronous first-in first-out buffer
  - CDC FIFO
  - dual-clock FIFO
sources:
  - type: primary
    citation: "Cummings, C.E. (2002) Simulation and Synthesis Techniques for Asynchronous FIFO Design. SNUG San Jose 2002."
  - type: secondary
    citation: "Xilinx UG473 (2021) 7 Series FPGAs Memory Resources. Section: FIFO Design Patterns."
schema_version: "7.0"
relations:
  - target_node_id: 130
    relation: fixes
    confidence: 0.98
    reasoning: "The Asynchronous FIFO keeps write and read pointers in their respective clock domains, crossing only Gray-coded pointer values through synchronizers, thereby completely eliminating multi-bit CDC data corruption."
    context_scope: Multi-Bit CDC
    causality_type: hard
  - target_node_id: 107
    relation: depends_on
    confidence: 0.97
    reasoning: "The Asynchronous FIFO depends on Gray code encoding for its pointer values. Gray code ensures consecutive pointer increments differ by exactly one bit, making each pointer crossing safe through a standard Two-Flip-Flop Synchronizer even if the crossing is captured mid-increment."
    context_scope: FIFO Pointer Crossing
    causality_type: hard
---

# Asynchronous FIFO

An Asynchronous FIFO (First-In First-Out buffer) is the standard design pattern for safely transferring multi-bit data between two asynchronous clock domains. It is the correct solution when a Two-Flip-Flop Synchronizer is insufficient — specifically, for any data bus wider than one bit.

The architecture maintains separate write and read pointer registers, each residing entirely in its own clock domain. The write clock increments the write pointer; the read clock increments the read pointer. The FIFO memory itself is typically implemented in dual-port Block RAM. The key challenge is safely communicating pointer values between domains for full/empty flag generation.

This challenge is solved by Gray code encoding: the write pointer is converted to Gray code before being passed through a Two-Flip-Flop Synchronizer to the read domain (and vice versa). Because Gray code changes exactly one bit per increment, any metastability event during the pointer crossing can only result in the sampled pointer value appearing as either the current value or the previous value — never a corrupt intermediate value. This single-bit-change property is the invariant that makes the Asynchronous FIFO correct.

The design requires careful handling of the full and empty flag generation to avoid false-full or false-empty conditions. Cummings (2002) documents the canonical implementation; Xilinx provides parameterized FIFO Generator IP that instantiates this pattern with verified timing constraints.

For a 32-bit counter crossing from a 100 MHz write domain to a 75 MHz read domain, an Asynchronous FIFO with Gray-coded pointers is the reference implementation.
