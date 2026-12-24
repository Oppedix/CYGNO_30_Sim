# Validation and production gates

## v5

The default is `cygno-optics-v5` with `cygno-radioassay-v5` (33 contributions, 35
with gas). `ctest -R v5` runs its checks:

- `optics_v5`, `optics_v5_legacy`, `optics_v5_water`: overlaps, element masses and
  counts, clear light path from the last GEM to every lens, uniform sampling.
- `source_and_mass_v5`, `external_v5_*`: source normalization, shields, GPS source.
- `detector_v5`: matrix, scenario files, module interior as in v4 with a centred field cage, rejected layouts.
- `tests/test_topology.py`: both scenarios on one synthetic campaign, and refusal of
  missing, extra or fixed activities. `tests/test_external.py`: external v5.

Run on 2026-12-24, macOS/arm64, Geant4 11.4.2 and ROOT 6.40.04. U238 and Th232
chains abort there with PART122, and the four-case preflight refuses v5 campaigns
as it does for v4. So **no v5 U238 or Th232 chain has been transported yet**: the
preflight and a complete 33-job smoke are still required on the production system.
Real K40 decays from all 33 sources were transported and analysed with both
scenarios as a software check.

## v4

Internal matrix: `cygno-radioassay-v4`
(22 material contributions by default), or `cygno-radioassay-v4-gas-v1`
(24 with `--gas-bkg yes`). [Gas-specific validation](GAS_VALIDATION.md)
records the added checks and the Rn222 transport limitation. [Current module](SINGLE_MODULE_GEOMETRY.md) and
[source provenance](STUDY_SOURCES.md) define the scientific contract.

Use a fresh build with testing enabled, matching Geant4 datasets, ROOT and the
Python analysis environment. `ctest --test-dir "$CYGNO_BUILD" --output-on-failure`
runs the available suites. `detector_v4` independently checks 60 µm solid copper,
Acrylic GEMs, all exported masses/counts and complete internal/external detector placement
identity (external enlarges only World to enclose the GPS source sphere) on all layouts. It compares unchanged optics against archived v3.
Python/ROOT synthetic campaign parity checks v4 lens Bq/piece normalization,
per-source scales, spectra, category sums and rejected historical-model relabeling.
Campaign tests reject cross-model resume before transport or probe writes.

Before production, run the four-case internal U238/Th232/Bi212 decay preflight,
then all 33 (v4: 22) small smoke jobs on the target installation and offline validation.
External gamma/neutron smoke and production qualification are independent.
PART122 environment failures remain failures. Software parity alone does not
validate physical background rates, detector response or source assumptions.

[Dated pre-v4 validation](history/TWO_STAGE_VALIDATION-pre-v4.md) is historical
reproducibility evidence only. The execution report for this change is
[V4_VALIDATION.md](V4_VALIDATION.md).
