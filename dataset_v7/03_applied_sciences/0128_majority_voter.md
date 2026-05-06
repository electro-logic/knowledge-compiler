---
node_id: 128
name: Majority Voter
node_type: concept
pillar: 03_applied_sciences
layer: rtl
domain: aerospace_hardware
functional_role: radiation_hardening
aliases:
  - majority vote circuit
  - 2-of-3 voter
  - triplicated voter
  - bit-level voter
sources:
  - type: primary
    citation: "Xilinx XAPP1098 (2012) Triple Modular Redundancy Design Techniques for Virtex-5 FPGAs."
  - type: secondary
    citation: "Wakerly, J.F. (2017) Digital Design: Principles and Practices, 5th ed. Pearson. Chapter 9."
schema_version: "7.0"
relations:
  - target_node_id: 124
    relation: part_of
    confidence: 0.99
    reasoning: "The Majority Voter is an essential architectural component of every TMR implementation. TMR without a voter cannot mask errors — the voter is the mechanism by which the three redundant copies produce a single correct output despite one copy being corrupted."
    context_scope: TMR Architecture
    causality_type: hard
---

# Majority Voter

The Majority Voter is the combinational logic circuit that is the functional heart of Triple Modular Redundancy. It accepts three binary inputs — A, B, and C, representing the outputs of the three triplicated logic copies — and produces an output equal to the value held by at least two of the three inputs:

  Y = (A AND B) OR (B AND C) OR (A AND C)

For multi-bit outputs, a separate majority voter is instantiated for each bit position, operating independently. This per-bit voting structure ensures that a single-bit SEU in any one copy of the triplicated logic is masked — the two correct copies outvote the corrupted copy regardless of which bit was flipped.

In TMR FPGA implementations, the majority voter itself is a potential SEU target. An SEU in the voter circuit can corrupt the voted output even when all three triplicated copies are correct. For this reason, the voter is sometimes triplicated as well (a "voted voter" architecture), or it is implemented using radiation-hardened cell libraries that are immune to single-particle upsets.

Voter granularity is an important architectural choice. Inserting voters only at module output ports reduces voter overhead but allows internal SEU faults to accumulate within a module across multiple clock cycles before being masked at the output. Inserting voters at every register boundary provides cycle-by-cycle error masking but triples the register count and adds a vote-to-register timing stage to every path.

The majority voter adds combinational delay between TMR copies. This delay must be accounted for in timing analysis, as it reduces the available setup margin for the downstream register capturing the voted result.
