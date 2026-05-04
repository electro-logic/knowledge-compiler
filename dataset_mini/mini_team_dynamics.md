# Team Dynamics in CDC-Heavy Designs

## Communication Fragmentation Across Clock Domains

When two engineering teams own logic on opposite sides of a Clock Domain
Crossing, they often communicate the CDC interface only through the SDC
constraint file rather than through synchronous design review. This pattern
is documented in post-mortems of large SoC integrations: when ownership of
the source clock and destination clock sit in different teams, missed CDC
constraints become significantly more likely than within a single-team
design. The mechanism is not technical — it is organizational. Each team
assumes the other has applied the synchronizer and the constraint, and the
gap is invisible until silicon validation.

This is an instance of Conway's Law applied to timing closure: the structure
of the design's clock domains tends to mirror the team boundaries that
created it, and the *interface* between clock domains becomes the *interface*
between teams. Conway's Law team-boundary fragmentation influences ASIC
manual CDC constraint methodology by increasing the rate of missed
constraints in proportion to the number of team boundaries crossed.

## Estimation Bias in Verification Scope

Engineers consistently underestimate the effort required to verify CDC
paths. The bias is well-documented: a CDC path looks like one line of
code (a synchronizer instantiation) and three lines of constraint, but
verifying that no functional bug, no glitch, and no metastability path
exists requires structural analysis, simulation, and (for safety-critical
designs) formal verification. The mismatch between perceived simplicity and
actual verification effort produces schedule slippage in CDC-heavy designs.

Estimation bias in verification scope influences ASIC manual CDC constraint
methodology by causing under-allocated verification resources, which
increases the probability of missed constraints reaching silicon.