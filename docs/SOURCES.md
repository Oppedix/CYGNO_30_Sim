# Radioactive sources (internal mode)

Which activities we assume, where they come from, and how the decays are simulated and turned
into rates. The full table with masses and total activities is
[materials](../visuals/materials.md); the gas is in [gas backgrounds](GAS_BACKGROUNDS.md).

> **Design assumption: ALL copper parts (vessel, lens barrels, cathodes, GEM skins, field-cage strips) are radiopure electroformed copper (EFCu), 0.131 uBq/kg U238 and 0.034 uBq/kg Th232, from thesis Table 7.1; this is not an assay of CYGNO parts, and K40 and cosmogenic activation (e.g. Co60) are not included.**

That is a lot of electroformed copper: 4734 kg of vessel, 5548 kg of barrels and about 65 kg of
cathodes, GEMs and strips, **10.3 t** in all.

## Contributions

One contribution is one isotope chain in one component; the runner simulates each of them
separately. The list is the [v5 matrix](../config/study/cygno-radioassay-v5.json). It has
**33 material contributions**, or **35 contributions** with the gas:

- U238 and Th232 in the parts without a K40 value: GEM cores, GEM copper, cathode, strips,
  vessel and barrels (6 × 2 = 12);
- U238, Th232 and K40 in the field-cage support, sensors, resistors, the three lens
  materials and the windows (7 × 3 = 21);
- with `--gas-bkg yes`, also C14 and Rn222 in the drift gas.

Of the 33 activities, 21 are fixed in the matrix. The other 12, for the lenses and the
windows, come from a [scenario](#scenarios) when you analyse.

## Fixed activities

`<` is an upper limit, which we use **as if it were the value**. "omitted" means that there is
no value and nothing is simulated; it does not mean zero.

| Component | Transport material | Assay reference | U238 | Th232 | K40 | Units | Status and source |
|---|---|---|---:|---:|---:|---|---|
| Vessel | copper | EFCu | 1.31e-7 | 3.4e-8 | omitted | Bq/kg | [thesis Table 7.1][thesis] |
| LensBarrel | copper | EFCu | 1.31e-7 | 3.4e-8 | omitted | Bq/kg | as the vessel; copper is [our assumption](GEOMETRY.md#lens) |
| Cathode | copper | EFCu | 1.31e-7 | 3.4e-8 | omitted | Bq/kg | thesis Table 7.1 |
| GEMsCopper | copper | EFCu | 1.31e-7 | 3.4e-8 | omitted | Bq/kg | thesis Table 7.1 |
| RingStrips | copper | EFCu | 1.31e-7 | 3.4e-8 | omitted | Bq/kg | thesis Table 7.1 |
| GEMsPolyimide | PMMA | SNO acrylic | <1.364e-5 | <4.466e-6 | omitted | Bq/kg | GEM cores. 95% CL limits, neutron activation, [Leonard Table 3, row 38][sno]. K was not reported |
| RingSupports | PMMA | Reynolds UVT acrylic | 9.05e-6 | 5.05e-6 | 7.12e-5 | Bq/kg | U and Th measured, [Arnquist Table 1][pmma]; the highest replicate, no uncertainty given. K is a stand-in from Table 7.1 |
| Sensors | silicon | Silicon | 0.002 | 0.0028 | 0.009 | Bq/kg | thesis Table 7.1; not known if measured or limit |
| Resistors | fused silica | MBNL resistor | 3.1324317694119256e-8 | 4.770319948916886e-9 | 1.4155278222802016e-7 | Bq/piece | measured, [Anker Table 9][resistor] and [MacLellan Table IV, row 60][radioassay] |

[sno]: https://arxiv.org/abs/0709.4524v2
[pmma]: https://doi.org/10.1016/j.nima.2019.162443
[resistor]: https://arxiv.org/abs/2601.05985v2
[radioassay]: https://arxiv.org/abs/2604.15406v1
[thesis]: ../config/study/thesis-table7.1.json

These are samples from the literature. None of them is a measurement of a CYGNO part.

## Scenarios

A scenario is a file with the 12 open activities: U238, Th232 and K40 for LensSilica, LensPMMA,
LensPC and Windows. You give it to the [analyzer](../analysis/common_c++/README.md#run) with
`--scenario`, so one simulation serves all scenarios. All values are in Bq/kg, as U238 / Th232 / K40.

| Component | [`measured`](../config/study/scenarios/measured.json) | Sample | [`optimistic`](../config/study/scenarios/optimistic.json) | Source |
|---|---|---|---|---|
| LensSilica | <6.2e-4 / <3.3e-4 / (8 ± 4)e-3 | Heraeus Spectrosil disks, HPGe GeMPI4 | <1.86e-5 / <9.338e-7 / 1.6775e-5 | Heraeus quartz, U and Th 90% CL limits, [nEXO Table 6.1][lens] |
| LensPMMA | (1.5 ± 0.4)e-3 / (1.0 ± 0.3)e-3 / <1.6e-2 | PMMA PCI DDT113 | 9.05e-6 / 5.05e-6 / 7.12e-5 | as RingSupports |
| LensPC | (7 ± 2)e-4 / (3 ± 1)e-4 / (7 ± 2)e-3 | TECANAT DDT8896 | 9.05e-6 / 5.05e-6 / 7.12e-5 | **assumption**: the PMMA values; we found no assay of ultra-pure polycarbonate |
| Windows | as LensPMMA | PMMA PCI DDT113 | as LensPMMA | as RingSupports |

[lens]: https://arxiv.org/abs/1805.11142v2

In `measured`, the assay gives several isotopes of each chain. For the whole chain we take
the value of Ra226 (U238) and of Th228 (Th232), the tightest ones.

**To add a scenario**, copy one of the two files, change `scenario_id` and the values, and say where
each value comes from. The file must have exactly these 12 entries.

## Conversions

Activity per gram: U **12400**, Th **4060** and natural K **30.5** Bq/g (the last already includes
the K40 fraction).

- U and Th: 1 ppt = 1 pg/g = 10⁻⁹ g/kg. SNO acrylic, 1.1 ppt each:
  1.1 × 10⁻⁹ × 12400 = 1.364 × 10⁻⁵ Bq/kg of U238, and 4.466 × 10⁻⁶ Bq/kg of Th232.
- K: 1 ppb = 10⁻⁶ g/kg. Heraeus quartz, (0.55 ± 0.04) ppb: × 30.5 = (1.6775 ± 0.122) × 10⁻⁵ Bq/kg.
- **Resistors**: measured 4.30 ± 0.20 ppt U, 2.00 ± 0.16 ppt Th and 7.90 ± 0.20 ppb K. We convert
  them once with the mass of a real tube (17 mm long, 6 mm outer and 4 mm inner diameter,
  2.20 g/cm³: 0.5875 g) into Bq per piece. Each simulated resistor, which is a much smaller block,
  counts as one piece. Coating and metal are left out. The papers show the same
  technology, not the same production batch.

## Normalization

For each contribution:

    rate [per year] = counts × activity × quantity × 31,536,000 / simulated decays

The quantity is the mass in kg, or the number of pieces for Bq/piece. Both come from the built
geometry (`quantities.tsv` in the campaign), and the number of decays from the ROOT file. A year
has 365 days. Contributions are scaled first and summed afterwards. The errors contain only the
statistics of the simulated counts, **not** the uncertainty of the activities.

## Where the decays start

Each event is one nucleus at rest, at a random point of the chosen component, uniform in the
volume of the material. First a piece is chosen, then a point inside it. For the lenses the
element is chosen in proportion to its volume. For the vessel only points in the copper are kept,
not in the gas or in the ports. Surface contamination is not simulated.

In your own macro, choose the component and the isotope like this (the names are those of the
tables above, plus `Gas`):

```text
/detector/RadElement Windows
/isotope/AtomicNumber 19
/isotope/MassNumber 40
```

Get a complete macro from the runner with `--list` or `--macros-dir`
([internal guide](../internal/README.md#1-look-at-what-will-run)).

## Decay settings

- **Whole chains.** U238 and Th232 are followed to stable lead in one event, with every daughter at
  the activity of the parent (secular equilibrium). This is an assumption: the assays do not prove
  it. K40 is a single decay. Rn222 stops before Pb210. The U235 chain is not simulated.
- **No time limit.** By default Geant4 11 does not let very long-lived nuclei decay. The macros raise the limit
  (`thresholdForVeryLongDecayTime 1.0e+60 year`). This is a technical setting, not an exposure time.
- **Recoil nuclei stop where they are born** (charge above 2). Alpha particles, electrons and
  gammas are followed normally.
- **Physics list**: `QGSP_BIC_EMZ` plus radioactive decay.
- **Seeds** come from the seed in the config and the name of the contribution, so the same config
  always gives the same random numbers.
- `/rdecay01/fullChain false` stops after the first decay. `/stopChain/ZStopDecay` and
  `/stopChain/AStopDecay` stop a chain before a given nucleus; 0 and 0 switch this off.

Before a campaign starts, the runner simulates four chains to see that Geant4 can do all this: U238
with and without the raised limit, Th232 and Bi212
([known problem on macOS](KNOWN_ISSUES.md#radioactive-decay-stops-on-macos-part122)).
