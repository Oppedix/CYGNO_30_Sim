# External background: gammas from the laboratory hall

How to simulate the gammas that reach the detector from the LNGS hall and turn
them into a background spectrum. First do the [setup and build](../docs/SETUP.md).

![Gammas from the hall entering the water tank](../visuals/images/tank-event.png)

One campaign is one source spectrum, one shield and one CPU. Each event is one
gamma that starts on an imaginary sphere around the shield and flies inward, as
the hall gammas do. Most of them miss the detector; they count all the same,
because they fix the exposure time. No radioactivity of the detector or of the
shield is simulated here.

| Shield | Option | What is built |
|---|---|---|
| Water tank (default) | `--shield water-tank` | water cylinder, 9.6 m across and 10.2 m high, with the detector in an air cavity |
| Copper box | `--shield copper20` | closed copper box, 20 cm thick |
| None | `--shield none` | detector in air, for comparison |

The sources, the shield dimensions, the exposure time and what is **not** modelled
are in [physics](docs/PHYSICS.md).

## 1. Small test

Without shield, so that something reaches the gas (about 20 s, mostly start-up and checks):

```bash
cd "$CYGNO_SRC"
python3 external/study/simulate.py --config external/config/hall-c-gamma-2026-proxy.json \
  --build "$CYGNO_BUILD" --output "$CYGNO_RUNS/external-test" \
  --shield none --primaries 100000 --output-mode compact
```

This works on a Mac too. To see the macro without running it, add `--dry-run`.

## 2. Production

```bash
python3 external/study/simulate.py --config external/config/hall-c-gamma-2026-proxy.json \
  --build "$CYGNO_BUILD" --output "$CYGNO_RUNS/external-gamma-water-s1" \
  --primaries 1000000 --output-mode compact --seed 1001
```

| Option | Meaning |
|---|---|
| `--primaries N` | number of gammas, at most 2,147,483,647; the config has 1000 |
| `--shield`, `--model`, `--seed` | replace the value in the config |
| `--output-mode compact` | smallest output; `both` also keeps every step ([formats](../docs/OUTPUT.md)) |

10⁶ gammas are only **0.34 s** of exposure with the water tank and 0.79 s without
it, so real statistics need billions of gammas: run several campaigns with
different seeds and [join them](merge/README.md). With v4, 10¹¹ gammas through the water
(500 jobs) gave only 1839 groups.

Each campaign stops after `timeout_seconds` of its config, 3600 s. One gamma
through the water tank takes about 30 µs on a Mac, 85 µs on the CNAF Jupyter machine and 180 µs on
the CNAF queue, so that is 10⁸, 4 × 10⁷ and 2 × 10⁷ gammas. For longer runs, copy the config, raise that value and
pass your copy with `--config`.

**Neutrons**: use `hall-c-neutron-wulandari-proxy.json`, only with `--shield copper20`
or `none` ([why not with water](docs/PHYSICS.md#neutrons)). Test them on the
production machine first: on a Mac, neutron capture in copper
[stopped the program](../docs/KNOWN_ISSUES.md#neutron-capture-in-copper-stops-on-macos).

## 3. Resume

- Repeat the same command to check a finished campaign.
- After a failure or an interruption, repeat it with `--retry-failed`. The gammas
  start again from zero in a new `attempt-NNNN` directory; nothing is overwritten.
- A different shield, seed, number of gammas, code or build needs a new directory
  ([why](../docs/OUTPUT.md#campaign-identity)).

## 4. On a cluster node

[`cluster/run.sh`](cluster/run.sh) runs the same command from variables:

```bash
export CYGNO_CAMPAIGN=external-gamma-water-s1 CYGNO_PRIMARIES=1000000
bash external/cluster/run.sh --seed 1001
```

It needs `CYGNO_SRC`, `CYGNO_BUILD` and `CYGNO_RUNS` from the setup. Optional:
`CYGNO_CONFIG` (default: the gamma config), `CYGNO_OUTPUT_MODE` (default `compact`),
`CYGNO_PYTHON` (default `python3`). If `G4LAB` is set, it activates that workspace.
Other arguments go to the runner.

To send many campaigns to the CNAF queue, see the [queue guide](../condor/README.md).

## 5. Archive and move

Pack the whole campaign, not only the ROOT file, and do it **before** you
[join](merge/README.md), because packing adds a file to the campaign:

```bash
python3 condor/campaign_transfer.py pack "$CYGNO_RUNS/external-test" "$CYGNO_RUNS/external-test.tar"
```

Copy `external-test.tar` **and** `external-test.tar.sha256`. At the destination,
this checks and unpacks them:

```bash
python3 condor/campaign_transfer.py restore /path/to/external-test.tar "$CYGNO_RUNS/external-test"
```

## 6. Analyse

[Compile the analyzer](../analysis/common_c++/README.md#compile) once, then:

```bash
"$CYGNO_ANALYSIS_BIN/AnalyzeCompactCampaign" "$CYGNO_RUNS/external-test" \
  "$CYGNO_ANALYSIS_RUNS/external-test"
```

It recognises an external campaign, or a join, by itself. The counting, cuts and
plots are the [same as for internal](../docs/ANALYSIS.md); only the scale differs:
flux instead of activity. `--scenario` is refused, because detector activities do
not enter. Raw-only campaigns are not accepted.

Remember two limits: results are **groups per year, not gammas per year**, and
nuclear recoils made by neutrons are not counted.

The analyzer refuses campaigns made until 24 December 2026, because their
[grouping](../docs/ANALYSIS.md#difference-from-the-thesis) was different.
