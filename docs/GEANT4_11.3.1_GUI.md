# Geant4 11.3.1: clean build and GUI

Updated 2026-10-06 for this macOS workspace. Requires a C++17 compiler,
CMake ≥3.24 (`--fresh`), and the installed Homebrew Qt. CERN ROOT is unnecessary.
Both layouts use the same source; `--layout` selects the geometry at runtime.

## 1. Activate the environment

Open a normal desktop terminal and start a clean Bash session. Run all subsequent
commands in that session:

```sh
bash --noprofile --norc
export HEP_DIR="/Users/giuseppemariaoppedisano/Desktop/GSSI/PHD/CYGNO/SolarNu/SimSamuele/hep"
export CYGNO_SRC="$HEP_DIR/projects/CYGNO_30_Sim"
export Geant4_DIR="$HEP_DIR/software/geant4-11.3.1/lib/cmake/Geant4"
source "$HEP_DIR/software/geant4-11.3.1/bin/geant4.sh"
export CMAKE_PREFIX_PATH="/opt/homebrew/opt/qt:/opt/homebrew/opt/zlib"
export G4UI_USE_QT=1
unset G4UI_USE_TCSH G4UI_USE_XM
geant4-config --version          # must print 11.3.1
geant4-config --has-feature qt   # must print yes
```

Use `software/geant4-11.3.1`, the installation with Qt/OpenGL support.
The cluster's headless configuration (`WITH_GEANT4_UIVIS=OFF`) is unsuitable for
this GUI workflow.

## 2. Clean compile and launch: 25 × 3

```sh
export BUILD_25X3="$HEP_DIR/build/cygno-gui-25x3-g4-11.3.1"
cmake --fresh -S "$CYGNO_SRC" -B "$BUILD_25X3" \
  -DGeant4_DIR="$Geant4_DIR" -DCMAKE_BUILD_TYPE=Release \
  -DWITH_GEANT4_UIVIS=ON -DCYGNO_BUILD_ANALYSIS=OFF -DBUILD_TESTING=OFF
cmake --build "$BUILD_25X3" --clean-first --parallel 4
(cd "$BUILD_25X3" && ./rdecay01 --layout legacy-25x3)
```

This opens the Qt GUI for **75 modules / 150 gas cells**. Close it before
continuing to the next launch.

## 3. Clean compile and launch: 11 × 7

```sh
export BUILD_11X7="$HEP_DIR/build/cygno-gui-11x7-g4-11.3.1"
cmake --fresh -S "$CYGNO_SRC" -B "$BUILD_11X7" \
  -DGeant4_DIR="$Geant4_DIR" -DCMAKE_BUILD_TYPE=Release \
  -DWITH_GEANT4_UIVIS=ON -DCYGNO_BUILD_ANALYSIS=OFF -DBUILD_TESTING=OFF
cmake --build "$BUILD_11X7" --clean-first --parallel 4
(cd "$BUILD_11X7" && ./rdecay01 --layout cygno-11x7-v1)
```

This opens the Qt GUI for **77 modules / 154 gas cells** in one Z plane.
`--fresh` resets CMake configuration; `--clean-first` removes compiled targets
before rebuilding. Existing simulation output files are retained.

## 4. View and run from the GUI

Launching without a macro opens the GUI and loads the build directory's
`vis.mac`. Always pass `--layout`: the application's default is 5 × 5 × 3.
For an unobstructed face-on view, enter these commands in the GUI command field:

```text
/vis/geometry/set/visibility World 0 false
/vis/geometry/set/visibility Vessel 0 false
/vis/viewer/set/viewpointThetaPhi 0 0
/vis/viewer/set/style wireframe
/vis/viewer/flush
```

To simulate a few events using the current source settings, enter `/run/beamOn 10`.
For a study, configure the source first; see [source commands](SOURCES.md).
Viewing the geometry does not require running events. Local macOS decay runs
have a documented PART122 limitation; see [known issues](KNOWN_ISSUES.md).
