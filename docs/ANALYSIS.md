# Internal analysis and normalization

**v5 (default).** `cygno-optics-v5` campaigns are analysed only by the native
[`AnalyzeCompactCampaign`](../analysis/common_c++/README.md); the Python analysis
stops with a message that says so. The matrix leaves 12 lens and window
activities open, so `--scenario FILE` is **required**:

```bash
for s in measured optimistic; do
  AnalyzeCompactCampaign "$CYGNO_RUNS/CAMPAIGN" "$CYGNO_ANALYSIS_RUNS/CAMPAIGN-$s" \
    --scenario "$CYGNO_SRC/config/study/scenarios/$s.json"
done
```

Both outputs come from the same simulated events: the counts are identical and
only the weights of the 12 open contributions change. The scenario name appears in
the figure captions, in `summary.txt`, in `normalization-scenario.json` and as
`NormalizationScenario` in `analysis.root`; the file itself is copied to
`scenario.json`. The option is refused for older models and for external
campaigns. v5 adds two reporting categories, `Windows` and `Lens Barrels`, and
`Camera Lenses` sums the silica, PMMA and polycarbonate elements. See the
[scenario values](STUDY_SOURCES.md#v5-activity-scenarios).

**v4.** The model/matrix pair is `cygno-copper-cathode-v4` /
`cygno-radioassay-v4` (22 material contributions), or the optional
`cygno-radioassay-v4-gas-v1` (24 contributions). Analyze newly transported v4 campaigns
in new output directories. Existing v3 transport cannot be relabeled or
reweighted into v4. Model, matrix, geometry hashes, receipts, metadata and
campaign fingerprints must agree. Earlier v4 matrices also fail the updated
canonical assay checks; neither analyzer offers an independent activity override.
Keep those campaigns intact and use their archived source for their original
interpretation. This update requires fresh internal campaign directories.

Python: `study/analyze.py`, using uproot/numpy/matplotlib. Native ROOT:
[`AnalyzeCompactCampaign`](../analysis/common_c++/README.md), consuming a completed,
unpacked compact campaign. Both preserve the source matrix and write
`normalization-scenario.json` with the matching model/matrix identity.

Both use the same operation order:
`activity * quantity * 60 * 60 * 24 * 365 / actual_generated_primaries`.
Bq/kg uses constructed component kg; **Bq/piece uses actual placement count**.
Lens and Resistors are per piece. Lens U/Th/K activities are exactly
<1.86e-5 / <9.338e-7 / (1.6775 ± 0.122)e-5 Bq/piece, from
**`nEXO-1805.11142v2-table6.1-Heraeus-quartz`**. The measured mass of **1 kg per
physical lens** is already included in those values (mass source:
“Lens mass  measured from cygno team”). Never multiply by it again or
use the Geant4 lens mass. Lens transport geometry remains unchanged.
For planar 11×7, 308 actual lens placements enter normalization.

The entire solid `Cathode` mass uses EFCu U/Th. There are no cathode-core or
copper-skin source contributions. Scale each source before combining the seven material
categories. Gas-enabled campaigns append separate `Gas C14` and `Gas Rn222`
categories throughout tables, legends, stacks and totals, including all native
ROOT topology cutflows and figures. Each uses total constructed sensitive-gas kg;
no extra daughter multiplier or carbon-mass multiplier is applied. Gas rows have
no historical Table 7.3 reference. [Gas assumptions](GAS_BACKGROUNDS.md) define
the activity conversion and Rn stop-before-Pb210 policy. Analysis reads the
saved scenario automatically; there is no analysis gas flag. `Cathodes = Cathode`, `GEMs = GEMsPolyimide + GEMsCopper`,
`Field Cage = RingSupports + RingStrips`.

Existing grouping, event/EOF boundaries, first-position fiducialization, exact
energy windows, 365-day year, flow bins, topology cuts and group-Poisson errors
are retained. Systematic assay/geometry uncertainties are not propagated.
The provenance source matrix is copied into Python reports/manifests and
embedded verbatim in native ROOT output, including physical-lens metadata.

[Workflow commands](../internal/README.md), [source specification](STUDY_SOURCES.md),
[Python analysis architecture](../analysis/README.md), and
[validation](TWO_STAGE_VALIDATION.md) give operating details. Optional historical
ROOT reference programs still accept explicit unit-paired normalization files;
that interface and historical unversioned-input rules are archived in
[the pre-v4 reference](history/ANALYSIS-pre-v4.md).
External campaigns go through this same analysis, with
[their own flux normalization](../external/docs/OUTPUT.md) instead of internal
activity weights.
