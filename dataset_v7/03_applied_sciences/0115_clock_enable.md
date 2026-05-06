---
node_id: 115
name: Clock Enable
node_type: concept
pillar: 03_applied_sciences
layer: architecture
domain: fpga_fabric
functional_role: power
aliases:
  - CE pin
  - clock enable signal
  - CE register
  - synchronous enable
sources:
  - type: primary
    citation: "Xilinx UG949 (2023) UltraFast Design Methodology Guide for FPGAs and SoCs. Section: Clock Enable Usage and Power Reduction."
schema_version: "7.0"
relations:
  - target_node_id: 108
    relation: mitigates
    confidence: 0.88
    reasoning: "Clock enable operates through dedicated synchronous CE pins, leaving the clock network untouched. This avoids the clock skew and glitch risks that clock gating introduces by manipulating the clock distribution tree, effectively mitigating skew-induced timing violations."
    context_scope: FPGA Power Reduction
    causality_type: hard
  - target_node_id: 114
    relation: similar_to
    confidence: 0.70
    reasoning: "Clock enable achieves the same functional goal as clock gating (suppressing register state changes to save power) but through a structurally different mechanism that is safe for FPGA fabric."
    context_scope: Power Management Alternatives
    causality_type: soft
---

# Clock Enable

The Clock Enable (CE) pin is the FPGA-native mechanism for suppressing register activity and reducing dynamic power consumption without manipulating the clock distribution network. All FPGA flip-flops include a dedicated CE input; when CE is de-asserted, the register holds its current state regardless of clock edges, but the clock tree continues operating normally.

This design is architecturally superior to clock gating for FPGA fabric because it does not affect the timing of the clock signal reaching any flip-flop. The clock network — global buffer, regional buffers, and routing — remains fully active and phase-aligned. Only the flip-flop's data capture function is suppressed. This means no skew is introduced, no glitches are possible on the clock signal, and Static Timing Analysis remains fully valid because the clock domain itself is unmodified.

Synthesis tools (Vivado, Quartus) automatically infer CE usage from RTL constructs:

```vhdl
if rising_edge(clk) then
    if enable = '1' then
        q <= d;
    end if;
end if;
```

This infers a flip-flop with CE connected to the enable signal, not a clock gate. The CE signal is routed on data routing resources, not the clock network, keeping it fully visible to timing analysis.

FPGA automated synchronizer detection also remains effective when CE is used for power reduction, because the clock domain structure is unchanged. Contrast this with clock gating on ASIC designs: gating the source clock of a CDC domain can create new metastability paths that are invisible to STA, as the false_path constraint remains applied to the original (ungated) CDC crossing annotation.
