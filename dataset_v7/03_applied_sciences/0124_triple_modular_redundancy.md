---
node_id: 124
name: Triple Modular Redundancy
node_type: pattern
pillar: 03_applied_sciences
layer: architecture
domain: aerospace_hardware
functional_role: radiation_hardening
aliases:
  - TMR
  - triple redundancy
  - hardware triplification
  - triplication
sources:
  - type: primary
    citation: "NASA Technical Handbook NASA-HDBK-4001 (2013) Radiation Effects on Electronics. National Aeronautics and Space Administration."
  - type: primary
    citation: "ESA ECSS-Q-ST-60-02C (2013) Techniques for Radiation Hardness Assurance. European Space Agency."
  - type: secondary
    citation: "Wakerly, J.F. (2017) Digital Design: Principles and Practices, 5th ed. Pearson. Chapter 9: Fault Tolerance."
  - type: secondary
    citation: "Xilinx XAPP1098 (2012) Triple Modular Redundancy Design Techniques for Virtex-5 FPGAs."
schema_version: "7.0"
relations:
  - target_node_id: 127
    relation: prevents
    confidence: 0.97
    reasoning: "TMR triplicates the logic and uses a majority voter to mask single-event upsets before they corrupt the output. With three copies, any one copy experiencing a soft error is outvoted by the two correct copies, preventing the error from affecting the design output."
    context_scope: Single-Event Upset Mitigation
    causality_type: hard
  - target_node_id: 128
    relation: depends_on
    confidence: 0.98
    reasoning: "TMR fundamentally depends on a majority voter circuit to compare the outputs of the three triplicated copies and select the correct (majority) value. Without the voter, triplification alone provides no error masking."
    context_scope: TMR Architecture
    causality_type: hard
---

# Triple Modular Redundancy

Triple Modular Redundancy (TMR) is the principal fault-tolerance design pattern for radiation-hardened digital electronics. It operates by triplicating the logic circuit three times and feeding all three copies' outputs into a Majority Voter, which selects the value held by at least two of the three copies.

The fault model TMR targets is the Single-Event Upset (SEU): a transient bit flip in a flip-flop or SRAM cell caused by an ionizing particle strike. When one of the three TMR copies experiences an SEU, its output disagrees with the other two. The Majority Voter outputs the value held by two copies, masking the error completely from the downstream logic.

TMR provides masking — not detection — of single errors. It cannot correct double errors (two copies simultaneously flipping), though the probability of simultaneous upsets in space environments is several orders of magnitude lower than single upsets for any given logic block.

For FPGAs, TMR is applied at multiple granularities. Full-device TMR triplicates every flip-flop and combinational element, then inserts majority voters at module boundaries. Partial TMR applies only to critical state registers. Configuration memory is addressed separately by Configuration Scrubbing, which periodically refreshes the FPGA's programming memory from a known-good bitstream to remove latent SEU-induced faults before they accumulate into multi-bit failures.

The evidence base for TMR effectiveness in space applications is extensive: NASA HDBK-4001, ESA ECSS-Q-ST-60-02C, and numerous mission-specific qualification reports document TMR as the standard mitigation against Single-Event Effects in FPGA-based space systems.
