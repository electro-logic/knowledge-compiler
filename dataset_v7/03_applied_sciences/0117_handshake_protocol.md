---
node_id: 117
name: Handshake Protocol
node_type: pattern
pillar: 03_applied_sciences
layer: architecture
domain: fpga_fabric
functional_role: cdc
aliases:
  - req-ack protocol
  - request-acknowledge handshake
  - four-phase handshake
  - two-phase handshake
sources:
  - type: primary
    citation: "Cummings, C.E. (2008) CDC Design & Verification Techniques Using SystemVerilog. SNUG San Jose 2008. Section: Handshaking Protocols."
schema_version: "7.0"
relations:
  - target_node_id: 130
    relation: fixes
    confidence: 0.88
    reasoning: "A handshake protocol safely crosses multi-bit data between asynchronous domains by ensuring the destination acknowledges receipt before the source can change the data, preventing multi-bit CDC corruption."
    context_scope: Multi-Bit CDC — Low-Bandwidth Transfers
    causality_type: hard
  - target_node_id: 105
    relation: depends_on
    confidence: 0.92
    reasoning: "Handshake protocol REQ and ACK signals must each be synchronized using Two-Flip-Flop Synchronizers when crossing the asynchronous clock boundary, making the 2FF synchronizer a required primitive."
    context_scope: Signal Crossing Implementation
    causality_type: hard
---

# Handshake Protocol

A Handshake Protocol is a CDC design pattern that safely transfers data between asynchronous clock domains by using a Request/Acknowledge (REQ/ACK) signaling pair. Unlike Asynchronous FIFOs — which are suited for high-bandwidth streaming — handshake protocols are optimized for infrequent, low-bandwidth data transfers where simplicity and correctness are paramount.

The four-phase (or "return to zero") handshake operates as follows:
1. The source domain asserts REQ and places stable data on the bus.
2. The destination domain synchronizes REQ through a Two-Flip-Flop Synchronizer and captures the data.
3. The destination asserts ACK.
4. The source synchronizes ACK and de-asserts REQ.
5. The destination de-asserts ACK.

Because the data is held stable for the entire duration of the handshake, there is no risk of multi-bit CDC corruption — individual bits can be resolved independently by the destination's synchronizer without the bus becoming an inconsistent intermediate value.

The primary limitation of handshake protocols is throughput: a complete four-phase cycle requires multiple round-trip synchronizer latencies (typically 4–8 destination clock periods for REQ detection plus 4–8 source clock periods for ACK detection). For megahertz-rate data transfers, an Asynchronous FIFO is more appropriate.

In practice, handshake protocols are used for configuration register updates, power management signals, slow control interfaces, and any domain crossing where data changes rarely but must be transferred reliably. The simplicity of the circuit makes formal verification tractable.
