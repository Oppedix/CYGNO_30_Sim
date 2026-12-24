# Source generation and decay policy

The default internal identity is `cygno-optics-v5 / uniform-volume-v1`.
Both modes share the same construction; external has a
[separate environmental source contract](../external/docs/PHYSICS.md).
v5 `/detector/RadElement` families: `Cathode`, `GEMsPolyimide`, `GEMsCopper`,
`RingSupports`, `RingStrips`, `Resistors`, `Vessel`, `LensBarrel`, `LensSilica`, `LensPMMA`,
`LensPC`, `Windows`, `Sensors`, plus optional `Gas`.
v4 families: `Cathode`, `GEMsPolyimide`, `GEMsCopper`,
`RingSupports`, `RingStrips`, `Resistors`, `Vessel`, `Lens`, `Sensors`, plus optional `Gas` for C14/Rn222.
The cathode is one solid copper slab; no cathode core/skin source exists in v4 or v5.
The stable `GEMsPolyimide` identifier denotes the retained 50 µm PMMA core.

`RadioactiveSourceSampler::Sample()` chooses a physical placement uniformly from
its family, then samples its material volume uniformly. Every placement in a
family has identical solid/material, verified by tests; one common vessel is a
singleton. GEM copper skins remain independently selectable.

- Boxes: independent uniform X/Y/Z.
- Cylinders: uniform phi, radius `sqrt(r0²+(r1²-r0²)*U)`, uniform Z.
- Rectangular shells/frames: subtract the clipped, displaced inner box bounds;
  peel non-overlapping axis slabs and select one proportional to volume. No
  inefficient thin-shell bounding-box rejection.

v5 adds three cases. A lens family contains different elements, so the element is
chosen in proportion to its volume, and the point is drawn in its bounding
cylinder until it falls inside the lens. The barrel uses the same rejection. The
vessel is a copper box that contains the gas, so points in the gas or in a port are
rejected. All give uniform density in the material, checked by `optics_checks`.

Points use Geant4's physical OBJECT rotation and translation. Current parts are
direct World daughters. `SampleLocal()` asserts containment in debug builds;
validation explicitly checks containment in Release, analytic moments and ranges,
including the asymmetric strip frame and a rotated vessel. No production
surface/depth sampling remains. CLHEP owns all source draws, so no Geant4 surface
RNG seed API is needed on 11.3. `source_checks` replays 90 same-event vertices
across nine families and tests 20000 placed points/family/profile;
`uniform_volume` tests 100000 local points/family and 10000 rotated samples.

`PrimaryGeneratorAction::GeneratePrimaries()` samples immediately before that
event's vertex. `/isotope/AtomicNumber` and `/isotope/MassNumber` select a neutral,
zero-energy ground-state ion on the next event, including later runs. Default is
U238; `/gun/particle` remains usable until an isotope update. Multi-worker
scheduling can change source histories; archive seeds, build/data and metadata.

## Assays and normalization

The [v5 matrix](../config/study/cygno-radioassay-v5.json) has 33 material contributions,
12 of them without an activity until the analysis reads a
[scenario file](STUDY_SOURCES.md#v5-activity-scenarios).
The [v4 matrix](../config/study/cygno-radioassay-v4.json) has 22 material contributions by default. `--gas-bkg yes` appends two
gas contributions using `GasVolume` placements and total sensitive-gas mass.
See [gas provenance](GAS_BACKGROUNDS.md) for C14 conversion, Rn short-chain
termination before Pb210, assumptions and limitations.
EFCu U/Th applies to the entire `Cathode` and `Vessel` masses; SNO acrylic U/Th upper limits apply only to
GEM cores; unreported K is optimistically assumed zero and its job is omitted. Lenses use exact Bq/piece values from
`nEXO-1805.11142v2-table6.1-Heraeus-quartz`: 1 kg is ONE physical lens (mass source: “Lens mass  measured from cygno team”), converted
once; normalize by actual placements without changing lens transport.
[STUDY_SOURCES.md](STUDY_SOURCES.md) specifies activities and assumptions.

## Retained decay physics

Physics remains `QGSP_BIC_EMZ + G4RadioactiveDecayPhysics`. Tracking stops ions
with charge >2 at rest. `/rdecay01/fullChain false` kills secondary ions; true
permits full chains. `/stopChain/ZStopDecay` and `/stopChain/AStopDecay` stop the
selected ground-state ion before radioactive decay, retaining existing excited
state treatment. `/rdecay01/timeWindow` controls activity bookkeeping.

U/Th use full-chain transport with secular equilibrium as a modelling assumption.
The completed MBNL resistor contributes U238, Th232 and K40 only; each macro
resets both stop controls to 0/0. K40 is one parent contribution. Historical
Al2O3 split-chain measurements are not transferred to the new component. No U235 assay
is invented for the laminate. Study macros set the very-long-decay threshold to
`1e60 year`; effective settings are recorded. Four-case preflight failures,
including environment-specific PART122, remain failures;
[KNOWN_ISSUES.md](KNOWN_ISSUES.md) documents their scope.
