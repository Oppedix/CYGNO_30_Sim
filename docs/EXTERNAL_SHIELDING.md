# External shields and the source sphere

External mode (`rdecay01 --mode external`, or the external runner) places the
unchanged common detector inside one of three shield options. Internal mode is
always unshielded and rejects `--shield` values other than `none`. The shield is
chosen on the command line before initialization; a macro cannot change it.
All shield and source-sphere constants live in `common/ExternalGeometry.hh`,
whose SHA-256 is stored in every external campaign (`ExternalGeometryHash`).
The construction is in `src/geometry/DetectorConstruction.cc`.

## The three options

| Flag | What is built | Material | Dimensions | Source-sphere radius |
|---|---|---|---|---|
| `--shield water-tank` (**default** in external mode and in the supplied configs) | Water cylinder centred on the detector, axis along y, with a box-shaped air cavity cut out for the detector | `G4_WATER` | Diameter 9600 mm, height 10200 mm; cavity = detector envelope + 10 mm (below) | sqrt(4800² + 5100²) + 100 = **7103.57 mm**, all layouts that fit |
| `--shield copper20` | Four nested closed copper box shells, 50 mm each | `G4_Cu` | Inner surface = same cavity as the water tank; 200 mm total at each flat face | outer copper corner + 100 mm (**4672.48 mm** for `cygno-11x7-v1`; 4567.39 mm with v4) |
| `--shield none` | Nothing: detector in air | — | — | same as `copper20` |

How to run the copper shield: add `--shield copper20` to the external runner
command (or to `rdecay01 --mode external`), with a new campaign directory.

## Source sphere

The source sphere is an **imaginary surface**, not a volume or material. It is
centred on the detector. Each primary (one gamma or neutron per event) starts at
a uniformly random point on that surface and is aimed inward with a cosine-law
(Lambert) direction relative to the inward normal: p(μ) = 2μ, where μ is the
cosine to the normal. Uniform positions plus cosine-law directions are exactly
the crossings that an isotropic radiation field makes through a closed surface,
so the sphere stands in for the hall flux arriving from all directions. Nothing
aims primaries at the detector and nothing rejects misses: a primary that misses
the shield or detector is still part of the simulated flux and still counts.

The sphere must enclose the whole shield, so its radius depends on the shield
(table above). Everything outside the shield and inside the World box is air
(`G4_AIR`), including the gap between the sphere and the shield. There is no
hall, rock, concrete or floor. External World half-sizes are at least the
source radius + 100 mm; internal World dimensions are unchanged.

With R the stored `SourceRadius_mm`, S = 4π(R/10)² cm² is the sphere area. For
an inward-current flux Φ (cm⁻² s⁻¹, the convention of the supplied gamma config)
the incident rate is Φ × S primaries per second, and N generated primaries
correspond to a simulated live time T = N / (Φ × S). For a scalar flux the rate
is Φ × S / 4. For the supplied gamma flux Φ = 0.46 cm⁻² s⁻¹ (derived from the
radii above; `cygno-11x7-v1`):

| Shield | R [mm] | S [cm²] | Incident rate [s⁻¹] | Live time of 10⁹ primaries |
|---|---|---|---|---|
| `water-tank` | 7103.57 | 6.341 × 10⁶ | 2.917 × 10⁶ | 342.8 s |
| `copper20`, `none` | 4672.48 | 2.744 × 10⁶ | 1.262 × 10⁶ | 792.4 s |
| `copper20`, `none` with v4 | 4567.39 | 2.621 × 10⁶ | 1.206 × 10⁶ | 829.3 s |

The analyzers always use the radius saved in the campaign, never a value typed
by hand; see [external output](../external/docs/OUTPUT.md).

## Water tank

The tank envelope is the XENON1T/XENONnT water tank: 9.6 m diameter and 10.2 m
height ([XENON1T instrument paper, arXiv:1708.07051](https://arxiv.org/abs/1708.07051)).
In the code it is `waterTankRadiusMm = 4800` and `waterTankHalfHeightMm = 5100`.
It is centred on the detector centre, with its axis along the code's y axis,
which is taken as vertical. The detector stands inside it.

An air cavity is cut out of the water: an axis-aligned box with the same
half-sizes as the copper shield's inner surface. Per axis, the cavity half-size
is the larger of the vessel outer half-size and the occupied module envelope
(which includes the outside lenses and sensors), plus 10 mm. The vessel and the
cameras therefore sit in air. **No housing wall around the cavity, no steel tank
wall, and no tank floor, roof or support structure is modelled**: water meets
air directly at the cavity faces and at the outer cylinder surface.

A layout whose cavity does not fit inside the cylinder is rejected before any
geometry is built, with an error naming the layout and the tank. The check is:
cavity half-height < 5100 mm and the cavity's horizontal corner distance
sqrt(hx² + hz²) < 4800 mm.

Water thickness between the cavity and the outside of the tank, derived from
the constants (cavity half-sizes hx, hy, hz in mm):

| Layout | Cavity half-size (hx, hy, hz) [mm] | Above and below (5100 − hy) | Sides on the mid-plane, ±x (4800 − hx) | Front and back, ±z (4800 − hz) | Minimum, at the four vertical cavity edges (4800 − sqrt(hx² + hz²)) |
|---|---|---|---|---|---|
| `cygno-11x7-v1`, **v5** | (2790, 2832, 1465.66) | 2268 mm | 2010 mm | 3334.34 mm | 1648.5 mm |
| `cygno-11x7-v1`, v4 | (2790, 2832, 1150.71) | 2268 mm | 2010 mm | 3649.29 mm | 1782.0 mm |
| `cygno-5x5x3-v1`, v4 only | (1278, 2028, 3436.13) | 3072 mm | 3522 mm | 1363.87 mm | 1133.9 mm |
| `legacy-25x3`, v4 | (6318, 1224, 1150.71) | does not fit: sqrt(hx² + hz²) = 6421.9 mm > 4800 mm | | | |

For the reference layout `cygno-11x7-v1` this is about 2.27 m of water above and
below the vessel, 2.0 m at the sides, 3.33 m in front of and behind the cavity,
and a minimum of about 1.65 m at the vertical edges. The v5 lenses make the cavity
longer than in v4. The minimum is at the edges because the tank is
round and the cavity is a box. `legacy-25x3` can only use `copper20` or `none`.

The tank is one World daughter named `WaterTank` (a `G4Tubs` minus the cavity
`G4Box`, rotated so the cylinder axis is y). In the Geant4 viewer it is drawn
semi-transparent blue, like the semi-transparent copper shells.

## Copper box (`copper20`)

Four adjacent World-daughter Boolean shells `ExternalCu0..3`, innermost first,
have inner half-sizes h + 50i mm and outer half-sizes h + 50(i+1) mm, where h is
the cavity half-size above. Material is `G4_Cu`, as for the common vessel. All
six faces are closed, with no gaps between layers; the total thickness normal to
a flat face is 200 mm and diagonal paths are longer. The 5 mm copper vessel is
additional detector material.

| Layout | Inner cavity half-size [mm] | Outer shield half-size [mm] |
|---|---|---|
| legacy-25x3 (v4) | (6318,1224,1150.710) | (6518,1424,1350.710) |
| cygno-11x7-v1, v5 | (2790,2832,1465.660) | (2990,3032,1665.660) |
| cygno-5x5x3-v1 (v4) | (1278,2028,3436.130) | (1478,2228,3636.130) |
| cygno-11x7-v1 (v4) | (2790,2832,1150.710) | (2990,3032,1350.710) |

Its source radius, norm(outer half-size) + 100 mm, is also used for `none`, so
the unshielded control sees the same incoming flux on the same sphere.

## Shared simplifications

Both shields are ideal geometric envelopes, not engineering designs or imported
meshes: no penetrations, cable paths, supports, seams or mechanical structure.
Neither shield, the water, nor the cavity air is radioactive in the simulation:
no water, steel, copper-shield or radon activity is included. Changes to module
bounds reach the cavity automatically through the shared provider.

`SimulationMetadata` and the external campaign identity record the shield name,
external geometry hash, source radius, physics and source hash. The common
detector `GeometryHash` does not change with the shield; compare simulations by
the complete identity, as in [external output](../external/docs/OUTPUT.md).
Validation of both shields is listed in [external validation](../external/docs/VALIDATION.md).
