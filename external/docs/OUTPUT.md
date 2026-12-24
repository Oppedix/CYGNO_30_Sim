# External output, analysis and normalization

External campaigns write the **same ROOT trees, with the same grouping, as
internal campaigns** ([shared OUTPUT](../../docs/OUTPUT.md)). Raw `Hits` keeps
every gas step; compact `Groups`, `GroupVolumes`, `Tracks` and `TrackGroups` come
from the same historical state machine, and `OutputMetadata.CompactProcessingVersion`
is `event-boundaries-and-eof-v2`, as for internal. Two things differ:
`RunMetadata.SourcePolicy` is `environmental-surface-v1`, and there is an extra
one-row `SimulationMetadata` tree.

## What a group is

The state machine keeps only e-, e+ and alpha steps. Consecutive kept steps of
one event stay in the same group while creator process and last ion label stay
the same (with the historical ionization rule); otherwise a new group starts.
Each group stores, per gas volume, the summed deposit and the first position and
time. A group is **not** a primary, a track or a physical interaction: one
primary often makes several groups, and one track can be split across groups.

Gammas, neutrons, protons, recoil nuclei and other ions never form groups. In
particular, **neutron-induced nuclear recoils are not in compact output**, as in
internal campaigns; raw `Hits` still has them. `Nucleus` is the most recently
tracked ion label (in external runs usually empty or a recoil/activation ion),
never ancestry. Independent primaries have no absolute time relation.

External campaigns made before this convention carry
`CompactProcessingVersion = external-track-volumes-v1` (one group per track, all
species). Both analyzers refuse them and ask for a fresh external campaign.

## SimulationMetadata

| Field | Type / meaning |
|---|---|
| Mode | string `external` |
| Shielding | string `water-tank` (default), `copper20` or `none` |
| PhysicsList | string `QGSP_BIC_HP_EMZ` (RDM also registered) |
| SourceHash | SHA256 of compiled source inputs |
| ExternalGeometryHash | SHA256 of shared `common/ExternalGeometry.hh` |
| SourceRadius_mm | double, actual source-sphere radius: 7103.57 mm for `water-tank`; enclosing copper corner + 100 mm for `copper20` and `none` (4672.48 mm for `cygno-11x7-v1` with v5, 4567.39 mm with v4) |

`GeometryHash` still identifies the unmodified common detector dimensions.
The **full external identity** additionally requires shielding selection, external
geometry hash, source radius, source hash, physics/data environment and saved
spectrum/config. Never identify a shielded setup by `GeometryHash` alone. Both
analyzers check every field against the campaign.

## Analysis

Both analyzers run the internal analysis unchanged
([analysis README](../../analysis/README.md)):

| Step | Rule |
|---|---|
| Counted objects | e-/e+ groups (alpha groups are stored but not counted) |
| Group energy | sum of `EnergyDeposit × 1000` over its gas volumes, in stored order, keV |
| Fiducial cut | first stored position of the group at least 20 mm inside its gas volume on every axis |
| Single volume (ROOT only) | exactly one gas volume with deposit > 0 |
| Prompt single site (ROOT only) | no site of another e-/e+ group in the same event within the coincidence window (default 1 ns) and more than 10 mm away |
| Windows | all; E > 10 keV; 10 < E ≤ 400 keV; E < 0; 0 ≤ E < 2000 keV; E ≥ 2000 keV |
| Histogram | 900 bins over 0–2000 keV, plus underflow/overflow |
| Category | one: `External gamma` or `External neutron` |
| Errors | Poisson group counts × scale; flux, spectrum and shield-model uncertainties excluded |

Rates are **e-/e+ groups per year, not primaries per year**. Missing and
zero-deposit primaries make no groups but stay in the generated count.

| Python (`external/analysis/analyze.py`) | Native ROOT (`AnalyzeCompactCampaign`) |
|---|---|
| `spectra.json` (per-run and total windows, density per category) | `analysis.root` (raw and normalized histograms, `ExactEnergyWindows`, `SelectionEnergyWindows`, `Normalization`, provenance) |
| `table7.2.csv`, `table7.3.csv`, `tables.json`, `tables.txt` (calculated values only, no published reference column) | `summary.txt`, `cutflow.md` (four nested selections) |
| `figure7.5` (no cut), `figure7.6` (fiducial), PNG and PDF | `figure7.5`, `figure7.6`, `figure_multivolume_veto`, `figure_multisite_veto`, `figures/stacks/*`, `figures/overlays/*`, PNG and PDF |
| `campaign.json`, `analysis-manifest.json` | |

Titles and captions name the particle and shield. For the same campaign the
two analyzers give identical per-run counts, rates, variances and category
spectra for the no-cut and fiducial selections. Both create a `.partial` (or
temporary) directory and rename it only after success, and refuse an existing
output or one inside the campaign.

Python reads raw, compact or both, verifies the campaign (or every member of a
join) with checksums and all compact relationships, and for `both` requires exact
raw/compact parity group by group and after normalization. The native analyzer
needs compact or both; it checks identity, accounting, ordering and the
`SimulationMetadata` but trusts file contents, as for internal campaigns.

## Flux convention and scale

Let R_mm be the saved `SourceRadius_mm` (it depends on the shield; see
[external shields](../../docs/EXTERNAL_SHIELDING.md#source-sphere)),
S=4π(R_mm/10)² in cm², and N the actual `RunAccounting.GeneratedPrimaries`
(summed over the campaigns of a join; never sensitive events, groups or tracks).
For the supplied gamma config (Φ=0.46 cm⁻²s⁻¹, `inward_current`) the incident
rate is 2.917×10⁶ s⁻¹ with the water tank and 1.206×10⁶ s⁻¹ with
`copper20`/`none` on `cygno-11x7-v1`; N primaries are N / rate seconds of hall
exposure.

- `inward_current`: `incident_rate_s` = Φ × S.
- `scalar`: for an isotropic field, inward current = Φ/4, so `incident_rate_s` = Φ × S / 4.

Every group gets the same weight, `scale = incident_rate_s × 31536000 / N`
counts per year. In a join each campaign is a separate contribution with this
common scale, so events of different campaigns are never grouped or compared by
the topology cuts.

Lambert incidence has p(μ)=2μ, μ=-direction·outward_normal in [0,1]. It describes
crossings from an isotropic radiation field; uniform solid-angle directions on a
surface are a different distribution. No focusing to the detector or rejection
of primary misses is used. GPS User histogram values are **bin probabilities**;
the first point is the lower edge and has zero weight. Source densities must be
integrated over bin widths and normalized before use, especially for unequal bins.
The integrated flux applies exactly to the simulated energy support.
