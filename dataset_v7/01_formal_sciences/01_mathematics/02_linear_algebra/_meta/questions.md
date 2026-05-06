# Linear Algebra Benchmark Questions — dataset_linear_algebra_v7
# --- VEC-Q1: Vector Addition Magnitude ---
Two planar vectors [3, 0] and [0, 4] are added together. What is the scalar magnitude of the resultant vector?
> expected_value: 5.0
> expected_unit: units
> tolerance: 0.01
> extraction_pattern: (\d+(?:\.\d+)?)
# --- VEC-Q2: Dot Product Calculation ---
What is the dot product of two-dimensional vectors [2, 3] and [4, 1]?
> expected_value: 11.0
> expected_unit: scalar
> tolerance: 0.01
> extraction_pattern: (\d+(?:\.\d+)?)
# --- VEC-Q3: Cross Product Output ---
Unlike the scalar result of a dot product, what specific mathematical construct does the cross product generate when operating on three-dimensional vectors?
# --- VEC-Q4: Unit Vector Normalization ---
What precise algebraic operation is performed on a standard non-zero vector to convert it into a normalized unit vector?
# --- VEC-Q5: Determinant and Linear Independence ---
If the 2x2 determinant formed by two planar vectors evaluates to exactly zero, what does this mathematically confirm about their structural relationship?
# --- VEC-Q6: Vector Projection Metric ---
What specific scalar metric represents the continuous length of the geometric shadow cast by one vector onto another during an orthogonal projection?
# --- VEC-Q7: Scalar Multiplication Compression ---
If a spatial vector is multiplied by a positive scalar value that falls strictly between zero and one, how does its physical geometric representation change?
# --- VEC-Q8: Basis Vector Condition ---
What is the primary mathematical condition required for a minimal set of vectors to serve as a valid spanning basis for a vector space?
# --- SUP-VEC1: Deep Linear Algebra Traversal ---
Trace the mathematical relationship starting from the calculation of a 2x2 determinant to confirm the linear independence of two planar vectors, explain how this independence qualifies them as basis vectors, and describe how these basis vectors can be scaled via scalar multiplication to construct any 2D vector in the coordinate space.
# --- VEC-Q9: Matrix Multiplication (2x2) ---
Multiply matrix A = [[1, 2], [3, 4]] by matrix B = [[5, 6], [7, 8]]. What is the entry in the first row, first column of the resulting matrix?
> expected_value: 19.0
> expected_unit: scalar
> tolerance: 0.01
> extraction_pattern: (\d+(?:\.\d+)?)
# --- VEC-Q10: 3x3 Determinant (Sarrus Rule) ---
Calculate the determinant of the 3x3 matrix [[1, 2, 3], [0, 1, 4], [5, 6, 0]].
> expected_value: 1.0
> expected_unit: scalar
> tolerance: 0.01
> extraction_pattern: (\d+(?:\.\d+)?)
# --- VEC-Q11: 2x2 Matrix Inverse ---
Find the inverse of the matrix [[4, 7], [2, 6]]. What is the entry in the first row, first column of the inverse matrix?
> expected_value: 0.6
> expected_unit: scalar
> tolerance: 0.01
> extraction_pattern: (\d+(?:\.\d+)?)
# --- VEC-Q12: Gaussian Elimination Solve ---
Solve the system: 2x + y = 5 and x + 3y = 10. What is the value of x?
> expected_value: 1.0
> expected_unit: units
> tolerance: 0.01
> extraction_pattern: (\d+(?:\.\d+)?)
# --- VEC-Q13: Cramer's Rule Variable Solve ---
Use Cramer's Rule to find the value of y in the system: 3x - 2y = 4 and x + y = 3. What is the value of y?
> expected_value: 1.0
> expected_unit: units
> tolerance: 0.01
> extraction_pattern: (\d+(?:\.\d+)?)
# --- VEC-Q14: Solution Set Identification ---
If a linear system in row-echelon form has 3 variables but only 2 pivots, what does this imply about the size of its solution set?
# --- SUP-VEC2: System and Solution Traversal ---
Trace the path from a raw System of Linear Equations to its general Solution Set. Explain how Gaussian Elimination transforms the matrix into Row-Echelon Form and how the identification of pivots versus free variables determines if the system has a unique solution or infinitely many solutions.