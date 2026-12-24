# Radioactive-source specification

The default is **`cygno-optics-v5` / `cygno-radioassay-v5`**. The
[v5 matrix](../config/study/cygno-radioassay-v5.json) has **33 material
contributions**, or **35 contributions** with `--gas-bkg yes`
(`cygno-radioassay-v5-gas-v1`). It keeps every v4 source except the lens, and adds
the lens elements, the windows and the lens barrels.

## v5 activity scenarios

The matrix fixes 21 of the 33 activities. The other **12**, U238, Th232 and K40 of
`LensSilica`, `LensPMMA`, `LensPC` and `Windows`, have no value in the matrix: a
scenario file gives them at analysis time. One simulation can therefore be
analysed with several scenarios, without new transport:

```bash
AnalyzeCompactCampaign CAMPAIGN OUTPUT --scenario config/study/scenarios/measured.json
```

A scenario must give exactly these 12 values and can never replace a fixed one.
All values are Bq/kg; `<` is an upper limit used as the value.

| Component | [`measured`](../config/study/scenarios/measured.json) U238 / Th232 / K40 | Sample | [`optimistic`](../config/study/scenarios/optimistic.json) U238 / Th232 / K40 | Source |
|---|---|---|---|---|
| LensSilica | <6.2e-4 / <3.3e-4 / (8 ± 4)e-3 | Heraeus Spectrosil disks, HPGe GeMPI4 | <1.86e-5 / <9.338e-7 / 1.6775e-5 | Heraeus quartz, [nEXO Table 6.1][lens] |
| LensPMMA | (1.5 ± 0.4)e-3 / (1.0 ± 0.3)e-3 / <1.6e-2 | PMMA PCI DDT113 | 9.05e-6 / 5.05e-6 / 7.12e-5 | Reynolds UVT acrylic, [Arnquist Table 1][pmma]; K40 is the old-table proxy |
| LensPC | (7 ± 2)e-4 / (3 ± 1)e-4 / (7 ± 2)e-3 | TECANAT DDT8896 | 9.05e-6 / 5.05e-6 / 7.12e-5 | **assumption**: PMMA values, no ultra-pure polycarbonate assay found |
| Windows | same as LensPMMA | PMMA PCI DDT113 | same as LensPMMA | same as LensPMMA |

Secular equilibrium is assumed. In `measured` the tightest value of each chain
is used for the whole chain: Ra226 for U238 and Th228 for Th232. Each file states
the basis and source of every value. To add a scenario, copy one of the files
and change `scenario_id` and the values.

## v4

**`cygno-copper-cathode-v4` / `cygno-radioassay-v4`** stays selectable,
with SNO acrylic GEM cores and a 5 mm electroformed-copper vessel, plus the Heraeus quartz lens
assay converted using **1 kg per physical lens**.
The [canonical JSON](../config/study/cygno-radioassay-v4.json) has **22 material
contributions**, nine component families and seven reporting categories.
Optional `--gas-bkg yes` adds C14/Rn222: **24 contributions**, ten families and
nine categories, under the existing `cygno-radioassay-v4-gas-v1` identity.
Model IDs, component IDs and CLI are retained. External GPS transport uses the
same detector but its own environmental source normalization.

## Fixed component assays at a glance (v4 and v5)

Activities are source-head values. `<` means an upper limit used numerically as
the nominal activity, not a measurement. Missing K sources are omitted. Transport
materials describe the existing Geant4 solids, not proven manufacturing choices.

> **Design assumption: ALL copper parts (vessel, lens barrels, cathodes, GEM skins, field-cage strips) are radiopure electroformed copper (EFCu), 0.131 uBq/kg U238 and 0.034 uBq/kg Th232, from thesis Table 7.1; this is not an assay of CYGNO parts, and K40 and cosmogenic activation (e.g. Co60) are not included.**

In v5 this assumption covers a lot of copper: the vessel is about 4734 kg and the
barrels about 5548 kg, so about **10.3 t of electroformed copper**. Cathodes, GEM
skins and strips add about 65 kg.

| Component | Transport material | Assay reference | U238 | Th232 | K40 | Units | Status and source |
|---|---|---|---:|---:|---:|---|---|
| GEMsPolyimide | PMMA, C5H8O2 | SNO acrylic | <1.364e-5 | <4.466e-6 | omitted | Bq/kg | U/Th 95% CL per Table 3 caption; imported SNO NAA [19]. K unreported: agreed optimistic K40=0 assumption, not measured zero. [Leonard Table 3 row 38][sno] |
| GEMsCopper | G4_Cu | EFCu | 1.31e-7 | 3.4e-8 | omitted | Bq/kg | Retained table values; K absent (x), not measured zero. [Thesis Table 7.1][thesis] |
| Cathode | G4_Cu | EFCu | 1.31e-7 | 3.4e-8 | omitted | Bq/kg | Same retained assay, applied to entire solid slab. [Thesis Table 7.1][thesis] |
| RingSupports | PMMA, C5H8O2 | Reynolds UVT solid acrylic | 9.05e-6 | 5.05e-6 | 7.12e-5 | Bq/kg | U/Th measurements, uncertainties unreported for chosen conservative replicate; K unmeasured old-table proxy. [Arnquist Table 1 p.7][pmma]; K [Table 7.1][thesis] |
| RingStrips | G4_Cu | EFCu | 1.31e-7 | 3.4e-8 | omitted | Bq/kg | Retained table values; K absent. [Thesis Table 7.1][thesis] |
| Vessel | G4_Cu | EFCu | 1.31e-7 | 3.4e-8 | omitted | Bq/kg | Retained table values; K absent. 5 mm shell, closed in v4, with gas-filled ports in v5. [Thesis Table 7.1][thesis] |
| LensBarrel | v5 only: G4_Cu | EFCu | 1.31e-7 | 3.4e-8 | omitted | Bq/kg | Vessel values. **Copper is our assumption**, Lobre does not state the material; see [geometry](SINGLE_MODULE_GEOMETRY.md#v5-optics-windows-and-vessel). |
| Lens | v4 only: Silicon Dioxide, SiO2 | Heraeus quartz, NAA | <1.86e-5 | <9.338e-7 | (1.6775 ± 0.122)e-5 | Bq/piece | U/Th 90% CL flip-flop limits; K central measurement and published Gaussian error. 1 kg/physical lens; mass source: “Lens mass  measured from cygno team”. [nEXO Table 6.1, printed p.141][lens] |
| Sensors | G4_Si | Silicon | 0.002 | 0.0028 | 0.009 | Bq/kg | Retained table values; measurement/limit confidence not established by retained transcription. [Thesis Table 7.1][thesis] |
| Resistors | ResistorFusedSilica, SiO2 | Completed MBNL, Suprasil 300/aSi/Ti/Pd | 3.1324317694119256e-8 | 4.770319948916886e-9 | 1.4155278222802016e-7 | Bq/reference-piece | Measurements: U 4.30±0.20 ppt, Th 2.00±0.16 ppt, natural K 7.90±0.20 ppb; analytical precision, not propagated. [Anker Table 9][resistor], [MacLellan Table IV row 60][radioassay] |
| Gas (optional) | CYGNO_gas, He/CF4 | Optimistic transferred benchmarks | — | — | — | Bq/kg mixture | C14=4.716324681686152e-5; Rn222=1e-6. Assumptions, not CYGNO measurements. [Gas sources and provenance](GAS_BACKGROUNDS.md) |

[sno]: https://arxiv.org/abs/0709.4524v2
[lens]: https://arxiv.org/abs/1805.11142v2
[pmma]: https://doi.org/10.1016/j.nima.2019.162443
[resistor]: https://arxiv.org/abs/2601.05985v2
[radioassay]: https://arxiv.org/abs/2604.15406v1
[thesis]: ../config/study/thesis-table7.1.json

## Conversions and physical reference pieces

Use the existing specific activities: U **12400**, Th **4060**, natural K
**30.5 Bq/g** (K already includes natural K40 abundance):

- U/Th: `pg/g = ppt = 1e-9 g/kg`; activity = concentration × 1e-9 × specific activity.
  SNO: 1.1 × 1e-9 × 12400 = **1.364e-5 Bq/kg**;
  1.1 × 1e-9 × 4060 = **4.466e-6 Bq/kg** (both limits).
- Natural K: `ppb = 1e-6 g/kg`; activity = ppb × 1e-6 × 30.5.
  Heraeus: (0.55 ± 0.04) × 1e-6 × 30.5 = **(1.6775 ± 0.122)e-5 Bq/kg**.

| Heraeus lens isotope | Specific activity Bq/kg | × 1 kg = Bq/physical piece |
|---|---:|---:|
| U238: <1.5 ppt | <1.86e-5 | <1.86e-5 |
| Th232: <0.23 ppt | <9.338e-7 | <9.338e-7 |
| K40: natural K 0.55±0.04 ppb | (1.6775 ± 0.122)e-5 | (1.6775 ± 0.122)e-5 |

These exact per-piece central/limit values are stored in the matrix. Multiply
only by the actual lens placement count: four/module, **308** for 11×7 or
**300** for 75 modules. The 1 kg mass is already included; never multiply by
a mass again or use the much smaller Geant4 surrogate mass.
Mass source: **“Lens mass  measured from cygno team”**. This measures the physical
lens mass; the radioassay remains the Heraeus sample from nEXO Table 6.1.

The Heraeus sample's exact optical grade and equivalence to a finished CYGNO
lens are **not demonstrated**. Neither assay substitution verifies a change in
manufacturing or optical performance. GEM transport remains 50 µm PMMA with
5 µm copper skins; lens transport remains the existing SiO2 cylinder at
2.65 g/cm³. The vessel is electroformed copper (`G4_Cu`, 8.96 g/cm³) with closed
5 mm walls and unchanged dimensions and placement, using the EFCu assay.

Resistor concentrations use a nominal tube: length 17 mm, OD 6 mm, ID 4 mm,
density 2.20 g/cm³, mass 0.000587477826221 kg. Convert once to Bq/reference-piece
and assign each compact surrogate one piece; coating and metal masses are omitted.
The publications establish matching technology/results, not unique batch identity.
Machine provenance retains concentrations, uncertainties, sample limitations,
confidence conventions, upper-limit flags, chain assumptions and conversion constants.

## Normalization, integrity and execution

v5 contributions: GEM core2 + GEM copper2 + cathode2 + supports3 + strips2 + vessel2
+ barrel2 + sensors3 + resistors3 + LensSilica3 + LensPMMA3 + LensPC3 + windows3
= **33** (35 with gas).
v4 contributions: GEM core2 + GEM copper2 + cathode2 + supports3 + strips2 + vessel2
+ lenses3 + sensors3 + resistors3 = **22** (24 with gas). There is no GEM K job.
U/Th secular equilibrium is a modelling assumption, not proven by chain-head
assays; K40 is a single parent. Material macros reset stop controls to 0/0;
optional Rn222 alone stops before Pb210 (82/210).

Python and native ROOT both use, left to right:
`activity * quantity * 60 * 60 * 24 * 365 / actual_generated_primaries`.
Quantity is actual constructed kg for Bq/kg, actual placement count for Bq/piece.
Scale contributions before category sums. Group-Poisson errors do not propagate
assay uncertainty or geometry/model uncertainty.

**Rebuild and use fresh internal and external campaigns in new directories.**
The copper vessel sets particle transport. Stored matrices, fingerprints and
checksums remain immutable; existing output keeps its original scientific
identity and must not be relabeled or reweighted into this configuration.

```bash
# Repository root; environment/path setup from SETUP.md.
python3 study/source_matrix.py config/study/cygno-radioassay-v5.json
python3 study/simulate.py --config config/study/cygno-11x7-v5.json --list
```

See the [internal guide](../internal/README.md), [cluster/CNAF commands](../internal/docs/WORKFLOW.md)
and [validation gates](TWO_STAGE_VALIDATION.md). `internal/cluster/run.sh` runs
the internal campaign inside an allocated node; `condor/subber_geant4.sh internal`
submits a smoke/qualification-size one as one CNAF queue job ([guide](../condor/README.md)). Historical specifications remain
in [history](history/DETECTOR_MODELS.md).
