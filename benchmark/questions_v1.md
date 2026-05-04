# =============================================================================
# KNOWLEDGE COMPILER: EXPERT REASONING BATCH
# These queries test multi-hop causal chains and architectural trade-offs.
# =============================================================================

# --- Topic 1: Physical Layer & Timing ---
What is the primary root cause of metastability, and what specific timing parameters are violated?
Explain the chain of events that happens during a Clock Domain Crossing (CDC). How does it eventually lead to unpredictable logic values?

# --- Topic 2: Design Patterns & Mitigation ---
If my system is suffering from data loss due to asynchronous clocks, what specific design pattern should I implement to fix it, and how does it work?
How does a Reset Synchronizer specifically address the issues of recovery and removal time violations during system initialization?
Compare the use of Debouncing Logic versus Input Synchronizers when interfacing mechanical switches with an internal FSM.

# --- Topic 3: Advanced FPGA Architecture ---
Why is Block RAM (BRAM) preferred over Distributed RAM for implementing deep Asynchronous FIFOs in high-speed designs?
How do Phase-Locked Loops (PLLs) mitigate the risk of setup and hold time violations across a large silicon footprint?
Explain the interaction between the AXI Bus handshake protocol and the underlying Asynchronous FIFO structures in an SoC design.

# --- Topic 4: Optimization & Constraints ---
How does Register Retiming differ from standard Pipelining when attempting to resolve negative slack in Static Timing Analysis (STA)?
Why is Clock Gating considered an anti-pattern in FPGA design, and what synchronous alternative is recommended to avoid metastability?

# --- Topic 5: Neuro-Symbolic Arbitration (Contradiction Testing) ---
What is the industry consensus on the best design pattern for system Resets? Are there conflicting opinions based on the target architecture (e.g., ASIC vs. modern FPGA vs. Aerospace)?
The graph contains conflicting information about Clock Gating. Does it cause Metastability and Clock Skew, or does it fix excessive dynamic power consumption? Explain the context of this contradiction.

# --- Topic 6: Cloud Graph Testing ---
If a satellite experiences an ionizing radiation strike, what design patterns should I use to prevent predictable logic states, and what trade-offs will that introduce to my clock frequencies?