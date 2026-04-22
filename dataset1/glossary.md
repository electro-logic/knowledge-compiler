# Digital Logic & FPGA Glossary

This glossary progresses from fundamental Boolean concepts through advanced FPGA timing closure. It serves as both a pedagogical reference and a consistent terminology baseline for the Knowledge Compiler's extraction and reasoning.

---

## Part 1: Foundations — Boolean Logic & Combinational Circuits

### Boolean Algebra
- **Boolean Value**: A variable that can only be `0` (false) or `1` (true).
- **Logic Gate**: An electronic circuit that performs a Boolean function on one or more inputs.
- **AND Gate**: Output is `1` only if **all** inputs are `1`.
- **OR Gate**: Output is `1` if **at least one** input is `1`.
- **NOT Gate (Inverter)**: Output is the opposite of the single input.
- **NAND Gate**: Output is `0` only if all inputs are `1` (inverse of AND).
- **NOR Gate**: Output is `1` only if all inputs are `0` (inverse of OR).
- **XOR Gate (Exclusive OR)**: Output is `1` if an **odd number** of inputs are `1`.
- **Truth Table**: A table showing all possible input combinations and their corresponding outputs for a logic circuit.
- **Logic Expression**: A mathematical formula using Boolean operators (e.g., `Y = A AND (NOT B)`).

### Signals and Wires
- **Signal**: A voltage on a wire that represents a Boolean value (e.g., `0` = 0V, `1` = 3.3V).
- **Bus**: A group of multiple signals treated as a single unit (e.g., an 8‑bit data bus).
- **Net**: A logical connection between components in a circuit schematic or HDL code.
- **Propagation Delay**: The finite time it takes for a signal change to travel from the output of one gate to the input of the next.

### Combinational Logic
- **Combinational Circuit / Combinational Logic**: A circuit whose output depends **only** on the current inputs, with no memory of past states.
- **Multiplexer (MUX)**: A circuit that selects one of several input signals and forwards it to a single output, controlled by selection lines.
- **Decoder**: A circuit that converts an `n`‑bit binary input into `2^n` unique output lines, activating exactly one at a time.
- **Adder**: A combinational circuit that performs binary addition (e.g., half‑adder, full‑adder).

---

## Part 2: Sequential Logic — Memory and Time

### The Concept of State
- **State**: The current condition or memory of a sequential circuit (e.g., "waiting," "counting," "idle").
- **Sequential Circuit / Sequential Logic**: A circuit whose output depends on **both** current inputs and past history (state). Requires memory elements.
- **Bistable Element**: A circuit that can stably hold one of two values (the foundation of memory).

### Clocks and Synchronization
- **Clock Signal**: A regular square wave that oscillates between `0` and `1` at a fixed frequency, used to coordinate all state changes in synchronous logic.
- **Clock Period**: The time duration of one complete clock cycle (1 / frequency).
- **Clock Edge**: The precise moment when the clock signal transitions—either rising (`0` → `1`) or falling (`1` → `0`). Memory elements update **only** on a specific edge.
- **Synchronous System**: A design where all state‑holding elements share a common clock, ensuring coordinated behavior.
- **Asynchronous**: Signals or events that occur without a synchronized timing relationship to a specific clock.
- **Asynchronous System**: A design where components operate independently without a shared clock, requiring special handshaking.

### Memory Elements
- **Flip‑Flop (Register)**: The fundamental 1‑bit memory element in synchronous digital logic. It samples its input at the active clock edge and holds that value until the next edge.
- **Latch**: A level‑sensitive memory element (not edge‑sensitive). It is transparent when enabled and holds its value when disabled. Generally avoided in FPGA design due to timing hazards.
- **Shift Register**: A chain of flip‑flops where the output of one feeds the input of the next, used to delay signals by a precise number of clock cycles.

---

## Part 3: FPGA Architecture & Timing Constraints

### FPGA Building Blocks
- **FPGA (Field Programmable Gate Array)**: A semiconductor device containing programmable logic blocks and interconnects that can be configured by a designer after manufacturing.
- **VHDL (VHSIC Hardware Description Language)**: A programming language used to model, simulate, and design digital hardware systems.
- **LUT (Look‑Up Table)**: A small memory inside an FPGA that can implement any Boolean function of its inputs (e.g., a 4‑input LUT can emulate any 4‑input gate).
- **DSP Slice**: Dedicated hardware block optimized for high‑speed arithmetic (multiply, add, accumulate).
- **Block RAM (BRAM)**: Dedicated, high‑density memory blocks for storing larger amounts of data (e.g., FIFO buffers).
- **Distributed RAM**: Memory implemented by repurposing LUTs; suitable only for very small storage needs.

### Timing Fundamentals
- **Setup Time**: The minimum time a data signal must be stable **before** the active clock edge for the flip‑flop to reliably capture it.
- **Hold Time**: The minimum time a data signal must remain stable **after** the active clock edge for the flip‑flop to reliably capture it.
- **Recovery Time**: The minimum time an asynchronous reset signal must be de‑asserted before the next active clock edge.
- **Removal Time**: The minimum time an asynchronous reset signal must remain asserted after a clock edge.
- **Metastability**: A failure mode where a flip‑flop enters an unstable "in‑between" voltage state (neither `0` nor `1`) due to a setup/hold violation, causing unpredictable downstream behavior.
- **Clock Skew**: Variation in arrival time of the same clock edge at different flip‑flops due to physical routing differences on the chip.
- **Static Timing Analysis (STA)**: Automated tool that mathematically verifies every path in the design meets setup/hold requirements.
- **Negative Slack**: A condition reported by STA where the data path delay exceeds the available clock period, indicating a timing violation.

### Clock Domain Crossing (CDC)
- **Clock Domain**: A group of logic clocked by the same signal.
- **Clock Domain Crossing (CDC)**: Passing a signal from one clock domain to another asynchronous domain. This is the primary source of metastability.
- **Synchronizer**: A circuit (typically a chain of two or more flip‑flops) that dramatically reduces the probability of metastability when crossing domains.
- **Two‑Flip‑Flop Synchronizer**: A specific synchronizer implementation using two cascaded flip‑flops.
- **Asynchronous FIFO**: A specialized buffer for safely transferring **multi‑bit** data between clock domains, using Gray‑coded pointers and synchronizers.

---

## Part 4: Advanced Patterns & Design Techniques

### Mitigating Timing Failures
- **Pipelining**: Inserting extra flip‑flop stages into long combinational paths to break them into smaller, faster chunks (trades latency for higher clock frequency).
- **False Path Constraint**: A directive to the STA tool to ignore timing on a specific path that is known to be safe (e.g., paths protected by synchronizers).
- **Reset Synchronizer**: A synchronizer chain specifically placed on an asynchronous reset signal to ensure it de‑asserts cleanly relative to the local clock, preventing recovery/removal violations.
- **Register Retiming**: An advanced compiler optimization that automatically moves registers across combinational logic to balance timing paths.

### Control Logic
- **Finite State Machine (FSM)**: A model of computation consisting of a fixed set of states and rules for transitioning between them based on inputs.
- **Moore FSM**: FSM where outputs depend only on the current state (inherently glitch‑free).
- **Mealy FSM**: FSM where outputs depend on current state **and** inputs (faster response but can propagate input glitches).
- **Two‑Process Method**: A VHDL design pattern that separates combinational "next‑state" logic from sequential "state‑register" logic, especially useful for implementing FSMs.
- **Handshake Protocol**: A CDC method using request/acknowledge signals (synchronized via flip‑flops) to safely transfer data without FIFOs.

### Specialized Techniques
- **Gray Coding**: A binary numeral system where only one bit changes between consecutive values, used in FIFO pointers to prevent multi‑bit sampling errors.
- **Debouncing Logic**: A circuit that filters mechanical switch noise using synchronizers and counters to produce a clean digital signal.
- **Clock Enable**: A synchronous control signal that safely gates register updates without manipulating the physical clock tree.
- **Phase‑Locked Loop (PLL)**: A dedicated hardware block that generates stable, synchronized clock signals and compensates for routing delays.
- **AXI Bus**: A standardized on‑chip interconnect protocol used for communication between processors and FPGA fabric in SoC designs.

### Common Pitfalls & Anti‑Patterns
- **Unintended Latch Inference**: Accidentally creating a latch in HDL code by forgetting an `else` clause or default assignment in a combinational process. Latches break timing analysis and cause glitches.
- **Clock Gating (Anti‑Pattern)**: Using logic gates to turn the clock signal on/off. In FPGAs, this causes severe clock skew and glitches. The recommended alternative is a **Clock Enable**.
- **Setup/Hold Violation**: A failure to meet setup or hold requirements, leading to metastability and unpredictable logic states.
- **Recovery/Removal Violation**: A failure to meet reset timing requirements, causing metastability during system initialization.
- **MTBF (Mean Time Between Failures)**: A statistical reliability metric; in FPGAs, it often refers to the expected time between metastability‑induced system failures.