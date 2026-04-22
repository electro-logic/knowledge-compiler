# FPGA Engineering Glossary

This glossary defines core concepts and terminology used throughout the knowledge dataset to ensure consistent interpretation by language models.

## Core Fundamentals
- **FPGA (Field Programmable Gate Array)**: A semiconductor device containing programmable logic blocks and interconnects that can be configured by a designer after manufacturing.
- **VHDL (VHSIC Hardware Description Language)**: A programming language used to model, simulate, and design digital hardware systems.
- **Register (Flip-Flop)**: The basic memory element in an FPGA that stores one bit of data, typically updating its state on the active edge of a clock signal.
- **Combinational Logic**: Logic gates (AND, OR, NOT) where the output depends solely on the current inputs, without memory or clocking.
- **Sequential Logic**: Logic where the output depends on both current inputs and previous states (memory), synchronized by a clock.

## Timing and Synchronization
- **Clock Domain**: A group of logic elements all driven by the same clock signal.
- **Clock Domain Crossing (CDC)**: The process of passing a signal from one clock domain to another asynchronous domain.
- **Asynchronous**: Signals or events that occur without a synchronized timing relationship to a specific clock.
- **Setup Time**: The minimum time a data signal must be stable *before* the clock edge arrives at a register.
- **Hold Time**: The minimum time a data signal must remain stable *after* the clock edge has arrived at a register.
- **Metastability**: A state where a digital signal is between valid logic levels (0 and 1) for an unpredictable time, usually caused by setup/hold violations.

## Failures and Constraints
- **Setup/Hold Violation**: A failure to meet timing requirements, leading to metastability and unpredictable logic states.
- **Unintended Latch Inference**: A common VHDL error where combinational logic accidentally creates a memory element (latch) due to incomplete conditional statements (missing 'else' or 'default').
- **MTBF (Mean Time Between Failures)**: A statistical reliability metric; in FPGAs, it often refers to the expected time between metastability-induced system failures.
- **False Path**: A timing constraint that tells the synthesizer to ignore specific paths that are mathematically impossible or handled via synchronization.

## Design Patterns
- **Synchronizer**: A circuit (usually a chain of flip-flops) used to safely capture asynchronous signals and resolve metastability.
- **Two-Process Method**: A VHDL design pattern that separates combinational "next-state" logic from sequential "state-register" logic for clarity and reliability.
- **Pipelining**: A technique of breaking down long combinational paths by inserting registers, increasing clock speed at the cost of latency.
- **FIFO (First-In-First-Out)**: A buffer used to transfer multi-bit data between clock domains safely, often utilizing Gray coding for pointers.
- **FSM (Finite State Machine)**: A control logic structure that moves through discrete states based on defined inputs and transitions.