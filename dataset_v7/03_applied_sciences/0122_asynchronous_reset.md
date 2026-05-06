---
node_id: 122
name: Asynchronous Reset
node_type: concept
pillar: 03_applied_sciences
layer: rtl
domain: fpga_fabric
functional_role: reset
aliases:
  - async reset
  - asynchronous reset strategy
  - async active-low reset
sources:
  - type: primary
    citation: "Cummings, C.E. (2002) Asynchronous & Synchronous Reset Design Techniques — Best Practices. SNUG San Jose 2002."
schema_version: "7.0"
relations:
  - target_node_id: 101
    relation: causes
    confidence: 0.85
    reasoning: "Asynchronous reset de-assertion can cause metastability if the reset signal releases within the recovery time window of the destination flip-flop's clock edge. This is the primary hazard associated with asynchronous reset design."
    context_scope: Asynchronous Reset De-assertion
    causality_type: hard
  - target_node_id: 118
    relation: depends_on
    confidence: 0.92
    reasoning: "Safe asynchronous reset design requires a Reset Synchronizer to synchronize de-assertion to the local clock domain, preventing recovery time violations."
    context_scope: Safe Async Reset Implementation
    causality_type: hard
---

# Asynchronous Reset

Asynchronous reset is a reset strategy in which the reset signal directly asserts the flip-flop's asynchronous reset input (typically RST or RSTB), bypassing the clock entirely. Reset assertion takes immediate effect regardless of the clock state; no clock edge is required.

This immediate assertion behavior is the key advantage of asynchronous reset: the design can be placed into a known state instantly, even when the clock is stopped, gated, or has not yet stabilized after power-up. For this reason, asynchronous reset is commonly used as the primary power-on reset mechanism.

In Verilog/SystemVerilog:
```systemverilog
always_ff @(posedge clk or posedge rst) begin
    if (rst) q <= '0;
    else     q <= d;
end
```

The critical hazard is reset de-assertion (the transition from reset to normal operation). When reset releases, if any flip-flop observes the de-assertion within its recovery time window, it enters a metastable state. In a complex design with many flip-flops across multiple clock domains, this scenario is essentially certain to occur on some flip-flop unless de-assertion is explicitly synchronized.

The safe implementation of asynchronous reset follows the AASD (Asynchronous Assert, Synchronous Deassert) pattern: assert reset asynchronously (which is safe), but synchronize de-assertion through a Reset Synchronizer to the local clock domain. This pattern combines the immediacy benefit of asynchronous assertion with the timing safety of synchronous de-assertion.

On Xilinx FPGAs, flip-flops have dedicated asynchronous reset inputs (AR) that assert without clock dependency, matching this pattern.
