---
node_id: 136
name: Input Synchronizer
node_type: pattern
pillar: 03_applied_sciences
layer: architecture
domain: fpga_fabric
functional_role: cdc
aliases:
  - external input synchronizer
  - async input sync
  - off-chip signal synchronizer
  - IO synchronizer
sources:
  - type: primary
    citation: "Xilinx UG949 (2023) UltraFast Design Methodology Guide. Section: Synchronizer Guidelines for External Inputs."
schema_version: "7.0"
relations:
  - target_node_id: 105
    relation: depends_on
    confidence: 0.96
    reasoning: "An input synchronizer for off-chip signals is essentially a Two-Flip-Flop Synchronizer applied to the external input. The 2FF synchronizer is the mandatory primitive for handling any signal that is asynchronous to the FPGA's internal clock."
    context_scope: External Signal Synchronization
    causality_type: hard
  - target_node_id: 101
    relation: fixes
    confidence: 0.92
    reasoning: "The input synchronizer fixes metastability at the FPGA's clock domain boundary by providing a full clock period of resolution time for any metastable flip-flop before its output is sampled by internal logic."
    context_scope: External Asynchronous Signal Handling
    causality_type: hard
---

# Input Synchronizer

An Input Synchronizer is the design pattern for safely handling any signal that arrives at an FPGA from outside the device's synchronous clock domain — including external control signals, sensor inputs, communication interfaces, and mechanical switch signals. Because off-chip signals are asynchronous to the FPGA's internal clock, they will, with certainty, violate setup or hold time at some point during operation.

The implementation is a Two-Flip-Flop Synchronizer instantiated at the FPGA's I/O boundary. The first flip-flop captures the external signal with the FPGA clock; this flip-flop is the metastability absorber and must be given a full clock period to resolve before its output is sampled by the second flip-flop. The second flip-flop provides the stable, synchronized version of the input to the internal logic.

In Xilinx FPGAs, the ASYNC_REG attribute must be applied to both flip-flops of the synchronizer, instructing the implementation tools to:
1. Place both flip-flops in the same logic slice (minimizing inter-stage routing delay)
2. Apply a set_max_delay -datapath_only constraint between the async input and the first synchronizer FF
3. Set a false_path from the external signal to suppress setup/hold checks on the first FF's input

Failure to use ASYNC_REG does not prevent the two-FF placement from working, but it removes the tool guarantee of optimal placement and the false_path constraint, causing spurious timing violations in the report.

When the external signal comes from a mechanical source (button, switch), debouncing logic should precede the input synchronizer in the signal chain.
