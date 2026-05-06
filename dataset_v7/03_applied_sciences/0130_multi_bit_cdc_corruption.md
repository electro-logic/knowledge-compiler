---
node_id: 130
name: Multi-Bit CDC Corruption
node_type: failure
pillar: 03_applied_sciences
layer: architecture
domain: fpga_fabric
functional_role: cdc
aliases:
  - multi-bit CDC glitch
  - bus CDC corruption
  - multi-bit synchronizer failure
  - gray code violation
sources:
  - type: primary
    citation: "Cummings, C.E. (2002) Simulation and Synthesis Techniques for Asynchronous FIFO Design. SNUG San Jose 2002."
schema_version: "7.0"
relations:
  - target_node_id: 106
    relation: implies
    confidence: 0.95
    reasoning: "Multi-bit CDC corruption implies the need for an Asynchronous FIFO (or equivalent multi-bit safe crossing technique) to eliminate the root cause — independent bit sampling across asynchronous clock edges."
    context_scope: Multi-Bit CDC Failure Recovery
    causality_type: soft
---

# Multi-Bit CDC Corruption

Multi-bit CDC corruption is the failure mode that occurs when a multi-bit signal — a data bus, counter, address, or control vector — is transferred between asynchronous clock domains using a synchronization approach that is only valid for single-bit signals (such as a Two-Flip-Flop Synchronizer applied directly to a bus).

The failure mechanism: in the source domain, multiple bits of the bus may be changing simultaneously during a multi-bit counter increment or data update. The transition is not atomic from the perspective of the destination domain clock — different bits can arrive at the destination flip-flops at different times relative to the destination clock edge. Some bits are captured at their old value and some at their new value, producing an intermediate bit pattern that was never a valid bus value. This corrupted intermediate can be an out-of-range address, an illegal opcode, or a completely wrong data value.

A concrete example: a 4-bit binary counter transitioning from 0111 (7) to 1000 (8) requires all four bits to change. If the destination domain samples when bits 3, 2, and 1 have changed but bit 0 has not yet resolved, it captures 1110 (14), which was never a valid counter value. This corrupted value then drives incorrect downstream logic for one or more clock cycles.

Solutions to multi-bit CDC corruption operate by ensuring only one bit changes per crossing event (Gray code encoding in Asynchronous FIFOs) or by ensuring data is stable for the full duration of the crossing (Handshake Protocols). Two-Flip-Flop Synchronizers are explicitly insufficient for multi-bit buses and must not be applied to them.
