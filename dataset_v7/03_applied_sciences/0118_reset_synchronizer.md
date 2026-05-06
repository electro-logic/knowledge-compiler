---
node_id: 118
name: Reset Synchronizer
node_type: pattern
pillar: 03_applied_sciences
layer: architecture
domain: fpga_fabric
functional_role: reset
aliases:
  - reset sync
  - asynchronous assert synchronous deassert synchronizer
  - reset tree synchronizer
  - reset bridge
sources:
  - type: primary
    citation: "Cummings, C.E. (2002) Asynchronous & Synchronous Reset Design Techniques — Best Practices. SNUG San Jose 2002."
schema_version: "7.0"
relations:
  - target_node_id: 101
    relation: fixes
    confidence: 0.93
    reasoning: "The reset synchronizer prevents metastability during reset de-assertion by synchronizing the release of reset to the destination clock edge, ensuring all flip-flops see reset deassert at a safe setup/hold margin relative to their clock."
    context_scope: Asynchronous Reset De-assertion
    causality_type: hard
  - target_node_id: 123
    relation: implements
    confidence: 0.95
    reasoning: "The Reset Synchronizer circuit implements the AASD (Asynchronous Assert, Synchronous Deassert) pattern — asserting reset immediately upon source event but synchronizing de-assertion to the clock."
    context_scope: AASD Implementation
    causality_type: hard
---

# Reset Synchronizer

The Reset Synchronizer is the design pattern for safely controlling reset de-assertion in systems with asynchronous reset sources. The core challenge: while reset assertion must be immediate (asserting reset at any time is safe), reset de-assertion must be synchronized to the local clock to prevent metastability.

When a global reset signal de-asserts, different flip-flops across the design can observe the de-assertion at different times relative to their local clock edges. A flip-flop that observes de-assertion within its setup or hold window enters a metastable state. In a design with thousands of flip-flops, the probability that at least one enters metastability on any given reset event is essentially certain without synchronization.

The Reset Synchronizer circuit consists of two flip-flops in series, with their asynchronous reset inputs tied to the incoming reset signal, their D inputs tied to logic 1, and their clock inputs tied to the destination domain clock. The output of the second flip-flop is the synchronized reset for the domain.

Operation: When reset asserts asynchronously, both flip-flops immediately assert their outputs to 1 (logic reset), bypassing the clock. When reset de-asserts, the flip-flops cannot release until two consecutive clean clock edges pass the value 1 through the chain, synchronizing de-assertion to the local clock domain.

Each clock domain in a multi-domain design requires its own Reset Synchronizer. De-assertion ordering between domains must be managed by the system-level reset sequencer to avoid functional issues in domain-crossing interfaces.
