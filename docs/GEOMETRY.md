# Geometry

What the simulated detector is made of and where each part is. Start with the
[pictures](../visuals/detector.md); masses and materials are in the
[materials table](../visuals/materials.md), written by the program.

This page describes the default model, `cygno-optics-v5`. The older one is in [V4](V4.md).
Internal and external simulations use the same detector. The code is in
[`common/DetectorGeometry.hh`](../common/DetectorGeometry.hh) (dimensions),
[`common/LensPrescription.hh`](../common/LensPrescription.hh) (lenses) and
[`src/geometry/DetectorConstruction.cc`](../src/geometry/DetectorConstruction.cc).
All lengths are in mm.

## In short

- 77 identical **modules**, in an array of 11 × 7, inside one copper **vessel** full of He/CF4 gas.
- Each module has a copper **cathode** in the middle and two **drift volumes** of
  500 × 800 × 500, one on each side. Each ends in three **GEM** foils.
- Each side has four **cameras** outside the vessel. The light crosses a hole in the
  copper (**port**), an acrylic **window** and a 12-element **lens** in a copper **barrel**.
- Z is the drift direction, Y is vertical, and the origin is the detector centre.
- Only the 154 drift volumes are **sensitive**: they are what we call "the gas".

## One module

X, Y and Z start from the cathode centre. The −Z side mirrors the +Z side.

| Part | Material | Size | Position | Per module |
|---|---|---|---|---:|
| Cathode | copper | 500 × 800 × 0.060 | 0, 0, 0 | 1 |
| Drift gas (sensitive) | He/CF4 | 500 × 800 × 500 | Z = ±250.03 | 2 |
| GEM core | PMMA | 500 × 800 × 0.050 | Z = ±500.06, ±502.12, ±504.18 | 6 |
| GEM copper | copper | 500 × 800 × 0.005 | both faces of each core | 12 |
| Gas between GEMs | He/CF4 | 500 × 800 × 2 | Z = ±501.09, ±503.15 | 4 |
| Field-cage strip | copper | frame, 0.035 thick, 10 wide in Z | Z = ±(10.03 + 20 i), i = 0…24 | 50 |
| Field-cage support | PMMA | frame, 0.075 thick, 500 long | around the strips | 2 |
| Resistor | fused silica | 1.6 × 0.55 × 3.2 | Y = 400.385, in the gaps between strips | 52 |
| Port | He/CF4 | Ø110 × 5 | Z = ±(1089.21 to 1094.21) | 8 |
| Window | PMMA | Ø120 × 10 | Z = ±(1094.21 to 1104.21) | 8 |
| Lens, 12 elements | silica, PMMA, polycarbonate | see [below](#lens) | Z = ±(1104.21 to 1448.8) | 8 |
| Lens barrel | copper | outer Ø105, 10 sections | Z = ±(1106.31 to 1451.31) | 8 |
| Sensor | silicon | 10.6 × 18.8 × 1 | front face at Z = ±1454.66 | 8 |

- The cameras are at X = ±125, Y = ±200.
- The strips cover half of the field-cage length. A particle leaving the drift gas sideways
  crosses 35 µm of copper (where there is a strip) and 75 µm of PMMA, on all four sides.
- The resistors are at |Z| = 2.53, 20.03, 40.03, … 480.03 and 497.53.
- A module has 257 placed volumes and fits in −250.11…250.11, −400.11…400.66, ±1455.66.

**Simplifications.** The GEMs are continuous foils: their holes are not simulated. The cathode
thickness is an assumption until there is a mechanical drawing. Not simulated: camera
electronics, the flange of L12, small retaining rings, the aperture stop, cables and supports.

## Lens

The Lobre 12-element design, with a focal length of 25 mm ([pictures](../visuals/lens.md)).
Z starts at the front of L1 (1104.21 from the cathode). A positive radius has its centre
towards the sensor.

| Element | Material | Z | Thickness | Front radius | Back radius | Ø | Mass [g] |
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

- **Origin of the shapes.** L1, L2, L8 and L9 come from the Lobre manufacturing drawings. The
  eight plastic elements and the barrel were read from the drawings in Lobre report P22-003
  (15/10/2025). The same reading of the four silica elements agrees with their real
  radii within about 3% and with their masses within 1%. All 12 together give a focal length
  of 24.7 mm.
- **The barrel is copper by our assumption.** Lobre does not state its material. Aluminium would be
  much worse: the purest in [arXiv:1105.3591](https://arxiv.org/abs/1105.3591), Table 3
  (1.4 mBq/kg Th228, 0.27 mBq/kg Ra226), gives about 3.8 mBq of Th228 per barrel, against
  0.81 mBq for all elements of one lens with the measured activities.
- The volumes and masses are computed from exact formulas and compared with Geant4 in the tests.
- Between the flat window and the curved L1 there is a thin wedge of air, about 5.5 mm at 40 mm
  from the axis. The space between the lens elements is air too.

## Vessel and layouts

The vessel is a copper box with 5 mm walls and one port per camera. The rest of its inside is
He/CF4 gas, not sensitive and not a radioactive source
([why](GAS_BACKGROUNDS.md#which-gas-is-a-source)). Outside there is air.

| Layout | Modules | Vessel, outer | World | Module centres |
|---|---:|---|---|---|
| `cygno-11x7-v1` (default) | 77 | 5560 × 5644 × 2188.42 | 14000 × 6644 × 3911.32 | ((ix−5)·504, (iy−3)·804, 0) |
| `legacy-25x3` | 75 | 12616 × 2428 × 2188.42 | 14000 × 3428 × 3911.32 | ((ix−12)·504, (iy−1)·804, 0) |

Neighbouring modules are 3.78 mm apart in X and 3.23 mm in Y. `cygno-5x5x3-v1`, with three
planes, exists only in [V4](V4.md): the v5 cameras have no room between planes.
`cygno-11x7-v1` has 19,792 placed volumes.

The external mode adds the [water tank or copper box](../external/docs/PHYSICS.md#shields) and
enlarges the World.

## Names and copy numbers

To read raw output or draw a part you need these. With N modules, module number m is
ix·7 + iy for 11x7 and ix·3 + iy for 25x3.

- **Drift gas**: `GasVolume_<copy>` with copy = side·N + m. Side 0 is +Z, side 1 is −Z. This
  copy is `VolumeNumber` in the [output](OUTPUT.md).
- **Other parts**: `<name>_<copy>` with copy = k·N + m, where k counts the pieces of one module:
  `Cathode`, `GEMsPolyimide`, `GEMsCopper`, `GEMTransferGas`, `RingSupport`, `RingStrip`,
  `Resistor`.
- **Cameras**: `Port`, `Window`, `LensL1` … `LensL12`, `LensBarrel` and `Sensor`, with
  k = 4·side + camera. Cameras 0 to 3 are at (−X,−Y), (+X,−Y), (−X,+Y), (+X,+Y).
- `GEMsPolyimide` is an old name kept for compatibility: the GEM cores are **PMMA**.
- `Vessel` is the full copper box. It contains `VesselGas`, which contains the modules, and the
  ports. Windows, lenses, barrels and sensors are directly in the World.
