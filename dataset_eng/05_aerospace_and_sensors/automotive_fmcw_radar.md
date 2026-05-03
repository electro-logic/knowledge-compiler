# Automotive FMCW Radar Systems

Automotive radar has become the primary sensing modality for adaptive cruise control, automatic emergency braking, and blind-spot detection. At 77 GHz, millimeter-wave FMCW radar delivers centimeter-scale range resolution unaffected by lighting, weather, or dust — properties that cameras and LiDAR cannot match simultaneously. The performance of an automotive radar system depends strictly on waveform design, DSP processing chain, and antenna array geometry, each of which introduces distinct failure modes when not properly specified.

## FMCW Waveform and Range-Velocity Estimation

Frequency-Modulated Continuous Wave (FMCW) radar transmits a chirp: a linear frequency sweep from f_start to f_start + B over chirp duration T_chirp. When the transmitted signal reflects from a target at range R and returns with time delay τ = 2R/c, the receiver mixes the delayed return with the current transmit signal. The resulting IF (intermediate frequency) beat signal has frequency:

    f_b = 2R × S / c

where S = B / T_chirp is the chirp slope in Hz/s. This equation reveals that range maps linearly to beat frequency, enabling range measurement through spectral analysis. Range resolution is set exclusively by bandwidth:

    ΔR = c / (2B)

At 77 GHz with B = 4 GHz, ΔR = 3.75 cm. A wider bandwidth yields finer range resolution but requires faster ADC sampling and more processing bandwidth.

A moving target at radial velocity v introduces a Doppler frequency shift on the beat tone:

    f_d = 2v / λ

where λ = c / f_c is the carrier wavelength. At 77 GHz, λ ≈ 3.9 mm, so a pedestrian moving at 1.5 m/s produces f_d ≈ 769 Hz. **Range-Doppler Coupling** occurs because a moving target's Doppler shift adds directly to the beat frequency in a single chirp, shifting the apparent range by:

    Δr = v × T_chirp / 2

For a chirp of T_chirp = 100 µs and v = 30 m/s, the apparent range error is 1.5 mm — negligible for most targets. However, for very fast targets or long chirp durations (T_chirp > 500 µs), the coupling exceeds ΔR and causes mis-ranging. The fix is to use shorter chirps (reducing T_chirp) and measure velocity from the phase progression across multiple chirps rather than from a single chirp's beat frequency.

## MIMO Virtual Aperture

Angular resolution is the fundamental limitation of compact automotive radar. Physical aperture with N_RX receive elements spaced at d = λ/2 achieves angular resolution:

    θ_res ≈ λ / (N_RX × d)

A single-chip radar with N_RX = 4 antennas achieves θ_res ≈ 30°, insufficient for precise lane-change detection or pedestrian localization. **MIMO Virtual Array** solves this by adding N_TX transmit antennas operating in Time-Division Multiplexing (TDM-MIMO). N_TX transmitters activate sequentially, each illuminating the scene; N_RX receivers capture each transmission. The resulting N_V = N_TX × N_RX = 12 virtual receive elements effectively form a 12-element array that achieves:

    θ_res = λ / (N_V × d) ≈ 15°

for standard λ/2 element spacing. MIMO virtual array trades processing complexity for angular resolution without increasing chip area. It depends strictly on target position remaining stationary across the TDM switching period; a fast-moving target decorrelates between TX slots and prevents coherent aperture synthesis.

**Ghost Target Interference** occurs in MIMO processing when two real targets at different range-Doppler cells but similar azimuth angles produce aliased virtual-array responses that appear as a spurious target at a false azimuth. The symptom is a third detected target that does not correspond to any physical object. OS-CFAR (Ordered Statistic CFAR) detection does not inherently suppress ghost targets because the ghost appears as a genuine peak in the 2D FFT output. Ghost suppression requires spatial MIMO disambiguation algorithms or increasing angular FFT resolution through zero-padding and peak-consistency checking across frames.

## 2D FFT Processing Chain

The full radar processing pipeline is the **2D FFT Range-Doppler Processing** chain, which solves the problem of separating range and velocity for multiple simultaneous targets. Processing proceeds in two stages. First, a range FFT is applied to each chirp along the fast-time dimension (ADC samples within one chirp). This converts the IF time-domain samples to range bins, with each bin corresponding to a specific beat frequency f_b and therefore a specific range R. Second, a Doppler FFT is applied across multiple chirps along the slow-time dimension (corresponding samples from successive chirps in the frame). Phase accumulation of the beat tone from chirp to chirp encodes Doppler shift, converting slow-time samples to velocity bins.

The result is a 2D Range-Doppler map with axes [range bin, velocity bin] and complex-valued amplitude in each cell. Velocity resolution is:

    Δv = λ / (2 × N_chirp × T_chirp)

With N_chirp = 128 chirps and T_chirp = 60 µs, the velocity resolution at 77 GHz is approximately 0.25 m/s. After 2D FFT, **CFAR Target Detection on Range-Doppler Map** identifies target peaks above a locally adaptive threshold, solving the problem of detecting targets in spatially non-stationary clutter and noise. CA-CFAR (Cell-Averaging CFAR) estimates the noise level by averaging guard-cell-excluded surrounding cells and sets the threshold at a constant factor above the estimate. However, CA-CFAR degrades when multiple targets appear in the same range row because target energy from adjacent cells inflates the noise estimate, suppressing weaker targets. OS-CFAR (Ordered Statistic CFAR) fixes this by sorting the surrounding cells and using the k-th ordered value as the noise estimate, which is more robust to multiple targets than CA-CFAR. OS-CFAR trades higher computational cost for improved detection consistency in dense-target scenarios.

**Angle-FFT with Spatial Oversampling** solves the poor angular resolution of small physical arrays by computing an FFT across the virtual array elements with a DFT size larger than the element count. Zero-padding to 64 points from 12 virtual elements interpolates the beam pattern and reduces the angle-estimation error from approximately ±7.5° to ±1° through peak interpolation, without actually improving the Rayleigh resolution limit.

## Interference and Ghost Targets

**Mutual Radar Interference** occurs when two vehicles' FMCW radars sweep the same frequency band simultaneously. If both radars use the same chirp slope S but different starting frequencies or timing, the interfering radar's chirp beats against the victim radar's chirp at a time-varying frequency. The result in the range-FFT is a structured interference pattern that appears as a high-amplitude, fast-frequency-modulated tone — generating a floor of false targets spread across multiple range bins. CA-CFAR is especially vulnerable because mutual interference raises the global noise floor, increasing false alarm rate or suppressing real targets.

Mutual interference fixes include randomizing chirp timing (random start-of-frame delay 0–2 ms), using OFDM radar waveforms (each chirp subcarrier is orthogonal), or applying interference detection by identifying chirps with abnormally high energy variance before the range FFT and zeroing those chirps. Zeroing corrupted chirps trades reduced Doppler coherence — because fewer chirps contribute to the slow-time FFT — for improved range FFT cleanliness.

**Radar Blockage** occurs when ice, mud, or a radome coating attenuates the transmitted power to the point where maximum detection range drops below the system safety requirement. At 77 GHz, wet foam or ice layers 2–5 mm thick can cause 6–15 dB of insertion loss, reducing maximum range by 50–75%. Blockage detection is implemented by monitoring the received power level during self-test: a dedicated corner-reflector target at known range and cross-section provides a reference; if received power drops more than 6 dB below calibration, the system declares blockage and alerts the ADAS controller to reduce confidence in radar detections. Radar blockage depends strictly on radome material selection — foamed polyurethane with low dielectric loss (ε_r ≈ 1.1) and low loss tangent (tan δ < 0.002) at 77 GHz prevents loss accumulation compared to structural thermoplastics used for styling.
