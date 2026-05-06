---
node_id: 123
name: AASD Reset Pattern
node_type: pattern
pillar: 03_applied_sciences
layer: rtl
domain: fpga_fabric
functional_role: reset
aliases:
  - AASD
  - async assert sync deassert
  - asynchronous assert synchronous deassert
  - ADSD reset
sources:
  - type: primary
    citation: "Cummings, C.E. (2002) Asynchronous & Synchronous Reset Design Techniques — Best Practices. SNUG San Jose 2002."
schema_version: "7.0"
relations:
  - target_node_id: 101
    relation: prevents
    confidence: 0.95
    reasoning: "The AASD pattern prevents metastability at reset de-assertion by synchronizing the release of reset to a clean clock edge, guaranteeing recovery time is satisfied for every flip-flop in the domain."
    context_scope: Reset De-assertion Safety
    causality_type: hard
  - target_node_id: 119
    relation: depends_on
    confidence: 0.90
    reasoning: "AASD pattern correctness depends on satisfying the recovery time constraint during the synchronized de-assertion. The synchronizer ensures the de-assertion always meets recovery time."
    context_scope: Reset Synchronizer Operation
    causality_type: hard
---

# AASD Reset Pattern

The Asynchronous Assert, Synchronous Deassert (AASD) pattern is the recommended reset design methodology for complex multi-clock-domain FPGA and ASIC designs. It combines the immediate assertion behavior of asynchronous reset with the timing safety of synchronous de-assertion, capturing the benefits of both approaches while eliminating their respective hazards.

Assert behavior (asynchronous): When the reset source activates — whether from a power-on-reset controller, watchdog timer, or external reset pin — reset is immediately asserted asynchronously to all flip-flops. This ensures the design can be placed in a known safe state regardless of clock status.

Deassert behavior (synchronous): Reset de-assertion is never allowed to reach flip-flops directly from the source. Instead, a Reset Synchronizer in each clock domain delays the de-assertion until two consecutive clock edges have passed, ensuring de-assertion occurs with full setup timing margin relative to the local clock.

The RTL implementation:
```systemverilog
// Reset synchronizer
always_ff @(posedge clk or posedge rst_async) begin
    if (rst_async) {rst_r1, rst_sync} <= 2'b11;
    else           {rst_r1, rst_sync} <= {1'b0, rst_r1};
end
```

The rst_sync signal is the domain-local synchronized reset, safe to use as a synchronous or asynchronous reset for all flip-flops in the domain. The chain of two flip-flops ensures de-assertion is synchronized with full recovery time margin.

Multi-domain designs require one Reset Synchronizer per clock domain. The order in which domains release from reset is controlled by the power sequencing logic at the system level.
