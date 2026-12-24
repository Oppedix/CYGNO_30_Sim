# The ROOT analyzer

How to compile and run `AnalyzeCompactCampaign`, which turns a finished campaign into spectra,
tables and figures. What it computes is explained in [analysis](../../docs/ANALYSIS.md).

It is one C++ file. It needs ROOT with RooFit (used only to read JSON), and no Geant4 or
Python. It reads internal campaigns, external campaigns and external joins.

## Compile

Activate ROOT and set the [variables](../../docs/SETUP.md#variables). Then, with **ROOT 6.40**:

```bash
cd "$CYGNO_SRC"
c++ -O3 -std=c++17 -ffp-contract=off analysis/common_c++/AnalyzeCompactCampaign.cpp -I. \
  $(root-config --cflags --libs) -lRooFitHS3 \
  -o "$CYGNO_ANALYSIS_BIN/AnalyzeCompactCampaign"
```

With **ROOT 6.30** (CNAF) add one more library:

```bash
cd "$CYGNO_SRC"
c++ -O3 -std=c++17 -ffp-contract=off analysis/common_c++/AnalyzeCompactCampaign.cpp -I. \
  $(root-config --cflags --libs) -lRooFitHS3 -lRooFitJSONInterface \
  -o "$CYGNO_ANALYSIS_BIN/AnalyzeCompactCampaign"
```

- Compile again after you change the ROOT version or update the code.
- Keep `-ffp-contract=off` and never add `-ffast-math`: the results are compared bit by bit with
  the Python version.
- Tested versions: 6.40.04 (Mac), and 6.30.02 (Linux, GCC 11.4) before the v5 part was added. ROOT may change the JSON reader in other versions; then [run the tests](../../docs/VALIDATION.md#run-the-tests).

## Run

```text
AnalyzeCompactCampaign CAMPAIGN NEW_OUTPUT [--scenario FILE]... [--coincidence-ns VALUE]
```

An internal campaign with both scenarios:

```bash
"$CYGNO_ANALYSIS_BIN/AnalyzeCompactCampaign" "$CYGNO_RUNS/internal-v5" \
  "$CYGNO_ANALYSIS_RUNS/internal-v5" \
  --scenario config/study/scenarios/measured.json --scenario config/study/scenarios/optimistic.json
```

An external campaign or join:

```bash
"$CYGNO_ANALYSIS_BIN/AnalyzeCompactCampaign" "$CYGNO_RUNS/external-test" \
  "$CYGNO_ANALYSIS_RUNS/external-test"
```

| Argument | Meaning |
|---|---|
| `CAMPAIGN` | directory of a **complete, unpacked** campaign; internal: `compact` only, external: `compact` or `both` |
| `NEW_OUTPUT` | a directory that does not exist yet, outside the campaign |
| `--scenario FILE` | the 12 [lens and window activities](../../docs/SOURCES.md#scenarios). Required for internal v5; refused for external and older models. |
| `--coincidence-ns VALUE` | time window of [cut 3](../../docs/ANALYSIS.md#cuts); default 1 ns, our production results use 10000 |

The campaign is not changed. Exit code 0 is success, 1 is an error with a message. The output is
first written to a directory ending in `.partial` and renamed at the end; after a failure, delete
`NEW_OUTPUT` and `NEW_OUTPUT.partial` and try again.

The data are read once, whatever the number of results:

| Campaign | Results in `NEW_OUTPUT` |
|---|---|
| external, or internal with one scenario | directly there |
| internal with several scenarios | `measured/`, `optimistic/`: same simulated counts, other scales for the lenses and windows |
| internal [with gas](../../docs/GAS_BACKGROUNDS.md) | `with-gas/` and `without-gas/`, inside each scenario if there are several |

## Output files

| File | Content |
|---|---|
| `cutflow.md` | **start here**: counts, rates and efficiencies after each cut, per contribution and category, for all energies. The last table adds E > 10 keV and 10–400 keV |
| `figure7.5` | spectrum without cuts |
| `figure7.6` | after the 20 mm fiducial cut |
| `figure_multisite_veto` | after all cuts, with the coincidence cut |
| `figures/stacks/` | the same three, zoomed to 0–100 keV and 100–2000 keV |
| `figures/overlays/` | total before and after the cuts |
| `summary.txt` | everything used: input files, activities, quantities, scales, all windows |
| `analysis.root` | histograms and trees, see below |
| `scenario.json`, `normalization-scenario.json` | the scenario used (internal only) |

All figures are PNG and PDF, in counts per keV per year. The categories are stacked from the
smallest to the largest in the range shown.

In `cutflow.md`, the step efficiency compares with the cut before, and the cumulative one with no cut.
For categories and totals they are ratios of rates.

## Inside `analysis.root`

```text
no_cut/                       the same for each of the 3 cuts
  categories/<category>       spectrum, counts / keV / year
  total                       sum of the categories
contributions/<contribution>/ raw_no_cut, raw_fiducial_20mm, …: simulated counts, not scaled
SelectionEnergyWindows        tree: Contribution, Category, Selection, Window, Count, RatePerYear, VariancePerYear2
ExactEnergyWindows            tree: the same for the first two cuts, with Fiducial = 0 or 1
Normalization                 tree: activity, quantity, simulated primaries, scale, input file
provenance/                   campaign, matrix, geometry, scenario, settings, ROOT version
```

In the spectra, the underflow and overflow bins are in counts per year, not per keV.
[Take rates from the trees](../../docs/ANALYSIS.md#energy-windows-and-histograms), not from the bins.
Example, in ROOT started from `$CYGNO_ANALYSIS_RUNS`:

```cpp
TFile f("internal-v5/measured/analysis.root");
f.Get<TH1D>("no_cut/total")->Draw("HIST");
f.Get<TTree>("SelectionEnergyWindows")->Scan("Contribution:Count:RatePerYear",
    "Selection==\"fiducial_20mm\" && Window==\"gt10_le400\"");
```

## What it checks, and what it does not

The analyzer stops if something does not fit together: a missing contribution, a job that is not
complete, another layout or geometry, a wrong number of simulated particles, activities that differ
from the known ones, or a scenario with missing or additional entries.

It **trusts the content of the ROOT files** and does not compute their checksums, because that is slow. To check them:

- internal: restoring an [archive](../../internal/README.md#6-archive-and-move) checks everything;
- external: `python3 external/merge/merge.py --output JOIN --verify --full`, or restoring an archive.

Masses and gas positions come from the campaign, so older campaigns can still be analysed if their
activities have not changed. A campaign cannot be changed to another model or matrix; simulate again.

## Change the analysis

The file has seven numbered sections, from reading the campaign to drawing. The cuts are in
section 5 and in `fillEvent`. [`analysis/common/topology.py`](../common/topology.py) and
[`spectra.py`](../common/spectra.py) are independent Python versions of the same rules. If you change
a rule, change both and run `tests/test_topology.py`, which compares every bin
([how](../../docs/CODE_GUIDE.md#change-recipes)).
