# What the analysis computes

How simulated energy deposits become a background spectrum. To compile and run the program, see
the [analyzer guide](../analysis/common_c++/README.md). Internal and external campaigns are counted in
the same way.

The result is the rate of **electron-like groups** in the gas, in counts per year and in counts per keV
per year, after three cuts applied one after the other.

## Groups

Geant4 gives many small steps. The simulation joins them into **groups**: **one group per electron**.

- A group is one electron that comes from a decay, a Compton scatter or an absorbed photon, plus **all the electrons it knocks
  out** of the gas, directly or through other electrons. An alpha with the electrons it knocks out is a group too.
- A photon that is absorbed elsewhere starts a group of its own. A gamma that scatters twice gives two groups.
- Electrons made together at the same point, like a photoelectron and its Auger electrons, are one group.
- If the parent never entered the gas, the electrons it knocked into the gas are one group.
- Only steps in the drift gas are used, and a group never continues into the next event.
- For each gas volume it touches, a group stores the total energy, the position and time of its **first** step, and the
  **box** around all its steps (smallest and largest X, Y and Z).

The spectra use groups labelled e− or e+. Alpha groups are stored but not plotted. The energy
is the sum over the gas volumes of the group.

A group is **not** a decay. One decay often gives several groups, so the rates are
**groups per year, not decays or gammas per year**. The stored nucleus is the last one that Geant4
followed, which need not be the parent.

### Difference from the thesis

Samuele's thesis, and this code until 24 December 2026, used another rule. A knocked-out electron was counted in the group
that came **just before it in the file**, not in the group of the electron that knocked it out. The two differ when a photon
is absorbed in between:

| Order in the file | What happens | Thesis | Now |
|---|---|---|---|
| 1 | an electron leaves the wall | group 1 | group 1 |
| 2 | it knocks out some electrons | group 1 | group 1 |
| 3 | a photon it emitted is absorbed in the gas and frees an electron | group 2 | group 2 |
| 4 | more electrons knocked out by the **first** electron | **group 2** | **group 1** |

So the thesis rule split about 4% of the electron tracks in two. The second piece of a track that starts at the wall often seems to start inside
the gas, and then passes the fiducial cut. In a test with v5, 10–400 keV, the same simulated decays gave:

| Source | After the fiducial cut: thesis | now | After all cuts: thesis | now |
|---|---:|---:|---:|---:|
| K40, cathodes | 240 | 19 | 6 | 6 |
| Bi210 (U238 chain), cathodes | 197 | 12 | 2 | 2 |
| Tl208 (Th232 chain), cathodes | 399 | 209 | 45 | 45 |
| Tl208, field-cage supports | 391 | 212 | 48 | 50 |
| Tl208, silica lenses | 485 | 462 | 422 | 428 |

- The present numbers agree with a reference that uses only positions and joins all deposits closer than 10 mm.
- **Fiducial rates made with the thesis rule are too high** for sources near the gas. Figure 7.6 of the thesis
  was made with that rule. The rates after all cuts are almost the same, because the coincidence cut removes the pieces.
- Old files store only the sum of each group, so they cannot be corrected. The analyzer refuses them; commit `dfa2d6f` still
  analyses them with the old rule.

## Cuts

| # | Name in the files | A group passes if |
|---|---|---|
| 1 | `no_cut` | always |
| 2 | `fiducial_20mm` | its first position is at least 20 mm inside its gas volume, in X, Y and Z |
| 3 | `fiducial_20mm_prompt_single_site` | also, no other e−/e+ group of the same event is near in time and far in space: within **1 ns**, and starting more than **10 mm** from the whole track |

- Cuts 1 and 2 are those of the thesis (Figures 7.5 and 7.6). Cut 3, the coincidence cut, is ours.
- For cut 2 only the first position in the first gas volume counts. Exactly 20 mm passes.
- For cut 3 the other group may be anywhere in the gas, inside or outside the fiducial volume. Exactly
  10 mm passes. Different events are never compared.
- The distance goes from the start of the other group to the box around the track. A group that touches several gas volumes has
  one box in each, and the other group must be more than 10 mm from all of them.
- 1 ns is the default. **Our production results use 10,000 ns** (`--coincidence-ns 10000`), for internal and external:
  use the same value to compare with them.
- Cut 3 removes events like a gamma that scatters twice, but it does not prove a Compton scatter.
- Until 24 December 2026 there was one more cut: the group had to stay in a single gas volume. It was removed because its
  signal loss depends strongly on the energy: nothing up to 100 keV, 12% at 300 keV, 52% at 600 keV. Final rates made with
  it cannot be compared with the present ones.

**Limits of cut 3.** 1 ns and 10 mm are assumptions for a feasibility study, not the
resolution of the detector. A second deposit inside the box of a long track counts as next to it. In U238 and Th232 chains the cut [rejects about 1% too much](KNOWN_ISSUES.md#times-in-the-u238-and-th232-chains).
Coincidences between independent decays are neglected, because we expect a low rate. An electron that crosses two modules counts as one group: this assumes that the
reconstruction joins its two tracks, otherwise the real cut would reject it.

### Signal loss

Cut 2 keeps 80.4% of the gas. The loss to cut 3 was measured with single electrons released uniformly in the v5 gas (26,000 per
energy, 26 directions, 10,000 ns), as a share of those that pass cut 2:

| Electron energy (keV) | 25 | 50 | 100 | 200 | 300 | 400 | 600 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Lost to cut 3 | 0.1% | 0.1% | 0.3% | 0.3% | 0.3% | 0.3% | 0.4% |

With the distance measured from the start of the track, as before 24 December 2026, the loss was about 4% from 100 keV up:
the electrons emit X-rays that are absorbed next to the track, but far from its start.

## Energy windows and histograms

Counts are kept exactly, before any binning, in these windows:

| Name | Energy E |
|---|---|
| `all` | everything |
| `gt10` | E > 10 keV |
| `gt10_le400` | 10 < E ≤ 400 keV |
| `in_range` | 0 ≤ E < 2000 keV |
| `underflow`, `overflow` | E < 0, E ≥ 2000 keV |

The histograms have 900 bins from 0 to 2000 keV. For a rate in one of these windows, read the
window; do not sum the bins.

## From counts to a rate

- **Internal**: counts × activity × quantity × 31,536,000 / simulated decays, for each contribution
  ([details](SOURCES.md#normalization)). The lens and window activities come from a
  [scenario](SOURCES.md#scenarios).
- **External**: counts × (particles per second on the sphere) × 31,536,000 / simulated particles
  ([details](../external/docs/PHYSICS.md#source-sphere-and-exposure-time)).

Contributions are summed after scaling. They have different scales, so sum rates, not counts, and compute
efficiencies from rates. The error of a rate is √counts × scale. It does **not** include the
uncertainties of activities, flux or geometry, and it treats groups of one decay as independent,
which they are not. With zero counts the
program gives 0 ± 0: this is not a limit, the sample is only too small.

## Categories in the plots

| Category | Components |
|---|---|
| Camera Lenses | LensSilica, LensPMMA, LensPC |
| Vessel | Vessel |
| Camera Sensors | Sensors |
| Cathodes | Cathode |
| Resistors | Resistors |
| GEMs | GEMsPolyimide (the PMMA cores), GEMsCopper |
| Field Cage | RingSupports, RingStrips |
| Windows | Windows |
| Lens Barrels | LensBarrel |
| Gas C14, Gas Rn222 | Gas, only in the result `with-gas` of a [campaign with gas](GAS_BACKGROUNDS.md) |

An external campaign has one category, `External gamma` or `External neutron`.

## Not included

Energy resolution, quenching, diffusion, light collection, trigger, reconstruction and efficiency. The energy is the
one deposited in the gas. Nuclear recoils do not enter the groups at all.

The program compares nothing with the published tables of the thesis, and those tables have open
questions of their own ([known issues](KNOWN_ISSUES.md#comparison-with-the-thesis)).
