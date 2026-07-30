# v7.14 cross-pillar discrimination test
#
# Single composite question across 5 pillars (math, mechanics, FPGA, nanoelectronics, biochemistry).
# Tests whether the 10 cross-pillar bridges added in v7.13 produce graph-mode answers
# that beat RAG on a question designed to require those bridges.

# --- BRG-V714-Q1: Near-Threshold τ Calculation ---
A flip-flop fabricated on a 7nm FinFET process is operated at near-threshold voltage (V_DD = 0.4V, V_T = 0.35V). The reduced gate overdrive degrades the latch's regenerative-loop transconductance, reducing the loop's gain-bandwidth product from a nominal 12 GHz to 3 GHz. Compute the metastability resolution time constant τ for this near-threshold flip-flop, in picoseconds.
> expected_value: 53.05
> expected_unit: ps
> tolerance: 1.0

# --- BRG-V714-Q2: Gate Oxide Leakage Quantum Origin ---
Identify the quantum-mechanical phenomenon that fundamentally limits how thin the gate oxide of a modern FinFET transistor can be made before parasitic leakage current dominates the standby power budget. State the functional form of this leakage current's dependence on the gate oxide thickness t_ox.

# --- BRG-V714-Q3: State-Space and Mechanics Analog ---
The flip-flop's regenerative loop dynamics near the metastable equilibrium can be written as a one-dimensional linear state-space system dx/dt = A·x. Three parts:
(a) State the matrix A in terms of τ and identify the eigenvalue λ of A.
(b) Identify the classical mechanics system whose linearized dynamics near its unstable equilibrium are governed by the same first-order exponential ODE form.
(c) State the mechanical parameter (in terms of fundamental constants of the mechanics system) that plays the role of τ.

# --- BRG-V714-Q4: Biochemistry Cross-Pillar Bridge ---
Michaelis-Menten enzyme kinetics under substrate-saturation conditions exhibits an approach-to-equilibrium dynamics governed by a first-order linear ODE of the same mathematical form as the flip-flop's metastability dynamics. Two parts:
(a) Express the enzyme system's characteristic time constant τ_enz in terms of the Michaelis constant K_m, the catalytic rate constant k_cat, and the total enzyme concentration [E_total].
(b) State the single mathematical property of the linear state-space system that distinguishes the enzyme's saturation dynamics from the flip-flop's metastability dynamics — i.e., the precise reason one approaches equilibrium exponentially while the other diverges from equilibrium exponentially. Both are first-order linear systems near a fixed point; what one parameter differs?
