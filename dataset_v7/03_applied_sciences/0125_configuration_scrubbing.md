---
node_id: 125
name: Configuration Scrubbing
node_type: pattern
pillar: 03_applied_sciences
layer: architecture
domain: fpga_fabric
functional_role: radiation_hardening
aliases:
  - FPGA scrubbing
  - configuration memory scrubbing
  - configuration refresh
  - bitstream scrubbing
sources:
  - type: primary
    citation: "Xilinx XAPP1073 (2010) Virtex-5 FPGA Configuration User Guide — SEU Mitigation. Xilinx Inc."
  - type: secondary
    citation: "NASA/CR-2008-215009 Reliability and Radiation Effects in Compound Semiconductors. NASA Glenn Research Center."
schema_version: "7.0"
relations:
  - target_node_id: 127
    relation: fixes
    confidence: 0.93
    reasoning: "Configuration scrubbing repairs soft errors that have corrupted the FPGA's configuration memory (SRAM bits that define the routing and logic). By periodically rewriting the configuration from a stored golden bitstream, scrubbing removes latent faults before they accumulate into uncorrectable multi-bit corruption."
    context_scope: FPGA Configuration Memory SEU Repair
    causality_type: hard
  - target_node_id: 126
    relation: mitigates
    confidence: 0.88
    reasoning: "Configuration scrubbing mitigates the long-term impact of Single Event Upsets in FPGA configuration memory by limiting the dwell time of any configuration fault before it is repaired."
    context_scope: SEU Mitigation Strategy
    causality_type: hard
---

# Configuration Scrubbing

Configuration Scrubbing is a radiation-hardening technique specific to SRAM-based FPGAs. Unlike flip-flop-based soft errors, which affect the design's runtime state, FPGA configuration memory (SRAM cells that define routing connections and LUT contents) is also susceptible to Single-Event Upsets. A bit flip in the configuration memory silently changes the logical structure of the implemented circuit, potentially corrupting any computation that uses the affected routing or LUT.

Scrubbing periodically re-reads the configuration bitstream from a radiation-hardened storage medium (typically EDAC-protected flash or EEPROM) and rewrites it to the FPGA's configuration memory. On Xilinx FPGAs, the ICAP (Internal Configuration Access Port) or JTAG interface is used for frame-by-frame configuration verification and repair.

Two scrubbing strategies exist. Blind scrubbing unconditionally rewrites every configuration frame at a fixed interval, regardless of whether any upset has occurred. Readback scrubbing reads each frame, compares it to the expected bitstream, and only rewrites frames with detected errors. Readback scrubbing uses less bus bandwidth but requires on-device comparison logic.

Configuration scrubbing is complementary to TMR, not a replacement. TMR masks single-event upsets in flip-flops at the moment they occur. Scrubbing repairs accumulated faults in configuration memory over time. A complete radiation-hardening strategy for high-reliability FPGA designs typically employs both: TMR for runtime logic, and scrubbing for configuration memory integrity.

The scrub period must be chosen to keep the probability of a second SEU occurring in the same configuration frame before the first is repaired below the system's reliability target.
