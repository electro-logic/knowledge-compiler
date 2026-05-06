# =============================================================================
# KNOWLEDGE COMPILER: TEST BATCH v2
# Covers all major features: causal chains, design patterns, contradicts edges,
# power domain reasoning, backward BFS (root cause), functional role filtering,
# and cross-domain arbitration.
# =============================================================================

# --- Topic 1: Physical Layer & Timing ---
What is the primary root cause of metastability, and what specific timing parameters are violated?

Explain the chain of events that happens during a Clock Domain Crossing (CDC). How does it eventually lead to unpredictable logic values?

# --- Topic 2: Design Patterns & Single-Bit CDC ---
If a single-bit signal is crossing between asynchronous clock domains, what specific design pattern fixes the resulting metastability, and how does it work?

How do Phase-Locked Loops (PLLs) mitigate the risk of setup and hold time violations across an FPGA design?

# --- Topic 3: Multi-Bit CDC ---
Why is the Two-Flip-Flop Synchronizer insufficient for crossing a multi-bit bus between asynchronous clock domains, and what patterns should be used instead?

A designer needs to safely transfer a 32-bit counter value from a 100MHz write clock domain to a 75MHz read clock domain. What is the correct implementation approach, and what encoding technique makes it safe?

# --- Topic 4: ASIC vs FPGA Contradictions ---
Compare ASIC and FPGA approaches to implementing Clock Domain Crossing synchronizers. What is the key risk of the ASIC approach that does not exist on FPGAs?

# --- Topic 5: Cloud & Radiation Testing ---
If a satellite experiences an ionizing radiation strike, what phenomenon is triggered in the silicon, and what design pattern can mask the resulting soft errors?

Explain the relationship between the Majority Voter and Triple Modular Redundancy (TMR).

# --- Topic 6: Power Domain Failures ---
What failures occur when isolation cells are missing from a power-gated design, and what is the root cause of X-propagation?

A design team power-gates a DSP block but after resuming from power-off the DSP produces incorrect results. What is the most likely root cause, and what hardware component would prevent it?

# --- Topic 7: Cross-Domain Interaction ---
How does applying clock gating to a CDC source clock introduce a risk that static timing analysis alone cannot detect?

# --- Topic 8: Cross-Pillar (v7 architecture validation) ---
How might team organizational boundaries affect the rate of missed CDC
constraints in an ASIC design, and what is the underlying mechanism?

# --- Topic 9: Uncertainty Handling ---
Is a four-flip-flop reset synchronizer measurably better than a two-flip-flop
synchronizer in modern FPGA designs?

# --- Topic 10: Provenance Distinction ---
What evidence does the system have that Triple Modular Redundancy mitigates
soft errors, and how strong is that evidence compared to the recommendation
of Two-Flip-Flop Synchronizers for CDC?