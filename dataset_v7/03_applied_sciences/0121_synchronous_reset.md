---
node_id: 121
name: Synchronous Reset
node_type: concept
pillar: 03_applied_sciences
layer: rtl
domain: fpga_fabric
functional_role: reset
aliases:
  - sync reset
  - synchronous reset strategy
  - clocked reset
sources:
  - type: primary
    citation: "Xilinx UG949 (2023) UltraFast Design Methodology Guide. Section: Reset Strategies."
  - type: secondary
    citation: "Cummings, C.E. (2002) Asynchronous & Synchronous Reset Design Techniques — Best Practices. SNUG San Jose 2002."
schema_version: "7.0"
relations:
  - target_node_id: 122
    relation: contradicts
    confidence: 0.82
    reasoning: "Synchronous and asynchronous reset represent opposing reset strategies with different trade-offs in timing analysis, FPGA resource usage, and glitch immunity. Choosing one implies not using the other on the same register."
    context_scope: Reset Strategy Selection
    causality_type: soft
  - target_node_id: 101
    relation: prevents
    confidence: 0.90
    reasoning: "Synchronous reset prevents metastability at reset boundaries by constraining reset de-assertion to a clean clock edge, ensuring all flip-flops receive the release signal with proper setup margin."
    context_scope: FPGA Reset Design
    causality_type: hard
---

# Synchronous Reset

Synchronous reset is a reset strategy in which the reset signal is sampled at the clock edge and only takes effect when a clock edge is present. The flip-flop does not use its asynchronous reset input; instead, reset is implemented as a condition in the data path logic:

```vhdl
if rising_edge(clk) then
    if rst = '1' then
        q <= '0';
    else
        q <= d;
    end if;
end if;
```

The primary advantage of synchronous reset is that it eliminates asynchronous reset timing hazards entirely. Since reset is captured at the clock edge like any other data signal, no recovery time or removal time violations are possible. Static Timing Analysis treats the synchronous reset path as an ordinary data path, making the timing fully analyzable.

On FPGAs, synchronous reset has a key advantage: it can use the dedicated CE input to implement reset without consuming LUT resources for the reset mux. However, Xilinx FPGA flip-flops include a dedicated synchronous Set/Reset input (S/R) which can be used for synchronous reset, but only one polarity is available per flip-flop — mixing synchronous set and reset on the same register typically requires additional LUT logic.

The disadvantage of synchronous reset is that it requires an active clock to take effect. If the clock is stopped or gated, synchronous reset cannot propagate. This makes synchronous reset unsuitable as the only reset mechanism in designs where the clock may be gated or halted. A combination of asynchronous assertion with synchronous de-assertion (AASD) addresses this limitation.
