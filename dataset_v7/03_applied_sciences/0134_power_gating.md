---
node_id: 134
name: Power Gating
node_type: concept
pillar: 03_applied_sciences
layer: architecture
domain: fpga_fabric
functional_role: power
aliases:
  - power domain gating
  - power shutoff
  - PSO
  - power switch
sources:
  - type: primary
    citation: "Synopsys (2022) Power Compiler User Guide: Power Domain Management. Synopsys Inc."
  - type: secondary
    citation: "Xilinx UG906 (2021) Vivado Design Suite User Guide: Design Analysis and Closure Techniques. Power Analysis Section."
schema_version: "7.0"
relations:
  - target_node_id: 131
    relation: depends_on
    confidence: 0.96
    reasoning: "Power gating depends on isolation cells to safely manage the domain boundary. Without isolation cells, the floating outputs of the powered-down domain corrupt the always-on logic with X-propagation."
    context_scope: Safe Power Gating Implementation
    causality_type: hard
  - target_node_id: 132
    relation: depends_on
    confidence: 0.88
    reasoning: "Power gating with state preservation depends on retention registers. Without retention registers, all flip-flop state is lost when the domain powers down, requiring full re-initialization on resume."
    context_scope: State-Preserving Power Gating
    causality_type: soft
  - target_node_id: 133
    relation: causes
    confidence: 0.80
    reasoning: "Power gating without properly configured isolation cells causes X-propagation. The powered-down domain's outputs float to indeterminate voltages that propagate as unknown values into the always-on domain."
    context_scope: Missing Isolation Cell
    causality_type: soft
---

# Power Gating

Power gating is a dynamic power reduction technique that completely removes the supply voltage from a block of logic when that block is idle, eliminating both dynamic switching power and static leakage current in the gated domain. It achieves deeper power reduction than clock gating, which only suppresses switching power while leakage remains.

Power gating is implemented using header switches (PMOS transistors in the supply path) or footer switches (NMOS transistors in the ground path) that are controlled by a power management controller. When a domain is powered down, the switch network disconnects the supply, starving all logic in the domain.

Safe power gating requires a specific sequence of operations. Before power-down: (1) the domain's functional clocks are stopped; (2) retention register save is triggered (if state must be preserved); (3) isolation cells are enabled to clamp all domain outputs to defined logic levels; (4) the power switch network is de-energized. On power-up, the sequence reverses: switch network re-energized, isolation cells disabled, retention registers restored, clocks re-enabled.

Violating this sequence introduces well-defined failure modes. Missing isolation cells → X-propagation into always-on logic. Missing retention registers → state loss, incorrect computation after resume. Disabling isolation before power is stable → transient X-propagation. Enabling clocks before isolation is disabled → functional race conditions.

In FPGA designs, coarse-grained power gating is supported via Xilinx Dynamic Function eXchange (DFX) or through power management architecture where the FPGA controls external power rails to ASIC subsystems. In both cases, the isolation and retention requirements are identical to ASIC power gating.
