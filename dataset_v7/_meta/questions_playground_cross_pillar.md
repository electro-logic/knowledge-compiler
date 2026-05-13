# Cross-pillar bridge playground — small-LLM discriminator
#
# Tests whether the knowledge graph's explicit bridges (FPGA latch ↔
# inverted pendulum ↔ linearized state-space) produce better answers
# than RAG on a chain that requires composing across pillars.

# --- BRG-MFP-Q1: Latch Resolution Time Constant ---
A flip-flop fabricated on a 16nm FinFET process has a regenerative loop gain-bandwidth product of 12 GHz. Compute the metastability resolution time constant τ for this flip-flop, in picoseconds.
> expected_value: 13.26
> expected_unit: ps
> tolerance: 0.5

# --- BRG-MFP-Q2: Mechanics Analog Identification ---
The flip-flop's regenerative latch near its metastable equilibrium is governed by the same first-order linear ODE as a classical mechanics system near an unstable equilibrium. Name this mechanics system, state its linearized equation of motion, and state the mechanical parameter that plays the role of the latch's resolution time constant τ.

# --- BRG-MFP-Q3: State-Space Eigenvalue Confirmation ---
Write the latch's linearized dynamics near the metastable point as a continuous-time state-space system dx/dt = A·x with x being the 1-dimensional state perturbation. State the matrix A in terms of τ, the eigenvalue λ of A, and confirm that 1/λ equals τ from part 1.

# --- BRG-MFP-Q4: Resolution Time Calculation ---
The flip-flop from part 1 enters a metastable state at t=0 with an initial state perturbation of 1 mV out of a 0.9 V supply rail. The downstream logic requires the latch output to reach 100 mV before it samples a defined logic level. Compute the time required for the perturbation to grow from 1 mV to 100 mV, in picoseconds.
> expected_value: 61.06
> expected_unit: ps
> tolerance: 1.0

# --- BRG-MFP-Q5: Metastability Probability ---
The flip-flop is clocked at a period of 1.5 ns. Using the standard MTBF model where the probability that metastability remains unresolved at time t equals e^(-t/τ), compute the probability that the metastability has not resolved before the next clock edge.
> expected_value: 2.0e-49
> expected_unit: dimensionless
> tolerance: 1.0e-48
