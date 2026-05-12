# Phase 0c — Direction-selection value experiment
# 10 queries spanning 5 natural categories (Phase 0a).
# Each query is run twice: once with forward, once with both.

# --- ANA-Q1: Distance Calculation ---
Two points on a Cartesian coordinate plane are located at (1, 2) and (4, 6). What is the Euclidean distance between these points?
> expected_value: 5.0
> expected_unit: units
> tolerance: 0.01

# --- VEC-Q10: 3x3 Determinant ---
Calculate the determinant of the 3x3 matrix [[1, 2, 3], [0, 1, 4], [5, 6, 0]].
> expected_value: 1.0
> expected_unit: scalar
> tolerance: 0.01

# --- GEO-Q4: Hypotenuse Calculation ---
A right triangle has legs of length 3 and 4. What is the length of the hypotenuse?
> expected_value: 5.0
> expected_unit: units
> tolerance: 0.01

# --- VEC-Q2: Dot Product Calculation ---
What is the dot product of two-dimensional vectors [2, 3] and [4, 1]?
> expected_value: 11.0
> expected_unit: scalar
> tolerance: 0.01

# --- GEO-Q1: Right Triangle Properties ---
What defines a right triangle and its longest side?

# --- VEC-Q8: Basis Vector Condition ---
What is the primary mathematical condition required for a minimal set of vectors to serve as a valid spanning basis for a vector space?

# --- Q34: Diagonalization Trace ---
Trace the mathematical relationship from the General Determinant to the Characteristic Polynomial. Explain how solving this polynomial yields the specific scalar Eigenvalues, and describe how pairing those values with a full set of linearly independent Eigenvectors enables the structural computation of Matrix Diagonalization.

# --- TOPIC1-Q2: CDC Chain Explanation ---
Explain the chain of events that happens during a Clock Domain Crossing (CDC). How does it eventually lead to unpredictable logic values?

# --- TOPIC1-Q1: Metastability Root Cause ---
What is the primary root cause of metastability, and what specific timing parameters are violated?

# --- TOPIC4-Q1: ASIC vs FPGA Comparison ---
Compare ASIC and FPGA approaches to implementing Clock Domain Crossing synchronizers. What is the key risk of the ASIC approach that does not exist on FPGAs?
