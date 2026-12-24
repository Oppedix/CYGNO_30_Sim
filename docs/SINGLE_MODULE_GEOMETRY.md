# Shared detector geometry and materials

Pictures: [detector](../visuals/detector.md), [lens](../visuals/lens.md), [materials](../visuals/materials.md).

The default detector model in both internal and external modes is
**`cygno-optics-v5`**. It keeps the v4 module interior (cathode, GEMs, field
cage, resistors, gas volumes and copy numbers), centres the
[field cage](#v5-field-cage) and replaces the cameras, windows and vessel; see
[v5 optics](#v5-optics-windows-and-vessel).
**`cygno-copper-cathode-v4`** stays selectable with `--model`. The sections after
the v5 one describe v4, and everything in them about the module interior also
holds for v5. The shared builder is
`src/geometry/DetectorConstruction.cc`; millimetre dimensions and placement
formulas are in `common/DetectorGeometry.hh`. Source mode changes physics and
primary generation, never detector materials or geometry. External places this same
detector in a water tank (default) or a 20 cm copper box. No internal source jobs enter external GPS.

## v5 optics, windows and vessel

Lens and barrel dimensions are in `common/LensPrescription.hh`, the other
dimensions in `OpticsDimensions` of `common/DetectorGeometry.hh`. Z is measured
from the cathode centre; the −Z side mirrors the +Z side.

Each side of a module has **four cameras**, at X=±125, Y=±200 mm: 8 per module,
616 for `cygno-11x7-v1`. The light from the last GEM (outer face at
Z=504.21 mm) crosses the gas, a gas-filled port in the copper wall and an acrylic
window, and then enters the lens.

| Volume | Material; density g/cm³ | Shape/dimensions mm | Z mm | Pieces, 11×7 | kg/piece; kg, 11×7 |
|---|---|---|---|---:|---:|
| Vessel | G4_Cu; 8.96 | box, outer 5560 × 5644 × 2188.42, wall 5, with 616 ports | wall 1089.21–1094.21 | 1 | 4734.361 |
| Port | CYGNO_gas | cylinder Ø110 × 5, through the wall | 1089.21–1094.21 | 616 | not a source |
| Windows | PMMA; 1.19 | disk Ø120 × 10, on the outer face of the wall | 1094.21–1104.21 | 616 | 0.134586; 82.905 |
| LensSilica (L1, L2, L8, L9) | LensFusedSilica; 2.20 | 4 elements per lens | see below | 2464 | 0.94079 per lens; 579.523 |
| LensPMMA (L3, L5, L6, L10, L12) | PMMA; 1.19 | 5 elements per lens | see below | 3080 | 0.38241 per lens; 235.564 |
| LensPC (L4, L7, L11) | G4_POLYCARBONATE; 1.20 | 3 elements per lens | see below | 1848 | 0.38173 per lens; 235.146 |
| LensBarrel | G4_Cu; 8.96 | polycone, 10 sections, outer Ø105 | 1106.31–1451.31 | 616 | 9.0066; 5548.048 |
| Sensors | G4_Si; 2.33 | box 10.6 × 18.8 × 1 | front face 1454.66 | 616 | 0.000464; 0.286 |

The rest of the vessel interior is `CYGNO_gas` and is not sensitive. Outside the
vessel there is air, including the thin wedge between the flat window and the
convex front of L1 (zero on the axis, about 5.5 mm at 40 mm from it). The World is
14000 × 6644 × 3911.32 mm. The module has 257 placements, and the whole
`cygno-11x7-v1` detector 19,792 including World and vessel.
v5 accepts the single-plane layouts only: `cygno-5x5x3-v1` is rejected, because the
cameras of the inner planes would have no room.

The 12-element lens is the Lobre low-radioactivity design. Z starts at the L1
front vertex (1104.21 mm). A positive radius has its centre towards the sensor.

| Element | Material | Z | Thickness | Front radius | Back radius | Ø | Mass g |
|---|---|---:|---:|---:|---:|---:|---:|
| L1 | silica | 0.00 | 23.0 | 149.093 | 46.568 | 95.0 | 474.1 |
| L2 | silica | 44.60 | 6.7145 | −102.276 | 78.178 | 95.0 | 264.3 |
| L3 | PMMA | 91.60 | 25.0 | 221.3 | −173.6 | 95.0 | 161.4 |
| L4 | polycarbonate | 159.00 | 25.0 | 88.1 | 56.6 | 95.0 | 239.4 |
| L5 | PMMA | 192.20 | 25.0 | 94.1 | −202.4 | 95.0 | 134.2 |
| L6 | PMMA | 237.50 | 21.6 | 70.5 | −79.1 | 75.0 | 61.6 |
| L7 | polycarbonate | 260.60 | 12.0 | −78.1 | 83.3 | 75.0 | 111.7 |
| L8 | silica | 273.70 | 12.03 | 84.23 | −587.319 | 75.0 | 69.1 |
| L9 | silica | 287.30 | 22.4166 | 58.282 | −163.032 | 75.0 | 133.3 |
| L10 | PMMA | 310.70 | 12.3 | 34.3 | flat | 50.0 | 16.9 |
| L11 | polycarbonate | 326.40 | 4.2 | −125.3 | 19.6 | 52.0 | 30.7 |
| L12 | PMMA | 333.80 | 10.8 | 24.7 | 91.3 | 31.8 | 8.2 |

**Where the shapes come from.** L1, L2, L8 and L9 come from Lobre manufacturing
drawings. The eight plastic elements were read from the layout and the mechanical
section in Lobre report P22-003 (15/10/2025). The same reading applied to the
four silica elements gives their radii within about 3% and their drawing masses
within 1%, and the 12 elements together have a paraxial focal length of 24.7 mm
(nominal 25 mm).

**Barrel: the material is our assumption.** Its shape is a simplified copy of the
mechanical section (Fig. 3 of the same report). Lobre does not state the material.
We assume electroformed copper with the vessel activities. The purest aluminium
in [arXiv:1105.3591](https://arxiv.org/abs/1105.3591) Table 3 (1.4 mBq/kg Th228,
0.27 mBq/kg Ra226) would give about 3.8 mBq of Th228 per barrel, more than all
the lens elements with measured activities (0.81 mBq).

**Not simulated:** the camera electronics, the L12 flange, the small retaining
rings and the aperture stop. The gas between the last GEM and the wall is
simulated as material but not as a radioactive source: C14 electrons emitted there
cannot cross the GEM stack.

Lens volumes and masses are exact formulas, not Geant4 estimates. `optics_checks`
compares them with Geant4 and also checks overlaps, counts, the light path from
the GEM to every lens, and source sampling. To draw the lenses, keep
`/vis/viewer/set/lineSegmentsPerCircle` at 24 or 36: Geant4 fails to draw them at
40, 48, 60 or 72. This affects pictures only, not transport.

## v5 field cage

Strips and support are centred on the drift gas, so on all four sides a particle
leaving the gas crosses 35 µm of copper (where there is a strip) and 75 µm of
PMMA. Gas, strip, support and resistors touch and do not overlap. In v4 small
sideways shifts made these parts overlap; shapes, masses, counts and Z positions
are the same in both models.

## Solid copper cathode and Acrylic-core GEMs

Each module has **one `Cathode`**, a solid `G4_Cu` box 500 × 800 × 0.060 mm,
centred at the original module centre, with faces at local Z = ±0.030 mm.
It fills exactly the former sandwich envelope: position, external dimensions
and thickness are retained. There is no cathode PMMA/Polyimide core or separate
copper skin. Its entire mass is EFCu-assayed. This retained thickness is a
scientific assumption pending authoritative mechanical specification.

Only GEMs have 50 µm PMMA cores (`GEMsPolyimide`, stable source identifier) and
two 5 µm copper skins. Three GEMs per side: six cores and twelve skins/module.
Foil thickness is 0.060 mm, clear gas gap 2.000 mm, centre pitch 2.060 mm.
Core centres are local |Z| = 500.060, 502.120, 504.180 mm; the last outer face
is 504.210 mm. Non-sensitive He/CF4 fills the four transfer gaps. Sensitive
drift boxes are 500 × 800 × 500 mm, centred at local Z = ±250.030 mm.
Cathode, gas and first foil meet without overlap or extra copper.

## Constructed dimensions, material, mass and placements (v4)

The following masses use actual dimensions/densities; Boolean frame/vessel
masses are constructed `GetMass()` estimates, with export as authoritative.
There are 77 unrotated modules for `cygno-11x7-v1`.

| Component ID | Material; density g/cm³ | Shape/dimensions mm | Pieces/module; 11×7 | kg/piece; kg for 11×7 |
|---|---|---|---:|---:|
| Cathode | G4_Cu; 8.96 | box 500 × 800 × 0.060 | 1; 77 | 0.21504; 16.55808 |
| GEMsPolyimide | PMMA; 1.19 | box 500 × 800 × 0.050 | 6; 462 | 0.0238; 10.9956 |
| GEMsCopper | G4_Cu; 8.96 | box 500 × 800 × 0.005 | 12; 924 | 0.01792; 16.55808 |
| RingSupports | PMMA; 1.19 | outer 500.220 × 800.220 × 500, cut 500.070 × 800.070 × 510 | 2; 154 | ≈0.1157534; ≈17.8260 |
| RingStrips | G4_Cu; 8.96 | outer 500.070 × 800.070 × 10; cut 500 × 800 × 20, shifted −0.0175 in X/Y | 50; 3850 | ≈0.00818128; ≈31.49795 |
| Resistors | ResistorFusedSilica; 2.20 | box 1.6 × 0.55 × 3.2 | 52; 4004 | 6.1952e-6; 0.0248055808 |
| Lens | Silicon Dioxide; 2.65 | full cylinder radius 10, thickness 2 | 4; 308 | 0.0016650441064; 0.512833584772 |
| Sensors | G4_Si; 2.33 | box 10.6 × 18.8 × 1 | 4; 308 | 0.0004643224; 0.1430112992 |
| Vessel | G4_Cu; 8.96 | outer 5560 × 5644 × 1028.420; inner 5550 × 5634 × 1018.420 | shared; 1 | ≈3833.162680; ≈3833.162680 |

| Additional volume | Material; density g/cm³ | Dimensions mm | Pieces/module; 11×7 | kg/piece; kg for 11×7 |
|---|---|---|---:|---:|
| Sensitive GasVolume | CYGNO_gas; 0.0015273872 | box 500 × 800 × 500 | 2; 154 | 0.30547744; 47.04352576 |
| Transfer gaps | CYGNO_gas; 0.0015273872 | box 500 × 800 × 2 | 4; 308 | 0.00122190976; 0.37634820608 |

Transfer gas is not a radioactive source even when optional gas backgrounds are
selected. It remains non-sensitive. The vessel dimensions above give about
3833.162680 kg for the shared 5 mm copper shell; use the actual exported mass.

| Component | Local placement in module (mm) |
|---|---|
| Cathode | X=Y=Z=0 |
| GEM cores | X=Y=0; Z=±500.060, ±502.120, ±504.180 |
| GEM copper skins | Same X/Y; each core centre Z ±0.0275 along Z |
| Sensitive drift gas | X=Y=0; Z=±250.030 |
| Transfer gaps | X=Y=0; Z=±501.090, ±503.150 |
| RingSupports | X=−0.035, Y=−0.0175 (v5: X=Y=0); Z=±250.030 |
| RingStrips | X=−0.0091 (v5: X=0), Y=0; Z=±(10.030+20i), i=0…24 |
| Resistors | X=0, Y=400.385; Z=±2.530, ±20.030…±480.030 (20-mm steps), ±497.530 |
| Lens | X=0, Y=±95; Z=±1080.210 |
| Sensors | X=0, Y=±95; Z=±1140.210 |
| Vessel | Shared, centred at world origin; layout bounds determine its envelope |

Module placement adds the layout centre to these local coordinates. The 11×7
array is centred with X pitch 504 mm and Y pitch 804 mm (no rotation).
See [layout definitions](LAYOUT.md) for all supported module centres.

PMMA is C5H8O2. Gas is retained He/CF4 60/40 by volume at the existing density
and state. Copper transport uses the existing NIST material, without any
radioactive primary generation in external mode. EFCu describes the source
assay, not a modified copper transport composition.

A module has **137 placements**: cathode1 + GEM core6/skin12 + transfer gas4 +
support2 + strip50 + resistor52 + lens4 + sensor4 + drift2. Including the shared
vessel and World gives **10,551** placements for 77 modules or **10,277** for
75 modules. Gas copies are `side*moduleCount+moduleID`.

## Retained cage, optics and enclosure (v4)

Each drift side has 25 copper bands of length 10 mm, separated by 24 clear
10 mm gaps with 5 mm endpoint half-gaps: 50% longitudinal copper fill.
Band centres are local |Z| = 10.030 + 20i mm, i=0…24. Twenty-six resistors
per side lie in the gap centres at |Z| = 2.530, 20.030, …, 480.030, 497.530 mm,
Y=400.385 mm. Supports are shifted −0.035 mm in X and −0.0175 mm in Y.
Strip placements retain the −0.0091 mm X shift. The retained small transverse
strip/gas and strip/support intersections remain documented limitations.

**Lens geometry and transport are unchanged.** Four/module, X=0, Y=±95 mm,
Z=±1080.210 mm, full Ø20 × 2 mm cylinder at 2.65 g/cm³. Sensors lie at
Z=±1140.210 mm with the same X/Y. The measured mass **1 kg is one
physical lens** (mass source: “Lens mass  measured from cygno team”), used only to convert the Heraeus quartz assay to Bq/piece.
The [nEXO Table 6.1 assay](https://arxiv.org/abs/1805.11142v2) does not rescale
these transport solids. Its exact optical grade and finished CYGNO lens
equivalence are not demonstrated. This is an assay substitution, not verified
optical or manufacturing modification.

The single copper vessel has closed 5 mm walls, no optical apertures; planar
optics are outside. Current planar World is 14000 × 6644 × 3281.420 mm.
Module envelopes and pitches are unchanged, including 504/804 mm in X/Y and
2285.420 mm in Z for the three-plane layout. Layouts and bounds are in
[LAYOUT.md](LAYOUT.md); external [shields](EXTERNAL_SHIELDING.md) are separate.

## Export, assays and validation

`geometry_quantities` sums actual logical masses over actual source placements,
checks unique placements and matching component mass totals, and exports kg,
pieces, material, density and volume. `geometry.json` carries model, layout,
policy, compiled-source/geometry hashes and the actual gas map. Native and
Python analyses choose mass or pieces from each matrix row's unit.
The combined assay default uses [SNO acrylic, Leonard Table 3 row 38](https://arxiv.org/abs/0709.4524v2)
for GEM-core U/Th, with unreported K omitted under an optimistic zero
assumption; lenses use Heraeus quartz, nEXO Table 6.1, printed p.141, converted
using 1 kg per piece. The vessel is `G4_Cu` with the EFCu assay, with its 5 mm
wall, dimensions and placement retained. Support PMMA and all other assays are retained.
See [all source activities and provenance](STUDY_SOURCES.md).

`detector_v4` compares complete placement/material/solid audits between internal
and external (excluding the externally enlarged GPS World), checks masses/counts
on all layouts and compares all non-cathode parts, including the copper vessel,
against archived v3. Geometry
checks enforce cathode/GEM/gas disjointness,
interfaces, envelope clearance and counts. GEM microscopic holes remain absent;
full solid foils are a transport approximation. Lens/sensor dimensions, vessel
wall and transverse cage alignment are retained assumptions, described in
[known issues](KNOWN_ISSUES.md). Old models are [historical only](history/DETECTOR_MODELS.md).
