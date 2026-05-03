# Engineering Knowledge Base Glossary

This glossary defines the canonical terms used throughout the dataset_eng knowledge base. Terms listed here receive lexicon-locking treatment: their exact names are used consistently across all files to ensure the Knowledge Compiler's canonicalizer assigns a single stable node identity to each concept.

## Device Physics and Semiconductor Terms

- **Bandgap** — Energy difference between valence and conduction bands in a semiconductor; determines intrinsic carrier concentration and switching threshold.
- **MOSFET** — Metal-Oxide-Semiconductor Field-Effect Transistor; the fundamental switching element in digital and analog CMOS circuits.
- **FinFET** — Fin Field-Effect Transistor; a multi-gate transistor architecture wrapping the gate around three sides of a vertical semiconductor fin for improved short-channel control.
- **Threshold Voltage (Vth)** — Gate-source voltage at which an inversion channel forms; the switching threshold of a MOSFET.
- **DIBL** — Drain-Induced Barrier Lowering; a short-channel effect where the drain's electric field lowers the source potential barrier, effectively reducing Vth at high drain voltage.
- **Subthreshold Leakage** — Current flowing through an off-state MOSFET when Vgs < Vth; dominant component of static power in scaled CMOS.
- **Electromigration** — Gradual displacement of metal atoms in an interconnect under high current density, causing void formation and eventual open-circuit failure.
- **SEU** — Single Event Upset; a soft error where a single ionizing particle strike flips a stored bit in a semiconductor memory element.
- **SEL** — Single Event Latchup; a destructive radiation event triggering the parasitic PNPN thyristor in bulk CMOS, causing uncontrolled current flow.
- **TID** — Total Ionizing Dose; cumulative radiation exposure causing permanent Vth shift in gate oxide, leading to stuck logic failures.
- **ESD** — Electrostatic Discharge; the transient transfer of charge between objects at different potentials that can destroy gate oxide or junction structures.
- **Latchup** — A CMOS failure where parasitic bipolar transistors form a self-sustaining low-impedance current path from VDD to VSS.
- **SiC** — Silicon Carbide; a wide-bandgap semiconductor enabling high-voltage, low-RDSon power MOSFETs for power electronics.
- **GaN** — Gallium Nitride; a wide-bandgap semiconductor used in high-electron-mobility transistors (HEMTs) for microwave and high-frequency power switching.

## Analog and RF Terms

- **Op-Amp** — Operational Amplifier; a high-gain differential amplifier used as the core element in analog signal conditioning, filtering, and conversion circuits.
- **PSRR** — Power Supply Rejection Ratio; the ability of an amplifier or regulator to reject supply voltage variations from appearing at its output.
- **Slew Rate** — The maximum rate of change of an amplifier's output voltage, set by the compensation capacitor charging current.
- **Phase Margin** — The additional phase shift beyond 90° at the unity-gain frequency of a feedback amplifier; must exceed 45° for stability.
- **Noise Figure (NF)** — The degradation in SNR caused by a two-port network, expressed in dB.
- **LNA** — Low-Noise Amplifier; the first active stage in a receive chain, optimized for minimum noise figure.
- **IIP3** — Input Third-Order Intercept Point; characterizes the linearity of an amplifier; higher IIP3 means more resilience to intermodulation from strong interferers.
- **VSWR** — Voltage Standing Wave Ratio; characterizes impedance mismatch; VSWR = (1 + |S11|)/(1 - |S11|).
- **S-parameters** — Scattering parameters; describe a multi-port network in terms of incident and reflected traveling waves.
- **LDO** — Low-Dropout Regulator; a linear voltage regulator using a PMOS pass element to regulate output voltage with minimal input-output differential.
- **Buck Converter** — A switching step-down voltage regulator using an inductor, capacitor, and controlled switch to convert a higher input voltage to a lower regulated output.
- **ADC** — Analog-to-Digital Converter; samples a continuous-time signal and produces a binary representation.
- **ENOB** — Effective Number of Bits; the dynamic performance metric of an ADC accounting for noise and distortion.
- **SFDR** — Spurious-Free Dynamic Range; the ratio of the fundamental to the largest spurious component in an ADC's output spectrum.
- **PLL** — Phase-Locked Loop; a feedback circuit that generates an output clock phase- and frequency-locked to a reference clock.
- **VCO** — Voltage-Controlled Oscillator; an oscillator whose frequency is proportional to a control voltage; the core element of a PLL.
- **Phase Noise** — Short-term frequency instability of an oscillator, expressed as dBc/Hz at a given offset from the carrier.

## Digital Logic and HDL Terms

- **Setup Time** — Minimum interval a flip-flop's data input must be stable before the active clock edge.
- **Hold Time** — Minimum interval a flip-flop's data input must remain stable after the active clock edge.
- **Metastability** — The indeterminate output state of a flip-flop when sampled during its setup/hold window; resolves randomly after an exponentially distributed settling time.
- **Critical Path** — The combinational path with the maximum delay between any two register stages; determines the maximum operating frequency.
- **Latch Inference** — The unintentional inference of a level-sensitive latch by synthesis when an HDL conditional does not cover all input combinations.
- **BRAM** — Block RAM; dedicated on-chip memory blocks in FPGAs synthesized from two-dimensional arrays with registered read and write ports.
- **DSP Slice** — A dedicated multiply-accumulate arithmetic block in FPGAs; implements multipliers and MACs in silicon without consuming LUT resources.
- **ICG** — Integrated Clock-Gating cell; a latch-based AND structure used in ASIC design for glitch-free clock gating.
- **Clock Enable (CE)** — A flip-flop input that suppresses data capture on the clock edge when deasserted; the FPGA-safe alternative to clock gating.
- **One-Hot Encoding** — FSM state encoding where exactly one flip-flop is asserted per state; reduces decode logic depth at the cost of additional registers.
- **Gray Code** — A binary encoding where adjacent values differ by exactly one bit; used in FSM encoding and CDC pointer synchronization.

## Clock Domain Crossing Terms

- **CDC** — Clock Domain Crossing; the condition where a signal generated in one clock domain is sampled by logic in another clock domain with no defined phase relationship.
- **Two-Flip-Flop Synchronizer (2FF)** — The canonical pattern for single-bit CDC: two flip-flops in series clocked by the destination domain, providing one clock period of metastability settling time.
- **MTBF** — Mean Time Between Failures; the statistical metric for synchronizer reliability, growing exponentially with settling time and inversely with source and destination clock frequencies.
- **Async FIFO** — Asynchronous FIFO; a first-in-first-out buffer with separate write and read clocks for multi-bit CDC of streaming data.
- **AASD** — Asynchronous Assert, Synchronous Deassert; the standard reset synchronizer pattern preventing reset removal metastability.
- **Coherence Time** — The duration over which a wireless channel's impulse response remains approximately constant; determines the minimum time-diversity spacing needed.

## Memory and Cache Terms

- **SRAM** — Static Random-Access Memory; a 6-transistor bistable latch cell providing fast access without refresh; used for on-chip caches and register files.
- **DRAM** — Dynamic Random-Access Memory; a 1-transistor 1-capacitor cell requiring periodic refresh; used for main memory.
- **tRCD** — RAS to CAS Delay; DRAM timing parameter specifying the minimum interval from row activation to column access.
- **tCL** — CAS Latency; DRAM timing parameter specifying cycles from column address to data output.
- **MESI Protocol** — Modified-Exclusive-Shared-Invalid; the four-state cache coherence protocol used in multicore processors to maintain a consistent view of shared memory.
- **False Sharing** — A cache coherence performance failure where two threads on different cores independently write different variables that share a cache line, causing continuous invalidation traffic.
- **TLB** — Translation Lookaside Buffer; a cache for page table entries, reducing the cost of virtual-to-physical address translation.
- **DMA** — Direct Memory Access; a mechanism allowing peripherals to transfer data to/from memory without CPU involvement.

## Bus Protocol Terms

- **AXI** — Advanced eXtensible Interface; the ARM AMBA high-performance bus protocol supporting multiple outstanding transactions on separate address, data, and response channels.
- **AHB** — Advanced High-performance Bus; the ARM AMBA moderate-performance bus with pipelined single-outstanding transactions.
- **APB** — Advanced Peripheral Bus; the ARM AMBA low-speed non-pipelined bus for register-mapped peripheral access.
- **PCIe** — PCI Express; the dominant high-speed serial point-to-point interconnect for boards, using differential pairs and a layered transaction/data-link/physical protocol.
- **I2C** — Inter-Integrated Circuit; a two-wire (SCL/SDA) multi-master serial bus using open-drain signaling and 7-bit or 10-bit device addressing.
- **SPI** — Serial Peripheral Interface; a four-wire (SCLK/MOSI/MISO/CS) full-duplex synchronous serial bus with no addressing, using separate chip-select per slave.
- **UART** — Universal Asynchronous Receiver/Transmitter; an asynchronous serial protocol with start/stop framing and baud-rate-based timing.

## Signal Integrity Terms

- **Characteristic Impedance (Z0)** — The intrinsic impedance of a transmission line, determined by its geometry and dielectric; signals must see Z0 to propagate without reflection.
- **Return Loss** — The ratio of reflected to incident power at a port, expressed in dB; high return loss means low reflection and good impedance match.
- **Crosstalk** — Unwanted electromagnetic coupling between adjacent signal traces via capacitive and inductive mechanisms; subdivided into NEXT and FEXT.
- **PDN** — Power Distribution Network; the complete path from voltage regulator to transistor power pins, characterized by its impedance profile.
- **IBIS** — I/O Buffer Information Specification; a standardized model format describing the electrical characteristics of IC I/O buffers for signal integrity simulation.
- **Eye Diagram** — An oscilloscope display formed by overlaying consecutive symbol periods; eye height and width represent noise and timing margin respectively.
- **PAPR** — Peak-to-Average Power Ratio; the ratio of the maximum instantaneous power to the average power in a modulated signal; high PAPR reduces power amplifier efficiency.

## Communications Terms

- **SNR** — Signal-to-Noise Ratio; the ratio of signal power to noise power, expressed in dB; determines achievable modulation order and BER.
- **BER** — Bit Error Rate; the fraction of received bits that are incorrect; the primary quality metric for digital communication systems.
- **ISI** — Intersymbol Interference; the spreading of a symbol's response into adjacent symbol intervals due to limited channel bandwidth or multipath.
- **OFDM** — Orthogonal Frequency-Division Multiplexing; a multi-carrier modulation technique transmitting parallel QAM symbols on orthogonal subcarriers; standard in WiFi, LTE, and 5G.
- **MIMO** — Multiple-Input Multiple-Output; antenna technology using multiple transmit and receive antennas to achieve spatial multiplexing and beamforming gain.
- **FEC** — Forward Error Correction; encoding transmitted data with redundancy allowing the receiver to correct errors without retransmission.
- **LDPC** — Low-Density Parity Check code; an iterative FEC code approaching Shannon capacity, used in WiFi, 5G, and NVMe flash storage.
- **Viterbi Decoder** — The maximum-likelihood decoding algorithm for convolutional codes, using dynamic programming on a trellis diagram.
- **HARQ** — Hybrid Automatic Repeat reQuest; combines FEC with retransmission, using incremental redundancy or chase combining to improve spectral efficiency.
- **DWDM** — Dense Wavelength Division Multiplexing; the optical multiplexing technique packing 80+ independent optical channels on a single fiber at 50 or 12.5 GHz spacing.
- **EDFA** — Erbium-Doped Fiber Amplifier; an optical amplifier that simultaneously amplifies all WDM channels in the C-band through stimulated emission in erbium-doped fiber.
- **Chromatic Dispersion** — Wavelength-dependent propagation speed in optical fiber, causing pulse broadening over distance; limits uncompensated transmission reach.
- **Rayleigh Fading** — Statistical model for multipath wireless channel amplitude fluctuations in non-line-of-sight environments; follows a Rayleigh distribution.
- **Link Budget** — The end-to-end power accounting of a communication system, summing all gains and losses to determine the received SNR margin.
