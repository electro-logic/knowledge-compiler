---
node_id: 137
name: Block RAM
node_type: concept
pillar: 03_applied_sciences
layer: architecture
domain: fpga_fabric
functional_role: null
aliases:
  - BRAM
  - block memory
  - 18K BRAM
  - 36K BRAM
  - true dual-port RAM
sources:
  - type: primary
    citation: "Xilinx UG473 (2021) 7 Series FPGAs Memory Resources User Guide. Xilinx Inc."
schema_version: "7.0"
relations:
  - target_node_id: 106
    relation: used_in
    confidence: 0.88
    reasoning: "Block RAM is the standard storage element for the data buffer in Asynchronous FIFO implementations. Its true dual-port capability (independent read and write ports on different clocks) enables the FIFO to maintain independent read and write clock domains."
    context_scope: Asynchronous FIFO Implementation
    causality_type: hard
---

# Block RAM

Block RAM (BRAM) is a dedicated, embedded memory resource built into FPGA fabric. Unlike distributed RAM (implemented from LUT flip-flop pairs), Block RAM consists of purpose-built SRAM arrays with synchronous read and write interfaces. Xilinx 7-series devices provide BRAMs in 18 Kbit and 36 Kbit configurations; UltraScale devices offer 36 Kbit BRAMs with optional FIFO logic.

Block RAM supports true dual-port (TDP) operation: two fully independent ports, each with its own clock, address, data, and control signals. This true dual-port capability is the key enabling feature for Asynchronous FIFO implementations — the write port operates in the write clock domain, the read port operates in the read clock domain, and the BRAM handles the physical memory access internally. No additional CDC logic is required for the data path; only the pointer synchronization (handled by Gray-coded values through 2FF synchronizers) requires cross-domain signal handling.

Block RAM supports configurable aspect ratios (width × depth) to match a wide range of storage requirements. A 36 Kbit BRAM can be configured as 32K×1, 16K×2, 8K×4, 4K×9, 2K×18, 1K×36, or 512×72 (with ECC). Multiple BRAMs can be cascaded in depth and width using dedicated cascade ports.

Block RAM has a read latency of one clock cycle (registered output mode) or supports optional output register pipelining for higher clock frequency at the cost of an additional latency cycle. Both modes are handled transparently by synthesis tools when BRAM primitive inference is used. Explicit BRAM instantiation via primitive (RAMB36E1, RAMB18E2) gives full control over all configuration parameters including collision behavior and initialization values.
