# Validation

How to test the software, what the tests check, what to do before a production, and what is still
unproven.

## Run the tests

You need Geant4, ROOT **with its Python module** (`python3 -c "import ROOT"` must work) and the
[Python packages](SETUP.md#python-packages), all active in one terminal. Build everything, tests included:

```bash
cmake -S "$CYGNO_SRC" -B "$CYGNO_BUILD-tests" -DCMAKE_BUILD_TYPE=Release \
  -DGeant4_DIR="$Geant4_DIR" -DPython3_EXECUTABLE="$(command -v python3)" \
  -DWITH_GEANT4_UIVIS=OFF -DBUILD_TESTING=ON -DCYGNO_BUILD_ANALYSIS=ON
cmake --build "$CYGNO_BUILD-tests" --parallel 4
ctest --test-dir "$CYGNO_BUILD-tests" --output-on-failure -j 6
```

Then the Python tests, up to six files at the same time (about 90 seconds):

```bash
cd "$CYGNO_SRC"
export CYGNO_ACRYLIC_BUILD="$CYGNO_BUILD-tests" CYGNO_TRANSPORT_BUILD="$CYGNO_BUILD-tests"
export CYGNO_REFERENCE_BUILD="$CYGNO_BUILD-tests"
(cd tests && ls test_*.py) | xargs -P 6 -n 1 python3 -m unittest discover -s tests -p
```

`CYGNO_ACRYLIC_BUILD` adds the tests that build the geometry, `CYGNO_TRANSPORT_BUILD` those that run a few
decays, `CYGNO_REFERENCE_BUILD` the comparison with the older ROOT programs. Without them, or without ROOT,
these tests are **skipped, not passed**: look for `skipped` in the output. One test is always skipped unless you ask
for it: real C14 and Rn222 decays, with `CYGNO_GAS_TRANSPORT_BUILD` (it fails on a Mac).

## What the tests check

| Tests | They check |
|---|---|
| `optics_v5*` | v5: no overlaps, masses and numbers of lenses, windows and barrels, free light path from the GEM to every lens, uniform sources |
| `detector_v5`, `source_and_mass_v5` | v5: the 33 contributions, scenarios, masses, number of pieces, refused layouts |
| `external_v5_*`, `external_*` | shield sizes and materials, no overlaps, flux on the sphere (position, angle, energy), recoil nuclei not stopped |
| `detector_v4`, `geometry`, `layout_*`, `source_and_mass*`, `acrylic_geometry` | the same for v4 and older models |
| `uniform_volume`, `chain_boundaries`, `long_lived_decay` | uniform sources in every shape; chains stop and continue where they should |
| `transport`, `test_compact.py` | raw, compact and both agree; number of events; several runs |
| `simulation_python`, `study_runner`, `test_workflow.py`, `test_offline.py` | the runner: resume, failures, refused changes, archives |
| `test_topology.py`, `test_external.py`, `test_external_merge.py`, `test_gas.py` | the ROOT analyzer against the independent Python version, count by count and bin by bin |
| `test_root_compatibility.py`, `test_parity.py`, `source_matrix`, `analysis` | the older ROOT programs give the same |
| `test_condor.py` | the CNAF scripts, with an imitation of the site commands |
| `test_docs.py`, `test_visuals.py`, `test_notebooks.py` | documentation, pictures and notebooks fit the current code |

Two tests can also be run alone: `optics_checks cygno-11x7-v1` and
`external_checks cygno-11x7-v1 cygno-optics-v5 water-tank`, both in `$CYGNO_BUILD-tests/validation/`.

**After changing the ROOT analyzer**, run `test_topology.py`, `test_external.py` and
`test_root_compatibility.py` with ROOT 6.40 **and** with 6.30 (CNAF): a program that compiles
with one may fail with the other.

## Gates before production

On the machine where the production will run, and in this order. Internal:

1. The tests above pass.
2. The four decay chains pass:
   ```bash
   python3 study/preflight.py --build "$CYGNO_BUILD" --output "$CYGNO_RUNS/preflight-check"
   ```
   They are U238 with the default time limit (the chain must stop) and with the raised one (it must go on), Th232 and
   Bi212 (both must reach stable lead without PART122). The runner repeats this for every campaign and there
   is no way to skip it.
3. A complete [small campaign](../internal/README.md#2-small-test) with all 33 contributions ends with exit code 0.
4. Its archive can be restored and analysed with both scenarios.

External: the tests, a [small run](../external/README.md#1-small-test) with the shield of the production, and its
analysis. The internal preflight says nothing about neutrons: run a small neutron campaign first if you need them.

A failed gate means that the machine cannot be used. Do not remove the check, change the decay data or
use the ROOT file of a failed job.

## What has been tested

- **v5, 24 December 2026**, Mac, Geant4 11.4.2, ROOT 6.40.04: K40 decays in place of every isotope in
  all 33 contributions, analysed with both scenarios, as a software test. External: 2 million gammas with the water tank (no hits) and 100,000 without shield (472 groups).
- **v4 at CNAF, December 2026** (Ubuntu 22.04, serial Geant4 11.3.1, ROOT 6.30.02): two complete campaigns, analysed with a
  10,000 ns window. They also passed the preflight, the queue, the join and the analysis on Linux.

  | Groups per year | No cut | 20 mm fiducial | Old final cut |
  |---|---:|---:|---:|
  | Internal, without gas, 3 million decays per contribution | 91,300 | 7,240 | 3,140 |
  | External gammas behind the water tank, 10¹¹ gammas (1839 groups) | 1,690,000 | 790,000 | 585,000 |

  These use the [grouping of the thesis](ANALYSIS.md#difference-from-the-thesis), so the fiducial rate of the internal
  campaign is too high. The old final cut also required a [single gas volume](ANALYSIS.md#cuts).

- The preflight fails on the Macs.

Dated reports are in the [history](history/README.md).

## What is still unproven

- **No v5 U238 or Th232 chain has been simulated yet**, so there is no v5 background prediction. The first
  complete v5 campaign on Linux is still to do.
- There is no v5 rate with the water tank either; only v4 has been run with enough gammas.
- No neutron campaign has been completed on a Mac, and none was run with the water tank.
- The v5 part of the analyzer has not been compiled with ROOT 6.30.02.
- Internal and v5 campaigns have not been run on the [CNAF queue](../condor/README.md); external v4 ones have.

Passing tests show that the software does what we intended. They do not show that the activities, the
flux or the geometry are right; see [known issues](KNOWN_ISSUES.md).
