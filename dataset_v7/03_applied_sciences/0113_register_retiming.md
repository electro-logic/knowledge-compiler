---
node_id: 113
name: Register Retiming
node_type: concept
pillar: 03_applied_sciences
layer: rtl
domain: fpga_fabric
functional_role: null
aliases:
  - retiming
  - logic retiming
  - register balancing
  - automated retiming
sources:
  - type: secondary
    citation: "Leiserson, C.E. and Saxe, J.B. (1991) Retiming Synchronous Circuitry. Algorithmica 6(1):5-35."
  - type: primary
    citation: "Xilinx UG949 (2023) UltraFast Design Methodology Guide. Section: Retiming and Performance Optimization."
schema_version: "7.0"
relations:
  - target_node_id: 111
    relation: fixes
    confidence: 0.88
    reasoning: "Register retiming moves existing register boundaries across combinational logic to balance path delays, converting negative slack on overloaded paths into positive slack without adding pipeline latency."
    context_scope: Timing Optimization
    causality_type: hard
  - target_node_id: 112
    relation: similar_to
    confidence: 0.75
    reasoning: "Register retiming achieves similar timing improvement goals as pipelining but does so by rebalancing existing registers rather than inserting new ones, resulting in no additional latency."
    context_scope: Timing Closure Strategy
    causality_type: soft
---

# Register Retiming

Register retiming is a timing optimization technique in which flip-flop register boundaries are moved across combinational logic gates to balance the delay distribution between sequential stages. Unlike pipelining, which adds new registers and increases pipeline depth, retiming preserves the total number of register stages and therefore does not increase latency.

The algorithm identifies paths where one pipeline stage is timing-critical (the combinational delay exceeds the clock period) while the adjacent stage has excess slack. It moves a register across the logic boundary: logically equivalent transformations that push registers through adders, comparators, muxes, and other combinational primitives while preserving the circuit's transfer function.

Retiming is performed by synthesis tools (Vivado Synthesis, Synplify) during optimization. Designers enable it via synthesis attributes (RETIMING attribute in Vivado) or implementation directives. The tool attempts to minimize the critical path delay while satisfying all functional equivalence constraints.

Limitations exist: retiming cannot cross module boundaries that the tool treats as black boxes, and it cannot move registers past asynchronous reset logic without breaking the reset behavior. Complex counter or state machine registers are often retiming-exempt due to their feedback structure.

The distinction from pipelining: a designer who writes a three-stage pipeline in RTL is explicitly controlling latency; retiming is a tool optimization that moves latency-transparent registers invisibly. Both aim to reduce the critical path, but retiming preserves the original RTL latency specification while improving physical timing.
