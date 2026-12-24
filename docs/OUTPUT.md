# Output files

What a campaign directory contains and what is inside the ROOT files. Internal and external
simulations write the same trees. To get rates, use the [analyzer](../analysis/common_c++/README.md);
you need this page only to read the ROOT files yourself.

## Output modes

| `--output-mode` | Written | Use |
|---|---|---|
| `raw` | every step in the drift gas | detailed studies and debugging; large files. The default of the internal runner |
| `compact` | [groups](ANALYSIS.md#groups) with their energy, first position and time | **production**; needed by the analyzer |
| `both` | both, from the same events | to check compact against raw |

The mode does not change the simulated physics or the random numbers.

## Campaign directory

Internal:

```text
campaign.json            status and identity of the campaign
config.json              layout, model, number of decays, seed
matrix.json              contributions and activities
geometry.json            gas positions and sizes, geometry checksum
quantities.tsv           mass, pieces and volume of each component
source/                  copy of the code that was used
probes/                  logs of the environment test and of the preflight
jobs/<contribution>/
  manifest.json          status, and which attempt is the good one
  attempt-0001/
    run.mac              the exact macro
    simulation.log       the Geant4 output
    manifest.json        checksums of the files
    outfiles_V2/compact.root      (compact_t0.root with a multithreaded Geant4)
```

An external campaign has one job, so `attempt-0001/` is directly in the campaign and there is no
`matrix.json`.

`campaign.json` has a `status`. Internal: `preflight`, `preflight_failed`, `incomplete` or `complete`;
external: `running`, `interrupted`, `failed` or `complete`. Only `complete` campaigns can be analysed. A ROOT file alone does not prove that
its job worked; the status does.

## Campaign identity

A campaign stores the checksums of the code, the two executables, the Geant4 version and datasets, the
config and the matrix; an internal one also the Python version and the Geant4, ROOT and library variables of the terminal. When you resume, all of them must be the same, so that no result mixes two versions.

This includes **every file of the checkout**: a commit, an edited documentation page or a new file
that Git does not ignore is enough to refuse a resume. So keep outputs outside the checkout, and do not update it during a
campaign. If it happened, restore the old state (for example with `git switch --detach <commit>`, or a
second checkout) or start a new campaign. The commit is in `campaign.json`.

## Trees

All energies are in MeV, positions in mm (detector coordinates) and times in ns. To match rows of two
trees, use `EventNumber` together with `GroupIndex`.

**In all modes**, one row each:

| Tree | Content |
|---|---|
| `RunMetadata` | `Layout`, `DetectorModel`, `GeometryHash`, `SourcePolicy` (`uniform-volume-v1` internal, `environmental-surface-v1` external) |
| `RunAccounting` | `RunID`, `RequestedEvents`, `GeneratedPrimaries`, `ProcessedEvents`, `AbortedEvents`. Normalize with `GeneratedPrimaries` |
| `OutputMetadata` | `OutputFormat`, `OutputSchemaVersion` (2), `TimingDefinition`, `CompactProcessingVersion` (`one-group-per-electron-v3`) |
| `SimulationMetadata` | external only: `Mode`, `Shielding`, `PhysicsList`, `SourceHash`, `ExternalGeometryHash`, `SourceRadius_mm` |

`GeometryHash` is the same for every shield: compare `Shielding` and `SourceRadius_mm` too.

**`raw`**: tree `Hits`, one row per step in the drift gas, also for steps without energy.

| Column | Meaning |
|---|---|
| `EventNumber` | event in this file |
| `ParticleID`, `ParentID` | Geant4 track number, and that of its parent |
| `ParticleName`, `ParticleTag` | name; 0 e−, 1 e+, 2 gamma, 3 alpha, −1 others |
| `x_hits`, `y_hits`, `z_hits`, `GlobalTime_ns` | at the start of the step |
| `EnergyDeposit` | energy left in this step |
| `VolumeNumber` | [drift volume](GEOMETRY.md#names-and-copy-numbers) |
| `ProcessType` | the process that **created** the track, not that of the step |
| `Nucleus` | the last nucleus that Geant4 followed; not always the parent. Empty in external runs |

**`compact`**: two trees.

| Tree | One row per | Columns |
|---|---|---|
| `Groups` | group | `EventNumber`, `GroupIndex`, `ParticleName`, `Nucleus`, `ProcessType`, `StepCount`, `TrackCount`, `VolumeCount` |
| `GroupVolumes` | drift volume of a group | `EventNumber`, `GroupIndex`, `VolumeOrder`, `VolumeNumber`, `EnergyDeposit`, `x_first`, `y_first`, `z_first`, `FirstHitTime_ns`, `x_min`, `y_min`, `z_min`, `x_max`, `y_max`, `z_max` |

- `x_min` to `z_max` are the box around the starts of all steps of the group in that volume.
- `GroupIndex` starts from 0 in every event. `TrackCount` is the number of particle tracks in the group.
- `x_first`, `y_first`, `z_first` and `FirstHitTime_ns` belong to the first step of the group in that volume, even if
  it left no energy. They are not averages.
- Times are counted from the start of the event. Different events have no time relation. After a very long decay they are
  [not precise](KNOWN_ISSUES.md#times-in-the-u238-and-th232-chains).

Files with `OutputSchemaVersion` 1, made until 24 December 2026, have the [grouping of the thesis](ANALYSIS.md#difference-from-the-thesis) and
two more trees, `Tracks` and `TrackGroups`. For single tracks, make a small run with `raw`.

For example, all compact files of a run by hand:

```cpp
TChain g("GroupVolumes");
g.Add("outfiles_V2/compact*.root");
g.Draw("EnergyDeposit*1000", "EnergyDeposit>0");
```

## Compare compact with raw

To simulate the same 30 K40 decays in all three modes and compare them, without starting a campaign:

```bash
python3 validation/compact_transport.py --build "$CYGNO_BUILD" --output "$CYGNO_RUNS/compact-check"
```

It needs the [Python packages](SETUP.md#python-packages) and prints `parity` and the file sizes.
