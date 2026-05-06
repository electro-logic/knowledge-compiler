---
node_id: 201
name: Conway Law Team Fragmentation
node_type: concept
pillar: 04_social_sciences
layer: architecture
domain: organizational
functional_role: organizational
aliases:
  - Conway's Law
  - team boundary CDC failure
  - Conway fragmentation
  - organizational CDC failure
sources:
  - type: secondary
    citation: "Conway, M.E. (1968) How Do Committees Invent? Datamation 14(5):28-31."
  - type: secondary
    citation: "Forsgren, N., Humble, J., and Kim, G. (2018) Accelerate: The Science of Lean Software and DevOps. IT Revolution Press. Chapter 4: Technical Practices."
schema_version: "7.0"
relations:
  - target_node_id: 130
    relation: increases
    confidence: 0.82
    reasoning: "When two engineering teams own logic on opposite sides of a Clock Domain Crossing, organizational communication gaps — Conway's Law applied to timing closure — increase the probability of multi-bit CDC data corruption through missed CDC constraints. Each team assumes the other has applied the synchronizer; the gap is invisible until silicon validation."
    context_scope: ASIC Design Teams with Multiple Clock Domains
    causality_type: soft
  - target_node_id: 104
    relation: increases
    confidence: 0.78
    reasoning: "Team fragmentation across CDC boundaries increases the rate of missed CDC constraints in ASIC designs. Clock domain crossings that span team ownership boundaries are statistically more likely to have missing SDC constraints than within-team crossings."
    context_scope: Multi-Team ASIC Design
    causality_type: soft
---

# Conway Law Team Fragmentation

Conway's Law (1968) states that organizations which design systems are constrained to produce designs that mirror the communication structures of those organizations. Applied to hardware design, this principle predicts that clock domain boundaries in a complex SoC tend to align with team ownership boundaries — and that the interfaces between clock domains become the interfaces between teams.

The mechanism by which this fragmentation increases missed CDC constraints is organizational, not technical. When the source clock domain is owned by Team A and the destination clock domain is owned by Team B, the CDC interface is communicated through specification documents, SDC constraint files, and design review meetings rather than through direct code ownership. Each team may reasonably assume the other has correctly annotated the synchronizer and its associated timing constraints. The gap is invisible until CDC simulation or — in ASIC designs — silicon validation reveals the missing constraint.

Post-mortems of large SoC integration failures consistently document this pattern: missed CDC constraints between team-boundary clock domain crossings. The probability of a missed constraint increases in proportion to the number of team boundaries crossed by a given CDC path. This is not a property of any individual engineer's skill; it is a systemic property of the communication structure.

The mechanism is specifically acute in ASIC designs because ASIC CDC methodology requires manual SDC constraint annotation for every crossing. FPGA automated synchronizer insertion provides a partial organizational buffer — the tool can detect synchronizer pairs even when no human explicitly annotated them — but ASIC designs carry the full organizational risk.

Team boundaries at CDC interfaces are an early warning indicator of missed CDC constraints. Design reviews that audit CDC path ownership gaps are a documented mitigation in SoC post-mortem literature.
