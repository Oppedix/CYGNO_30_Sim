# Code guide

Where things are in the code, what happens in one event, and what to edit for the usual changes.

## Directories

| Directory | Content |
|---|---|
| `app/` | the two programs: `rdecay01.cc` (simulation) and `geometry_quantities.cc` (masses and pieces) |
| `common/` | dimensions of detector, lenses and shields; names of models and layouts |
| `src/`, `include/cygno/` | the simulation: `geometry`, `source`, `actions`, `output` |
| `config/study/` | campaign configs, activity matrices, scenarios |
| `study/` | internal runner, preflight, archive, Python analysis |
| `external/` | external configs, runner, join, identity checks |
| `internal/` | internal guide, and links to the directories above |
| `analysis/` | [analysis code](../analysis/README.md) |
| `condor/` | CNAF queue scripts |
| `tests/`, `validation/` | [tests](VALIDATION.md): Python and C++ |
| `visuals/` | [pictures](../visuals/README.md) and the program that makes them |
| `data/`, `legacy/`, `docs/history/` | reference material and old code; not used by the simulation |

## One event

1. `rdecay01.cc` reads mode, model, layout and shield from the command line, builds the detector
   (`DetectorConstruction`) and runs the macro.
2. `PrimaryGeneratorAction` creates one particle. Internal: a nucleus at a point chosen by
   `RadioactiveSourceSampler`. External: a gamma or neutron on the sphere, from the Geant4 particle source.
3. Geant4 follows all particles. `TrackingAction` stops recoil nuclei (internal mode only), ends chains at the wanted
   nucleus and remembers the last nucleus.
4. For every step in a drift volume, `SensitiveDetector` makes one `StepRecord`. In raw mode it is written; in
   compact mode `CompactAccumulator` adds it to a [group](ANALYSIS.md#groups).
5. At the end of the event the last group is written. At the end of the run `RunAction` writes the metadata and prints the
   number of events, which the runner checks.

Around this, the runner (`study/simulate.py` or `external/study/simulate.py`) writes the macros, starts one process per job and records
[what was used](OUTPUT.md#campaign-identity).

## Change recipes

After every change in C++ or in the geometry, rebuild and run the [tests](VALIDATION.md#run-the-tests); `ctest -R NAME`
below means only the tests with that name. Results made
before cannot be mixed with new ones: start new campaigns.

| To change | Edit | Then |
|---|---|---|
| a dimension of the module, camera or vessel | `common/DetectorGeometry.hh` | update [GEOMETRY.md](GEOMETRY.md); make the pictures again; `ctest -R v5` |
| a lens element or the barrel | `common/LensPrescription.hh` | the same |
| a material | the materials in `src/geometry/DetectorConstruction.cc`; the expected material in `study/source_matrix.py` | update the colours in `visuals/drawing.py`; make the pictures again; `ctest -R v5` |
| a lens or window activity | copy a file in `config/study/scenarios/` | analyse again; **no new simulation** |
| a fixed activity | `config/study/cygno-radioassay-v5.json`; the same value in `study/source_matrix.py` and, for copper and GEM cores, in `AnalyzeCompactCampaign.cpp`, which check it | update [SOURCES.md](SOURCES.md); make the pictures again; new campaign |
| a source component | `src/geometry/DetectorConstruction.cc` (list of placements), `src/source/RadioactiveSourceSampler.cc` if the shape is new, the matrix, `study/source_matrix.py`, the analyzer | update SOURCES.md; `ctest -R v5`; `tests/test_v5.py` |
| a layout | `BuildModuleLayout` in `common/DetectorGeometry.hh`, `LAYOUT_MODULE_COUNTS` in `study/source_matrix.py`, a new config | update GEOMETRY.md; `ctest -R layout`. Give it a new name. Modules cannot be rotated |
| a shield | `common/ExternalGeometry.hh`, `src/geometry/DetectorConstruction.cc` | update [PHYSICS.md](../external/docs/PHYSICS.md); `ctest -R external` |
| the hall flux or spectrum | copy a file in `external/config/`, with a new `id` | `tests/test_external.py`; new external campaign |
| an analysis cut | section 5 and `fillEvent` in `analysis/common_c++/AnalyzeCompactCampaign.cpp`, and the same rule in `analysis/common/topology.py` or `spectra.py` | update [ANALYSIS.md](ANALYSIS.md); `tests/test_topology.py`, `tests/test_external.py`; analyse again |
| the pictures or the materials page | `visuals/make_visuals.py`, `visuals/materials.py` | `python3 visuals/make_visuals.py --build BUILD` |
| a documentation page | the page; each fact is written in one place only, other pages link to it | `python3 -m unittest discover -s tests -p test_docs.py` |

If you change the meaning of a model (geometry, materials or activities) and others already have results with it, give the
new version a new name, as was done from v4 to v5.
