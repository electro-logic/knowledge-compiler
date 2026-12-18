You are reviewing knowledge-graph relations extracted from a short geometry and topology glossary by 7 different extractors. The extractors are anonymous; judge each relation on its own merits.

Relation types (read "X --type--> Y" as a sentence about X):
- depends_on: X cannot be defined or stated without Y.
- part_of: X is a component or special case contained in Y.
- enables: Y follows from, or is made possible by, X.
- implements: X is a concrete procedure or realisation of Y.
- used_in: X is applied within Y.
- similar_to: X and Y are analogous, equivalent, or one generalises the other.
- contradicts: X and Y cannot both hold in the same setting.
- Any other type name is itself an error (wrong_type).

For EVERY relation give one verdict:
- correct: true, the right direction and a reasonable type;
- wrong_direction: true only with source and target swapped;
- wrong_type: the two concepts are related, but not like this;
- unsupported: false, or not supported by the glossary or standard mathematics;
- trivial: technically true but useless (a self-loop or a near-tautology).
Duplicates within a set have already been removed.

Output format, one line per relation, no other prose until the summary:
<id> <verdict> [optional note of at most 12 words]

After all relations, write a summary table: for each set, its count of each verdict and its % correct.
Then name the single most serious systematic error you saw in each set, in one line each.
If you are running out of space, shorten the notes rather than skipping relations.
Finish with the line END OF REVIEW.

## The glossary the relations were extracted from

# Geometry and Topology Lexicon
**Angle Measurement Systems**: The conventions used to assign numerical values to the rotational separation between two rays sharing a vertex; the two standard systems are degrees, which divide a full rotation into 360 equal parts, and radians, which equate one full rotation to two pi.
**Betti Number**: A sequence of integers representing the number of k-dimensional holes in a topological space.
**Compactness**: A property ensuring every open cover of a space has a finite subcover, generalizing the concept of being closed and bounded.
**Connectedness**: A topological condition where a space cannot be divided into two or more disjoint non-empty open sets.
**Cosine Function**: The periodic trigonometric function defined classically as the ratio of the adjacent leg to the hypotenuse in a right triangle and generalised by the unit circle to all real arguments; the x-coordinate of the unit-circle point at angle θ.
**Curvature**: The mathematical measure of how much a geometric object deviates from being flat or Euclidean.
**Euclidean Geometry**: The axiomatic geometric system based on Euclid's five postulates, characterised by the parallel postulate and zero intrinsic curvature; the setting in which the triangle angle sum equals 180 degrees and the Pythagorean theorem holds.
**Euler Characteristic**: A topological invariant, often calculated as the alternating sum of the dimensions of cells in a complex (e.g., $V - E + F$).
**Fundamental Group**: An algebraic group that captures the structure of loops within a topological space to identify its holes.
**Genus**: An integer representing the number of handles or "holes" on a continuous surface.
**Geodesic**: The generalization of a straight line to curved spaces, representing the shortest path between two points on a manifold.
**Homeomorphism**: A continuous, bijective mapping between two spaces whose inverse is also continuous, defining topological equivalence.
**Homology**: A sequence of abelian groups used to characterize the topological features of a space across different dimensions.
**Hypotenuse**: The side of a right triangle directly opposite the interior right angle; necessarily the longest side and the common denominator of the sine and cosine ratios for either acute angle.
**Law of Cosines**: The trigonometric identity c² = a² + b² − 2ab cos(C) that relates the three side lengths of a planar triangle to the cosine of one of its interior angles; the Pythagorean theorem is the special case in which the included angle is a right angle.
**Law of Sines**: The trigonometric theorem stating that for any planar triangle the ratio of each side length to the sine of its opposite angle is constant and equal to twice the radius of the circumscribed circle.
**Manifold**: A topological space that locally resembles Euclidean space at every point, supporting local coordinate systems.
**Metric Space**: A set where a specific distance function (metric) is defined between all elements, satisfying the triangle inequality.
**Non-Euclidean Geometry**: An axiomatic geometric system obtained by replacing Euclid's parallel postulate with an alternative, producing models of curved spaces; the principal branches are spherical geometry (positive curvature) and hyperbolic geometry (negative curvature), both special cases of Riemannian geometry.
**Pythagorean Theorem**: The Euclidean identity stating that for a right triangle with legs a, b and hypotenuse c, a² + b² = c²; equivalent to the parallel postulate and the source of the Cartesian distance formula.
**Pythagorean Theorem Application**: The computational pattern that solves for an unknown side of a right triangle by squaring the known sides, summing or differencing the squares according to whether the unknown is the hypotenuse or a leg, and taking the positive square root.
**Right Triangle**: A planar triangle possessing exactly one interior right angle; the side opposite the right angle is the hypotenuse and the other two sides are the legs (or catheti).
**Simplicial Complex**: A topological space constructed by joining points, segments, triangles, and higher-dimensional tetrahedra.
**Sine Function**: The periodic trigonometric function defined classically as the ratio of the opposite leg to the hypotenuse in a right triangle and generalised by the unit circle to all real arguments; the y-coordinate of the unit-circle point at angle θ.
**Tangent Function**: The periodic trigonometric function equal to the sine divided by the cosine, classically the ratio of the opposite leg to the adjacent leg in a right triangle; characterises the slope of a line through the origin.
**Topological Space**: A set of points defined by a collection of open sets that determine the space's continuity and global structure.
**Triangle Angle Sum**: The Euclidean theorem stating that the three interior angles of any planar triangle sum to exactly 180 degrees, or pi radians; equivalent to the parallel postulate and a direct local test of Euclidean flatness.
**Unit Circle**: The circle of radius one centred at the origin, defined by x² + y² = 1; the geometric setting that extends the trigonometric functions from acute angles to all real arguments.


## The relation sets

### Set A (15 relations)
A1. concept_pythagorean_theorem --contradicts--> concept_non_euclidean_geometry
A2. concept_open_sets --defines--> concept_topological_space
A3. concept_law_of_cosines --complementary--> concept_law_of_sines
A4. concept_angle_measurement_systems --includes--> concept_degrees
A5. concept_angle_measurement_systems --includes--> concept_radians
A6. concept_sine_function --ratio_of--> concept_tangent_function
A7. concept_curvature --contrasts_with--> concept_euclidean_geometry
A8. concept_law_of_cosines --special_case--> concept_hypotenuse
A9. concept_triangle_angle_sum --tests--> concept_parallel_postulate
A10. concept_cosine_function --generalizes_to--> concept_unit_circle
A11. concept_unit_circle --supports--> concept_trigonometric_functions_extension
A12. concept_right_triangle --applies_to--> concept_pythagorean_theorem
A13. concept_manifold --supports--> concept_metric_space
A14. concept_geometry --related_to--> concept_topology
A15. concept_triangle_angle_sum --equivalent_to--> concept_parallel_postulate

### Set B (6 relations)
B1. concept_degrees --part_of--> concept_angle_measurement_systems
B2. concept_non_euclidean_geometry --part_of--> concept_spherical_geometry
B3. concept_pythagorean_theorem --used_in--> concept_right_triangle
B4. concept_radians --part_of--> concept_angle_measurement_systems
B5. concept_law_of_cosines --special_case--> concept_pythagorean_theorem
B6. concept_non_euclidean_geometry --part_of--> concept_hyperbolic_geometry

### Set C (67 relations)
C1. concept_pythagorean_theorem --depends_on--> concept_hypotenuse
C2. concept_right_triangle --depends_on--> concept_pythagorean_theorem
C3. concept_law_of_cosines --similar_to--> concept_pythagorean_theorem
C4. concept_law_of_sines --depends_on--> concept_sine_function
C5. concept_law_of_sines --depends_on--> concept_circumscribed_circle
C6. concept_non_euclidean_geometry --contradicts--> concept_euclidean_geometry
C7. concept_manifold --enables--> concept_local_coordinate_system
C8. concept_radians --part_of--> concept_angle_measurement_systems
C9. concept_right_triangle --part_of--> concept_legs
C10. concept_geodesic --part_of--> concept_manifold
C11. concept_law_of_sines --part_of--> concept_planar_triangle
C12. concept_pythagorean_theorem --similar_to--> concept_parallel_postulate
C13. concept_curvature --similar_to--> concept_euclidean_geometry
C14. concept_parallel_postulate --enables--> concept_non_euclidean_geometry
C15. concept_pythagorean_theorem --enables--> concept_cartesian_distance_formula
C16. concept_triangle_angle_sum --enables--> concept_euclidean_flatness
C17. concept_manifold --depends_on--> concept_euclidean_space
C18. concept_geodesic --similar_to--> concept_straight_line
C19. concept_triangle_angle_sum --similar_to--> concept_parallel_postulate
C20. concept_homology --implements--> concept_topological_features
C21. concept_hyperbolic_geometry --implements--> concept_curvature
C22. concept_hyperbolic_geometry --part_of--> concept_riemannian_geometry
C23. concept_euclidean_geometry --enables--> concept_pythagorean_theorem
C24. concept_compactness --similar_to--> concept_closed_and_bounded
C25. concept_betti_number --part_of--> concept_topological_space
C26. concept_pythagorean_theorem --depends_on--> concept_right_triangle
C27. concept_sine_function --depends_on--> concept_unit_circle
C28. concept_square_root --used_in--> pattern_pythagorean_theorem_application
C29. concept_homeomorphism --part_of--> concept_topological_space
C30. concept_side_length --part_of--> concept_planar_triangle
C31. concept_right_triangle --part_of--> concept_hypotenuse
C32. concept_homeomorphism --similar_to--> concept_manifold
C33. concept_degrees --part_of--> concept_angle_measurement_systems
C34. concept_curvature --similar_to--> concept_hyperbolic_geometry
C35. concept_law_of_sines --used_in--> concept_planar_triangle
C36. concept_tangent_function --used_in--> concept_right_triangle
C37. concept_parallel_postulate --contradicts--> concept_non_euclidean_geometry
C38. concept_law_of_cosines --trades_off--> concept_right_triangle
C39. concept_tangent_function --depends_on--> concept_cosine_function
C40. concept_compactness --depends_on--> concept_finite_subcover
C41. concept_spherical_geometry --implements--> concept_curvature
C42. concept_curvature --similar_to--> concept_non_euclidean_geometry
C43. concept_tangent_function --similar_to--> concept_slope_of_line
C44. concept_curvature --similar_to--> concept_spherical_geometry
C45. concept_hypotenuse --part_of--> concept_right_triangle
C46. concept_compactness --part_of--> concept_topological_space
C47. concept_hypotenuse --used_in--> concept_cosine_function
C48. concept_euclidean_geometry --enables--> concept_triangle_angle_sum
C49. concept_spherical_geometry --part_of--> concept_non_euclidean_geometry
C50. concept_hyperbolic_geometry --part_of--> concept_non_euclidean_geometry
C51. concept_sine_function --depends_on--> concept_hypotenuse
C52. concept_hypotenuse --similar_to--> concept_right_triangle
C53. concept_sine_function --depends_on--> concept_right_triangle
C54. concept_pythagorean_theorem --used_in--> pattern_pythagorean_theorem_application
C55. concept_spherical_geometry --part_of--> concept_riemannian_geometry
C56. concept_manifold --part_of--> concept_topological_space
C57. concept_tangent_function --depends_on--> concept_sine_function
C58. concept_hypotenuse --used_in--> concept_sine_function
C59. concept_compactness --depends_on--> concept_open_cover
C60. concept_zero_curvature --part_of--> concept_euclidean_geometry
C61. concept_curved_space --enables--> concept_geodesic
C62. concept_opposite_angle --part_of--> concept_planar_triangle
C63. concept_leg --part_of--> concept_right_triangle
C64. concept_homology --depends_on--> concept_abelian_groups
C65. concept_law_of_cosines --depends_on--> concept_cosine_function
C66. concept_parallel_postulate --enables--> concept_euclidean_geometry
C67. concept_squaring --used_in--> pattern_pythagorean_theorem_application

### Set D (81 relations)
D1. concept_triangle_angle_sum --depends_on--> concept_parallel_postulate
D2. concept_euler_characteristic --similar_to--> concept_euler_characteristic
D3. concept_hypotenuse --implements--> concept_right_triangle
D4. concept_geodesic --depends_on--> concept_manifold
D5. concept_radians --part_of--> concept_angle_measurement_systems
D6. concept_parallel_postulate --enables--> concept_pythagorean_theorem
D7. concept_tangent_function --similar_to--> concept_line_slope
D8. concept_non_euclidean_geometry --contradicts--> concept_parallel_postulate
D9. concept_distance_metric --part_of--> concept_triangle_inequality
D10. concept_spherical_geometry --part_of--> concept_riemannian_geometry
D11. concept_sine_function --used_in--> concept_right_triangle
D12. concept_pythagorean_theorem --depends_on--> concept_hypotenuse
D13. concept_law_of_sines --used_in--> concept_planar_triangle
D14. concept_manifold --enables--> concept_local_coordinate_system
D15. pattern_pythagorean_theorem_application --depends_on--> concept_hypotenuse
D16. concept_metric_space --depends_on--> concept_triangle_inequality
D17. concept_pythagorean_theorem --part_of--> concept_law_of_cosines
D18. concept_topological_space --depends_on--> concept_open_sets
D19. concept_hyperbolic_geometry --part_of--> concept_non_euclidean_geometry
D20. concept_triangle_angle_sum --contradicts--> concept_non_euclidean_geometry
D21. concept_triangle_angle_sum --part_of--> concept_euclidean_geometry
D22. concept_metric_space --similar_to--> concept_topological_space
D23. concept_tangent_function --used_in--> concept_right_triangle
D24. concept_parallel_postulate --part_of--> concept_euclidean_geometry
D25. concept_manifold --similar_to--> concept_euclidean_space
D26. concept_zero_intrinsic_curvature --part_of--> concept_euclidean_geometry
D27. concept_compactness --depends_on--> concept_open_cover
D28. concept_spherical_geometry --depends_on--> concept_curvature
D29. concept_unit_circle --enables--> concept_sine_function
D30. concept_sine_function --used_in--> concept_unit_circle
D31. concept_pythagorean_theorem --enables--> concept_cartesian_distance_formula
D32. concept_tangent_function --depends_on--> concept_cosine_function
D33. concept_metric_space --depends_on--> concept_distance_metric
D34. concept_local_coordinate_system --part_of--> concept_manifold
D35. concept_geodesic --similar_to--> concept_straight_line
D36. concept_right_angle --part_of--> concept_right_triangle
D37. concept_pythagorean_theorem --similar_to--> concept_parallel_postulate
D38. concept_cosine_function --depends_on--> concept_unit_circle
D39. concept_tangent_function --depends_on--> concept_sine_function
D40. pattern_pythagorean_theorem_application --implements--> concept_pythagorean_theorem
D41. concept_unit_circle --part_of--> concept_trigonometric_functions
D42. concept_hyperbolic_geometry --depends_on--> concept_curvature
D43. concept_euler_characteristic --depends_on--> concept_simplicial_complex
D44. concept_triangle_angle_sum --used_in--> concept_curvature
D45. concept_law_of_sines --depends_on--> concept_sine_function
D46. concept_sine_function --depends_on--> concept_hypotenuse
D47. concept_sine_function --depends_on--> concept_right_triangle
D48. concept_fundamental_group --depends_on--> concept_topological_space
D49. concept_open_sets --part_of--> concept_topological_space
D50. concept_manifold --depends_on--> concept_topological_space
D51. concept_hyperbolic_geometry --part_of--> concept_riemannian_geometry
D52. concept_non_euclidean_geometry --depends_on--> concept_parallel_postulate
D53. concept_law_of_cosines --used_in--> concept_right_triangle
D54. concept_zero_intrinsic_curvature --enables--> concept_triangle_angle_sum
D55. concept_topological_space --enables--> concept_continuity
D56. concept_cosine_function --used_in--> concept_right_triangle
D57. concept_connectedness --depends_on--> concept_topological_space
D58. concept_cosine_function --depends_on--> concept_hypotenuse
D59. concept_law_of_cosines --depends_on--> concept_cosine_function
D60. concept_spherical_geometry --part_of--> concept_non_euclidean_geometry
D61. concept_topological_space --enables--> concept_global_structure
D62. concept_pythagorean_theorem --part_of--> concept_euclidean_geometry
D63. concept_unit_circle --enables--> concept_trigonometric_functions
D64. concept_degrees --part_of--> concept_angle_measurement_systems
D65. concept_compactness --similar_to--> concept_closed_bounded_set
D66. pattern_pythagorean_theorem_application --depends_on--> concept_right_triangle
D67. concept_pythagorean_theorem --depends_on--> concept_right_triangle
D68. concept_law_of_sines --depends_on--> concept_circumscribed_circle
D69. concept_parallel_postulate --enables--> concept_triangle_angle_sum
D70. concept_right_triangle --part_of--> concept_euclidean_geometry
D71. concept_hypotenuse --part_of--> concept_right_triangle
D72. concept_spherical_geometry --similar_to--> concept_hyperbolic_geometry
D73. pattern_pythagorean_theorem_application --depends_on--> concept_euclidean_geometry
D74. concept_euclidean_geometry --used_in--> concept_pythagorean_theorem_application
D75. concept_open_sets --enables--> concept_continuity
D76. concept_cosine_function --depends_on--> concept_right_triangle
D77. concept_catheti --part_of--> concept_right_triangle
D78. concept_curvature --depends_on--> concept_euclidean_geometry
D79. concept_degrees --similar_to--> concept_radians
D80. concept_right_triangle --depends_on--> concept_right_angle
D81. concept_cosine_function --similar_to--> concept_sine_function

### Set E (48 relations)
E1. concept_sine_function --depends_on--> concept_right_triangle
E2. concept_manifold --depends_on--> concept_topological_space
E3. concept_cosine_function --depends_on--> concept_hypotenuse
E4. concept_degrees --part_of--> concept_angle_measurement_systems
E5. concept_fundamental_group --depends_on--> concept_topological_space
E6. concept_non_euclidean_geometry --depends_on--> concept_parallel_postulate
E7. concept_homeomorphism --enables--> concept_topological_equivalence
E8. concept_pythagorean_theorem --part_of--> concept_law_of_cosines
E9. concept_pythagorean_theorem --enables--> concept_cartesian_distance_formula
E10. concept_pythagorean_theorem --depends_on--> concept_right_triangle
E11. concept_unit_circle --enables--> concept_cosine_function
E12. concept_sine_function --depends_on--> concept_hypotenuse
E13. concept_triangle_angle_sum --depends_on--> concept_angle_measurement_systems
E14. concept_law_of_sines --depends_on--> concept_sine_function
E15. concept_euclidean_geometry --depends_on--> concept_euclids_five_postulates
E16. concept_distance_function --depends_on--> concept_triangle_inequality
E17. concept_spherical_geometry --depends_on--> concept_curvature
E18. pattern_pythagorean_theorem_application --depends_on--> concept_hypotenuse
E19. concept_hyperbolic_geometry --part_of--> concept_non_euclidean_geometry
E20. concept_spherical_geometry --part_of--> concept_riemannian_geometry
E21. concept_hyperbolic_geometry --part_of--> concept_riemannian_geometry
E22. concept_betti_number --depends_on--> concept_topological_space
E23. concept_geodesic --depends_on--> concept_manifold
E24. concept_manifold --similar_to--> concept_euclidean_geometry
E25. concept_radians --part_of--> concept_angle_measurement_systems
E26. concept_law_of_cosines --depends_on--> concept_cosine_function
E27. concept_right_triangle_legs --part_of--> concept_right_triangle
E28. concept_euclidean_geometry --enables--> concept_pythagorean_theorem
E29. concept_pythagorean_theorem --part_of--> concept_euclidean_geometry
E30. concept_hyperbolic_geometry --depends_on--> concept_curvature
E31. concept_pythagorean_theorem --similar_to--> concept_parallel_postulate
E32. concept_tangent_function --depends_on--> concept_right_triangle
E33. concept_triangle_angle_sum --part_of--> concept_euclidean_geometry
E34. concept_non_euclidean_geometry --enables--> concept_curvature
E35. concept_euclidean_geometry --depends_on--> concept_curvature
E36. concept_metric_space --depends_on--> concept_distance_function
E37. concept_hypotenuse --part_of--> concept_right_triangle
E38. concept_euclidean_geometry --enables--> concept_triangle_angle_sum
E39. concept_cosine_function --depends_on--> concept_right_triangle
E40. concept_tangent_function --depends_on--> concept_sine_function
E41. pattern_pythagorean_theorem_application --depends_on--> concept_right_triangle
E42. concept_euclidean_geometry --depends_on--> concept_parallel_postulate
E43. concept_tangent_function --depends_on--> concept_cosine_function
E44. concept_spherical_geometry --part_of--> concept_non_euclidean_geometry
E45. concept_unit_circle --enables--> concept_sine_function
E46. concept_parallel_postulate --part_of--> concept_euclids_five_postulates
E47. concept_degrees --similar_to--> concept_radians
E48. concept_triangle_angle_sum --depends_on--> concept_euclidean_geometry

### Set F (29 relations)
F1. concept_cosine_function --used_in--> concept_right_triangle
F2. concept_radians --part_of--> concept_angle_measurement_systems
F3. concept_geodesic --depends_on--> concept_manifold
F4. concept_non_euclidean_geometry --contradicts--> concept_parallel_postulate
F5. concept_tangent_function --depends_on--> concept_sine_function
F6. concept_tangent_function --used_in--> concept_right_triangle
F7. concept_pythagorean_theorem --depends_on--> concept_right_triangle
F8. concept_sine_function --depends_on--> concept_hypotenuse
F9. concept_hypotenuse --part_of--> concept_right_triangle
F10. concept_pythagorean_theorem --similar_to--> concept_parallel_postulate
F11. concept_tangent_function --depends_on--> concept_cosine_function
F12. concept_degrees --part_of--> concept_angle_measurement_systems
F13. concept_leg --part_of--> concept_right_triangle
F14. concept_sine_function --depends_on--> concept_right_triangle
F15. concept_right_triangle --part_of--> concept_hypotenuse
F16. concept_cosine_function --depends_on--> concept_hypotenuse
F17. concept_pythagorean_theorem_application --implements--> concept_right_triangle
F18. concept_right_triangle --part_of--> concept_legs
F19. concept_non_euclidean_geometry --contradicts--> concept_euclidean_geometry
F20. concept_right_triangle --depends_on--> concept_pythagorean_theorem
F21. concept_law_of_sines --depends_on--> concept_circumscribed_circle
F22. concept_cosine_function --generalised_by--> concept_unit_circle
F23. concept_betti_number --part_of--> concept_topological_space
F24. concept_sine_function --implements--> concept_unit_circle
F25. concept_pythagorean_theorem --implements--> concept_law_of_cosines
F26. concept_pythagorean_theorem --enables--> concept_cartesian_distance_formula
F27. concept_law_of_sines --implements--> concept_planar_triangle
F28. concept_euclidean_geometry --implements--> concept_triangle_angle_sum
F29. concept_euclidean_geometry --implements--> concept_pythagorean_theorem

### Set G (102 relations)
G1. concept_manifold --enables--> concept_local_coordinate_system
G2. concept_cosine_function --part_of--> concept_tangent_function
G3. concept_tangent_function --implements--> concept_slope_of_line
G4. concept_cosine_function --depends_on--> concept_hypotenuse
G5. concept_simplicial_complex --similar_to--> concept_topological_space
G6. concept_cosine_function --depends_on--> concept_unit_circle
G7. concept_triangle_side_lengths --part_of--> concept_planar_triangle
G8. concept_sine_function --part_of--> concept_tangent_function
G9. concept_legs_catheti --part_of--> concept_right_triangle
G10. concept_degrees --part_of--> concept_angle_measurement_systems
G11. concept_spherical_geometry --part_of--> concept_non_euclidean_geometry
G12. pattern_pythagorean_theorem_application --implements--> concept_pythagorean_theorem
G13. concept_triangle_angle_sum --part_of--> concept_euclidean_geometry
G14. concept_triangle_angle_sum --similar_to--> concept_parallel_postulate
G15. concept_homeomorphism --depends_on--> concept_continuous_bijective_mapping
G16. concept_pythagorean_theorem --depends_on--> concept_right_triangle
G17. concept_spherical_geometry --depends_on--> concept_curvature
G18. concept_sine_function --similar_to--> concept_cosine_function
G19. concept_spherical_geometry --part_of--> concept_riemannian_geometry
G20. concept_hypotenuse --depends_on--> concept_right_angle
G21. concept_homeomorphism --used_in--> concept_topological_space
G22. concept_betti_number --depends_on--> concept_topological_space
G23. concept_law_of_cosines --used_in--> concept_planar_triangle
G24. concept_parallel_postulate --enables--> concept_pythagorean_theorem
G25. concept_law_of_cosines --depends_on--> concept_interior_angle
G26. concept_cosine_function --depends_on--> concept_right_triangle
G27. concept_euclidean_flatness --depends_on--> concept_curvature
G28. concept_parallel_postulate --part_of--> concept_euclids_five_postulates
G29. pattern_pythagorean_theorem_application --depends_on--> concept_pythagorean_theorem
G30. concept_unit_circle --enables--> concept_sine_function
G31. concept_triangle_angle_sum --contradicts--> concept_non_euclidean_geometry
G32. concept_simplicial_complex --depends_on--> concept_simplex_building_blocks
G33. concept_geodesic --depends_on--> concept_manifold
G34. concept_parallel_postulate --part_of--> concept_euclidean_geometry
G35. concept_pythagorean_theorem --enables--> concept_cartesian_distance_formula
G36. concept_law_of_cosines --depends_on--> concept_cosine_function
G37. concept_curvature --used_in--> concept_euclidean_geometry
G38. concept_sine_function --used_in--> concept_unit_circle
G39. concept_right_triangle --similar_to--> concept_planar_triangle
G40. concept_curvature --depends_on--> concept_euclidean_geometry
G41. concept_euclidean_geometry --depends_on--> concept_euclids_five_postulates
G42. concept_triangle_angle_sum --used_in--> concept_planar_triangle
G43. concept_acute_angle_trigonometry --part_of--> concept_trigonometric_functions
G44. concept_unit_circle --enables--> concept_cosine_function
G45. concept_hyperbolic_geometry --depends_on--> concept_curvature
G46. concept_distance_function --part_of--> concept_metric_space
G47. concept_hyperbolic_geometry --part_of--> concept_riemannian_geometry
G48. concept_degrees --similar_to--> concept_radians
G49. concept_pythagorean_theorem --used_in--> concept_right_triangle
G50. concept_non_euclidean_geometry --contradicts--> concept_euclidean_geometry
G51. concept_sine_function --depends_on--> concept_hypotenuse
G52. concept_hypotenuse --part_of--> concept_right_triangle
G53. concept_right_angle --enables--> concept_pythagorean_theorem
G54. concept_euclidean_geometry --depends_on--> concept_curvature
G55. concept_metric_space --depends_on--> concept_distance_function
G56. concept_law_of_sines --depends_on--> concept_sine_function
G57. concept_unit_circle --enables--> concept_trigonometric_functions
G58. concept_simplex_building_blocks --part_of--> concept_simplicial_complex
G59. concept_interior_angle --part_of--> concept_planar_triangle
G60. concept_triangle_angle_sum --used_in--> concept_euclidean_geometry
G61. pattern_pythagorean_theorem_application --depends_on--> concept_right_triangle
G62. concept_circumscribed_circle --part_of--> concept_planar_triangle
G63. concept_radians --part_of--> concept_angle_measurement_systems
G64. concept_positive_square_root --depends_on--> concept_squaring_summing_known_sides
G65. concept_manifold --depends_on--> concept_topological_space
G66. concept_non_euclidean_geometry --depends_on--> concept_parallel_postulate
G67. concept_triangle_angle_sum --used_in--> concept_euclidean_flatness
G68. concept_pythagorean_theorem --used_in--> concept_euclidean_geometry
G69. concept_pythagorean_theorem --implements--> concept_law_of_cosines
G70. concept_homology --depends_on--> concept_topological_space
G71. concept_sine_function --depends_on--> concept_right_triangle
G72. concept_tangent_function --used_in--> concept_right_triangle
G73. concept_triangle_angle_sum --depends_on--> concept_angle_measurement_systems
G74. concept_squaring_summing_known_sides --part_of--> pattern_pythagorean_theorem_application
G75. concept_pythagorean_theorem --similar_to--> concept_law_of_cosines
G76. concept_triangle_angle_sum --depends_on--> concept_parallel_postulate
G77. concept_right_angle --part_of--> concept_right_triangle
G78. concept_pythagorean_theorem --similar_to--> concept_parallel_postulate
G79. concept_law_of_cosines --depends_on--> concept_triangle_side_lengths
G80. concept_unit_circle --similar_to--> concept_acute_angle_trigonometry
G81. concept_homeomorphism --depends_on--> concept_continuous_inverse
G82. concept_manifold --depends_on--> concept_euclidean_geometry
G83. concept_geodesic --similar_to--> concept_straight_line
G84. concept_positive_square_root --part_of--> pattern_pythagorean_theorem_application
G85. concept_legs_catheti --depends_on--> concept_right_angle
G86. concept_tangent_function --depends_on--> concept_sine_function
G87. concept_unit_circle --depends_on--> concept_circle_equation
G88. concept_distance_function --depends_on--> concept_triangle_inequality
G89. concept_tangent_function --depends_on--> concept_cosine_function
G90. concept_spherical_geometry --similar_to--> concept_hyperbolic_geometry
G91. concept_law_of_sines --used_in--> concept_planar_triangle
G92. concept_homology --depends_on--> concept_abelian_group
G93. concept_homeomorphism --implements--> concept_topological_equivalence
G94. concept_right_angle --decreases--> concept_cosine_function
G95. concept_pythagorean_theorem --depends_on--> concept_euclidean_geometry
G96. concept_euclidean_geometry --depends_on--> concept_parallel_postulate
G97. concept_law_of_sines --depends_on--> concept_circumscribed_circle
G98. concept_trigonometric_functions --used_in--> concept_unit_circle
G99. concept_parallel_postulate --enables--> concept_triangle_angle_sum
G100. concept_local_coordinate_system --part_of--> concept_manifold
G101. concept_hyperbolic_geometry --part_of--> concept_non_euclidean_geometry
G102. pattern_pythagorean_theorem_application --depends_on--> concept_hypotenuse
