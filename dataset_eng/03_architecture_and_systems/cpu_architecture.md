# Computer Architecture and Processor Design

## Instruction Set Architecture

An Instruction Set Architecture (ISA) is the hardware-software interface of a processor: the set of instructions the processor can execute, the architectural registers visible to software, the memory addressing modes, and the interrupt and exception model. The ISA defines the binary encoding of instructions, the semantics of each operation, and the calling convention that software must follow. Hardware implementations of the same ISA can differ radically in microarchitecture — the physical organization and optimization strategy — while remaining software-compatible.

RISC (Reduced Instruction Set Computer) architectures use a small, uniform instruction set where most operations are register-to-register and memory access is restricted to explicit load/store instructions. Uniform instruction encoding simplifies decode logic and enables fully pipelined, single-cycle execution of most instructions. RISC-V is an open-standard RISC ISA with a base integer instruction set (RV32I) and optional extensions for multiplication (M), atomic operations (A), floating point (F/D), and compressed encodings (C). The modular extension model allows implementors to include exactly the instruction support needed for their application domain.

ARM (Advanced RISC Machine) is the dominant ISA in mobile and embedded devices. ARM's Thumb-2 instruction set interleaves 16-bit compressed and 32-bit standard instructions, reducing code size without performance penalty. The ARM architecture defines strict memory ordering rules (weakly ordered by default with specific barrier instructions for synchronization) that affect how software must synchronize access to shared data across cores.

CISC (Complex Instruction Set Computer) architectures, exemplified by x86, include complex multi-step instructions encoded in variable-length formats (1–15 bytes in x86-64). Modern x86 implementations internally decode CISC instructions into RISC-like micro-operations (µops) before execution. The x86 ISA's complexity requires substantial front-end hardware (decode logic), but the silicon area devoted to legacy instruction support is a fixed cost amortized over billions of processors.

## The Classic Pipeline

A pipeline divides instruction execution into discrete stages, each completed in one clock cycle. The classic five-stage RISC pipeline uses: Instruction Fetch (IF), Instruction Decode and Register Read (ID), Execute (EX), Memory Access (MEM), and Write-Back (WB). With pipelining, five instructions are in flight simultaneously, one at each stage. The throughput approaches one instruction per cycle (IPC = 1) when the pipeline flows without stalls.

Pipeline stages must be balanced in delay so that the critical stage determines the clock period. An unbalanced stage — one taking significantly longer than others — acts as a bottleneck: the clock period must accommodate the slowest stage, wasting the slack in all other stages. Stage Imbalance Failure causes the processor to operate at the frequency of its slowest pipeline stage rather than the achievable frequency if logic were balanced across stages.

Pipeline Control Hazards arise because branch and jump instructions change the program counter, but several instructions following the branch have already entered the pipeline before the branch target is known. When a taken branch is detected at the Execute stage, the two instructions already fetched after the branch are wrong — they must be flushed, causing a Branch Misprediction Penalty of two to three cycles in a classic pipeline and 15–25 cycles in a deep out-of-order pipeline. Branch Penalty Waste is the performance loss from flushing and refetching instructions on mispredicted branches. Processors mitigate this with Branch Prediction.

## Hazard Detection and Resolution

A Data Hazard occurs when an instruction depends on the result of a preceding instruction that has not yet completed. In a five-stage pipeline with no mitigation, a RAW (Read After Write) hazard stalls the pipeline until the producing instruction reaches the Write-Back stage and its result is available in the register file. This can cause two stall cycles for back-to-back dependent instructions.

Data Forwarding (also called Bypassing) resolves most RAW hazards without stalls by routing the result from an earlier stage directly to a later stage's input, bypassing the register file. The Execute stage result is forwarded to the next instruction's Execute stage inputs. Memory-read results can be forwarded from the MEM stage, but a Load-Use Hazard — where an instruction immediately following a load instruction uses the loaded value — requires exactly one stall cycle because the data is not available until after the MEM stage completes.

A Structural Hazard occurs when two instructions require the same hardware resource simultaneously. In early designs with a unified instruction and data memory, a load instruction accessing memory and a simultaneously-fetched instruction both needing memory access is a structural hazard. Modern designs use separate instruction cache and data cache to eliminate this hazard.

A WAW (Write After Write) hazard and WAR (Write After Read) hazard arise in out-of-order processors when instructions can complete in a different order than they were issued. Register Renaming maps each architectural register reference to a pool of physical registers, giving each instruction's output a unique physical register. Renaming eliminates WAW and WAR hazards because each write produces a new unique physical register name that does not conflict with earlier instructions still in flight.

## Branch Prediction

Branch Prediction is the speculative execution of instructions along a predicted program path before the branch outcome is known. The Branch Target Buffer (BTB) is a cache keyed by instruction address that stores the predicted target address and branch direction (taken/not-taken) from previous executions. On an instruction fetch, if the BTB hits, the processor immediately fetches from the predicted target. If the prediction is wrong, the speculatively fetched instructions must be flushed and the pipeline restarted from the correct path — this is the Branch Misprediction Recovery.

Two-bit Saturating Counter predictors use a state machine per entry: strongly-not-taken, weakly-not-taken, weakly-taken, strongly-taken. Two misses are required to flip from one direction to the other, providing hysteresis for branches that mostly follow a pattern but occasionally deviate. Two-bit counters achieve 85–90% prediction accuracy on typical workloads.

Modern processors use Tournament Predictors that select between a local history predictor (based on the branch's own recent history) and a global history predictor (based on the recent behavior of all branches) for each branch, choosing whichever is more accurate for that branch. TAGE (TAgged GEometric history length) predictors use multiple tables with geometrically increasing history lengths and achieve over 95% prediction accuracy.

Return Address Stack (RAS) is a dedicated hardware stack that predicts the return address for function calls. On each CALL instruction, the return address is pushed onto the RAS; on each RET instruction, the top of the RAS is used as the predicted return address. RAS depth mismatches — when the RAS overflows due to deep call chains or is corrupted by longjmp-style jumps — cause Return Address Misprediction Failure, with each mispredicted return costing a full pipeline flush.

## Superscalar and Out-of-Order Execution

A Superscalar processor issues multiple instructions per clock cycle by replicating execution units. A 4-wide superscalar can theoretically execute 4 instructions per cycle. The practical limit is determined by data dependencies, resource conflicts, and the dispatch bandwidth. Instruction-Level Parallelism (ILP) is the number of independent instructions available per cycle; real programs have ILP of 2–5, not the theoretical maximum.

Out-of-Order Execution allows instructions to execute as soon as their operands are ready, regardless of program order. The Reorder Buffer (ROB) maintains program order for committed state: instructions are fetched and entered into the ROB in order, may execute out of order, and are committed in order from the ROB head. This preserves the illusion of sequential execution for software while allowing hardware to find and exploit ILP dynamically.

The Reservation Station (RS) or Issue Queue holds decoded instructions waiting for their source operands. When an execution unit produces a result, the result is broadcast to all waiting reservation stations; entries whose operand tags match begin executing on the next cycle. This Common Data Bus broadcasting is the mechanism by which out-of-order processors schedule dependent instructions without programmer or compiler intervention.

Load-Store Ordering is a critical complexity in out-of-order processors. Loads must not read stale data from the store queue when there is a preceding store to the same address that has not yet committed. Load-Store Ordering Failure — a load that returns data from cache before a preceding store to the same address has been applied — causes incorrect execution of programs that rely on sequential memory ordering. The memory ordering model of the ISA defines the rules; hardware must enforce them, typically through a store queue and load-store dependency checking.

## Cache Architecture and Memory Hierarchy Integration

The Memory Hierarchy exploits temporal and spatial locality in programs. Registers provide sub-nanosecond access but are limited in count. L1 cache (16–64 KB) provides 3–5 cycle access. L2 cache (256 KB–1 MB) provides 10–20 cycle access. L3 cache (4–32 MB) provides 30–50 cycle access. Main memory (DRAM) provides 100–300 cycle access. The processor never accesses DRAM directly; all memory references go through the cache hierarchy.

Cache Miss Penalty is the performance cost of a cache miss at each level. An L1 data cache miss that hits in L2 adds ~10 cycles of stall; a miss all the way to DRAM adds ~200 cycles. Out-of-order processors can overlap cache misses with other instruction execution — a technique called Memory Level Parallelism — but a long-latency miss to DRAM that blocks a dependent instruction chain eventually drains the ROB and causes the processor to stall completely. This L3 Cache Miss Stall is the dominant performance limiter for memory-bound workloads.

Prefetching reduces cache miss stalls by speculatively loading data before it is demanded. Hardware prefetchers detect sequential or strided access patterns and issue prefetch requests to bring cache lines into L1 or L2 before they are needed. Software Prefetch instructions (available in ARM and x86) allow compilers and programmers to issue prefetch hints explicitly. Prefetch Pollution — prefetching data that is never used, evicting useful cache lines — can degrade performance, making prefetch aggressiveness a critical tuning parameter.

## Interrupts, Exceptions, and Context Switching

An Interrupt is an asynchronous signal from hardware (timer, I/O device) that causes the processor to suspend the current instruction stream, save state, and execute an Interrupt Service Routine (ISR). An Exception is a synchronous event caused by the currently executing instruction (page fault, divide by zero, undefined instruction). Precise Interrupt Handling requires that all instructions before the interrupting instruction have committed, and no instructions after it have committed — the processor state appears exactly as if the interrupt occurred between two instructions.

Context Switching in an operating system saves the full processor architectural state (all registers, the program counter, the stack pointer, and processor status flags) to memory, loads the state of a different task, and resumes execution. Context Switch Overhead is the sum of: the time to save and restore register state; the TLB flush (on architectures without ASID tagging that distinguish between address spaces); and the cache warm-up cost from loading a new working set. Thread ID tagging in TLBs (ARM ASID, x86 PCID) eliminates TLB flush overhead on context switches.

Speculative Execution Security Violations — Spectre and Meltdown class attacks — exploit the fact that out-of-order and speculative execution accesses memory based on speculative state before checking permissions. Meltdown exploits a window where a load from a privileged address completes and its result is used in a subsequent instruction before the permission fault is raised, leaving a cache-side-channel trace of the accessed data. Mitigations require flushing the cache on privilege-level changes or using separate page table entries for kernel and user space (KPTI — Kernel Page Table Isolation), incurring a 5–30% system call performance penalty.
