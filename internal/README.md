# Internal background: radioactivity of the detector itself

How to simulate the radioactive decays in the detector parts and turn them into
a background spectrum. First do the [setup and build](../docs/SETUP.md).

A **campaign** is one directory with one job per **contribution**. A contribution
is one isotope chain in one part, for example `Windows_K40`. The default detector
(`cygno-optics-v5`, layout `cygno-11x7-v1`) has **33 contributions**, or 35 with
the gas isotopes C14 and Rn222. The parts and activities are in
[sources](../docs/SOURCES.md). The detector stands in air, without water tank or copper box.

> **Design assumption: ALL copper parts (vessel, lens barrels, cathodes, GEM skins, field-cage strips) are radiopure electroformed copper (EFCu), 0.131 uBq/kg U238 and 0.034 uBq/kg Th232, from thesis Table 7.1; this is not an assay of CYGNO parts, and K40 and cosmogenic activation (e.g. Co60) are not included.**

## 1. Look at what will run

This prints the Geant4 macro of every contribution and simulates nothing:

```bash
cd "$CYGNO_SRC"
python3 study/simulate.py --config config/study/cygno-11x7-v5.json --list
```

Always give `--config`. Without it the runner uses `samuele.json`, which is v5 in
the 25x3 layout.

## 2. Small test

**On Linux**, a complete campaign with 1000 decays per contribution:

```bash
python3 study/simulate.py --config config/study/cygno-11x7-v5.json \
  --build "$CYGNO_BUILD" --output "$CYGNO_RUNS/internal-test" \
  --primaries 1000 --output-mode compact --jobs 4
```

The runner first simulates four decay chains (the **preflight**) and stops if
Geant4 cannot run them. It does this for every new campaign.

**On a Mac** the preflight fails ([PART122](../docs/KNOWN_ISSUES.md#radioactive-decay-stops-on-macos-part122)),
so no campaign can start. You can still run one K40 job by hand:

```bash
python3 study/simulate.py --config config/study/cygno-11x7-v5.json --primaries 10000 \
  --output-mode compact --only Windows_K40 --macros-dir "$CYGNO_RUNS/k40-test"
(cd "$CYGNO_RUNS/k40-test" && "$CYGNO_BUILD/rdecay01" Windows_K40.mac 1 \
  --layout cygno-11x7-v1 --output-mode compact)
ls "$CYGNO_RUNS"/k40-test/outfiles_V2/compact*.root
```

The analyzer needs a complete campaign and does not accept this single file.

## 3. Production

```bash
python3 study/simulate.py --config config/study/cygno-11x7-v5.json \
  --build "$CYGNO_BUILD" --output "$CYGNO_RUNS/internal-v5" \
  --primaries 10000000 --output-mode compact --jobs 16 --archive
```

| Option | Meaning |
|---|---|
| `--primaries N` | decays **per contribution**; 10⁷ if omitted |
| `--output-mode compact` | needed by the ROOT analyzer; the default is `raw` ([formats](../docs/OUTPUT.md)) |
| `--jobs N` | contributions run at the same time, one CPU each; default 1 |
| `--gas-bkg yes` | adds [C14 and Rn222 in the gas](../docs/GAS_BACKGROUNDS.md). The analysis then gives both results, with and without gas |
| `--only ID ...` | runs only these contributions; you can add the others later |
| `--archive` | also writes `internal-v5.tar.gz` and its checksum |

Exit code: 0 all contributions complete, 2 some missing (1 with `--archive`), 1 error, 130 interrupted.
Pass the [gates before production](../docs/VALIDATION.md#gates-before-production) first.

## 4. Resume

- **Interrupted?** Repeat the same command. Finished jobs are checked and kept,
  the interrupted ones start again. Ctrl-C is safe.
- **A job failed?** The others continue. Read `jobs/ID/attempt-NNNN/simulation.log`,
  then repeat the command with `--retry-failed`.
- **The preflight failed?** Fix the environment and start a new campaign.
- Only `--jobs`, `--only`, `--retry-failed` and `--archive` may change. Other options, code, build and
  environment must be identical: use a terminal prepared in the same way, **without** ROOT or the Python
  packages if they were not active before. Otherwise start a new campaign ([why](../docs/OUTPUT.md#campaign-identity)).

Nothing is overwritten: each try has its own `attempt-NNNN` directory.

## 5. On a cluster node

On a node you have been given (for example a CNAF Jupyter terminal),
[`cluster/run.sh`](cluster/run.sh) runs the same command from variables:

```bash
export CYGNO_CAMPAIGN=internal-v5 CYGNO_PRIMARIES=10000000 CYGNO_JOBS=16
bash internal/cluster/run.sh --archive
```

It needs `CYGNO_SRC`, `CYGNO_BUILD` and `CYGNO_RUNS` from the setup. Optional:
`CYGNO_CONFIG` (default 11x7, v5), `CYGNO_OUTPUT_MODE` (default `compact`),
`CYGNO_PYTHON` (default `python3`). If `G4LAB` is set, it activates that workspace.
Other arguments go to the runner. Never start two runners on one campaign.

This is the way to run production. The [CNAF queue](../condor/README.md#6-internal-campaigns)
can take a whole small campaign, up to about 100,000 decays per contribution.

## 6. Archive and move

To archive a finished campaign later:

```bash
python3 -m study.archive --input "$CYGNO_RUNS/internal-v5"
```

The archive holds everything: data, logs, macros, source code and checksums.
Incomplete campaigns are refused. Copy `internal-v5.tar.gz` **and** its
`.sha256`, then unpack and check it at the destination in one step:

```bash
python3 condor/campaign_transfer.py restore /path/to/internal-v5.tar.gz "$CYGNO_RUNS/internal-v5"
```

## 7. Analyse

[Compile the analyzer](../analysis/common_c++/README.md#compile) once, then:

```bash
"$CYGNO_ANALYSIS_BIN/AnalyzeCompactCampaign" "$CYGNO_RUNS/internal-v5" \
  "$CYGNO_ANALYSIS_RUNS/internal-v5" \
  --scenario config/study/scenarios/measured.json --scenario config/study/scenarios/optimistic.json
```

The lens and window activities are chosen here, not in the simulation, so one
campaign serves both [scenarios](../docs/SOURCES.md#scenarios). The data are read once, and each
scenario gets its own directory in the output. The campaign must be complete,
unpacked and `compact`. The [analysis page](../docs/ANALYSIS.md) explains the results.

`analysis`, `config`, `legacy`, `macros`, `study` and `validation` in this directory
are links to the directories of the same content at the root; keep them.
