# Setup

How to get the code, set the paths and build the simulation and the analyzer.
Every other page uses the variables defined here.

You need Git, CMake ≥ 3.16, a C++17 compiler, Python ≥ 3.10 and Geant4 (tested: 11.3.1
and 11.4.2) with **all** its datasets, also G4NDL and G4CHANNELING. The simulation writes ROOT files through
Geant4 and does not need CERN ROOT. The analysis needs CERN ROOT and not Geant4.

## Variables

| Variable | Meaning |
|---|---|
| `CYGNO_SRC` | the checkout (root of the repository) |
| `CYGNO_BUILD` | the Geant4 build, one for internal and external |
| `CYGNO_RUNS` | parent directory of the simulation campaigns |
| `CYGNO_ANALYSIS_BIN` | directory of the compiled ROOT analyzer |
| `CYGNO_ANALYSIS_RUNS` | parent directory of the analysis results |

Keep builds and results outside the checkout: the runners refuse to write inside it.
Run all commands of the guides from `$CYGNO_SRC`.
Choose one of the two environments below, then [build](#build).

## Your own Mac or Linux workstation

Replace the two `/absolute/path/...` values.

```bash
export CYGNO_WORK=/absolute/path/to/a/new/workspace
export CYGNO_G4_PREFIX=/absolute/path/to/geant4-install

export CYGNO_SRC="$CYGNO_WORK/CYGNO_30_Sim"
export CYGNO_BUILD="$CYGNO_WORK/build/cygno"
export CYGNO_RUNS="$CYGNO_WORK/runs"
export CYGNO_ANALYSIS_BIN="$CYGNO_WORK/build/root-analysis"
export CYGNO_ANALYSIS_RUNS="$CYGNO_WORK/analysis"
source "$CYGNO_G4_PREFIX/bin/geant4.sh"
export Geant4_DIR="$CYGNO_G4_PREFIX/lib/cmake/Geant4"
mkdir -p "$CYGNO_RUNS" "$CYGNO_ANALYSIS_BIN" "$CYGNO_ANALYSIS_RUNS"
git clone git@github.com:Oppedix/CYGNO_30_Sim.git "$CYGNO_SRC"
```

If your Geant4 was built with Homebrew zlib, point CMake to it, or it takes the older system zlib:

```bash
export CMAKE_PREFIX_PATH="$(brew --prefix zlib)${CMAKE_PREFIX_PATH:+:$CMAKE_PREFIX_PATH}"
```

On the Macs we tested, Geant4 cannot run the full U238 and Th232 chains
([PART122](KNOWN_ISSUES.md#radioactive-decay-stops-on-macos-part122)). External
gammas, single K40 jobs and the viewer work there. Run internal campaigns on Linux.

## Private Linux machine and CNAF

Both use the same private workspace, with a serial Geant4 11.3.1. Connect as usual, then
start from a clean shell:

```bash
bash --noprofile --norc
export G4LAB=/private/SolarNu/MC30/geant4-private
source "$G4LAB/activate.sh"
export Geant4_DIR="$G4LAB/software/geant4-11.3.1-serial/lib/cmake/Geant4"
export CYGNO_SRC="$G4LAB/projects/CYGNO_30_Sim"
export CYGNO_BUILD="$G4LAB/build/cygno-common-11.3.1-linux"
export CYGNO_RUNS="$G4LAB/runs"
export CYGNO_ANALYSIS_BIN="$G4LAB/build/root-analysis"
export CYGNO_ANALYSIS_RUNS="$G4LAB/analysis"
mkdir -p "$CYGNO_RUNS" "$CYGNO_ANALYSIS_BIN" "$CYGNO_ANALYSIS_RUNS"
```

At CNAF, campaigns live on the storage mount. The mount is for storage only: keep
the checkout, the builds and the analysis results in the private workspace. To send jobs to the
queue, see the [CNAF queue guide](../condor/README.md).

```bash
export CYGNO_RUNS=/cnaf/cygno-sim/Users/goppedis/SolarNu
```

If the checkout does not exist yet:

```bash
git clone git@github.com:Oppedix/CYGNO_30_Sim.git "$CYGNO_SRC"
```

If it exists, check `git status` first, then `git pull --ff-only`.
**Do not update or edit a checkout while one of its campaigns is running or may
need a resume**: a campaign can only continue with exactly the files it started
with ([why](OUTPUT.md#campaign-identity)).

## Build

One build serves both workflows, all models and all layouts:

```bash
cmake -S "$CYGNO_SRC" -B "$CYGNO_BUILD" -DCMAKE_BUILD_TYPE=Release \
  -DGeant4_DIR="$Geant4_DIR" -DWITH_GEANT4_UIVIS=OFF -DBUILD_TESTING=OFF
cmake --build "$CYGNO_BUILD" --target rdecay01 geometry_quantities --parallel 4
"$CYGNO_BUILD/rdecay01" --help
```

`rdecay01` is the simulation; `geometry_quantities` writes masses and piece counts. Rebuild after every update of the checkout.
To build the tests as well, see [validation](VALIDATION.md#run-the-tests).

## Interactive viewer

You need a Geant4 with Qt and OpenGL, and a second build with the viewer on:

```bash
geant4-config --has-feature qt   # must print yes
cmake -S "$CYGNO_SRC" -B "$CYGNO_BUILD-gui" -DCMAKE_BUILD_TYPE=Release \
  -DGeant4_DIR="$Geant4_DIR" -DWITH_GEANT4_UIVIS=ON -DBUILD_TESTING=OFF
cmake --build "$CYGNO_BUILD-gui" --target rdecay01 --parallel 4
"$CYGNO_SRC/visuals/view.sh" "$CYGNO_BUILD-gui" internal   # or external, with the water tank
```

With Homebrew Qt, first add `$(brew --prefix qt)` to `CMAKE_PREFIX_PATH`. For another layout,
start the program in its build directory. If a terminal prompt opens instead of a window,
run `unset G4UI_USE_TCSH G4UI_USE_XM` first.

```bash
(cd "$CYGNO_BUILD-gui" && G4UI_USE_QT=1 ./rdecay01 --layout legacy-25x3)
```

## CERN ROOT

Only the [analyzer](../analysis/common_c++/README.md) needs ROOT. Activate it
(on your own machine, `source /path/to/root/bin/thisroot.sh`; at CNAF, follow the
instructions of the site) and check that `root-config --version` answers. Tested:
6.30.02 at CNAF and 6.40.04 on a Mac.

## Python packages

The simulation uses only the Python standard library. The Python analysis (v4 and
older), `external/merge/merge.py` and the pictures need a few packages:

```bash
python3 -m venv "$CYGNO_ANALYSIS_BIN/python"
source "$CYGNO_ANALYSIS_BIN/python/bin/activate"
python3 -m pip install -r "$CYGNO_SRC/study/requirements-analysis.txt"
```
