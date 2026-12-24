# What the analysis computes

How simulated energy deposits become a background spectrum. To compile and run the program, see
the [analyzer guide](../analysis/common_c++/README.md). Internal and external campaigns are counted in
the same way.

The result is the rate of **electron-like groups** in the gas, in counts per year and in counts per keV
per year, after four cuts applied one after the other.

## Groups

Geant4 gives many small steps. The simulation joins them into **groups**, following the
method of Samuele's thesis:

- Only steps of electrons, positrons and alpha particles in the drift gas are used.
- Consecutive steps of one event stay in the same group while the process that created the particle
  and the last nucleus stay the same. Steps of ionization electrons also continue the current
  group; after the first of them, only ionization steps do. Any other step starts a new group.
- A group never continues into the next event.
- For each gas volume it touches, a group stores the total energy, and the position and time of its
  **first** step.

The spectra use groups labelled e− or e+. An alpha with its ionization electrons stays an alpha group, which is
stored but not plotted. The energy
is the sum over the gas volumes of the group.

A group is **not** a track, an interaction or a decay. One decay often gives several groups, so the rates are
**groups per year, not decays or gammas per year**. The stored nucleus is the last one that Geant4
followed, which need not be the parent.

## Cuts

| # | Name in the files | A group passes if |
|---|---|---|
| 1 | `no_cut` | always |
| 2 | `fiducial_20mm` | its first position is at least 20 mm inside its gas volume, in X, Y and Z |
| 3 | `fiducial_20mm_single_volume` | also, it leaves energy in exactly one gas volume |
| 4 | `fiducial_20mm_single_volume_prompt_single_site` | also, no other e−/e+ group of the same event is near in time and far in space: within **1 ns** and more than **10 mm** away |

- Cuts 1 and 2 are those of the thesis (Figures 7.5 and 7.6). Cuts 3 and 4 are ours.
- For cut 2 only the first position in the first gas volume counts. Exactly 20 mm passes.
- For cut 4 the other group may be anywhere in the gas, inside or outside the fiducial volume. Exactly
  10 mm passes. Different events are never compared.
- 1 ns is the default. **Our production results use 10,000 ns** (`--coincidence-ns 10000`), for internal and external:
  use the same value to compare with them.
- Cut 4 removes events like a gamma that scatters twice, but it does not prove a Compton scatter.

**Limits of cuts 3 and 4.** 1 ns and 10 mm are assumptions for a feasibility study, not the
resolution of the detector. In U238 and Th232 chains cut 4 [rejects about 1% too much](KNOWN_ISSUES.md#times-in-the-u238-and-th232-chains).
Coincidences between independent decays are neglected, because we expect a low rate. Two separate deposits that end up in the same group and the same gas volume
cannot be told apart. A real electron from a solar neutrino may also cross two volumes, so both
cuts must be tested on the signal too.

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
| Gas C14, Gas Rn222 | Gas, only with `--gas-bkg yes` |

An external campaign has one category, `External gamma` or `External neutron`.

## Not included

Energy resolution, quenching, diffusion, light collection, trigger, reconstruction and efficiency. The energy is the
one deposited in the gas. Nuclear recoils do not enter the groups at all.

The program compares nothing with the published tables of the thesis, and those tables have open
questions of their own ([known issues](KNOWN_ISSUES.md#comparison-with-the-thesis)).
