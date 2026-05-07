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
# --- VEC-Q10: 3x3 Determinant ---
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

# --- VEC-Q15: Subspace Origin Condition ---
According to the foundational subspace test in linear algebra, what specific structural coordinate must be contained within a subset for it to qualify mathematically as a valid vector subspace?
> expected_value: origin
> extraction_pattern: (origin|zero vector)

# --- VEC-Q16: Linear Span Dimensions ---
If a set consists of exactly two linearly independent vectors operating within a three-dimensional parent space, what geometric structure represents the complete linear span of this set?
> expected_value: plane
> extraction_pattern: (plane|2d plane)

# --- VEC-Q17: Subspace Validation Check ---
A subset of a two-dimensional vector space contains only the vectors that lie on the line y = 2x + 1. Does this subset qualify as a vector subspace, and why?
> expected_value: No
> extraction_pattern: (no|false)
[Expected reason: It does not contain the zero vector (origin).]

# --- VEC-Q18: 3D Line Parametric Evaluation ---
A line in 3D space is defined by the anchor point (0, 0, 0) and the direction vector [1, 2, 2]. What is the x-coordinate of the point on the line when the scalar parameter t is equal to 5?
> expected_value: 5.0
> expected_unit: units
> tolerance: 0.01
> extraction_pattern: (\d+(?:\.\d+)?)

# --- VEC-Q19: Angle and Cauchy-Schwarz Equality ---
Two n-dimensional vectors u and v have magnitudes of 3 and 4, respectively. If their dot product is 12, what is the measure of the n-dimensional angle between them in degrees?
> expected_value: 0.0
> expected_unit: degrees
> tolerance: 0.01
> extraction_pattern: (\d+(?:\.\d+)?)

# --- SUP-VEC3: Subspace Span Computation ---
A formal vector space contains a vector subspace defined by the linear span of two basis vectors: v1 = [1, 2, 0] and v2 = [0, 1, 1]. To verify the subspace's closure under scalar multiplication and vector addition, a new vector is calculated as u = 3(v1) + 2(v2). What is the sum of the three coordinate components of the resulting vector u?
> expected_value: 13.0
> expected_unit: scalar
> tolerance: 0.01
> extraction_pattern: (\d+(?:\.\d+)?)

# --- SUP-VEC4: Plane and Line Angle Calculation ---
A 3D plane is defined with a normal vector n = [2, 2, 1], and a 3D line is defined with a direction vector v = [0, 3, 4]. To evaluate their intersection trajectory using the Cauchy-Schwarz bounding principles, calculate the cosine of the n-dimensional angle between these two vectors using their dot product and scalar magnitudes. If you multiply that resulting cosine value by 15, what is the final scalar value?
> expected_value: 10.0
> expected_unit: scalar
> tolerance: 0.01
> extraction_pattern: (\d+(?:\.\d+)?)

# --- SUP-VEC5: Scalar Projection Sign Logic ---
Two vectors u and v are given. If the dot product u·v is negative, what does this imply about the scalar projection of u onto v?
> expected_value: negative
> extraction_pattern: (negative|less than zero)

# --- SUP-VEC6: Orthogonal Complement Dimension ---
In a 5-dimensional vector space (R^5), a subspace V is defined as a 2D plane passing through the origin. What is the dimension of the orthogonal complement V-perp?
> expected_value: 3
> expected_unit: dimensions
> tolerance: 0.01
> extraction_pattern: (\d+(?:\.\d+)?)

# --- SUP-VEC7: Orthonormal Self Inner Product ---
In an orthonormal set of vectors {q1, q2, ..., qn}, what is the resulting scalar value of the dot product of any vector qi with itself?
> expected_value: 1
> tolerance: 0.01
> extraction_pattern: (\d+(?:\.\d+)?)

# --- VEC-Q20: Antiparallel Projection ---
Let v and w be non-zero vectors in R^3. If w = -v, what is the resulting vector of the orthogonal projection of v onto w (pr_w(v)) expressed in terms of v?
> expected_value: v
> extraction_pattern: (?i)\bv\b

# --- VEC-Q21: Projection Angular Relationship ---
Let v and w be non-zero vectors in R^3 with an included angle of theta. What is the value of the angle between the two vectors pr_w(v) and pr_v(w)?
> expected_value: theta
> extraction_pattern: (?i)theta|θ

# --- LIN-Q22: Rank-Nullity Conservation ---
A linear transformation maps data from a 7-dimensional formal vector space into a 4-dimensional vector space. If the image of this transformation geometrically spans a 3-dimensional flat volume, what is the exact dimension of the transformation's kernel?
> expected_value: 4.0
> expected_unit: dimensions
> tolerance: 0.01
> extraction_pattern: (\d+(?:\.\d+)?)

# --- LIN-Q23: Determinant Volume Scaling ---
A structural object in 3-dimensional space possesses an initial resting volume of 8.5 cubic meters. It undergoes an intense stress rotation characterized as a linear transformation whose general determinant evaluates to exactly -3. What is the absolute physical volume of the object following the transformation?
> expected_value: 25.5
> expected_unit: m**3
> tolerance: 0.01
> extraction_pattern: (\d+(?:\.\d+)?)

# --- LIN-Q24: Eigenvalue Expansion ---
A structural bridge is modeled as a formal vector space where continuous mechanical stress acts as a linear transformation. An eigenvector representing a specific normal mode of vibration is subjected to this transformation and expands geometrically to a length exactly 4.5 times its original continuous span, without reversing its spatial direction. What is the value of the eigenvalue paired to this specific eigenvector?
> expected_value: 4.5
> expected_unit: scalar
> tolerance: 0.01
> extraction_pattern: (\d+(?:\.\d+)?)

# --- LIN-Q25: Kernel Geometry Check ---
A fluid dynamics engineer computes the eigenvalues for a transformation tracking volumetric flow. If the specific numerical eigenvalue paired with the principal eigenvector evaluates to exactly zero, what is the dimension of the geometric shape cast by that specific eigenvector after the mathematical transformation is fully applied?
> expected_value: 0.0
> expected_unit: dimensions
> tolerance: 0.01
> extraction_pattern: (\d+(?:\.\d+)?)

# --- SUP-VEC8: Eigendecomposition Traversal ---
Trace the mathematical relationship from the General Determinant to the Characteristic Polynomial. Explain how solving this polynomial yields the specific scalar Eigenvalues, and describe how pairing those values with a full set of linearly independent Eigenvectors enables the structural computation of Matrix Diagonalization.