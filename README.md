# CYGNO-30 simulation

A Geant4 simulation of the background in a CYGNO detector with 77 modules filled with He/CF4 gas, and
the ROOT program that turns it into spectra.

![The detector, opened](visuals/images/detector-open.png)

There are two kinds of simulation, with the same detector and the same program:

- **[Internal](internal/README.md)**: radioactivity of the detector parts. One simulation for each isotope chain in each
  part: 33 contributions (35 with the gas).
- **[External](external/README.md)**: gammas from the LNGS hall, with the detector in a water tank.

> **Design assumption: ALL copper parts (vessel, lens barrels, cathodes, GEM skins, field-cage strips) are radiopure electroformed copper (EFCu), 0.131 uBq/kg U238 and 0.034 uBq/kg Th232, from thesis Table 7.1; this is not an assay of CYGNO parts, and K40 and cosmogenic activation (e.g. Co60) are not included.**

## Quick start

Set the environment and the variables as in [setup](docs/SETUP.md), then build:

```bash
cmake -S "$CYGNO_SRC" -B "$CYGNO_BUILD" -DCMAKE_BUILD_TYPE=Release \
  -DGeant4_DIR="$Geant4_DIR" -DWITH_GEANT4_UIVIS=OFF -DBUILD_TESTING=OFF
cmake --build "$CYGNO_BUILD" --target rdecay01 geometry_quantities --parallel 4
```

A small external run (100,000 gammas, about 20 seconds):

```bash
cd "$CYGNO_SRC"
python3 external/study/simulate.py --config external/config/hall-c-gamma-2026-proxy.json \
  --build "$CYGNO_BUILD" --output "$CYGNO_RUNS/external-test" \
  --shield none --primaries 100000 --output-mode compact
```

A small internal run (**Linux only**; on a Mac see [this test](internal/README.md#2-small-test)):

```bash
python3 study/simulate.py --config config/study/cygno-11x7-v5.json \
  --build "$CYGNO_BUILD" --output "$CYGNO_RUNS/internal-test" \
  --primaries 1000 --output-mode compact --jobs 4
```

[Compile the analyzer](analysis/common_c++/README.md#compile), then analyse either of them:

```bash
"$CYGNO_ANALYSIS_BIN/AnalyzeCompactCampaign" "$CYGNO_RUNS/external-test" "$CYGNO_ANALYSIS_RUNS/external-test"
"$CYGNO_ANALYSIS_BIN/AnalyzeCompactCampaign" "$CYGNO_RUNS/internal-test" "$CYGNO_ANALYSIS_RUNS/internal-test" \
  --scenario config/study/scenarios/measured.json
```

Open `cutflow.md` and `figure7.5.png` in the output directory.

## I want to...

| | |
|---|---|
| see the detector | [pictures](visuals/README.md), [materials and activities](visuals/materials.md) |
| know the dimensions, volume names and copy numbers | [geometry](docs/GEOMETRY.md) |
| know which activities are used, and why | [sources](docs/SOURCES.md), [gas](docs/GAS_BACKGROUNDS.md), [hall gammas and neutrons](external/docs/PHYSICS.md) |
| run a simulation | [internal](internal/README.md), [external](external/README.md), [on the CNAF queue](condor/README.md) |
| join external runs | [join](external/merge/README.md) |
| understand the spectra and the cuts | [analysis](docs/ANALYSIS.md) |
| run the analysis | [ROOT analyzer](analysis/common_c++/README.md) |
| read the ROOT files myself | [output files](docs/OUTPUT.md) |
| know what can go wrong and what is assumed | [known issues](docs/KNOWN_ISSUES.md) |
| test the software, or prepare a production | [validation](docs/VALIDATION.md) |
| change something | [code guide](docs/CODE_GUIDE.md) |
| use the older model, v4 | [v4](docs/V4.md) |
| find an old report | [history](docs/history/README.md), [older code](legacy/README.md) |

**Not validated yet.** No complete campaign of the present model (v5) with U238 and Th232 has been run, and there is
no rate with the water tank. The results so far test the software; they are not a background prediction
([status](docs/VALIDATION.md#what-is-still-unproven)).
