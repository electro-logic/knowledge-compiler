# Memory Systems and Cache Architecture

## Memory Technology Fundamentals

Memory devices are classified by their fundamental storage mechanism, speed, density, and volatility. SRAM (Static Random Access Memory) stores each bit in a cross-coupled inverter pair (a bistable latch), typically using 6 transistors per bit. SRAM is fast (access time 0.5–5 ns), does not require refresh, and retains data as long as power is applied. The 6T cell is large and consumes significant leakage power, making SRAM suitable for small, fast on-chip memory (caches, register files) rather than large off-chip storage.

DRAM (Dynamic Random Access Memory) stores each bit as charge on a capacitor accessed through a single access transistor (1T1C cell). The 1T1C cell is compact — roughly 6× smaller than SRAM — enabling DRAM to achieve high densities at low cost. DRAM is volatile and requires Refresh: capacitor charge leaks over time, and every row must be read and rewritten approximately every 64 ms to prevent data loss. The refresh operation occupies the array and reduces available memory bandwidth. DRAM Row Refresh Failure occurs when the refresh rate is insufficient (due to temperature increase, which accelerates leakage) or when refresh logic has a bug that skips rows.

NAND Flash memory stores charge in a floating-gate or charge-trap transistor. Multiple charge levels allow Multi-Level Cell (MLC, 2 bits/cell), Triple-Level Cell (TLC, 3 bits/cell), and Quad-Level Cell (QLC, 4 bits/cell) configurations. Increased bits per cell reduce cost but degrade write endurance (MLC: ~10,000 program/erase cycles vs. SLC's ~100,000). Flash Write Endurance Failure occurs when cells are worn beyond their P/E cycle rating, causing increasing bit error rates that eventually exceed the error correction capability of the flash controller.

NOR Flash is byte-addressable and executable-in-place (XIP), making it suitable for storing boot code. NAND Flash requires page-based reads and cannot be executed from directly but achieves much higher density and lower cost per bit. The fundamental tradeoff between NOR and NAND determines whether code can be executed from flash (NOR) or must be loaded into RAM (NAND) before execution.

## DRAM Architecture and Timing Parameters

DRAM is organized as a hierarchy of ranks, banks, rows, and columns. A rank is a set of DRAM chips wired in parallel to form a full memory bus width. Banks are independent subarrays within each chip that can operate concurrently. Each bank is a large two-dimensional array of 1T1C cells organized into rows (word lines) and columns (bit lines).

A DRAM access consists of: Row Activation (RAS) — a row address is presented and the selected row's cells drive the bit lines, which the sense amplifiers then amplify and latch; Column Read/Write (CAS) — a column address selects data from the latched row; and Precharge — the bit lines are returned to an equilibrium voltage, preparing the bank for the next row activation. The DRAM timing parameters tRCD (RAS to CAS delay), tCL (CAS latency), and tRP (precharge time) define the minimum intervals between these phases.

tRAS is the minimum time from row activation to precharge — the row must remain active long enough for the sense amplifiers to fully latch the data and for any write-back to complete. tRC = tRAS + tRP is the total time for a complete row access cycle to the same bank. Violating DRAM timing parameters — for example, issuing a precharge before tRAS has elapsed — causes data corruption because the sense amplifiers have not fully latched the row data. DRAM Timing Violation Failure is prevented by the memory controller, which must enforce all timing constraints based on the published JEDEC specifications for the installed DRAM.

DDR (Double Data Rate) DRAM transfers data on both the rising and falling edges of the data clock, doubling bandwidth relative to SDR SDRAM. DDR4 operates at 1600–3200 MT/s and DDR5 at 3200–6400 MT/s. High-speed DDR requires careful PCB design: controlled impedance trace routing, matched signal lengths for the data bus, proper termination, and adequate decoupling. DDR Signal Integrity Failure manifests as bit errors at high speed and temperature due to excessive inter-symbol interference, crosstalk, or reflections.

## Cache Architecture: Lines, Sets, and Ways

A cache is a small, fast memory that transparently stores copies of recently accessed main memory locations. The fundamental unit of cache storage is the cache line (also called cache block), typically 64 bytes. When a read misses the cache, the entire cache line containing the requested address is fetched from the next level, exploiting spatial locality.

A Direct-Mapped cache has exactly one possible location (set) for each memory address. While simple and fast to implement, direct-mapped caches suffer from Conflict Miss Failure: two addresses that map to the same cache set evict each other repeatedly even if the working set fits in the total cache size. A program that alternates between two arrays whose base addresses differ by a multiple of the cache size will experience a conflict miss on every access despite the cache being otherwise empty.

A Set-Associative cache has N ways per set, allowing N lines with the same index bits to coexist. A 4-way set-associative cache reduces conflict misses dramatically compared to direct-mapping while adding only a small comparison multiplexer. Modern L1 caches are 4–8 way associative; L2 and L3 caches are 8–16 way associative.

A Fully-Associative cache has only one set containing all lines, allowing any memory line to occupy any cache position. This eliminates conflict misses but requires comparing the tag against every line simultaneously, making it practical only for small caches (TLBs, victim caches).

The Replacement Policy determines which line is evicted when all ways in a set are occupied and a new line must be loaded. Least Recently Used (LRU) evicts the line not accessed for the longest time, which is optimal for workloads with temporal locality. Pseudo-LRU reduces hardware cost by approximating LRU with fewer state bits. Random replacement is surprisingly competitive with LRU in practice, avoids pathological LRU thrashing patterns, and is simpler to implement.

## Cache Coherence and MESI Protocol

In a multicore system, each core has its own L1 cache, and multiple cores may have cached copies of the same memory location. Cache Coherence guarantees that all cores observe a consistent view of memory — that a read from any core always returns the most recently written value. Without coherence, one core could observe stale cached data after another core writes the same address.

The MESI protocol maintains coherence through four cache-line states: Modified (M) — the line is valid in this cache, has been modified, and no other cache has a copy; Exclusive (E) — the line is valid in this cache, not modified, and no other cache has a copy; Shared (S) — the line is valid and may be present in other caches (all copies are identical); Invalid (I) — the line is not present or not valid in this cache.

A read request for an Invalid line triggers a cache fill from another cache or from memory. A write to a Shared or Exclusive line triggers an Invalidation broadcast to all other caches holding that line, forcing them to transition to the Invalid state. This ensures that only one Modified copy exists at any time. False Sharing is a cache coherence performance failure: two threads on different cores write to different variables that happen to reside in the same cache line. Every write by one core invalidates the line in all other cores, causing constant invalidation traffic even though the threads are accessing distinct data. False Sharing Mitigation requires padding data structures so that independently-written variables occupy separate cache lines (aligned to 64-byte boundaries).

Coherence Traffic Saturation occurs in highly parallel workloads with many cores competing for a small number of shared cache lines. A contended atomic counter incremented by all cores causes continuous invalidation traffic between all L1 caches, consuming interconnect bandwidth and causing each core to spend most of its time waiting for cache-line ownership. The solution is to reduce sharing: use per-core counters reduced periodically, or use lock-free algorithms that distribute the work.

## Memory Controllers and DMA

The Memory Controller sits between the processor bus and DRAM, translating memory bus transactions into DRAM row/column addresses, issuing activate/read/write/precharge commands with correct timing, handling refresh, and managing bank interleaving to maximize throughput.

Open-Page Policy keeps the last accessed row activated in each bank, assuming that the next access to that bank will hit the same row (temporal row locality). If the next access is to a different row, a precharge and new activation are required, incurring a row-switching penalty. Closed-Page Policy precharges immediately after each access, guaranteeing that the next access always finds an idle bank. Open-page is better for workloads with sequential access; closed-page is better for random access. Choosing the wrong page policy causes Memory Controller Throughput Failure — the memory subsystem cannot sustain the required bandwidth.

Bank Interleaving spreads successive cache lines across different banks so that the precharge of one bank can overlap with the activation and access of the next bank. A memory controller that uses only one bank at a time wastes available DRAM bandwidth: while one bank is precharging, the memory bus is idle. Bank Interleaving Failure occurs when the address mapping does not spread accesses across banks — for example, when sequential addresses map to a single bank — causing memory bandwidth utilization to fall far below the theoretical DRAM peak.

Direct Memory Access (DMA) allows peripherals to transfer data to and from system memory without CPU involvement. The DMA controller is programmed with source address, destination address, transfer length, and transfer width; it then autonomously generates memory bus transactions to complete the transfer and signals completion via an interrupt. DMA enables high-bandwidth I/O by overlapping data transfer with CPU computation.

DMA Coherence Failure occurs when the CPU cache contains data that the DMA controller reads from stale memory, or when the CPU reads stale cached data after the DMA has written new data to memory. Resolution requires explicit cache maintenance: before a DMA read from memory (device to memory), the CPU must flush the relevant cache lines to ensure memory is up-to-date; before a CPU read of DMA-written data, the CPU must invalidate the relevant cache lines so it reads from memory rather than stale cache. Missing cache maintenance operations causes DMA Coherence Failure — corrupted data transfers that are extremely difficult to reproduce consistently.

## Virtual Memory and Address Translation

Virtual Memory gives each process a private address space larger than physical memory by mapping virtual addresses to physical addresses through a page table. The Memory Management Unit (MMU) performs address translation on every memory access. A page is the unit of mapping, typically 4 KB. The page table is a hierarchical data structure stored in memory; each level lookup reads from memory, making a full translation 3–5 memory accesses for a 4-level page table.

The Translation Lookaside Buffer (TLB) is a cache for page table entries, storing the virtual-to-physical mapping for the most recently accessed pages. A TLB hit completes address translation in 1 cycle; a TLB miss requires a page table walk, costing 10–100 cycles. TLB Miss Storm occurs when a workload accesses more distinct pages than the TLB has entries (a typical L2 TLB has 1024–4096 entries), causing frequent page table walks that dominate execution time. Huge pages (2 MB or 1 GB page sizes) map larger memory regions with a single TLB entry, reducing TLB misses for large working sets.

A Page Fault occurs when a virtual address is accessed that is not mapped in the page table or when a mapped page's physical frame is not in physical memory (it has been swapped to disk). The OS fault handler brings the required page into memory, updates the page table, and resumes execution. Page Fault Latency is 1–10 ms when serving from disk, causing the faulting process to stall completely. Memory Over-Commitment Failure occurs when total virtual memory allocations from all processes exceed available physical memory plus swap space, causing the OS to kill processes to reclaim memory.

## Memory-Mapped I/O and Barriers

Memory-Mapped I/O (MMIO) makes peripheral device registers appear as memory addresses. A CPU write to an MMIO address sends a command to a peripheral; a read from an MMIO address reads peripheral status. The peripheral side typically requires device registers to be accessed in specific orders and with guaranteed ordering relative to previous accesses.

Memory Ordering Barriers (fences) are instructions that prevent the CPU from reordering memory operations across the barrier. Out-of-order processors and weakly-ordered memory systems (ARM, POWER) can reorder load and store operations for performance; this is invisible to single-threaded code but violates the assumptions of multi-core synchronization and device driver programming. A missing memory barrier in a device driver causes MMIO Write Ordering Failure: the device receives commands in a different order than the driver issued them, causing incorrect device behavior that is not reproducible on strongly-ordered systems (x86).

Memory Ordering Failure in concurrent software is distinct from MMIO ordering: without explicit synchronization, a thread may read a stale value cached in a register or local write buffer rather than the value written by another thread. The C11/C++11 memory model defines acquire and release semantics for atomic operations that generate the required hardware memory barriers on architectures that need them.
