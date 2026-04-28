# Metastability in Digital Design
Metastability is a dangerous condition where a signal fails to settle into a stable logical state within the required time. The primary root cause of metastability is the violation of Setup and Hold Times in flip-flops. Setup time is the minimum time data must be stable before the clock edge; hold time is the minimum time it must remain stable after.

# Clock Domain Crossing (CDC)
A Clock Domain Crossing occurs when a data signal is transferred from a system driven by one clock to a system driven by a completely different, asynchronous clock. Clock Domain Crossing directly causes Setup and Hold Time violations. This leads to system failures and data loss.

# The Two-Flip-Flop Synchronizer Pattern
To safely pass single-bit signals between asynchronous clock domains, engineers use the Two-Flip-Flop Synchronizer. The solution chains two flip-flops together on the receiving clock domain. The first flip-flop might go metastable, but it will almost always settle to a stable state before the second clock edge hits the second flip-flop. The Two-Flip-Flop Synchronizer fixes metastability caused by Clock Domain Crossing.

# Phase-Locked Loops (PLL) and Clock Management
FPGAs utilize dedicated hardware blocks called Phase-Locked Loops (PLLs) to handle CDC at the system level. A PLL generates stable, synchronized clock signals and actively compensates for routing delays. By reducing Clock Skew, a PLL prevents Setup and Hold Time Violations.
