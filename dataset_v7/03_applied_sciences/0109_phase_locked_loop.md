---
node_id: 109
name: Phase-Locked Loop
node_type: concept
pillar: 03_applied_sciences
layer: architecture
domain: fpga_fabric
functional_role: timing
aliases:
  - PLL
  - DLL
  - Digital Phase-Locked Loop
  - clock synthesizer
  - MMCM
sources:
  - type: primary
    citation: "Xilinx UG472 (2021) 7 Series FPGAs Clocking Resources User Guide. Xilinx Inc."
schema_version: "7.0"
relations:
  - target_node_id: 108
    relation: decreases
    confidence: 0.96
    reasoning: "A PLL generates stable, phase-aligned output clocks that minimize arrival-time differences at flip-flop clock pins across the device, directly reducing clock skew."
    context_scope: FPGA Clock Management
    causality_type: hard
  - target_node_id: 101
    relation: mitigates
    confidence: 0.88
    reasoning: "By reducing clock skew and providing stable clock edges, PLLs indirectly mitigate the risk of metastability caused by timing margin erosion."
    context_scope: Timing Margin Improvement
    causality_type: hard
---

# Phase-Locked Loop

A Phase-Locked Loop (PLL), or Mixed-Mode Clock Manager (MMCM) on Xilinx devices, is a dedicated analog clock management block embedded in FPGA fabric. Its primary functions are frequency synthesis, phase shifting, duty cycle correction, and clock skew reduction across the device.

The PLL operates by comparing a reference clock to a divided version of its output through an internal feedback loop. A phase detector measures the error, a charge pump adjusts a voltage-controlled oscillator (VCO), and the loop locks when the output is phase-aligned to the reference. Once locked, the PLL maintains this alignment with tight jitter specifications — typically under 100 ps RMS.

PLLs mitigate setup and hold time violations by two mechanisms. First, they reduce clock skew by providing low-impedance, matched clock distribution to all downstream clock domains. Second, they allow phase shifting of derived clocks to deliberately position clock edges within the safe sampling window of destination flip-flops — a technique used for source-synchronous interfaces (DDR memory, high-speed serial).

FPGAs provide dedicated global clock buffers (BUFG) that work in conjunction with PLLs to distribute clock signals through the lowest-skew routing resources. Using a PLL output without an appropriate BUFG, or routing a PLL output on non-clock routing, negates its skew-reduction benefit.

PLLs require a lock-time after power-up and must be held in reset during startup. Designs that sample PLL-derived clocks before lock is asserted introduce timing violations.
