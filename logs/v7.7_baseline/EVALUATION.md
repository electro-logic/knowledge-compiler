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

