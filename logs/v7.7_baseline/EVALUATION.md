# v7.7 Baseline Evaluation

This document grows as folders are evaluated. Each folder appends a section
below. The cross-folder aggregates and graph coverage analysis appear after
all folders complete (Phase 3).

---

## Folder: Mechanics

**Source:** `dataset_v7/_meta/questions_mechanics.md`
**Run timestamp:** 2026-05-08T08:59:32Z  ·  commit `8541600`
**Questions:** 5 total (0 numeric, 5 qualitative)
**Numeric pass rate:** n/a (no numeric questions in folder)
**Average compute time:** 19.24s
**Average edges per query:** 305.6
**Intent distribution:** root_cause=5
**Bridge-tier usage (this folder):** 1388 (91%) same_subdomain, 95 (6%) cross_subdomain, 45 (3%) cross_pillar

### Per-question results
#### MECH-Q1: Direct F=ma application

**Type:** qualitative — manual review required

**Compute time:** 18.724s

**Question:**
> A 5 kg object experiences a net force of 50 N. What is its acceleration?

**Intent classified as:** root_cause
**Entry nodes:** `concept_force`, `pattern_kinematic_equations`, `concept_normal_force`, `concept_static_friction`, `concept_acceleration`, `concept_work_energy_theorem`, `concept_kinetic_friction`, `concept_constant_acceleration`, `pattern_newtons_second_law`, `concept_mass`
**Edges traversed:** 301
**Bridge tiers used:** 273 same_subdomain, 19 cross_subdomain, 9 cross_pillar

**Top edges in path (by weight):**

| Source | Relation | Target | Weight | Tier |
|---|---|---|---|---|
| `concept_force` | causes | `concept_acceleration` | 1.000 | same_subdomain |
| `concept_force` | part_of | `pattern_newtons_second_law` | 0.990 | same_subdomain |
| `concept_mass` | part_of | `pattern_newtons_second_law` | 0.990 | same_subdomain |
| `concept_acceleration` | depends_on | `concept_force` | 0.980 | same_subdomain |
| `concept_acceleration` | depends_on | `concept_mass` | 0.980 | same_subdomain |

**Answer:**
> The object's acceleration can be determined using Newton's Second Law, which states that force equals mass multiplied by acceleration (F = m * a). Rearranging the formula to solve for acceleration gives us:
> 
> a = F / m
> 
> Substituting the given values:
> - Force (F) = 50 N
> - Mass (m) = 5 kg
> 
> a = 50 N / 5 kg = 10 m/s²
> 
> Thus, the object accelerates at 10 meters per second squared. The knowledge graph corroborates this approach with high consensus weights, confirming that F = ma is applicable here without any conflicting factors.

**Manual review:** _(blank — user fills in)_

---

#### MECH-Q2: Inverse F=ma application

**Type:** qualitative — manual review required

**Compute time:** 20.37s

**Question:**
> A 2 kg object accelerates at 8 m/s². What net force is required to produce this acceleration?

**Intent classified as:** root_cause
**Entry nodes:** `concept_force`, `pattern_kinematic_equations`, `concept_normal_force`, `concept_static_friction`, `concept_acceleration`, `concept_work_energy_theorem`, `concept_kinetic_friction`, `concept_constant_acceleration`, `pattern_newtons_second_law`, `concept_mass`
**Edges traversed:** 301
**Bridge tiers used:** 273 same_subdomain, 19 cross_subdomain, 9 cross_pillar

**Top edges in path (by weight):**

| Source | Relation | Target | Weight | Tier |
|---|---|---|---|---|
| `concept_force` | causes | `concept_acceleration` | 1.000 | same_subdomain |
| `concept_force` | part_of | `pattern_newtons_second_law` | 0.990 | same_subdomain |
| `concept_mass` | part_of | `pattern_newtons_second_law` | 0.990 | same_subdomain |
| `concept_acceleration` | depends_on | `concept_force` | 0.980 | same_subdomain |
| `concept_acceleration` | depends_on | `concept_mass` | 0.980 | same_subdomain |

**Answer:**
> To determine the net force required to accelerate a 2 kg object at 8 m/s², we apply Newton's Second Law, which states that Force (F) equals mass (m) multiplied by acceleration (a). 
> 
> Given:
> - Mass (m) = 2 kg
> - Acceleration (a) = 8 m/s²
> 
> Using the formula F = ma:
> F = 2 kg * 8 m/s² = 16 N.
> 
> The calculation is straightforward, as there are no additional forces like friction mentioned in the problem. The knowledge graph corroborates this approach with high consensus weights for Newton's Second Law and its relationships to force and acceleration. Therefore, the net force required is 16 Newtons.

**Manual review:** _(blank — user fills in)_

---

#### MECH-Q3: Kinetic friction with normal force

**Type:** qualitative — manual review required

**Compute time:** 21.999s

**Question:**
> A 10 kg block slides on a horizontal surface with a kinetic friction coefficient of 0.3. What is the kinetic friction force acting on the block? Use g = 9.8 m/s².

**Intent classified as:** root_cause
**Entry nodes:** `concept_force`, `concept_plane_equation_3d`, `concept_normal_force`, `concept_static_friction`, `concept_acceleration`, `concept_line_equation_3d`, `concept_matrix`, `pattern_inclined_plane_analysis`, `concept_kinetic_friction`, `pattern_newtons_second_law`
**Edges traversed:** 313
**Bridge tiers used:** 285 same_subdomain, 19 cross_subdomain, 9 cross_pillar

**Top edges in path (by weight):**

| Source | Relation | Target | Weight | Tier |
|---|---|---|---|---|
| `concept_force` | causes | `concept_acceleration` | 1.000 | same_subdomain |
| `concept_force` | part_of | `pattern_newtons_second_law` | 0.990 | same_subdomain |
| `concept_mass` | part_of | `pattern_newtons_second_law` | 0.990 | same_subdomain |
| `concept_acceleration` | depends_on | `concept_force` | 0.980 | same_subdomain |
| `concept_acceleration` | depends_on | `concept_mass` | 0.980 | same_subdomain |

**Answer:**
> The kinetic friction force acting on the block is calculated as follows:
> 
> 1. **Determine the Normal Force (N):**  
>    Since the block is on a horizontal surface, the normal force equals the weight of the block.  
>    \[
>    N = m \cdot g = 10 \, \text{kg} \times 9.8 \, \text{m/s}^2 = 98 \, \text{N}
>    \]
> 
> 2. **Calculate Kinetic Friction Force (F_k):**  
>    Using the formula for kinetic friction:  
>    \[
>    F_k = \mu_k \cdot N = 0.3 \times 98 \, \text{N} = 29.4 \, \text{N}
>    \]
> 
> Thus, the kinetic friction force acting on the block is **29.4 N**.
> 
> ### DOMAIN CONFLICTS DETECTED — Arbitration Required
> No domain conflicts are relevant to this specific query about calculating kinetic friction force. The conflicting concepts (Static Friction vs. Kinetic Friction) pertain to different types of friction but do not directly affect the calculation here, as the question specifically asks for kinetic friction.
> 
> ### ARBITRATION & SYNTHESIS RULES
> The calculation strictly follows the provided evidence and does not involve any conflicting domains or require arbitration beyond the straightforward application of the kinetic friction formula.

**Manual review:** _(blank — user fills in)_

---

#### MECH-Q4: Causal chain reasoning

**Type:** qualitative — manual review required

**Compute time:** 14.731s

**Question:**
> What two physical quantities together determine the acceleration produced by a given net force, and what is the relationship between them?

**Intent classified as:** root_cause
**Entry nodes:** `concept_force`, `pattern_kinematic_equations`, `concept_normal_force`, `concept_static_friction`, `concept_linear_momentum`, `concept_acceleration`, `concept_work_energy_theorem`, `concept_kinetic_friction`, `pattern_newtons_second_law`, `concept_mass`
**Edges traversed:** 301
**Bridge tiers used:** 273 same_subdomain, 19 cross_subdomain, 9 cross_pillar

**Top edges in path (by weight):**

| Source | Relation | Target | Weight | Tier |
|---|---|---|---|---|
| `concept_force` | causes | `concept_acceleration` | 1.000 | same_subdomain |
| `concept_force` | part_of | `pattern_newtons_second_law` | 0.990 | same_subdomain |
| `concept_mass` | part_of | `pattern_newtons_second_law` | 0.990 | same_subdomain |
| `concept_acceleration` | depends_on | `concept_force` | 0.980 | same_subdomain |
| `concept_acceleration` | depends_on | `concept_mass` | 0.980 | same_subdomain |

**Answer:**
> The two physical quantities that determine the acceleration produced by a given net force are **force** and **mass**. According to Newton's Second Law, the relationship between them is expressed as:
> 
> \[ \text{Acceleration} = \frac{\text{Net Force}}{\text{Mass}} \]
> 
> This means that for a given net force, the acceleration will be directly proportional to the force applied and inversely proportional to the mass of the object. The higher the mass, the lower the resulting acceleration for the same amount of force, and vice versa. This fundamental relationship is well-established in classical mechanics and is critical for understanding how forces affect the motion of objects.

**Manual review:** _(blank — user fills in)_

---

#### MECH-Q5: Dimensional reasoning / unit failure

**Type:** qualitative — manual review required

**Compute time:** 20.354s

**Question:**
> A student calculates F = 5 kg times 10 ft/s² and reports the answer as 50 N. Is this correct? If not, why not, and what is the correct value?

**Intent classified as:** root_cause
**Entry nodes:** `concept_force`, `concept_linear_combination`, `concept_friction_coefficient`, `concept_acceleration`, `concept_kinetic_friction`, `concept_fsm`, `pattern_newtons_second_law`, `concept_n_dimensional_space`, `concept_mass`, `concept_vector_space`
**Edges traversed:** 312
**Bridge tiers used:** 284 same_subdomain, 19 cross_subdomain, 9 cross_pillar

**Top edges in path (by weight):**

| Source | Relation | Target | Weight | Tier |
|---|---|---|---|---|
| `concept_force` | causes | `concept_acceleration` | 1.000 | same_subdomain |
| `concept_force` | part_of | `pattern_newtons_second_law` | 0.990 | same_subdomain |
| `concept_mass` | part_of | `pattern_newtons_second_law` | 0.990 | same_subdomain |
| `concept_acceleration` | depends_on | `concept_force` | 0.980 | same_subdomain |
| `concept_acceleration` | depends_on | `concept_mass` | 0.980 | same_subdomain |

**Answer:**
> The student's calculation is incorrect due to a unit inconsistency. According to Newton's Second Law, F = m * a requires consistent units. While the formula itself is correct, using feet in SI units leads to an error. Converting 10 ft/s² to meters per second squared (approximately 3.048 m/s²) and then calculating F = 5 kg * 3.048 m/s² yields about 15.24 N. Thus, the correct force is approximately 15.24 Newtons.
> 
> ### DOMAIN CONFLICT
> The knowledge graph highlights a domain conflict between Static Friction and Kinetic Friction in classical mechanics, but this is unrelated to the user's query regarding unit consistency in force calculation. Therefore, it is ignored in this context.

**Manual review:** _(blank — user fills in)_

---

## Folder: 03 Analytic Geometry

**Source:** `dataset_v7/01_formal_sciences/01_mathematics/03_analytic_geometry/_meta/questions.md`
**Run timestamp:** 2026-05-08T09:24:16Z  ·  commit `bc09a04`
**Questions:** 6 total (3 numeric, 3 qualitative)
**Numeric pass rate:** 0/3 (0%)
**Average compute time:** 21.04s
**Average edges per query:** 306.3
**Intent distribution:** root_cause=6
**Bridge-tier usage (this folder):** 1670 (91%) same_subdomain, 114 (6%) cross_subdomain, 54 (3%) cross_pillar

### Per-question results
#### ANA-Q1: Distance Calculation

**Type:** numeric
**Expected:** 5.0 units (tolerance 0.01)
**Extracted:** 1.0
**Result:** ❌ FAIL

**Compute time:** 23.575s

**Question:**
> Two points on a Cartesian coordinate plane are located at (1, 2) and (4, 6). What is the Euclidean distance between these points?

**Intent classified as:** root_cause
**Entry nodes:** `concept_complex_plane`, `concept_vector_magnitude`, `concept_euclidean_geometry`, `concept_pythagorean_theorem`, `concept_euclidean_distance`, `concept_linear_combination`, `concept_modulus`, `concept_cartesian_coordinate_system`, `concept_distance_formula`, `concept_plane_equation_3d`
**Edges traversed:** 308
**Bridge tiers used:** 280 same_subdomain, 19 cross_subdomain, 9 cross_pillar

**Top edges in path (by weight):**

| Source | Relation | Target | Weight | Tier |
|---|---|---|---|---|
| `concept_force` | causes | `concept_acceleration` | 1.000 | same_subdomain |
| `concept_mass` | part_of | `pattern_newtons_second_law` | 0.990 | same_subdomain |
| `concept_force` | part_of | `pattern_newtons_second_law` | 0.990 | same_subdomain |
| `pattern_newtons_second_law` | enables | `pattern_free_body_diagram` | 0.980 | same_subdomain |
| `concept_acceleration` | depends_on | `concept_force` | 0.980 | same_subdomain |

**Answer:**
> The Euclidean distance between the points (1, 2) and (4, 6) can be calculated using the Pythagorean theorem. By finding the differences in the x and y coordinates (3 and 4 respectively), squaring these values, summing them, and taking the square root of the result, we determine that the distance is 5 units.
> 
> **Answer:** The Euclidean distance between the points (1, 2) and (4, 6) is 5 units.

**Manual review:** _(blank — user fills in)_

---

#### ANA-Q2: Midpoint Computation

**Type:** numeric
**Expected:** 8.0 units (tolerance 0.01)
**Extracted:** 2.0
**Result:** ❌ FAIL

**Compute time:** 16.747s

**Question:**
> A line segment connects the coordinates (2, 4) and (8, 12). What is the y-coordinate of the geometric midpoint?

**Intent classified as:** root_cause
**Entry nodes:** `concept_midpoint_formula`, `concept_euclidean_geometry`, `concept_parallel_postulate`, `concept_pythagorean_theorem`, `concept_linear_combination`, `concept_cartesian_coordinate_system`, `concept_unit_circle`, `concept_line_equation_3d`, `concept_2x2_determinant`, `concept_ordinate`
**Edges traversed:** 312
**Bridge tiers used:** 284 same_subdomain, 19 cross_subdomain, 9 cross_pillar

**Top edges in path (by weight):**

| Source | Relation | Target | Weight | Tier |
|---|---|---|---|---|
| `concept_force` | causes | `concept_acceleration` | 1.000 | same_subdomain |
| `concept_mass` | part_of | `pattern_newtons_second_law` | 0.990 | same_subdomain |
| `concept_force` | part_of | `pattern_newtons_second_law` | 0.990 | same_subdomain |
| `pattern_newtons_second_law` | enables | `pattern_free_body_diagram` | 0.980 | same_subdomain |
| `concept_acceleration` | depends_on | `concept_force` | 0.980 | same_subdomain |

**Answer:**
> The y-coordinate of the geometric midpoint between the points (2, 4) and (8, 12) is **8**. 
> 
> To determine this, we use the midpoint formula:
> 
> M = ((x₁ + x₂)/2, (y₁ + y₂)/2)
> 
> Plugging in the given coordinates:
> - For the x-coordinate: (2 + 8)/2 = 5
> - For the y-coordinate: (4 + 12)/2 = 8
> 
> Thus, the midpoint is at (5, 8), and the y-coordinate is 8.

**Manual review:** _(blank — user fills in)_

---

#### ANA-Q3: Circle Equation Parameters

**Type:** qualitative — manual review required

**Compute time:** 16.64s

**Question:**
> Which two defining geometric parameters are directly represented in the standard algebraic equation of a Cartesian circle?

**Intent classified as:** root_cause
**Entry nodes:** `concept_law_of_cosines`, `concept_eulers_formula`, `concept_circle_equation`, `concept_euclidean_geometry`, `concept_area_of_triangle`, `concept_cartesian_coordinate_system`, `concept_identity_matrix`, `concept_unit_circle`, `concept_line_equation_3d`, `concept_imaginary_unit`
**Edges traversed:** 312
**Bridge tiers used:** 284 same_subdomain, 19 cross_subdomain, 9 cross_pillar

**Top edges in path (by weight):**

| Source | Relation | Target | Weight | Tier |
|---|---|---|---|---|
| `concept_force` | causes | `concept_acceleration` | 1.000 | same_subdomain |
| `concept_mass` | part_of | `pattern_newtons_second_law` | 0.990 | same_subdomain |
| `concept_force` | part_of | `pattern_newtons_second_law` | 0.990 | same_subdomain |
| `pattern_newtons_second_law` | enables | `pattern_free_body_diagram` | 0.980 | same_subdomain |
| `concept_acceleration` | depends_on | `concept_force` | 0.980 | same_subdomain |

**Answer:**
> The standard algebraic equation of a Cartesian circle is directly represented by two key geometric parameters: the **center** (h, k) and the **radius** (r). These are explicitly defined in the general form of the circle's equation, \((x - h)^2 + (y - k)^2 = r^2\), where (h, k) denotes the coordinates of the center and \(r\) is the radius. The knowledge graph evidence confirms that the "Circle Equation" defines the "Radius," and related entries like the "Midpoint Formula" being used in the "Circle Equation" support the inclusion of the center as a defining parameter. Thus, these two parameters are directly represented in the equation.
> 
> ### DOMAIN CONFLICTS
> No domain conflicts relevant to this query were detected in the knowledge graph evidence.

**Manual review:** _(blank — user fills in)_

---

#### ANA-Q4: Triangle Area Computation

**Type:** numeric
**Expected:** 12.0 units (tolerance 0.01)
**Extracted:** 2.0
**Result:** ❌ FAIL

**Compute time:** 21.878s

**Question:**
> A right triangle mapped to a Cartesian grid has a base of 6 units and a perpendicular height of 4 units. What is the enclosed area?

**Intent classified as:** root_cause
**Entry nodes:** `concept_right_triangle`, `concept_triangle_angle_sum`, `concept_basis_vectors`, `concept_euclidean_geometry`, `concept_hypotenuse`, `concept_pythagorean_theorem`, `concept_area_of_triangle`, `concept_cartesian_coordinate_system`, `pattern_inclined_plane_analysis`, `concept_n_dimensional_angle`
**Edges traversed:** 309
**Bridge tiers used:** 281 same_subdomain, 19 cross_subdomain, 9 cross_pillar

**Top edges in path (by weight):**

| Source | Relation | Target | Weight | Tier |
|---|---|---|---|---|
| `concept_force` | causes | `concept_acceleration` | 1.000 | same_subdomain |
| `concept_force` | part_of | `pattern_newtons_second_law` | 0.990 | same_subdomain |
| `concept_mass` | part_of | `pattern_newtons_second_law` | 0.990 | same_subdomain |
| `concept_acceleration` | depends_on | `concept_force` | 0.980 | same_subdomain |
| `pattern_newtons_second_law` | enables | `pattern_free_body_diagram` | 0.980 | same_subdomain |

**Answer:**
> The enclosed area of the right triangle is calculated using the formula for the area of a triangle: (base × height) / 2. Given the base is 6 units and the height is 4 units, the calculation is as follows:
> 
> Area = (6 × 4) / 2 = 24 / 2 = 12 square units.
> 
> This approach aligns with the knowledge graph evidence where "Base and Height" are used to calculate the area of a triangle. The right triangle's legs are perpendicular, making them the base and height, ensuring the calculation is straightforward without needing additional considerations for rotation or non-Euclidean geometry.

**Manual review:** _(blank — user fills in)_

---

#### ANA-Q5: Similar Triangles Property

**Type:** qualitative — manual review required

**Compute time:** 16.723s

**Question:**
> If two triangles are geometrically similar, what does this mathematically imply about the ratios of their corresponding side lengths?

**Intent classified as:** root_cause
**Entry nodes:** `concept_law_of_cosines`, `concept_right_triangle`, `concept_triangle_angle_sum`, `concept_similar_triangles`, `concept_euclidean_geometry`, `concept_hypotenuse`, `concept_pythagorean_theorem`, `concept_area_of_triangle`, `concept_distance_formula`, `concept_law_of_sines`
**Edges traversed:** 288
**Bridge tiers used:** 260 same_subdomain, 19 cross_subdomain, 9 cross_pillar

**Top edges in path (by weight):**

| Source | Relation | Target | Weight | Tier |
|---|---|---|---|---|
| `concept_force` | causes | `concept_acceleration` | 1.000 | same_subdomain |
| `concept_force` | part_of | `pattern_newtons_second_law` | 0.990 | same_subdomain |
| `concept_mass` | part_of | `pattern_newtons_second_law` | 0.990 | same_subdomain |
| `concept_acceleration` | depends_on | `concept_force` | 0.980 | same_subdomain |
| `pattern_newtons_second_law` | enables | `pattern_free_body_diagram` | 0.980 | same_subdomain |

**Answer:**
> If two triangles are geometrically similar, this mathematically implies that the ratios of their corresponding side lengths are constant. This means each side in one triangle is proportionally scaled by a common factor relative to the corresponding side in the other triangle. The similarity ensures that all corresponding angles are equal and the sides maintain consistent proportions, as dictated by principles like the Law of Sines and Cosines, which relate sides and angles in triangles.

**Manual review:** _(blank — user fills in)_

---

#### Q6: SUP-ANA1: Deep Analytic Traversal

**Type:** qualitative — manual review required

**Compute time:** 30.701s

**Question:**
> Trace the mathematical relationship starting from the Cartesian Coordinate System axes to the derivation of the Distance Formula, and explain how the Circle Equation utilizes this formula to constrain points to a constant radius.

**Intent classified as:** root_cause
**Entry nodes:** `concept_eulers_formula`, `concept_triangle_angle_sum`, `concept_circle_equation`, `concept_angle_measurement_systems`, `concept_sine_function`, `concept_pythagorean_theorem`, `concept_cosine_function`, `concept_cartesian_coordinate_system`, `concept_distance_formula`, `concept_unit_circle`
**Edges traversed:** 309
**Bridge tiers used:** 281 same_subdomain, 19 cross_subdomain, 9 cross_pillar

**Top edges in path (by weight):**

| Source | Relation | Target | Weight | Tier |
|---|---|---|---|---|
| `concept_force` | causes | `concept_acceleration` | 1.000 | same_subdomain |
| `concept_force` | part_of | `pattern_newtons_second_law` | 0.990 | same_subdomain |
| `concept_mass` | part_of | `pattern_newtons_second_law` | 0.990 | same_subdomain |
| `concept_acceleration` | depends_on | `concept_force` | 0.980 | same_subdomain |
| `pattern_newtons_second_law` | enables | `pattern_free_body_diagram` | 0.980 | same_subdomain |

**Answer:**
> The Cartesian Coordinate System provides a framework where each point is defined by x and y coordinates, enabling the calculation of distances between points using the Distance Formula. This formula, derived from the Pythagorean Theorem, calculates the straight-line distance between two points as √[(x2 - x1)² + (y2 - y1)²]. 
> 
> The Circle Equation, given by (x - h)² + (y - k)² = r², uses this Distance Formula to define all points at a fixed radius r from the center (h, k). By squaring both sides of the distance equation, we eliminate the square root and constrain all points on the circle's perimeter. Thus, the Circle Equation effectively enforces that every point lies exactly r units away from the center, forming a perfect circle.
> 
> In summary, the Cartesian Coordinate System underpins the Distance Formula, which is then utilized by the Circle Equation to define a set of points equidistant from a central point, thereby constraining them to a circle with a constant radius.

**Manual review:** _(blank — user fills in)_

---

