---
node_id: 127
name: Soft Error
node_type: failure
pillar: 03_applied_sciences
layer: physics
domain: aerospace_hardware
functional_role: radiation_hardening
aliases:
  - soft error
  - transient fault
  - bit-flip error
  - non-destructive upset
sources:
  - type: primary
    citation: "Baumann, R.C. (2005) Radiation-induced soft errors in advanced semiconductor technologies. IEEE Transactions on Device and Materials Reliability 5(3):305-316."
schema_version: "7.0"
relations:
  - target_node_id: 124
    relation: implies
    confidence: 0.90
    reasoning: "The presence of soft errors in a radiation environment implies the need for Triple Modular Redundancy or equivalent fault-masking mitigation to maintain system reliability."
    context_scope: Radiation-Hardened Design Requirement
    causality_type: soft
---

# Soft Error

A soft error is a data corruption event in a semiconductor storage element that results in an incorrect logic value being retained, without any permanent physical damage to the device. The term "soft" distinguishes this failure mode from hard errors (permanent device damage), reflecting the fact that the circuit itself remains functional and will operate correctly once the corrupted value is overwritten with correct data.

Soft errors are the operational consequence of Single-Event Upsets. When an ionizing particle flips a storage bit, the register or memory cell holds an incorrect value until the next write operation restores correct data. In a clocked digital design, the flipped bit will propagate through the logic on the next clock edge, potentially corrupting downstream computation or system state.

The severity of a soft error depends on where it occurs. A soft error in an arithmetic register used for a transient calculation may be benign — the computation simply produces one incorrect result. A soft error in a control register, address pointer, or FSM state register can cause catastrophic behavioral failures: an FSM entering an undefined state, a memory controller accessing the wrong address, or a communication controller corrupting a packet.

Soft errors occur in all environments: space (cosmic rays, solar particles), high altitude (atmospheric neutrons), and terrestrial (package-material alpha particles, atmospheric neutrons at sea level). The rate differs by many orders of magnitude between a low-Earth orbit satellite and a ground-based server, but the failure mechanism is identical.

Triple Modular Redundancy is the hardware-level mitigation: by voting three redundant copies, TMR prevents any single soft error from corrupting the majority output. Configuration Scrubbing repairs soft errors that accumulate in FPGA configuration SRAM between scrub cycles.
