# Nanoelectronics Lexicon

**Drain-Induced Barrier Lowering (DIBL)**: Short-channel effect in which V_DS reduces effective V_T. Typical 80-150 mV/V in planar 28nm bulk; 30-50 mV/V in 16nm FinFET. Sets the floor on minimum channel length for a given V_T-variability budget.
**FinFET Structure**: 3D MOSFET topology with vertical silicon fin and three-sided gate wrap. Suppresses short-channel effects (DIBL, V_T roll-off, S degradation) that dominate planar bulk MOSFETs at sub-22nm. Adopted commercially at 22nm (Intel, 2012); standard for modern FPGA processes (16nm and below).
**Gate Oxide Tunneling**: Direct quantum tunneling current through ultra-thin gate dielectric. I_leak ∝ e^(−2κt_ox); 1.5nm SiO₂ leaks ~10² A/cm². Dominant standby leakage in sub-22nm CMOS; mitigated by switching to high-k dielectrics (HfO₂).
**MOSFET Threshold Voltage (V_T)**: Gate-source voltage at which the channel inverts and conduction begins. Modern processes 0.3-0.5 V. Random-dopant fluctuation produces σ(V_T) ~ 30-50 mV at 16nm FinFET — directly couples to flip-flop latch imbalance and metastability bias.
**Near-Threshold Computing (NTC)**: Deliberate operation at V_DD ≈ V_T + 0.05-0.15 V. Trades 4-10× energy savings for 10-50× speed loss. Degrades transconductance and stretches metastability resolution time τ proportionally.
**Subthreshold Operation**: V_GS < V_T regime with exponential I_D vs V_GS. Subthreshold slope S ≥ 60 mV/decade at 300 K (Boltzmann limit); modern bulk CMOS S ≈ 80-100, FinFET S ≈ 65-75.
**Transconductance (g_m)**: Small-signal gain g_m = ∂I_D/∂V_GS. Sets the gain-bandwidth product of every amplification stage and of every flip-flop's regenerative latch loop. g_m collapse near threshold is the device-physics root of NTC's speed penalty.
