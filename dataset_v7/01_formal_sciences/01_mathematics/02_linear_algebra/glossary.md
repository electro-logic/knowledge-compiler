# Linear Algebra Lexicon

**Basis**: A set of linearly independent vectors that span a given vector space.
**Basis Vectors**: The elements of a basis; collectively a linearly independent set whose linear span is the entire vector space, with the standard basis e_1, …, e_n in n-dimensional Euclidean space being the canonical orthonormal example.
**Cauchy-Schwarz Inequality**: A foundational theorem stating that the absolute value of the dot product of two vectors is bounded above by the product of their magnitudes, with equality if and only if the vectors are linearly dependent.
**Characteristic Polynomial**: The polynomial in a scalar variable lambda defined as the determinant of A minus lambda times the identity matrix, whose roots are the eigenvalues of the square matrix A.
**Consistent System**: A linear system that possesses at least one valid solution.
**Cramer's Rule**: An explicit formula for solving a square linear system whose coefficient matrix has non-zero determinant; each component of the solution is expressed as a ratio of determinants.
**Cross Product**: A vector-valued operation on two three-dimensional vectors producing a vector perpendicular to both, with magnitude equal to the product of the magnitudes and the sine of the included angle.
**Determinant**: A scalar value characterising the signed volume scaling and invertibility of a square linear transformation; for a 2×2 matrix it evaluates to ad − bc, and for larger matrices it is computed by Laplace expansion or row reduction.
**Dot Product**: A scalar-valued operation on two vectors equal to the sum of the products of their corresponding components; geometrically the product of magnitudes and the cosine of the included angle.
**Eigenvalue**: A scalar associated with a square matrix and an eigenvector such that the matrix maps the eigenvector to a scalar multiple of itself; equivalently, a root of the matrix's characteristic polynomial.
**Eigenvector**: A non-zero vector whose direction is preserved by a given linear transformation, with the transformation acting on it solely as a scalar multiplication by the corresponding eigenvalue.
**Free Variable**: A variable in a system that does not correspond to a pivot column, allowing for infinitely many solutions.
**Gaussian Elimination**: A procedural algorithm used to solve linear systems by transforming a matrix into row-echelon form.
**Identity Matrix**: A square matrix with ones on the main diagonal and zeros elsewhere, acting as the multiplicative identity.
**Inconsistent System**: A system of equations with no solution, occurring when geometric hyperplanes are parallel and non-intersecting.
**Invertible**: A property of a square matrix that possesses an inverse, which is only possible if its determinant is non-zero.
**Kernel and Image**: Two complementary subspaces associated with a linear transformation; the kernel (null space) is the set of domain vectors mapped to zero, and the image (column space) is the set of all vectors in the codomain reachable by the transformation.
**Line Equation (3D)**: A parametric or vector-form equation describing the locus of points along a straight line in three-dimensional space, defined by an anchor point and a direction vector.
**Linear Combination**: An expression constructed from a set of vectors by multiplying each by a constant and adding the results.
**Linear Independence**: A property of a set of vectors stating that no vector in the set can be expressed as a linear combination of the others; equivalently, the only solution to their zero-sum equation is the trivial one.
**Linear Span**: The complete set of all vectors that can be produced as linear combinations of a given set of vectors; the smallest subspace containing that set.
**Linear System**: A finite collection of linear equations in shared unknown variables, equivalently the matrix equation Ax = b for a coefficient matrix A, an unknown vector x, and a constant vector b; the solution set is the intersection of hyperplanes defined by the equations.
**Linear Transformation**: A mapping between two vector spaces that preserves vector addition and scalar multiplication; equivalently, a function satisfying the principle of superposition.
**Linearized State-Space (Stable)**: System dx/dt = A·x where every eigenvalue of A has non-positive real part. Negative real eigenvalues give exponential decay; pure imaginary eigenvalues give bounded oscillation. Time constant τ = 1/|λ| for the dominant stable eigenvalue.
**Linearized State-Space (Unstable)**: System dx/dt = A·x where A has at least one eigenvalue with positive real part. Solution x(t) = e^(At)·x₀ exhibits exponential divergence along the unstable eigenvector. Time constant τ = 1/λ for the dominant positive eigenvalue.
**Matrix**: A rectangular array of numerical or symbolic entries organized into rows and columns; a matrix with equal row and column counts is called square. The set of m-by-n matrices forms a vector space, and matrices represent linear transformations between finite-dimensional vector spaces.
**Matrix Diagonalization**: The decomposition of a square matrix as P D P inverse, where D is diagonal with the eigenvalues on its diagonal and P has the corresponding linearly independent eigenvectors as columns; possible if and only if the matrix admits a basis of eigenvectors.
**Matrix Inverse**: The unique square matrix A^(-1) such that A·A^(-1) = A^(-1)·A = I; exists if and only if A is square with non-zero determinant, equivalently if A represents a bijective linear transformation.
**Matrix Multiplication**: A non-commutative operation combining two matrices of compatible dimensions, where each entry of the product is the dot product of a row of the first matrix and a column of the second.
**Matrix Transpose**: An operation that switches the rows and columns of a matrix by reflecting it across its main diagonal; reverses the order of products ((AB)^T = B^T A^T) and is involutive.
**N-Dimensional Angle**: The angle between two vectors in n-dimensional space, computed via the inverse cosine of the ratio of their dot product to the product of their magnitudes; well-defined because of the Cauchy-Schwarz inequality.
**N-Dimensional Space**: The generalization of coordinate geometry to an arbitrary finite number of dimensions, denoted R^n; an inner-product space when equipped with the dot product.
**Orthogonal Complement**: For a subspace V of a vector space W, the set of all vectors in W that are orthogonal to every vector in V; itself a subspace whose dimension sums with V's to give W's dimension.
**Orthogonal Vectors**: Two vectors whose dot product is zero, geometrically corresponding to a 90-degree angle of separation.
**Orthonormality**: A property of a set of vectors that are mutually orthogonal and individually normalized to unit magnitude.
**Pivot**: The first non-zero entry in a row of a matrix in row-echelon form.
**Plane Equation (3D)**: A linear equation in three variables describing the locus of points in a plane, typically expressed via a normal vector and a point.
**Rank-Nullity Theorem**: The theorem that for any linear transformation on a finite-dimensional domain, the dimension of the domain equals the sum of the rank (dimension of the image) and the nullity (dimension of the kernel).
**Row-Echelon Form**: A matrix state achieved through row operations where each leading entry is to the right of the leading entry in the row above it.
**Scalar Multiplication**: The operation of multiplying every component of a vector (or every entry of a matrix) by a scalar, producing a stretched, compressed, or reflected version of the original.
**Scalar Projection**: The signed scalar length of the orthogonal shadow of one vector cast onto another, computed via the dot product divided by the magnitude of the target vector.
**Singular**: A square matrix that lacks an inverse, occurring specifically when its determinant is zero.
**Solution Set of a Linear System**: The complete collection of variable assignments that satisfy every equation in a linear system; for a consistent system, this set is either a single point or an affine subspace parameterised by free variables.
**Span**: The complete set of all possible linear combinations that can be formed from a given set of vectors.
**Unit Vector**: A vector of magnitude exactly one, typically obtained by dividing a non-zero vector by its own magnitude; encodes pure direction without scale.
**Vector**: An ordered tuple of real numbers representing a quantity with both magnitude and direction; in two-dimensional space encoded as (x, y), in three-dimensional space as (x, y, z), and generalised to n components in higher dimensions.
**Vector Addition**: The component-wise sum of two vectors of equal dimension, geometrically equivalent to the head-to-tail concatenation of their directed segments.
**Vector Magnitude**: The non-negative scalar length of a vector, computed as the square root of the dot product of the vector with itself; equivalently the Euclidean norm or L2 norm.
**Vector Projection**: The component of one vector lying along the direction of another, computed by scaling the unit vector of the target by the scalar projection.
**Vector Space**: An algebraic structure consisting of a set with a vector-addition operation and a scalar-multiplication operation satisfying the eight vector-space axioms (four governing addition: closure, associativity, commutativity, identity, inverse; four governing scalar multiplication: closure, two distributivity laws, compatibility with field multiplication, and the unit-scalar identity); the abstract setting in which all linear-algebra reasoning takes place.
**Vector Subspace**: A subset of a vector space that is itself a vector space under the inherited operations; equivalently, a subset closed under vector addition and scalar multiplication that contains the zero vector.
