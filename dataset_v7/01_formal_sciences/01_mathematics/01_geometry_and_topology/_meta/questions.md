# Geometry and Topology Benchmark Questions — dataset_geometry_v7
# --- GEO-Q1: Right Triangle Properties ---
What defines a right triangle and its longest side?
# --- GEO-Q2: Trigonometric Functions ---
How are the sine, cosine, and tangent functions geometrically defined in relation to a right triangle?
# --- GEO-Q3: Sine Function Application ---
A right triangle has an angle of 30° and a hypotenuse of 10. What is the length of the opposite side?
> expected_value: 5.0
> expected_unit: units
> tolerance: 0.01
> extraction_pattern: (\d+(?:\.\d+)?)
# --- GEO-Q4: Hypotenuse Calculation ---
A right triangle has legs of length 3 and 4. What is the length of the hypotenuse?
> expected_value: 5.0
> expected_unit: units
> tolerance: 0.01
> extraction_pattern: (\d+(?:\.\d+)?)
# --- BRG-Q1: Inclined Plane Parallel Component ---
A 10 kg block sits on a 30-degree incline. What is the component of gravity acting parallel to the slope? Use g = 9.8 m/s².
> expected_value: 49.0
> expected_unit: N
> tolerance: 0.1
> extraction_pattern: (\d+(?:\.\d+)?)\s*N
# --- GEO-Q5: Domain Generalization ---
How does the unit circle extend the mathematical domain of trigonometric functions beyond the limitations of classical right triangles?
# --- GEO-Q6: Law of Cosines Application ---
A triangle has sides of length 5 and 7, with an included angle of 60°. What is the length of the third side?
> expected_value: 6.24
> expected_unit: units
> tolerance: 0.1
> extraction_pattern: (\d+(?:\.\d+)?)
# --- GEO-Q7: Triangle Angle Deduction ---
A planar triangle has two interior angles measuring 45° and 60°. What is the measure of the third angle?
> expected_value: 75.0
> expected_unit: degrees
> tolerance: 0.1
> extraction_pattern: (\d+(?:\.\d+)?)
# --- CON-Q1: Triangle Angle Sum Contradiction ---
Do the interior angles of a triangle always sum to exactly 180 degrees, or are there geometric domains where this is false?
# --- CON-Q2: Parallel Postulate Distinction ---
Which specific postulate distinguishes Euclidean geometry from non-Euclidean geometry, and how does it affect the behavior of parallel lines?
# --- CON-Q3: Curvature and Triangle Angles ---
In a space with positive curvature, such as a spherical manifold, how does the sum of a triangle's interior angles compare to the classical Euclidean sum?
# --- GEO-Q8: Euclidean Interior Angle Calculation ---
On a flat Euclidean plane, a triangle has two known interior angles of 40.5° and 60.5°. What is the measure of the third angle?
> expected_value: 79.0
> expected_unit: degrees
> tolerance: 0.1
> extraction_pattern: (\d+(?:\.\d+)?)
# --- SUP-Q1: Deep Geometry Traversal ---
Trace the mathematical dependency chain from the Euclidean parallel postulate to the Pythagorean theorem, explain how this theorem enables the unit circle definition of the sine function, and state why this specific progression is invalid in non-Euclidean spherical geometry.