---
node_id: 132
name: Retention Register
node_type: concept
pillar: 03_applied_sciences
layer: rtl
domain: fpga_fabric
functional_role: power
aliases:
  - state retention register
  - retention flip-flop
  - always-on flip-flop
  - shadow register
sources:
  - type: primary
    citation: "Synopsys (2022) Multipower Framework User Guide: State Retention Power Gating. Synopsys Inc."
schema_version: "7.0"
relations:
  - target_node_id: 134
    relation: enables
    confidence: 0.94
    reasoning: "Retention registers enable power-gating with state preservation. Without retention registers, all flip-flop state is lost when a domain is powered down, and the domain must be fully re-initialized on power-up. Retention registers allow the domain to resume from its pre-shutdown state."
    context_scope: State-Preserving Power Gating
    causality_type: hard
---

# Retention Register

A retention register (also called a retention flip-flop or state retention power gating cell) is a specialized sequential element with two power supplies: a primary supply shared with the main power domain, and a secondary always-on supply that powers only a small "shadow" latch within the register. When the main power domain is shut down, the shadow latch retains the flip-flop's last value using the always-on supply, preserving state across the power-off event.

Without retention registers, all flip-flop state in a power-gated domain is lost when the domain powers down. When the domain powers up again, every register resets to its initial value, requiring a full re-initialization sequence before the block can resume computation from where it left off. This full re-initialization can be prohibitively slow for time-critical applications (such as real-time DSP processing) or may be functionally impossible (for example, mid-computation state in an encryption engine).

When retention registers are present, the save operation copies the main flip-flop value into the shadow latch before power is removed. On power restoration, the restore operation copies the shadow latch value back into the main flip-flop, recreating the pre-shutdown state. The domain then resumes operation from exactly the point at which it was suspended.

The trade-off: retention registers are larger and more expensive than standard flip-flops — the shadow latch adds area and the always-on secondary supply increases standby leakage. The designer must evaluate whether the power savings from domain gating exceed the overhead of the retention infrastructure for each specific workload.

When a power-gated DSP block produces incorrect results after resuming from power-off, the most likely root cause is absent or incorrectly timed retention register save/restore operations, leaving the block's state registers at their reset values rather than their pre-shutdown computation state.
