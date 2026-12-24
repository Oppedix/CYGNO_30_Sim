# Internal — component radioactivity

An independent workflow using the [common Geant4 build](../README.md).
**The default is v5** (`cygno-optics-v5`, `cygno-radioassay-v5.json`):
**33 material contributions**, 35 with `--gas-bkg yes`. Lens and window
activities are left open in the matrix and are given to the native ROOT analyzer
with `--scenario`; the Python analysis refuses v5. See
[analysis](../docs/ANALYSIS.md) and [scenarios](../docs/STUDY_SOURCES.md#v5-activity-scenarios).
Only the single-plane layouts are possible.

> **Design assumption: ALL copper parts (vessel, lens barrels, cathodes, GEM skins, field-cage strips) are radiopure electroformed copper (EFCu), 0.131 uBq/kg U238 and 0.034 uBq/kg Th232, from thesis Table 7.1; this is not an assay of CYGNO parts, and K40 and cosmogenic activation (e.g. Co60) are not included.**

**v4** stays selectable with `cygno-11x7-v4.json`. It uses a solid EFCu cathode, Acrylic-core GEMs and
**22 material contributions** in `cygno-radioassay-v4.json`.
`--gas-bkg yes` adds **C14 and Rn222** (24 contributions;
`cygno-radioassay-v4-gas-v1`). Both are optimistic extrapolations, not CYGNO
measurements; see [gas assumptions, normalization and commands](../docs/GAS_BACKGROUNDS.md). Lens activity is Bq/piece
from `nEXO-1805.11142v2-table6.1-Heraeus-quartz`: the measured mass is 1 kg for
**one physical lens**, converted once, then multiplied by actual lens count.
Geant4 lens transport is unchanged. `uniform-volume-v1` and chain controls remain.
**Every v4 contribution needs new transport in a new campaign directory.**
Old results and manifests retain their original identities.

The default combines SNO acrylic U/Th limits for GEM cores (unreported K omitted
under an optimistic zero assumption), a **5 mm electroformed-copper vessel** with
EFCu U/Th, and Heraeus quartz lens U/Th/K. Lens mass source: “Lens mass  measured from cygno team”.
Vessel dimensions and lens transport are unchanged. Fresh internal output directories are required: existing
campaign matrices, fingerprints and checksums cannot be edited or reweighted
through the current CLI. Rebuild after updating the checkout so compiled-source
fingerprints match. See [source provenance](../docs/STUDY_SOURCES.md).

## Checkout and common build

Follow [setup](../docs/SETUP.md) in order: connect/open a terminal, clone in the
chosen parent, define `CYGNO_SRC`, `CYGNO_BUILD`, `CYGNO_RUNS`, activate Geant4,
and compile `rdecay01` plus `geometry_quantities` once. Separate examples cover
local, private Linux and CNAF. `CYGNO_SRC` always means the **repository root**,
not its `internal/` directory. Simulation requires Python ≥3.10, not CERN ROOT.
All commands below start from that root and use external output directories.

## Smoke simulation

```bash
# Directory: $CYGNO_SRC; common Geant4 environment/build from setup.
cd "$CYGNO_SRC"
python3 internal/study/preflight.py --build "$CYGNO_BUILD" --model cygno-optics-v5 \
  --output "$CYGNO_RUNS/internal-v5-preflight-NEW"
python3 internal/study/simulate.py --config internal/config/study/cygno-11x7-v5.json \
  --build "$CYGNO_BUILD" --output "$CYGNO_RUNS/internal-v5-smoke-NEW" \
  --mode smoke --primaries 2 --output-mode compact --jobs 1
```

The runner also performs its own mandatory four-case U238/Th232/Bi212 preflight.
All 33 jobs (35 with gas) must pass even for a tiny complete smoke. The macOS PART122 failure
remains open; use an environment where this gate passes. A complete smoke tests
software, not a statistically meaningful background prediction.

## Production campaign

After the target-environment preflight, smoke, archive/offline and parity gates
in [validation](../docs/TWO_STAGE_VALIDATION.md), run:

```bash
# Directory: $CYGNO_SRC; same common build/environment, fresh campaign directory.
cd "$CYGNO_SRC"
python3 internal/study/simulate.py --config internal/config/study/cygno-11x7-v5.json \
  --build "$CYGNO_BUILD" --output "$CYGNO_RUNS/internal-v5-production-NEW" \
  --primaries 10000000 --output-mode compact --jobs 1 --archive
```

10,000,000 primaries **per contribution** is the configured production target;
1M or 100k is an explicit `--primaries` override. Raise `--jobs` only within
allocated CPU/RAM/I/O resources (e.g. 16 for 16 independent contributions).
Each Geant4 process still has one worker. Add `--gas-bkg yes` to smoke or production commands to include both gas sources;
omitting it or using `--gas-bkg no` selects materials only. Use separate output
directories for the two choices. Both analyses discover gas sources from the
saved matrix, without another flag. Repeat the identical command to resume;
failed jobs require `--retry-failed`. Scientific identity changes require a new
campaign directory. See [operation, storage and recovery](docs/WORKFLOW.md).

The executable defaults to v5 in both modes; the runner always passes the
configured model. Historical workflows are documented separately in
[model history](../docs/history/DETECTOR_MODELS.md).

## Cluster

Use [the cluster recipe](docs/WORKFLOW.md#cluster-entry-point), which defines every
wrapper variable and invokes **`internal/cluster/run.sh`**. It uses the same
build, config and production rules as above. For the private workspace and CNAF
storage paths, see [common setup](../docs/SETUP.md). This internal cluster
entry point still needs accessible source/build/storage. Smoke and
qualification campaigns (up to about 100k primaries per contribution) can
instead run as **one CNAF Tier1 queue job**; see
[internal campaigns on the queue](../condor/README.md#6-internal-campaigns-one-job--one-complete-campaign).
Production campaigns are too large for one job's upload and stay on this recipe.

## C++ ROOT compact analysis

The standalone [native ROOT guide](analysis/common_c++/README.md#compile) gives
complete compile/run commands, including CNAF ROOT 6.30.02 and ROOT 6.40.04
link differences. It compiles `AnalyzeCompactCampaign` separately from Geant4
into `CYGNO_ANALYSIS_BIN`; no Geant4 or Python is needed on the ROOT worker.

Use the complete unpacked compact campaign above as input and a **new** analysis
directory. The analyzer checks the matching matrix; v5 also needs `--scenario FILE`. Raw, both, partial campaigns and
archives are not native inputs; use Python for those storage modes. Output
includes `analysis.root`, historical Figure 7.5/7.6 spectra, topology figures,
`summary.txt`, `cutflow.md` and normalization provenance. The extra topology
selections are native-analysis studies; Python's canonical report retains the
two historical selections.

## Python analysis (v4 and older)

Create/activate the [shared Python environment](../docs/SETUP.md#python-analysis-environment-either-workflow),
then run either input form below (different outputs):

```bash
# Directory: $CYGNO_SRC on the analysis machine; Python venv active.
cd "$CYGNO_SRC"
python internal/study/analyze.py --input "$CYGNO_RUNS/internal-v4-production-NEW" \
  --output "$CYGNO_ANALYSIS_RUNS/internal-v4-python-NEW"
python internal/study/analyze.py --input "$CYGNO_RUNS/internal-v4-production-NEW.tar.gz" \
  --output "$CYGNO_ANALYSIS_RUNS/internal-v4-python-archive-NEW"
```

Python accepts raw/compact/both, verifies full artifact integrity, and checks
raw/compact parity for both. It writes spectra/tables JSON/text, `table7.2.csv`,
`table7.3.csv`, `figure7.5.png/.pdf`, `figure7.6.png/.pdf`, copied `campaign.json`
and `analysis-manifest.json`. `--allow-partial` permits labeled diagnostics only
(exit 2). Actual generated counts and constructed masses/pieces normalize each
source before category summation. Both analyses preserve the simulation matrix
and separately record `normalization-scenario.json`.

## Scientific references and compatibility

- [Complete geometry/material tables](../docs/SINGLE_MODULE_GEOMETRY.md) and [source provenance](docs/STUDY_SOURCES.md): activities, upper limits, proxies, omitted isotopes and the solid EFCu cathode and physical-lens per-piece activity.
- [Workflow contract](docs/BACKGROUND_STUDY.md), [output/timing](docs/OUTPUT.md), [analysis semantics](docs/ANALYSIS.md), [notebooks](analysis/README.md).
- [Known issues](docs/KNOWN_ISSUES.md) and [development/reference checks](docs/DEVELOPMENT.md).

`analysis`, `study`, `config`, `macros`, `legacy`, `validation` and several guides
are intentional relative symlinks to their historical locations. Keep them when
copying the checkout; root paths remain supported. `macros` exposes `config/cygno`;
`legacy` contains historical combined workflows, not production defaults.
The stable `GEMsPolyimide` ID denotes GEM PMMA cores in v4 and v5; PMMA50 is a
study choice, not a claim about installed CYGNO foils. Internal physics is
`QGSP_BIC_EMZ + G4RadioactiveDecayPhysics`, unshielded. Retained grouping,
first-position fiducialization and heavy-ion stopping are internal assumptions;
use External for environmental neutron recoil transport.
