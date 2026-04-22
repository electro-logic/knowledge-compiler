# Metastability in Digital Design
Metastability is a dangerous condition in digital circuits where a signal fails to settle into a stable logical state (either 0 or 1) within the required time. 

This unstable state causes the system to read unpredictable logic values. The primary root cause of metastability is the violation of Setup and Hold Times in flip-flops. Setup time is the minimum time data must be stable before the clock edge. Hold time is the minimum time data must remain stable after the clock edge.