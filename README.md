# CYGNO-30 simulation

One shared Geant4 application serves two independent background workflows.
Build it once; choose the workflow at run time.

**[See the detector in pictures](visuals/README.md)**: vessel, modules, lens, water tank and materials.

> **Design assumption: ALL copper parts (vessel, lens barrels, cathodes, GEM skins, field-cage strips) are radiopure electroformed copper (EFCu), 0.131 uBq/kg U238 and 0.034 uBq/kg Th232, from thesis Table 7.1; this is not an assay of CYGNO parts, and K40 and cosmogenic activation (e.g. Co60) are not included.**

| Area | Responsibility | Start here |
|---|---|---|
| **Common** | Geant4 application, geometry, materials, CAD/reference context and shared technical documentation | [Setup and build](docs/SETUP.md), [module geometry](docs/SINGLE_MODULE_GEOMETRY.md), [layouts](docs/LAYOUT.md), [shielding](docs/EXTERNAL_SHIELDING.md) |
| **Internal** | Component radioactivity; **v5** | [Internal guide](internal/README.md) |
| **External** | LNGS hall gamma (and neutron) proxy scenarios; detector in a **water tank** by default, 20 cm copper box with `--shield copper20` | [External guide](external/README.md) |

The active detector uses analytical Geant4 solids, not an imported CAD detector.
Both modes default to **`cygno-optics-v5`**: four cameras per side of each module,
each with a 12-element silica, PMMA and polycarbonate lens in a copper barrel
(copper is our assumption), an acrylic window and a gas-filled port in the 5 mm
copper vessel. Internal radioactivity has 33 contributions (35 with
`--gas-bkg yes`). The lens and window activities are not fixed: the native ROOT
analyzer reads them from a [scenario file](docs/STUDY_SOURCES.md#v5-activity-scenarios),
`measured` or `optimistic`, so one simulation serves both. See
[v5 optics](docs/SINGLE_MODULE_GEOMETRY.md#v5-optics-windows-and-vessel).

**`cygno-copper-cathode-v4`** stays selectable; the rest of this section
describes it. It has the same module interior: one solid EFCu cathode
per module, with Acrylic/PMMA cores and copper skins only in the GEMs.
The cathode envelope remains 500 × 800 × 0.060 mm. Internal radioactivity uses
22 contributions from `cygno-radioassay-v4` by default; `--gas-bkg yes` adds
C14 and Rn222 gas contamination (24 contributions), with documented
[optimistic assumptions](docs/GAS_BACKGROUNDS.md). Lens activity is **Bq/piece**, from
`nEXO-1805.11142v2-table6.1-Heraeus-quartz`, normalized by actual lens placements.
The measured mass is **1 kg per physical lens** (mass source:
“Lens mass  measured from cygno team”); Geant4 lens geometry
and transport remain unchanged. External gamma/neutron sources use this same
detector with their separate physics and environmental normalization; their
output is grouped, cut and plotted exactly like internal output (e-/e+ groups,
20 mm fiducial and topology cuts, same tables and figures), in one
`External gamma`/`External neutron` category.

The default vessel is a **5 mm electroformed-copper shell** (`G4_Cu`, 8.96 g/cm³)
with its existing dimensions, assayed with the EFCu U/Th values; absent K is
omitted. GEM cores use SNO acrylic U/Th limits, with unreported K omitted under
an optimistic zero assumption. Lenses use the Heraeus quartz assay, converted
once using 1 kg per piece; SiO2 lens transport is unchanged.

**Rebuild and use fresh internal and external campaign directories for the copper vessel.**
Stored matrices, fingerprints and checksums are immutable; neither analyzer has
an activity override. Historical reconstruction is isolated in the
[model history](docs/history/DETECTOR_MODELS.md).

## Install and build the common application

Requirements: Git, CMake ≥3.16, a C++17 compiler, Geant4 11 with matching datasets
(including G4NDL for external neutrons), and Python ≥3.10. Simulation writes ROOT
files through Geant4 and needs no CERN ROOT, PyROOT or analysis packages.

Follow [setup](docs/SETUP.md) for complete clone, activation and build commands,
with separate local, private Linux and CNAF examples. After selecting that
environment and defining its paths, the common build is:

```bash
# Directory: repository root ($CYGNO_SRC); Geant4 environment already active.
cd "$CYGNO_SRC"
cmake -S . -B "$CYGNO_BUILD" -DCMAKE_BUILD_TYPE=Release \
  -DWITH_GEANT4_UIVIS=OFF -DCYGNO_BUILD_ANALYSIS=OFF -DBUILD_TESTING=OFF \
  -DGeant4_DIR="$Geant4_DIR"
cmake --build "$CYGNO_BUILD" --target rdecay01 geometry_quantities --parallel
```

This is the only detector build. The standalone C++ ROOT analyzer, used for
both internal and external campaigns, is compiled separately on an analysis
machine, as shown in its [guide](analysis/common_c++/README.md#compile).
`internal/` preserves relative symlinks to the historical `study/`, `config/`,
`analysis/` and validation paths; keep those links when copying the checkout.

For CNAF Tier1 queue submission of the existing runners (external replicas, and
complete internal campaigns of smoke/qualification size), see the
[CNAF queue submissions](condor/README.md).

## Technical references

For local Geant4 11.3.1 activation, clean builds and both layout GUIs, see the
[short macOS GUI guide](docs/GEANT4_11.3.1_GUI.md).

- [Source activities and provenance](docs/STUDY_SOURCES.md)
- [Code guide](docs/CODE_GUIDE.md) and [directory/compatibility review](docs/INTERNAL_EXTERNAL_REVIEW.md)
- [Internal output](docs/OUTPUT.md), [analysis](docs/ANALYSIS.md), [validation](docs/TWO_STAGE_VALIDATION.md)
- [External physics](external/docs/PHYSICS.md), [output](external/docs/OUTPUT.md), [validation](external/docs/VALIDATION.md)
- [Known environment/geometry limits](docs/KNOWN_ISSUES.md), [development checks](internal/docs/DEVELOPMENT.md), [license/history](legacy/README.md)

Software completeness does not establish a physically validated background
prediction. Internal decay and external neutron transport require their own
qualification on the production environment.
