# Known issues and scientific decisions

The default model is `cygno-optics-v5` in both modes, with 33 internal material
contributions (35 with optional gas). `cygno-copper-cathode-v4` (22, or 24 with gas)
stays selectable. A new model needs a rebuilt application and fresh internal and
external campaigns.

> **Design assumption: ALL copper parts (vessel, lens barrels, cathodes, GEM skins, field-cage strips) are radiopure electroformed copper (EFCu), 0.131 uBq/kg U238 and 0.034 uBq/kg Th232, from thesis Table 7.1; this is not an assay of CYGNO parts, and K40 and cosmogenic activation (e.g. Co60) are not included.**

## v5 optics

- **Barrel material.** Lobre does not state it. Electroformed copper with the
  vessel activities is our design assumption, see
  [geometry](SINGLE_MODULE_GEOMETRY.md#v5-optics-windows-and-vessel).
- **Lens and window activities** are not fixed in the matrix. They come from a
  [scenario file](STUDY_SOURCES.md#v5-activity-scenarios) chosen in the analysis.
  In `measured`, limits are used as values. In `optimistic`, the polycarbonate
  uses the PMMA values as an assumption, because no ultra-pure polycarbonate
  assay was found.
- **Plastic lens shapes** were read from a drawing, not from manufacturing data.
- **Not simulated:** camera electronics, L12 flange, small retaining rings,
  aperture stop, and the gas outside the drift volumes as a radioactive source.
- **Air wedge.** Light leaving a flat window crosses up to about 5.5 mm of air
  before the convex L1, because only the L1 vertex touches the window.
- **Layouts.** Single-plane only; `cygno-5x5x3-v1` is rejected. The A/B layout
  comparison configs `smoke-A.json` and `smoke-B.json` therefore stay on v4.
- **Python analysis** refuses v5. Use the native ROOT analyzer.
- **Overlap checks** report no overlap in any volume added by v5. The field-cage
  intersections listed below are inherited from v4 and unchanged.
- **Drawing.** Geant4 cannot draw the lenses with 40, 48, 60 or 72 segments per
  circle; 24 (its default) and 36 work. Transport is not affected.

## v4 detector

The solid EFCu
cathode fills the retained 60 µm envelope; GEMs alone retain PMMA50/Cu5 skins.
The 500 mm gas volumes meet cathode and first GEM faces exactly.
Lens activity uses physical-lens Bq/piece from `nEXO-1805.11142v2-table6.1-Heraeus-quartz`;
its measured 1 kg per piece changes no lens geometry or transport.
Mass source: “Lens mass  measured from cygno team”.
See [geometry and masses](SINGLE_MODULE_GEOMETRY.md) and [assays](STUDY_SOURCES.md).
Dated model qualifications below are historical evidence, not v4 rate validation.

## Optional gas scenario

`--gas-bkg yes` adds C14 and Rn222 under [explicit optimistic assumptions](GAS_BACKGROUNDS.md),
not measured CYGNO gas activities. Stationary bulk short-lived Rn daughters are
tracked only to Pb210; ion drift, plate-out, recoil motion, purification kinetics
and the long-lived tail are excluded. The local macOS serial Geant4 11.3.1
Rn222 test also fails with PART122 while registering Po214; C14 passes in all
three storage modes. [Gas validation](GAS_VALIDATION.md) separates passing
software/analysis checks from incomplete transport qualification.

## Unresolved geometry assumptions

The field-cage row holds for v4 and v5; the vessel, lens and sensor rows describe v4.

| Component | Active implementation retained | Unresolved evidence |
|---|---|---|
| Field cage | 25 Cu bands/side, agreed 50% longitudinal coverage; shifted Boolean frames retain small transverse strip/gas and strip/support intersections | Transverse mechanical cross sections/alignment remain unverified |
| Vessel | One common rectangular 5 mm copper shell, with no optical apertures; planar optics outside | Thesis prose describes 10 mm; physical enclosure/shielding paths unverified |
| Lens | Radius 10 mm, thickness 2 mm, SiO2-like transport | Thesis prose says diameter 10 mm, thickness 1 mm |
| Sensor | Silicon 10.6×18.8×1 mm³ | Thesis prose gives 18.0 mm in one direction |

No inter-module intersections, World protrusions or vessel crossings are allowed
by geometry validation. This does not make the retained field cage overlap-free.
GEM holes are absent: simulated foil fill is 100%, without an inferred physical
perforation factor. Assay uncertainty is retained as provenance, not propagated
into the existing statistical-error analysis.

## Analysis and attribution

`Nucleus` follows the last tracked ion and is not proven per-hit ancestry.
Inherited process/ionization groups can merge tracks and are not physical sites.
The fiducial cut uses the first grouped position. The optional topology selection
cannot distinguish separate sites compressed into the same group/gas volume.
Poisson group-count errors are not independent-primary or material-systematic
errors. World-Z position plots retain their historical range and can overflow.
The new overlay/range figures change presentation only.

The original Figure 7.5 production inputs/revision remain unresolved. Historical
normalization TSVs and the historical Table 7.1 geometry are references; their
old masses/model cannot normalize the updated detector. v4 retains
selected Table 7.1 component activities, with SNO acrylic GEM U/Th limits
(unreported K assumed zero and omitted) and Heraeus quartz lens activities per
1 kg physical piece, as detailed in [source provenance](STUDY_SOURCES.md).
Published Table 7.2's no-cut (10,400] value
exceeds its >10 value; it remains a reference discrepancy, never a rate-tuning
constraint.

## Environment-specific Geant4 PART122

Full-chain Th232/Bi212 transport has independently failed with duplicate-ion
registration `PART122` on macOS/arm64, including a geometry-free reproducer,
stock Geant4 11.3.1 rdecay01 and a truly serial build. Earlier 11.4.2 matrix smoke
also failed across U/Th chains. These dated results are in
[the retained finalization evidence](study-results/finalization.json).

The operator reported four passing preflight cases on Ubuntu 22.04.5 x86_64,
GCC 11.4.0, private Geant4 11.3.1 serial, with matching datasets. This is empirical
environment qualification, not evidence of a universal version fix. Local U238
threshold checks pass: explicitly enabling `1e60 year` permits daughter decay,
where the one-year default suppresses it.

The four-case production preflight remains mandatory. A transport failure is
retained and excluded from complete production; a ROOT file is not proof of
successful transport. No particle-table patch, exception suppression, nuclear
state removal, decay-chain alteration or dataset edit is used to pass tests.
`validation/external_decay_probe.cc` and the Bi212 macro remain diagnostic
reproducers. Geometry tests and short passing decay tests do not certify full
U/Th chains in this environment.

## External mode qualification

[External physics assumptions](../external/docs/PHYSICS.md) and
[executed validation](../external/docs/VALIDATION.md) are separate from internal
chain qualification. External uses HP neutron physics and preserves moving ion
recoils; raw output stores all gas deposits. Compact output and both analyses use
the internal grouping, which keeps only e-/e+/alpha steps: **neutron-induced
nuclear-recoil deposits are not in compact output or in the external spectra**,
and rates count e-/e+ groups, not primaries. External campaigns made before this
grouping (`external-track-volumes-v1`) are refused; rerun them. It does not add
a quenching/readout model.
Hall C integral/shape and neutron flux-convention assumptions are explicit.
The local macOS/arm64 Geant4 11.3.1 neutron smoke with the `copper20` shield also reproduces PART122
while decaying a Cu-capture product to Zn66. The failed attempt is retained and
rejected as complete; no particle-table/data patch or decay suppression is used.
Qualify capture/recoil transport on the target Linux environment before production.
Neutrons are not run with the default water tank (expected to give essentially
no hits without biasing). The water tank and copper box are ideal envelopes: no
cavity housing, steel wall, floor/roof, muon veto, or water/steel/shield/radon
activity; see [external shields](EXTERNAL_SHIELDING.md).
