---
node_id: 107
name: Gray Code
node_type: concept
pillar: 03_applied_sciences
layer: rtl
domain: digital_logic
functional_role: cdc
aliases:
  - Gray code encoding
  - reflected binary code
  - unit-distance code
  - single-bit-change encoding
sources:
  - type: primary
    citation: "Gray, F. (1953) Pulse Code Communication. US Patent 2,632,058. Bell Telephone Laboratories."
  - type: secondary
    citation: "Cummings, C.E. (2002) Simulation and Synthesis Techniques for Asynchronous FIFO Design. SNUG San Jose 2002."
schema_version: "7.0"
relations:
  - target_node_id: 106
    relation: enables
    confidence: 0.98
    reasoning: "Gray code encoding is the enabler of correct Asynchronous FIFO operation. By ensuring consecutive counter values differ by exactly one bit, it guarantees that pointer CDC crossings are safe even if metastability causes a sample to be ambiguous between two consecutive pointer values."
    context_scope: FIFO Pointer Encoding
    causality_type: hard
---

# Gray Code

Gray code (also called reflected binary code) is a binary encoding scheme in which any two consecutive values differ in exactly one bit position. This unit-distance property is the key invariant that makes Gray code the foundation of safe pointer crossing in Asynchronous FIFOs.

In standard binary counting, transitions between some values — for example, 0111 to 1000 (7 to 8) — require all four bits to change simultaneously. When such a value is sampled across a clock domain boundary, a timing skew of even a few picoseconds can cause the destination flip-flops to capture different combinations of old and new bits, producing a corrupted intermediate value (e.g., 1111 or 0110) that was never a valid counter state. This is the fundamental cause of multi-bit CDC data corruption.

Gray code eliminates this hazard. Because only one bit changes per increment, even if a crossing is captured mid-transition, the destination will observe either the previous valid value or the current valid value — never a corrupt intermediate. This property is what makes Gray-coded pointer synchronization in Asynchronous FIFOs provably correct.

The conversion from binary to Gray code is: G[n] = B[n] XOR B[n+1], where B is the binary representation. The inverse (Gray to binary) is: B[n] = XOR of all G[n] bits from MSB downward. Both conversions are inexpensive in RTL — a few XOR gates — and do not add meaningful pipeline stages or timing pressure.

Gray code is also used in rotary encoder interfaces and other applications where single-step-change invariants are required.
