# Knowledge Compiler v7 — Unified Polymath Corpus Glossary

Canonical definitions for all concepts across both pillars of dataset_v7.
These definitions override any conflicting extraction-based definitions (lexicon protection).

---

## Pillar 02 — Natural Sciences: Classical Mechanics

**Force (F)**: A push or pull on an object; causes acceleration. Units: Newton (N = kg·m/s²).

**Mass (m)**: A scalar measure of an object's inertia; resistance to changes in motion. Units: kilogram (kg).

**Acceleration (a)**: The rate of change of velocity. Units: metres per second squared (m/s²).

**Newton (N)**: SI unit of force. 1 N = 1 kg·m/s². Named after Sir Isaac Newton.

**Newton's Second Law**: F = m·a. The net force on an object equals the product of its mass and acceleration.

**Kinetic friction**: The resistive force between surfaces in relative motion. F_k = μ_k · N.

**Static friction**: The resistive force preventing motion between surfaces at rest. F_s ≤ μ_s · N.

**Normal force (N)**: The perpendicular contact force exerted by a surface on an object. On a flat horizontal surface, N = m·g.

**Free body diagram (FBD)**: A graphical method that represents all forces acting on an isolated object.

**Dimensional analysis**: A technique for checking equations by verifying that the units on both sides are consistent.

**SI units**: The International System of Units. Mechanics uses: kilogram (kg), metre (m), second (s), Newton (N).

---

## Pillar 03 — Applied Sciences: FPGA Hardware Design

**Metastability**: A failure mode where a flip-flop enters an indeterminate voltage state — neither valid 0 nor valid 1 — because its setup or hold time was violated. The output resolves probabilistically over time; downstream logic that captures an unresolved value propagates indeterminate data.

**Setup Time (Tsu)**: The minimum interval before the active clock edge during which the data input of a flip-flop must be stable. Violating setup time forces the flip-flop into a metastable state.

**Hold Time (Th)**: The minimum interval after the active clock edge during which the data input of a flip-flop must remain stable. Hold violations cannot be corrected by reducing clock frequency; they require physical path delay.

**Clock Domain Crossing (CDC)**: The transfer of a signal from logic clocked by one clock to logic clocked by a different, asynchronous clock. CDC is the primary architectural source of metastability in complex designs. On FPGAs, automated synchronizer detection minimizes missed CDC paths; on ASICs, manual SDC annotation is required and missed constraints are a common failure mode.

**Two-Flip-Flop Synchronizer**: The canonical design pattern for safely crossing a single-bit signal between asynchronous clock domains. Two flip-flops in series in the destination domain allow the first, potentially metastable flip-flop a full clock period to resolve before its output is sampled. Valid only for single-bit signals.

**Asynchronous FIFO**: The standard design pattern for safely transferring multi-bit data between asynchronous clock domains. Separate write and read pointers remain in their native clock domains; only Gray-coded pointer values are synchronized across the boundary.

**Gray Code**: A binary encoding in which consecutive values differ by exactly one bit. Prevents multi-bit CDC data corruption when used for FIFO pointer crossing; any sampling ambiguity can only produce the previous or current valid value, never a corrupt intermediate.

**Clock Skew**: The difference in clock arrival time between two flip-flops in the same clock domain. Excessive skew erodes setup and hold timing margins, causing negative slack or increasing metastability risk. PLLs and global clock buffers minimize skew.

**Phase-Locked Loop (PLL)**: A dedicated analog clock management block that generates stable, phase-aligned output clocks. PLLs reduce clock skew and provide frequency synthesis and phase shifting, mitigating setup/hold timing violations across an FPGA design.

**Static Timing Analysis (STA)**: An exhaustive graph-based verification methodology that checks setup and hold time constraints on every timing path. STA cannot detect metastability from CDC paths, which are intentionally excluded with false_path or datapath_only constraints.

**Negative Slack**: A timing failure condition in which a flip-flop path has insufficient margin to satisfy its setup or hold time requirement. Negative setup slack causes metastability in silicon; negative hold slack causes permanent data corruption independent of clock frequency.

**Pipelining**: An architectural pattern that inserts register stages into long combinational paths, breaking them into shorter segments that each meet timing at the target frequency. Pipelining increases latency but achieves higher operating frequency.

**Register Retiming**: A timing optimization technique that moves existing register boundaries across combinational logic to balance path delays without adding pipeline stages or increasing latency. Performed by synthesis tools when enabled.

**Clock Gating**: A power reduction technique (primarily for ASIC design) that inserts logic into the clock tree to disable the clock when a block is idle. On FPGAs, clock gating is contraindicated — it introduces skew and glitches; the Clock Enable pin is the correct FPGA equivalent.

**Clock Enable (CE)**: The FPGA-native power reduction mechanism. The CE pin on every FPGA flip-flop suppresses register state updates without affecting the clock distribution network, preserving timing closure integrity.

**Finite State Machine (FSM)**: A sequential logic construct modeling a system as a finite set of states with clock-edge-triggered transitions. FSMs require deterministic reset state and must synchronize all asynchronous inputs through Two-Flip-Flop Synchronizers before use in state transitions.

**Handshake Protocol**: A CDC design pattern for low-bandwidth multi-bit data crossing using Request/Acknowledge signaling. Data is held stable for the duration of the handshake, eliminating multi-bit CDC corruption at the cost of multi-synchronizer-latency throughput.

**Reset Synchronizer**: A design pattern that synchronizes reset de-assertion to the destination clock domain. It implements Asynchronous Assert, Synchronous Deassert (AASD) using two flip-flops with asynchronous reset inputs, preventing metastability at reset release.

**Recovery Time**: The minimum time an asynchronous reset must be de-asserted before the next active clock edge. Violating recovery time causes metastability at reset release, analogous to setup time violation for data signals.

**Removal Time**: The minimum time an asynchronous reset must remain asserted after the active clock edge. Violating removal time causes metastability at reset release, analogous to hold time violation for data signals.

**Synchronous Reset**: A reset strategy where reset is captured at the clock edge as a normal data signal. Eliminates recovery/removal time hazards; requires an active clock to propagate; preferred on FPGAs for timing analysis simplicity.

**Asynchronous Reset**: A reset strategy where reset directly drives the flip-flop's asynchronous reset input, taking effect immediately without requiring a clock edge. Requires a Reset Synchronizer for safe de-assertion.

**AASD Reset Pattern**: The recommended reset methodology: Asynchronous Assert, Synchronous Deassert. Reset asserts immediately (safe); de-assertion is synchronized to the local clock domain through a Reset Synchronizer chain, preventing recovery time violations.

**Triple Modular Redundancy (TMR)**: A fault-tolerance pattern that triplicates logic and uses a Majority Voter to mask single-event upsets. Extensively documented in NASA and ESA radiation hardness assurance standards as the primary mitigation for soft errors in space electronics.

**Configuration Scrubbing**: An FPGA-specific radiation-hardening technique that periodically re-reads and rewrites the FPGA's configuration memory from a known-good bitstream. Repairs single-event upsets in configuration SRAM before they accumulate into multi-bit failures.

**Single Event Upset (SEU)**: A transient bit flip in a semiconductor storage cell caused by an ionizing particle depositing charge in the cell's sensitive junction. Non-destructive and the primary cause of soft errors in space electronics.

**Soft Error**: A data corruption event in a storage element caused by a Single Event Upset, resulting in an incorrect logic value without permanent device damage. The corrupted value persists until overwritten. Mitigated by TMR (runtime) and Configuration Scrubbing (configuration memory).

**Majority Voter**: The combinational circuit at the heart of TMR that selects the value held by at least two of three triplicated inputs. An essential structural component of every TMR implementation; without the voter, triplification provides no error masking.

**Ionizing Radiation**: High-energy particle radiation (cosmic ray protons, heavy ions, solar energetic particles) that deposits charge in semiconductor junctions, causing Single Event Upsets. The primary reliability threat to electronics in space environments.

**Multi-Bit CDC Corruption**: The failure mode from applying a Two-Flip-Flop Synchronizer to a multi-bit bus. Different bits are captured at different clock edges, producing corrupt intermediate values that were never valid bus states. Fixed by Asynchronous FIFO with Gray-coded pointers.

**Isolation Cell**: A power domain boundary element that clamps the outputs of a powered-down domain to a defined logic level, preventing X-propagation into always-on downstream logic. Required on every signal path crossing from a power-gatable to an always-on domain.

**Retention Register**: A flip-flop with a secondary always-on power supply powering a shadow latch. On power-down, the shadow latch saves the main flip-flop's value; on power-up, it restores it, enabling state preservation across power-gating events.

**X-Propagation**: The spread of unknown/indeterminate logic values ('X') through the design from a point of origin (typically a floating output of a powered-down domain). Causes incorrect computation and cascading corruption through feedback paths. Root cause at power domain boundaries is missing isolation cells.

**Power Gating**: A dynamic power reduction technique that removes supply voltage from idle logic blocks, eliminating both dynamic and leakage power. Requires isolation cells (prevent X-propagation) and retention registers (preserve state) for safe operation.

**Debouncing Logic**: An RTL circuit that filters the rapid spurious transitions produced by mechanical switches during contact bounce. Typically implemented as a stable-sample counter. Always followed by a synchronizer before the FPGA clock domain.

**Input Synchronizer**: The design pattern for safely handling off-chip asynchronous signals at an FPGA's clock domain boundary. A Two-Flip-Flop Synchronizer with ASYNC_REG attributes applied at the I/O boundary, giving the first (metastable) flip-flop a full clock period to resolve.

**Block RAM (BRAM)**: Dedicated embedded SRAM in FPGA fabric with true dual-port support. The standard storage element for Asynchronous FIFO data buffers; independent read and write ports operate on different clocks, enabling CDC-safe dual-domain memory access.

**Distributed RAM (LUTRAM)**: FPGA on-chip memory implemented from LUT fabric. Granular (no minimum size), supports asynchronous read, but lacks true dual-port capability and is unsuitable for Asynchronous FIFO implementations requiring independent clock ports.

**AXI Bus**: The ARM AMBA standard on-chip interconnect protocol (AXI4, AXI4-Lite, AXI4-Stream). Used universally in FPGA SoC designs. AXI clock domain crossings use Asynchronous FIFOs and handshake synchronizers for each of the five independent channels.

---

## Pillar 04 — Social Sciences: Organizational Failure Modes in CDC

**Conway Law Team Fragmentation**: The application of Conway's Law to timing closure: clock domain boundaries tend to align with team ownership boundaries, making CDC interfaces between teams statistically more likely to have missed constraints than within-team crossings. An organizational (not technical) cause of CDC failures in ASIC designs.

**Estimation Bias in Verification**: The systematic underestimation of verification effort for CDC paths. Engineers anchor on the apparent simplicity of a synchronizer instantiation while the actual verification scope (structural CDC analysis, functional verification, formal closure) is orders of magnitude larger. Under-allocated verification resources increase the probability of missed constraints reaching silicon.

**Four-Flip-Flop Synchronizer (Unverified)**: A proposed extension of the Two-Flip-Flop Synchronizer to four stages, claimed in unverified secondary sources to offer improved MTBF in modern FPGAs at low frequencies. Not corroborated by any vendor documentation or peer-reviewed publication. The Two-Flip-Flop Synchronizer remains the documented best practice.
