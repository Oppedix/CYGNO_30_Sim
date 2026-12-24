# v4 validation contract

The default model is now [v5](TWO_STAGE_VALIDATION.md). This page covers `cygno-copper-cathode-v4` with `cygno-radioassay-v4`:
**22 material contributions**, or **24** with optional gas backgrounds.
The common vessel is **electroformed copper (`G4_Cu`, 8.96 g/cm³)**, with closed
**5 mm walls** and unchanged dimensions and placement. It uses the EFCu U/Th
assay; absent K is omitted. GEM cores use SNO acrylic U/Th limits, with
unreported K omitted under an optimistic zero assumption.

Lenses retain their SiO2 transport material, dimensions and placements.
Normalization uses the Heraeus quartz assay and **1 kg per physical lens**,
with mass source **“Lens mass  measured from cygno team”**. The exact nominal
U238/Th232/K40 activities are **1.86e-5 / 9.338e-7 / 1.6775e-5 Bq/piece**.
Both analyses multiply these values by actual lens placement count, never by
Geant4 surrogate mass or another physical-mass factor.

## Required checks

- `detector_v4`: exact lens conversion/provenance, vessel EFCu assay, canonical
  22/24-source defaults, rejection of stale matrices before campaign writes;
  constructed material/density/mass/counts for all three layouts; equal detector
  placements in internal/external modes; all non-cathode parts, including the
  copper vessel, identical to archived v3.
- `layout_geometry`, `geometry`, `external_*`, `uniform_volume`: dimensions,
  material construction, placement bounds, shielding and uniform source sampling.
- `source_matrix`, `test_topology.py`, `test_root_compatibility.py`: Python/native
  ROOT normalization parity, per-piece lens scales and rejection of invalid inputs.

Rebuild and use **fresh internal and external campaign directories** for the
copper vessel. Existing campaign output, matrix snapshots and checksums keep their
original identity and cannot be relabeled as this configuration.

## Local verification — 2026-12-04

Fresh build `cygno-efcu-vessel` on macOS/arm64 with Geant4 11.4.2,
ROOT 6.40.04 and Python 3.14.7. **All 24 CTest checks pass.** The 98-test
Python suite, with constructed-geometry, reference-build, 30-primary transport
and gas-transport builds enabled, passes 97 tests; the real Rn222 gas transport
aborts with the known local `PART122` (Po214) failure. For `cygno-11x7-v1`,
`geometry_quantities` exports the Vessel as `G4_Cu`, 8.96 g/cm³,
**3833.0658 kg** (constructed `GetMass()`) in both modes. The native analyzer
compiles and rejects SNO-acrylic vessel activities. Tutorial outputs and
implementation hashes are refreshed. No vessel U/Th decay transport, physical
production campaign or remote cluster run was executed.

## Production qualification

Software checks do not establish physical rates. The four-case U238/Th232/Bi212
preflight and a fresh complete smoke remain mandatory on the production system.
The known local macOS Geant4 `PART122` full-chain failure remains unresolved;
see [known issues](KNOWN_ISSUES.md). No decay/data patch or gate bypass is used.

See [source provenance](STUDY_SOURCES.md), [geometry](SINGLE_MODULE_GEOMETRY.md),
[internal validation gates](TWO_STAGE_VALIDATION.md) and
[external qualification](../external/docs/VALIDATION.md).
