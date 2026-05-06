---
node_id: 133
name: X-Propagation
node_type: failure
pillar: 03_applied_sciences
layer: rtl
domain: fpga_fabric
functional_role: power
aliases:
  - X-prop
  - unknown value propagation
  - X state corruption
  - indeterminate value spread
sources:
  - type: primary
    citation: "Mentor Graphics (2020) DFT and Low-Power Simulation Verification Guide. Siemens EDA."
schema_version: "7.0"
relations:
  - target_node_id: 131
    relation: implies
    confidence: 0.92
    reasoning: "X-propagation at a power domain boundary implies that isolation cells are absent or misconfigured. Correcting X-propagation requires isolation cells to clamp the domain boundary outputs to known values before power-down."
    context_scope: Power Domain Boundary Failure
    causality_type: soft
---

# X-Propagation

X-propagation (X-prop) is the simulation and silicon failure mode in which an unknown or indeterminate logic value — represented as 'X' in HDL simulation — spreads from its origin through downstream combinational and sequential logic, corrupting an increasingly large portion of the design's state.

In power domain contexts, X-propagation originates at the boundary between a powered-down domain and always-on logic. When the power-gated domain is shut off, its output flip-flops lose their supply voltage and their outputs float to an indeterminate voltage between the logic 0 and logic 1 thresholds. The downstream always-on gates receiving these signals interpret the floating voltages as metastable or unknown inputs, producing unpredictable outputs that themselves become X sources for the next logic level.

X-propagation is catastrophic in designs with feedback paths — an X value that feeds back into a register will corrupt the register's state, and the corruption persists across clock cycles, spreading to every logic node that depends on that register. The scope of corruption grows with each clock cycle until it reaches reset logic or constant-driven nodes.

In simulation, X-propagation is visible as X values spreading through the waveform viewer. In silicon, the effect is incorrect logic behavior: wrong computation results, stuck FSMs, incorrect address generation, and protocol failures. Unlike simulation, silicon does not display 'X' — the floating node resolves to either 0 or 1 based on transient conditions, making silicon X-propagation intermittent and difficult to debug.

Root cause analysis of X-propagation at power domain boundaries almost invariably finds absent or improperly timed isolation cells. The isolation cell prevents the floating output from reaching the always-on domain by clamping it to a defined logic level before the domain powers down.
