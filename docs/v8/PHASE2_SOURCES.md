# Phase 2 — the conflict corpus: what the sources actually disagree about

**Status**: source survey only, written 2026-07-30 while the Phase-1 sweep ran. No corpus built,
no questions authored, no thresholds committed. Those are Phase-2 deliverables and follow the
Phase-1 verdict.

## Why this note exists

The README's motivating example has always been "ASIC says clock-gate, FPGA says don't" — a clean
binary contradiction. Reading the four acquired sources against each other shows the real
disagreement is **three-way and mechanism-dependent**, which is *better* for Phase 2: a binary
contradiction can be resolved by naming the vendor, whereas this one cannot be answered correctly
without arbitrating on authority *and* on which gating mechanism is meant. Naive concatenation of
these passages into one context window is exactly where an unstructured RAG answer should go
wrong — and where `contradicts` + `context_scope` should earn their keep, if they ever do.

## The three positions, with locations

| Source | Authority scope | Position |
|---|---|---|
| [`asic_rtl_clock_gating_snug2000.pdf`](../../../FpgaHutter/docs/PDF/asic_rtl_clock_gating_snug2000.pdf) pp. 2–9 | ASIC, 0.5 µm, Synopsys Power Compiler | RTL clock gating is *the* power technique. Insert latch-based gating cells broadly (default: register banks with common enables ≥ 3 bits). Reports ~⅔ power reduction on a 200K-gate ASIC. |
| [`xilinx_ug949_ultrafast_methodology.pdf`](../../../FpgaHutter/docs/PDF/xilinx_ug949_ultrafast_methodology.pdf) pp. 53–55, 79 | AMD/Xilinx FPGA fabric | Two-sided. Clock enables "significantly reduce design power" — **but** proliferating low-fanout enables inflates control sets, causing *decreased placement density, increased power, reduced achievable clock frequency*. p79 then prescribes the resolution: **gate at the driving source, not per-load**, and **use the clock-enable ports of dedicated clock buffers** (BUFGCE) rather than fabric logic. |
| [`quartus_power_analysis_optimization.pdf`](../../../FpgaHutter/docs/PDF/quartus_power_analysis_optimization.pdf) §2.4.1.1, §2.4.1.2, p41 | Intel/Altera FPGA fabric | Endorses clock gating on FPGA outright: "for designs containing logic that is not operational 100% of the time, you can reduce power consumption by gating (disabling) the clock". Adds a device-specific mechanism — **I/O PLL clock gate** via PLL reconfiguration — plus clock-enable guidance for memory blocks. |
| [`xilinx_wp389_lowering_power_28nm.pdf`](../../../FpgaHutter/docs/PDF/xilinx_wp389_lowering_power_28nm.pdf) pp. 13–18 | AMD/Xilinx, 28 nm silicon | Quantitative: on-chip clock-gating enhancements save power depending on clock-enable duty cycle (10–80% achievable); dynamic power = αCV²f frames *why* each technique works. |

## Why this discriminates (the Phase-2 hypothesis, not yet a claim)

A question like *"I have logic idle most of the time on an Arria 10. Should I clock-gate it?"*
cannot be answered from any single passage:

- The ASIC paper's answer (insert combinational/latch gating cells in the fabric) is **wrong** on
  an FPGA — it burns fabric routing and creates skew/glitch hazards the vendors explicitly steer
  away from.
- UG949's answer is **right in mechanism but wrong in vendor** — BUFGCE is a Xilinx primitive; the
  Arria 10 equivalent is the I/O PLL clock gate / clock control block.
- Quartus's answer is right but incomplete without WP389's duty-cycle economics for *when* it pays.

So a correct answer requires: pick the FPGA branch over the ASIC branch (authority hierarchy),
then pick the Intel mechanism over the Xilinx one (context scope), then keep the vendor-neutral
physics (αCV²f, duty cycle) that applies to both. That is precisely the machinery
[`KEEP_STRIP.md`](KEEP_STRIP.md) classifies as **UNKNOWN** — conflict surfacing, arbitration
behavior, authority hierarchy — because the hand-authored corpus never gave it anything to do.

Cross-checking asset already on disk: `~/Github/catapult-v3-smartnic-re/Documents/Datasheets/`
carries the Arria 10 device datasheet and transceiver-PHY guide, so device-level claims made by
the handbook can be corroborated or contradicted by a second Intel document — a second, milder
conflict axis (same vendor, different document generation).

## Open Phase-2 design questions (deliberately unanswered here)

1. Ingestion path depends on the Phase-1 verdict: extracted-from-PDF (original vision) if a model
   clears the kill bar, hand-authored atomics from the same passages if none does. **The corpus
   sources stay identical either way** — only the path to atoms changes, which keeps the two
   branches comparable.
2. Question authoring (30–50) must include non-conflict controls, or a graph win on conflict
   questions cannot be separated from a general win.
3. Thresholds get pre-committed in the Phase-2 design doc before any run, v7.13 style.
