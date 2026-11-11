# Current v4 validation contract

The default is `cygno-copper-cathode-v4` with `cygno-radioassay-v4`:
**22 material contributions**, or **24** with optional gas backgrounds.
The common vessel is **PMMA at 1.190 g/cm³**, with closed **5 mm walls** and
unchanged dimensions and placement. Its SNO acrylic U/Th assay is the same as
the GEM cores; unreported K is omitted under the same optimistic zero assumption.

Lenses retain their SiO2 transport material, dimensions and placements.
Normalization uses the Heraeus quartz assay and **1 kg per physical lens**,
with mass source **“Lens mass  measured from cygno team”**. The exact nominal
U238/Th232/K40 activities are **1.86e-5 / 9.338e-7 / 1.6775e-5 Bq/piece**.
Both analyses multiply these values by actual lens placement count, never by
Geant4 surrogate mass or another physical-mass factor.

## Required checks

- `detector_v4`: exact lens conversion/provenance, vessel SNO assay, canonical
  22/24-source defaults, rejection of stale matrices before campaign writes;
  constructed material/density/mass/counts for all three layouts; equal detector
  placements in internal/external modes; retained vessel solids and optics.
- `layout_geometry`, `geometry`, `external_*`, `uniform_volume`: dimensions,
  material construction, placement bounds, shielding and uniform source sampling.
- `source_matrix`, `test_topology.py`, `test_root_compatibility.py`: Python/native
  ROOT normalization parity, per-piece lens scales and rejection of invalid inputs.

Rebuild and use **fresh internal and external campaign directories** for the
PMMA vessel. Existing campaign output, matrix snapshots and checksums keep their
original identity and cannot be relabeled as this configuration.

## Local verification — 2026-11-11

The shared application, geometry exporter and reference analyzers build on
macOS/arm64 with Geant4 11.4.2 and ROOT 6.40.04. The **98-test Python suite
passes (four optional integration skips)**, including constructed geometry on
all layouts and native ROOT/Python analysis parity. All **11 selected CTest
geometry, external shielding, sampling and source-matrix checks pass**.
A separate native rejection check covers the previous vessel and lens activities.
Tutorial outputs and implementation hashes are refreshed; matrix validation,
local documentation links and diff whitespace checks pass.
No full physical production campaign or remote cluster run was executed.

## Production qualification

Software checks do not establish physical rates. The four-case U238/Th232/Bi212
preflight and a fresh complete smoke remain mandatory on the production system.
The known local macOS Geant4 `PART122` full-chain failure remains unresolved;
see [known issues](KNOWN_ISSUES.md). No decay/data patch or gate bypass is used.

See [source provenance](STUDY_SOURCES.md), [geometry](SINGLE_MODULE_GEOMETRY.md),
[internal validation gates](TWO_STAGE_VALIDATION.md) and
[external qualification](../external/docs/VALIDATION.md).
