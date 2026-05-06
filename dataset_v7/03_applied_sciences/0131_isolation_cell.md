---
node_id: 131
name: Isolation Cell
node_type: concept
pillar: 03_applied_sciences
layer: rtl
domain: fpga_fabric
functional_role: power
aliases:
  - isolation buffer
  - power domain isolation cell
  - level shifter
  - domain boundary isolation
sources:
  - type: primary
    citation: "Synopsys (2022) Synopsys Low Power Application Note: UPF Power Domain Isolation. Synopsys Inc."
  - type: secondary
    citation: "IEEE P1801-2015 Standard for Design and Verification of Low-Power, Energy-Aware Electronic Systems (UPF)."
schema_version: "7.0"
relations:
  - target_node_id: 133
    relation: prevents
    confidence: 0.97
    reasoning: "Isolation cells clamp the output of a power-gated domain to a known logic level (0 or 1) before the domain is powered down. This prevents the floating or unknown output value from propagating as X-propagation into the always-on logic receiving the signal."
    context_scope: Power Domain Boundary
    causality_type: hard
---

# Isolation Cell

An isolation cell is a special-purpose logic element inserted at the boundary between a power-gatable domain and an always-on domain. When the source power domain is shut down, the isolation cell clamps its output to a defined logic level — typically 0 or 1, as specified in the power intent file (UPF or CPF) — preventing the floating or unknown output from the powered-down domain from propagating as X-propagation into the downstream always-on logic.

Without isolation cells, when a power domain is gated off, its output signals become indeterminate: they are neither driven to 0 nor to 1, but float to an intermediate voltage determined by leakage currents and parasitic capacitance. From the perspective of downstream logic, these signals appear as unknown values (X in simulation, indeterminate voltages in silicon). X-propagation can corrupt any logic that receives these signals, causing incorrect operation in the always-on portions of the design.

Isolation cells must be present on every signal path crossing from a power-gatable domain to an always-on domain. They are enabled (active clamping) before the domain is powered down and disabled (transparent pass-through) when the domain is active. The control signal for isolation cells must itself come from the always-on domain — using a power-gated signal to control the isolation of that same domain would create a race condition.

In FPGA designs, power gating is less common than in ASICs because FPGA fabric does not support fine-grained power domain gating. However, when FPGA designs interface with ASICs or SoC subsystems that use power gating, isolation cell requirements at the chip interface must be understood and verified. Power management controller designs on FPGAs must correctly sequence isolation cell enable before asserting power-down to any attached ASIC power domain.
