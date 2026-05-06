---
node_id: 101
name: Metastability
node_type: concept
pillar: 03_applied_sciences
layer: physics
domain: fpga_fabric
functional_role: cdc
aliases:
  - metastable state
  - flip-flop metastability
  - MTBF degradation
  - indeterminate output state
sources:
  - type: primary
    citation: "Chaney, T.J. and Molnar, C.E. (1973) Anomalous Behavior of Synchronizer and Arbiter Circuits. IEEE Transactions on Computers C-22(4)."
  - type: secondary
    citation: "Cummings, C.E. (2008) CDC Design & Verification Techniques Using SystemVerilog. SNUG San Jose 2008."
schema_version: "7.0"
relations:
  - target_node_id: 105
    relation: implies
    confidence: 0.97
    reasoning: "Metastability in a design implies the need for a synchronizer such as the Two-Flip-Flop Synchronizer to resolve the condition."
    context_scope: Clock Domain Crossing
    causality_type: hard
---

# Metastability

Metastability is a physics-level failure mode in digital sequential logic in which a storage element — most commonly a flip-flop — enters an indeterminate voltage state that is neither a valid logic 0 nor a valid logic 1. This condition arises whenever the data input of a flip-flop does not meet the required setup time or hold time constraints relative to the active clock edge.

When a flip-flop is forced into a metastable state, its output voltage resolves toward a stable level over time following an exponential decay process governed by the device's gain-bandwidth product. The critical danger is that the resolution time is probabilistic: if downstream logic samples the output before it has fully resolved, the captured value will be indeterminate, and logic errors propagate through the design.

Metastability cannot be eliminated from digital systems that interface with asynchronous signals — it can only be managed by allowing sufficient resolution time. This is the fundamental purpose of synchronizer circuits. The Mean Time Between Failures (MTBF) is the standard metric for quantifying metastability risk; it increases exponentially with additional synchronization stages and decreases with clock frequency.

In FPGA designs, vendor tools identify flip-flops inferred as synchronizer inputs and apply ASYNC_REG or equivalent attributes to place them in the same logic slice, minimizing inter-stage routing delay and maximizing MTBF. Failing to apply these attributes is a common source of intermittent field failures.

Primary root causes are setup time violation, hold time violation, and clock domain crossing events. Every synchronizer design in the system should be evaluated against the MTBF target for the intended operational environment.
