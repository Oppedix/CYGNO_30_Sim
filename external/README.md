# External — LNGS hall gammas inside a water tank

Pictures: [the water tank and one simulated run](../visuals/external.md).

An independent workflow using the [common Geant4 build](../README.md), geometry
and materials. It simulates radiation arriving **from the hall** (gammas, and
optionally neutrons) instead of the detector's own radioactivity. By default
the detector stands in a **water tank** the size of the XENONnT tank; a 20 cm
copper box and no shield remain selectable with one flag.

Both modes default to **`cygno-optics-v5`**, with the lenses, windows, ports and
copper barrels described in
[v5 optics](../docs/SINGLE_MODULE_GEOMETRY.md#v5-optics-windows-and-vessel).
v5 campaigns are analysed with the native ROOT analyzer only, and without
`--scenario`, because internal activities do not enter an external run.
`--model cygno-copper-cathode-v4` stays selectable. Both have one solid copper cathode
with the unchanged 60 µm envelope; only GEMs have 50 µm PMMA cores and 5 µm
copper skins. The common vessel is **electroformed copper (`G4_Cu`, 8.96 g/cm³)**,
with closed **5 mm walls**. External transport uses GPS sources only and never
schedules internal radioactive components. The supplied Hall C gamma and neutron
inputs are explicit **proxy scenarios**, not validated site predictions; see
[physics and source provenance](docs/PHYSICS.md).

## What is simulated

- **Source sphere.** Each event is one primary started on an imaginary sphere
  (a surface, not a material object) centred on the detector and enclosing the
  whole shield. Start points are uniform on the sphere; directions point inward
  with a cosine law. That is how an isotropic hall flux crosses a closed
  surface, so the sphere represents the hall flux from all directions. Primaries
  that miss the detector are kept and counted.
- **Rate and live time.** The incident rate is flux × sphere area,
  Φ × 4πR² for the supplied inward-current gamma flux Φ = 0.46 cm⁻² s⁻¹. N
  primaries represent a live time N / (Φ × 4πR²). For the default water tank
  R = 7103.57 mm, so the rate is 2.917 × 10⁶ s⁻¹ and **10⁹ primaries are
  342.8 s of hall exposure** (copper or no shield: R = 4672.48 mm,
  1.262 × 10⁶ s⁻¹, 792.4 s). Analyses read R from the campaign.
- **Shield.** One of the three options below.
- **Physics.** `QGSP_BIC_HP_EMZ + G4RadioactiveDecayPhysics`. The gas steps
  are written and grouped exactly as in internal mode (see
  [Analysis](#analysis-same-as-internal)); no quenching, readout or trigger.

| Shield | Select with | What is built | Source radius (`cygno-11x7-v1`) |
|---|---|---|---|
| Water tank (**default**) | nothing, or `--shield water-tank` | `G4_WATER` cylinder, Ø 9.6 m × 10.2 m, axis vertical (y), centred on the detector; an air cavity holds vessel and cameras | 7103.57 mm |
| Copper box | `--shield copper20` | Four closed 5 cm `G4_Cu` box shells (20 cm) around the same air cavity | 4672.48 mm |
| None | `--shield none` | Detector in air (control) | 4672.48 mm |

The air cavity is the detector envelope including the outside cameras plus
10 mm on each side. For `cygno-11x7-v1` with v5 that leaves about 2.27 m of water above
and below the vessel, 2.0 m at the sides, 3.33 m in front of and behind the
cavity, and at least 1.65 m at the cavity's vertical edges (the tank is
round, the cavity a box). **Not modelled:** any housing wall around the cavity,
the steel tank wall, the tank floor/roof or supports, a muon veto, the hall or
rock. `legacy-25x3` (12.6 m long) does not fit and is rejected; use
`--shield copper20` or `none` for it. All dimensions and per-layout water
thicknesses are in [external shields](../docs/EXTERNAL_SHIELDING.md).

**Not simulated:** muons and muon-induced neutrons; radioactivity of the water,
the steel, the copper shield or the cavity air (no radon); variance reduction or
biasing. **Neutrons are not run with the water tank:** about 2 m of water is
expected to moderate and capture the rock neutrons, so brute-force transport
would return essentially no detector hits for any affordable number of
primaries. This is a stated expectation, not a simulated result. The neutron
config is kept for HP transport qualification and for `--shield copper20` or
`none` studies.

## Checkout and common build

Follow [setup](../docs/SETUP.md) in order: connect/open a terminal, clone in the
chosen parent, define `CYGNO_SRC`, `CYGNO_BUILD`, `CYGNO_RUNS`, activate Geant4,
and compile `rdecay01` plus `geometry_quantities` once. Separate examples cover
local, private Linux and CNAF. Reuse the Internal build on the same machine.
Simulation needs Python ≥3.10 and matching Geant4 datasets including G4NDL,
not CERN ROOT. All commands below start from the repository root.

## Smoke simulation

One campaign is one source spectrum and one worker. Qualify gamma on the target
machine; the supplied config already selects the water tank:

```bash
# Directory: $CYGNO_SRC; common Geant4 environment/build from setup.
cd "$CYGNO_SRC"
python3 external/study/simulate.py --config external/config/hall-c-gamma-2026-proxy.json \
  --build "$CYGNO_BUILD" --output "$CYGNO_RUNS/external-gamma-water-smoke-NEW" \
  --primaries 1000 --output-mode compact
```

Copper box instead: the same command with `--shield copper20` and a different
output directory, e.g. `"$CYGNO_RUNS/external-gamma-cu20-smoke-NEW"`. Every
shield needs its own campaign directory; the runner refuses to mix them.

The runner passes model, shield and layout to its environment probe, the
transport and the geometry export, and checks logs, receipts and ROOT metadata
(`Shielding`, `SourceRadius_mm`). `--output-mode both` enables Python
same-transport parity checks in a separate diagnostic campaign. `--dry-run`
prints the macro without transporting particles. Never reuse an old campaign
directory for a changed model or shield. Historical read-only compatibility is
isolated in [model history](../docs/history/DETECTOR_MODELS.md).

## Production campaign

After geometry/GPS checks, gamma smoke, accounting, raw/compact parity and
physical-input review on the target environment, choose explicit statistics.
The count below is a **configurable example**, not a validated precision
target; the supplied configs default to 1000 primaries.

```bash
# Directory: $CYGNO_SRC; qualified common environment, fresh campaign directory.
cd "$CYGNO_SRC"
python3 external/study/simulate.py --config external/config/hall-c-gamma-2026-proxy.json \
  --build "$CYGNO_BUILD" --output "$CYGNO_RUNS/external-v5-gamma-water-production-NEW" \
  --primaries 1000000 --output-mode compact
```

Add `--shield copper20` (new directory) for the copper box. Review the
configured 3600 s timeout before scaling statistics; a changed config requires
a new campaign. Repeat an identical command to verify/reuse complete output; add
`--retry-failed` after failure/interruption. A separate `--seed` and new output
allow independent replicates. There is no external `--mode production` or
internal decay preflight. See [validation](docs/VALIDATION.md).

Neutron campaigns, only with `--shield copper20` or `--shield none`, use
`external/config/hall-c-neutron-wulandari-proxy.json` in the same command. The
local macOS neutron Cu-capture failure ([known issues](../docs/KNOWN_ISSUES.md#external-mode-qualification))
remains open; qualify HP neutron transport on the target Linux environment.

## Cluster

Use [the cluster recipe](docs/WORKFLOW.md#cluster-entry-point), which defines every
wrapper variable and invokes **`external/cluster/run.sh`**. It uses the same
build/configs and one CPU per invocation; extra arguments such as
`--shield copper20` pass to the runner. For the private workspace and CNAF
storage paths, use the [CNAF submission guide](../condor/README.md). The proven
CYGNO site scripts transfer frozen assets and return S3 campaign archives; no
private workspace or campaign mount is required on workers. For combined
replicas, see the [logical campaign joiner](merge/README.md).

## Analysis: same as internal

An external campaign is analysed with the **internal analysis**: the same
grouping, cuts, tables and figures. Only the normalization and the labels change.

- **What a group is.** Transport writes the gas steps through the same
  historical state machine as internal campaigns
  ([output contract](../docs/OUTPUT.md)): only e-, e+ and alpha steps are kept,
  and consecutive steps are merged by creator process, last ion and ionization.
  A group is not a primary, not a track and not a physical interaction; one
  primary can make several groups.
- **What is counted.** e-/e+ groups, as for internal. Rates are **groups per
  year, not primaries per year**. Errors are Poisson group counts.
- **Cuts.** No cut; historical first-position 20 mm fiducial cut. The native ROOT
  analyzer adds the two nested topology cuts: exactly one active gas volume, then
  no prompt spatially separated site in another e-/e+ group of the same event
  (`--coincidence-ns`, default 1 ns; separation > 10 mm).
- **Windows and bins.** All, E > 10 keV, 10 < E ≤ 400 keV, underflow, 0–2000 keV,
  overflow; 900 bins over 0–2000 keV.
- **One category.** `External gamma` or `External neutron`, from the config
  particle. There are no published reference values for an external spectrum,
  and the internal Tables 7.2/7.3 references are never shown.
- **Scale.** `incident_rate_s × 31536000 / generated primaries`, the same for
  every group. For a [join](merge/README.md), generated primaries are summed over
  the joined campaigns, and each campaign stays a separate contribution, so
  groups and topology cuts never mix events from two campaigns.
- **Neutrons.** Nuclear recoils (and other ions or protons) never form a
  group, so neutron-induced nuclear-recoil deposits are **not** in the compact
  output or in these spectra, exactly as in internal campaigns. Only the e-/e+
  part of a neutron run (for example from capture gammas) is counted. Raw output
  keeps every step.
- **Old campaigns.** External campaigns written before this convention
  (processing `external-track-volumes-v1`, one group per track) are refused by
  both analyzers with a message asking for a fresh external campaign. They
  cannot be reanalysed.

### Python (v4 and older)

The Python analysis refuses v5 campaigns; use native ROOT for them.

Create/activate the [shared Python environment](../docs/SETUP.md#python-analysis-environment-either-workflow),
then analyze the complete campaign or join:

```bash
# Directory: $CYGNO_SRC on the analysis machine; Python venv active.
cd "$CYGNO_SRC"
python external/analysis/analyze.py --input "$CYGNO_RUNS/external-v5-gamma-water-production-NEW" \
  --output "$CYGNO_ANALYSIS_RUNS/external-gamma-water-python-NEW"
```

It writes the same files as the internal `study/analyze.py`: `spectra.json`,
`table7.2.csv`, `table7.3.csv`, `tables.json`, `tables.txt`, `figure7.5` (no cut)
and `figure7.6` (fiducial) in PNG and PDF, `campaign.json` and
`analysis-manifest.json`. Titles and the status line say external, particle and
shield. Python accepts raw, compact or both **unpacked directories**, verifies
every checksum and track relationship, and for `both` checks raw/compact parity
exactly as for internal. [Transfer instructions](docs/WORKFLOW.md#provenance-attempts-and-transfer)
retain the entire campaign and verify an ordinary archive before unpacking.

### Native ROOT

The internal analyzer [`AnalyzeCompactCampaign`](../analysis/common_c++/README.md#compile)
detects an external campaign or join and needs no other option:

```bash
"$CYGNO_ANALYSIS_BIN/AnalyzeCompactCampaign" "$CYGNO_RUNS/external-v5-gamma-water-production-NEW" \
  "$CYGNO_ANALYSIS_RUNS/external-gamma-water-root-NEW" [--coincidence-ns VALUE]
```

It needs compact or both output, and writes the same files as for internal:
`summary.txt`, `cutflow.md` with the four nested selections, `analysis.root`,
`figure7.5`, `figure7.6`, `figure_multivolume_veto`, `figure_multisite_veto` and
the extra stacks/overlays under `figures/`. It checks campaign identity,
accounting and `SimulationMetadata` (mode, shield, physics list, source and
shield hashes, source radius) but, like the internal one, does not hash files;
run the Python analysis or `external/merge/merge.py --verify` for that. For the
same v4 campaign, both analyzers give identical counts, rates and spectra for the
no-cut and fiducial selections.

## Scientific references and boundaries

- [External shields and source sphere](../docs/EXTERNAL_SHIELDING.md), [physics/flux provenance](docs/PHYSICS.md), [output/normalization](docs/OUTPUT.md), [validation and limitations](docs/VALIDATION.md).
- [Common geometry](../docs/SINGLE_MODULE_GEOMETRY.md).
- `config/` holds flux/hall/energy probabilities; `macros/` holds standalone examples; the runner generates exact campaign macros.
- `study/` runs campaigns, `merge/` joins them, `analysis/` holds only the external identity checks and normalization; grouping, cuts and reports are the internal ones in [`analysis/`](../analysis/README.md). No detector or CAD is copied here.

Gamma combines a 2026 Hall C integral with a cropped historical shape; neutron
bins use Hall C dry Wulandari integrals with a provisional scalar-flux convention.
Do not transfer rates to Hall F or claim a 2026 measured spectral shape.
Normalization uses saved flux/surface conventions and actual generated primaries,
never internal component activities/masses. No quenching, response, efficiency,
trigger or calibrated NR/ER discrimination is included. Small or zero samples
cannot constrain a shielded rate; software success alone is insufficient.
No external rate has been produced with the water tank yet.
