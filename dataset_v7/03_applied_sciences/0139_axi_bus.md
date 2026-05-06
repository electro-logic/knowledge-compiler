---
node_id: 139
name: AXI Bus
node_type: concept
pillar: 03_applied_sciences
layer: architecture
domain: fpga_fabric
functional_role: null
aliases:
  - AXI
  - AXI4
  - AMBA AXI
  - AXI4-Lite
  - AXI4-Stream
  - Advanced eXtensible Interface
sources:
  - type: primary
    citation: "ARM (2021) AMBA AXI and ACE Protocol Specification AXI3, AXI4, and AXI4-Lite. ARM IHI0022H."
schema_version: "7.0"
relations:
  - target_node_id: 104
    relation: depends_on
    confidence: 0.85
    reasoning: "AXI bus crossings between clock domains depend on correct CDC handling. AXI interconnects that cross clock domain boundaries (e.g., AMBA Clock Domain Converters) must implement proper CDC synchronization for all handshaking signals."
    context_scope: Multi-Clock AXI Interconnect
    causality_type: hard
  - target_node_id: 106
    relation: used_in
    confidence: 0.80
    reasoning: "Asynchronous FIFOs are used in AXI clock domain converter implementations to buffer AXI data bursts crossing between asynchronous clock domains while preserving burst ordering and flow control."
    context_scope: AXI Clock Domain Converter
    causality_type: soft
---

# AXI Bus

The AXI (Advanced eXtensible Interface) bus is the industry-standard on-chip communication protocol defined in the ARM AMBA specification family. It is the dominant interconnect standard in FPGA SoC designs (Xilinx Zynq, Intel SoC) and is supported by all major FPGA vendor IP ecosystems.

AXI4 provides five independent channels: Write Address (AW), Write Data (W), Write Response (B), Read Address (AR), and Read Data (R). The five-channel architecture allows outstanding transactions (multiple transfers in flight), burst transfers (up to 256 beats per transaction), and independent flow control via VALID/READY handshaking on each channel. AXI4-Lite is a simplified subset for register-mapped control interfaces. AXI4-Stream is a unidirectional streaming protocol without address channels, used for data-plane pipelines.

Clock domain crossings in AXI-based designs are common in multi-clock SoCs where the CPU subsystem, DDR controller, and user logic run at different frequencies. The standard solution is an AXI Clock Domain Converter IP block, which wraps an Asynchronous FIFO for each channel's data, passing VALID and READY handshaking signals through Two-Flip-Flop Synchronizers. The independent VALID and READY synchronization must preserve the AXI handshake invariant: data must not be transferred until both VALID and READY are asserted in the same clock cycle at the destination.

AXI interconnect implementations use Gray-coded FIFOs for burst data channels and handshake synchronizers for the request-response channels, combining the techniques documented in the Asynchronous FIFO and Handshake Protocol patterns to handle all five AXI channel types safely across clock domains.
