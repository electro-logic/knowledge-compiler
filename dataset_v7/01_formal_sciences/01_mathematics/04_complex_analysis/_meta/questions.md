# Complex Analysis Benchmark Questions — dataset_complex_v1

# --- CPLX-Q1: Imaginary Unit Exponentiation ---
What specific algebraic outcome results from raising the imaginary unit 'i' to the power of two?
> expected_value: -1.0
> expected_unit: scalar
> tolerance: 0.01
> extraction_pattern: (-?\d+(?:\.\d+)?)

# --- CPLX-Q2: Squared Modulus Computation ---
A complex number is defined as 3 + 4i. What is the scalar result of multiplying this complex number by its complex conjugate?
> expected_value: 25.0
> expected_unit: scalar
> tolerance: 0.01
> extraction_pattern: (\d+(?:\.\d+)?)

# --- CPLX-Q3: Complex Plane Geometric Transformation ---
If a complex number is plotted on an Argand diagram, what specific geometric transformation occurs to that coordinate point when its complex conjugate is calculated?

# --- CPLX-Q4: Polar Modulus Calculation ---
What is the scalar modulus (r) of the complex number represented in rectangular form as 3 + 4i?
> expected_value: 5.0
> expected_unit: units
> tolerance: 0.01
> extraction_pattern: (\d+(?:\.\d+)?)

# --- CPLX-Q5: Euler's Identity Output ---
According to Euler's Identity, what is the exact scalar evaluation of the expression e^(iπ) + 1?
> expected_value: 0.0
> expected_unit: scalar
> tolerance: 0.01
> extraction_pattern: (-?\d+(?:\.\d+)?)

# --- CPLX-Q6: Complex Multiplication Rotation ---
When multiplying two complex numbers with polar arguments of 30 degrees and 45 degrees, what is the geometric argument of the resulting product in degrees?
> expected_value: 75.0
> expected_unit: degrees
> tolerance: 0.1
> extraction_pattern: (\d+(?:\.\d+)?)

# --- CPLX-Q7: Roots of Unity Geometry ---
How many distinct fifth roots of unity exist on the complex plane, and what specific geometric arrangement do they form when plotted?
> expected_value: 5.0
> expected_unit: roots
> tolerance: 0.01
> extraction_pattern: (\d+(?:\.\d+)?)

# --- SUP-CPLX1: Conjugate Modulus Bridge to Distance Formula ---
Trace the relationship between the complex conjugate operation and the standard 2D distance formula. Explain why multiplying a complex number a + bi by its conjugate produces the squared Euclidean distance from the origin in the complex plane.

# --- SUP-CPLX2: Exponential Traversal ---
Trace the mathematical relationship starting from the Cartesian rectangular form of a Complex Number to its Polar Form. Explain how Euler's Formula translates this geometric radius and angle into an exponential expression, and describe how this exponential form simplifies Complex Multiplication.
