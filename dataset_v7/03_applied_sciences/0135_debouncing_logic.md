---
node_id: 135
name: Debouncing Logic
node_type: concept
pillar: 03_applied_sciences
layer: rtl
domain: fpga_fabric
functional_role: null
aliases:
  - debounce filter
  - switch debouncer
  - button debouncing
  - contact bounce filter
sources:
  - type: primary
    citation: "Xilinx UG949 (2023) UltraFast Design Methodology Guide. Section: I/O Timing and External Signal Handling."
schema_version: "7.0"
relations:
  - target_node_id: 136
    relation: used_in
    confidence: 0.85
    reasoning: "Debouncing logic is used in input synchronizer designs for mechanical switch and button inputs, where contact bounce produces multiple rapid signal transitions that must be filtered before the signal is safely synchronized into the FPGA clock domain."
    context_scope: Mechanical Input Interface
    causality_type: soft
---

# Debouncing Logic

Debouncing logic is an RTL circuit that filters the rapid, spurious transitions produced by mechanical switches, buttons, and relay contacts as their metal contacts physically bounce during a state change. A mechanical switch does not produce a single clean transition when pressed or released; instead, it generates a burst of transitions over a period of 1–50 milliseconds as the contacts make and break contact multiple times before settling.

From an FPGA's perspective, these bounce transitions appear as a valid signal oscillating between 0 and 1 at audio frequencies. Without debouncing, a single button press would register as multiple events in the FPGA's clocked domain, causing incorrect behavior in event-driven designs (FSMs, counters, edge detectors).

The canonical debounce implementation is a counter-based filter: the input signal is sampled at a slow rate (typically 1–10 ms per sample). Only when the signal has been stable at the new value for a defined number of consecutive samples (e.g., 16 or 32 samples) does the output register update. This approach is insensitive to bounce patterns and requires no analog components.

An alternative approach uses a one-shot (pulse extender) design: detect the first edge, suppress all transitions for a fixed dead time, then re-enable detection. This is less reliable when bounce extends beyond the dead time.

Debouncing logic is always followed by a synchronizer when the mechanical input enters an FPGA clock domain. The complete signal chain for a button input is: mechanical button → debounce filter → Two-Flip-Flop Synchronizer → domain-internal registered signal. Omitting the synchronizer after debouncing still results in metastability, since the debouncer operates asynchronously to the FPGA clock.
