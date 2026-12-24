# Analysis code

Where each part of the analysis code is. For the default model you only need the
[ROOT analyzer](common_c++/README.md). What it computes is in [docs/ANALYSIS.md](../docs/ANALYSIS.md).

| Directory | What it is |
|---|---|
| [`common_c++/`](common_c++/README.md) | **`AnalyzeCompactCampaign`**, the ROOT analyzer for all campaigns |
| `common/` | Python: groups, cuts, normalization, tables and figures |
| `compact/` | Python: reads compact output; compares it with raw output |
| `raw/` | Python: reads raw output and makes the groups |
| `reference_cpp/` | the older ROOT programs from the thesis, with the present grouping; kept as a reference in the tests |

The Python code refuses v5. It is used to analyse [v4 campaigns](../docs/V4.md#python-analysis), and
in the tests as an independent check of the ROOT analyzer. The programs you start are
`study/analyze.py` and `external/analysis/analyze.py`.

    raw output ───── raw/ ──────┐
                                ├── groups ── common/ ── spectra, tables, figures
    compact output ─ compact/ ──┘

| Python file | Content |
|---|---|
| `common/model.py` | the group object that all readers give |
| `raw/preprocess.py` | the [grouping](../docs/ANALYSIS.md#groups), written independently of the simulation |
| `common/spectra.py` | energy, fiducial cut, windows, bins |
| `common/topology.py` | cut 3; used only by tests |
| `common/normalization.py` | scale of each contribution |
| `common/reporting.py` | tables and figures, with the published numbers of the thesis |

## Notebooks

Three notebooks explain the code step by step, with small invented data:

- [background analysis](common/CYGNO30_background_analysis_walkthrough.ipynb): from groups to spectra
- [compact output](compact/CYGNO30_compact_preprocessing_walkthrough.ipynb): from trees to groups
- [raw output](raw/CYGNO30_raw_preprocessing_walkthrough.ipynb): from steps to groups

They store the checksums of the code they show, and `tests/test_notebooks.py` fails if the code has
changed since. Then run them again:

```bash
python3 validation/execute_notebooks.py --output analysis
```
