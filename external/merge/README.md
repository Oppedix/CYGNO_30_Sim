# Join external campaigns

How to combine several finished external campaigns into one larger sample. Internal
campaigns cannot be joined.

You need the [Python packages](../../docs/SETUP.md#python-packages), not Geant4.
The campaigns must differ only in seed and number of particles.

```bash
cd "$CYGNO_SRC"
python3 external/merge/merge.py --output "$CYGNO_RUNS/external-gamma-water-joined" \
  --inputs "$CYGNO_RUNS/external-gamma-water-s1" "$CYGNO_RUNS/external-gamma-water-s2"
"$CYGNO_ANALYSIS_BIN/AnalyzeCompactCampaign" "$CYGNO_RUNS/external-gamma-water-joined" \
  "$CYGNO_ANALYSIS_RUNS/external-gamma-water-joined"
```

The join is a small directory with a `campaign.json` that holds the **absolute paths** of
its members. No ROOT data are copied and the members are not changed. **Do not move, edit,
pack, delete or run the members again.** If you must, make a new join afterwards.

To check a join, with all checksums, and with `--full` also every event relation:

```bash
python3 external/merge/merge.py --output "$CYGNO_RUNS/external-gamma-water-joined" --verify --full
```

The ROOT analyzer does not check the checksums of the files, so run this check once before
an important analysis.

## How a join is counted

With N the total number of simulated particles of all members:

    scale [per year] = particles per second × 31,536,000 / N
    rate             = (sum of groups) × scale
    variance         = (sum of groups) × scale²

Each member is grouped and cut on its own. Event numbers start from 0 in every member, so
this keeps events of different members apart. Particles without any hit stay in N. In the
analysis output the members are called `<config id>_m1`, `_m2`, … in the order you gave.

## What is refused

- Members that are incomplete, raw-only, or already a join.
- The same campaign or ROOT file twice, or **two members with the same seed** (the two
  seeds that Geant4 really used are compared too).
- Members that differ in particle, spectrum, flux, layout, model, shield, output mode,
  Geant4 version, datasets or simulation code. Name, number of particles, seed and time
  limit may differ. A different Git commit is fine if the simulation code is the same.
- Members whose executables differ, unless the saved build records prove that only analysis
  code changed and that compiler, flags, Geant4 and libraries are the same. Campaigns
  from the [CNAF queue](../../condor/README.md) share one executable and one build record.
- Links inside a member directory.

There is no option to force a join: leave the refused campaign out. If a join fails, its
`.partial` directory stays for inspection and no join is written.
