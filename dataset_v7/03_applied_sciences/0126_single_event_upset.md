---
node_id: 126
name: Single Event Upset
node_type: concept
pillar: 03_applied_sciences
layer: physics
domain: aerospace_hardware
functional_role: radiation_hardening
aliases:
  - SEU
  - single bit upset
  - bit flip
  - radiation-induced bit flip
sources:
  - type: primary
    citation: "Petersen, E.L. (2011) Single Event Effects in Aerospace. Wiley-IEEE Press."
schema_version: "7.0"
relations:
  - target_node_id: 127
    relation: causes
    confidence: 0.98
    reasoning: "A Single Event Upset directly causes a soft error by flipping a storage cell bit from its correct state to the complementary state, corrupting the value stored in that register or memory cell."
    context_scope: Radiation Effects in Sequential Logic
    causality_type: hard
---

# Single Event Upset

A Single Event Upset (SEU) is a change of state in a semiconductor storage element caused by the passage of a single ionizing particle through the sensitive volume of the device. The particle — a cosmic ray proton, a heavy ion, or an alpha particle from package material radioactive decay — deposits electrical charge along its track. If this charge is collected by the p-n junction associated with a storage node, it can generate a current transient sufficient to flip the logic state of the cell.

SEUs are characterized by their non-destructive and transient nature: the particle does not permanently damage the silicon, and the device continues to operate correctly in subsequent clock cycles. However, the corrupted bit value persists in the storage cell until it is explicitly overwritten or reset. This persistence is what makes SEUs potentially dangerous to long-duration space missions.

The probability of an SEU is quantified by the device's cross-section (cm²/bit), measured in heavy-ion and proton irradiation tests per JEDEC JESD57 methodology. The expected SEU rate in orbit is computed from the cross-section and the particle flux at the target orbit, yielding an upset rate in upsets/bit-day or upsets/device-day.

SEUs in flip-flops corrupt the runtime state of the logic. SEUs in FPGA configuration memory (SRAM cells) corrupt the circuit structure itself, potentially causing incorrect logic behavior. Both categories must be addressed in radiation-hardened designs: Triple Modular Redundancy for flip-flop upsets, and Configuration Scrubbing for configuration memory upsets.

Alpha-particle SEUs can also occur at sea level in terrestrial applications, particularly in high-density memory arrays — this is the origin of ECC in server DRAM.
