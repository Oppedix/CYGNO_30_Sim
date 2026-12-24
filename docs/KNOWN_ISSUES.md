# Known issues and open assumptions

What does not work, and which assumptions a result depends on.

> **Design assumption: ALL copper parts (vessel, lens barrels, cathodes, GEM skins, field-cage strips) are radiopure electroformed copper (EFCu), 0.131 uBq/kg U238 and 0.034 uBq/kg Th232, from thesis Table 7.1; this is not an assay of CYGNO parts, and K40 and cosmogenic activation (e.g. Co60) are not included.**

## Radioactive decay stops on macOS (PART122)

On the Macs we tried (Apple Silicon), Geant4 stops with the fatal error **PART122** when it simulates the U238, Th232,
Bi212 or Rn222 chain: it registers the same nucleus twice. The two U238 preflight tests pass only because they are very short.

- Seen with Geant4 11.3.1 and 11.4.2, also in a serial build, and in the unmodified Geant4 example without our
  geometry. So it is not caused by our code.
- **Consequence**: the preflight fails and no internal campaign can start on a Mac. K40 jobs, C14 and external gammas work.
- **What to do**: run on Linux. The four chains passed on Ubuntu 22.04 with GCC 11.4 and serial Geant4 11.3.1. Other
  Linux machines are not tested.
- Do not work around it by changing the decay data or by using the ROOT file of a stopped job.

To reproduce it, run `validation/macros/known_bi212_failure.mac`, or `validation/external_decay_probe.cc` without our geometry.
The [dated evidence](history/study-results/finalization.json) is in the history.

## Neutron capture in copper stops on macOS

An external neutron run with the copper box stopped with the same error, in the decay of a nucleus made by capture in copper.
Try a small neutron campaign on the production machine first.

## Times in the U238 and Th232 chains

Geant4 adds the times of all decays of a chain, and the first one takes billions of years. At about 10²⁶ ns a stored
time can only change in steps of **seconds to minutes** (2 to 70 s in a test with U238). Two consequences:

- [Cut 3](ANALYSIS.md#cuts) compares times. Two different decays of one chain that are seconds apart can get the
  same time, and are then rejected as if they were simultaneous. This happened in 2 of 23 simulated Th234 → Pa234 pairs.
- Fast pairs like Bi214 → Po214 (0.2 ms) always look simultaneous.

So the rate after cut 3 is slightly too low for U238 and Th232: **about 1%** for U238 in the field-cage support
and in the cathode (0.9 ± 0.2% and 1.2 ± 0.6%, Th234 → Pa234 → U234 in v4, with the old grouping). The other close pairs (Pb214 → Bi214,
Pb212 → Bi212 → Tl208) are estimated, not simulated, to add less than that. This is far below the uncertainty of the
activities, so we leave it. A wider time window does not change it. Cuts 1 and 2 do not use times. K40, C14, Rn222 and
external runs are not affected.

## Assumptions on the materials

- **Copper.** Purity as stated above, for about 10.3 t. If only one part is not electroformed, its background changes completely.
- **Lens barrel.** That it is copper is [our assumption](GEOMETRY.md#lens).
- **Lenses and windows.** The two [scenarios](SOURCES.md#scenarios) use samples from the literature. In `measured`, several
  values are upper limits. In `optimistic`, polycarbonate has the PMMA values, because we found no assay of a pure one.
- **GEM cores.** SNO acrylic limits; K40 is missing because it was not reported.
- **No surface contamination**, and no isotopes made by cosmic rays.
- **Gas.** C14 and Rn222 are [assumed](GAS_BACKGROUNDS.md), and the radon outside the drift volumes is not simulated.

## Assumptions on the geometry

- The eight plastic lens elements and the barrel were read from a drawing, not from manufacturing data.
- The GEMs have no holes. The cathode thickness (60 µm), the 5 mm vessel wall and the cross section of the
  field cage have no mechanical drawing behind them. The thesis text says 10 mm for the vessel.
- The thesis text gives 18.0 mm for one side of the sensor; we use 18.8 mm.
- Camera electronics, cables, supports and the flange of L12 are missing.
- The [water tank and the copper box](../external/docs/PHYSICS.md#shields) are ideal shapes without walls or openings.

## Assumptions in the external source

The gamma spectrum is older than the flux, the position in the hall is not confirmed, and the neutron flux may be wrong by a
factor 4: see [physics](../external/docs/PHYSICS.md).

## Limits of the analysis

- Groups are [electrons, not decays](ANALYSIS.md#groups). Neutron recoils are not counted.
- The errors contain only the statistics of the simulation.
- The 1 ns and 10 mm of [cut 3](ANALYSIS.md#cuts) are assumptions.

## Comparison with the thesis

We cannot reproduce the published numbers exactly, and never tune our rates to them:

- We count [one group per electron](ANALYSIS.md#difference-from-the-thesis). The rule of the thesis splits some tracks, which makes its
  fiducial rates too high.
- The input files and the code version behind Figure 7.5 are not known.
- In the published Table 7.2, the rate without cuts for 10–400 keV is larger than the rate above 10 keV, which is impossible.
- The detector and the activities have changed since then.

## Pictures

The Geant4 viewer cannot draw the lenses with 40, 48, 60 or 72 `lineSegmentsPerCircle`; use 24 (the default) or 36. Only the
drawing is affected.
