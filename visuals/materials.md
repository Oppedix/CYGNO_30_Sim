# Materials and radioactivity

<!-- Written by visuals/make_visuals.py: do not edit by hand. -->

> **Design assumption: ALL copper parts (vessel, lens barrels, cathodes, GEM skins, field-cage strips) are radiopure electroformed copper (EFCu), 0.131 uBq/kg U238 and 0.034 uBq/kg Th232, from thesis Table 7.1; this is not an assay of CYGNO parts, and K40 and cosmogenic activation (e.g. Co60) are not included.**

What each part is made of in Geant4, how much there is of it, and how radioactive it is assumed to be. The colours are the ones used in all the pictures.

![Total activity per component](images/activity.png)

Total activity of each component. Only the windows and the lens elements differ between the two scenarios.

## Composition and mass

| | Component | Geant4 material | Composition by mass | Density g/cm³ | Pieces | Total mass kg |
|---|---|---|---|---:|---:|---:|
| <img src="images/chip-G4_Cu.svg" alt="copper"> | Vessel | `G4_Cu` | Cu 100.0% | 8.96 | 1 | 4734 |
| <img src="images/chip-G4_Cu.svg" alt="copper"> | Lens barrels | `G4_Cu` | Cu 100.0% | 8.96 | 616 | 5548 |
| <img src="images/chip-G4_Cu.svg" alt="copper"> | Cathodes | `G4_Cu` | Cu 100.0% | 8.96 | 77 | 16.6 |
| <img src="images/chip-G4_Cu.svg" alt="copper"> | GEM copper skins | `G4_Cu` | Cu 100.0% | 8.96 | 924 | 16.6 |
| <img src="images/chip-PMMA.svg" alt="PMMA (acrylic)"> | GEM cores | `PMMA` | C 60.0%, O 32.0%, H 8.1% | 1.19 | 462 | 11.0 |
| <img src="images/chip-G4_Cu.svg" alt="copper"> | Field-cage strips | `G4_Cu` | Cu 100.0% | 8.96 | 3,850 | 31.5 |
| <img src="images/chip-PMMA.svg" alt="PMMA (acrylic)"> | Field-cage support | `PMMA` | C 60.0%, O 32.0%, H 8.1% | 1.19 | 154 | 17.8 |
| <img src="images/chip-ResistorFusedSilica.svg" alt="fused silica"> | Resistors | `ResistorFusedSilica` | O 53.3%, Si 46.7% | 2.2 | 4,004 | 0.0248 |
| <img src="images/chip-PMMA.svg" alt="PMMA (acrylic)"> | Windows | `PMMA` | C 60.0%, O 32.0%, H 8.1% | 1.19 | 616 | 82.9 |
| <img src="images/chip-LensFusedSilica.svg" alt="fused silica"> | Lens, silica elements | `LensFusedSilica` | O 53.3%, Si 46.7% | 2.2 | 2,464 | 580 |
| <img src="images/chip-PMMA.svg" alt="PMMA (acrylic)"> | Lens, PMMA elements | `PMMA` | C 60.0%, O 32.0%, H 8.1% | 1.19 | 3,080 | 236 |
| <img src="images/chip-G4_POLYCARBONATE.svg" alt="polycarbonate"> | Lens, polycarbonate elements | `G4_POLYCARBONATE` | C 75.6%, O 18.9%, H 5.5% | 1.2 | 1,848 | 235 |
| <img src="images/chip-G4_Si.svg" alt="silicon"> | Sensors | `G4_Si` | Si 100.0% | 2.33 | 616 | 0.286 |
| <img src="images/chip-CYGNO_gas.svg" alt="He/CF4 gas"> | Drift gas (sensitive) | `CYGNO_gas` | F 80.8%, C 12.8%, He 6.4% | 0.00153 | 154 | 47.0 |
| <img src="images/chip-CYGNO_gas.svg" alt="He/CF4 gas"> | Gas between the GEMs | `CYGNO_gas` | F 80.8%, C 12.8%, He 6.4% | 0.00153 | 308 | 0.376 |
| <img src="images/chip-CYGNO_gas.svg" alt="He/CF4 gas"> | Gas in the rest of the vessel | `CYGNO_gas` | F 80.8%, C 12.8%, He 6.4% | 0.00153 | 1 | 56.6 |
| <img src="images/chip-CYGNO_gas.svg" alt="He/CF4 gas"> | Gas in the ports | `CYGNO_gas` | F 80.8%, C 12.8%, He 6.4% | 0.00153 | 616 | 0.0447 |
| <img src="images/chip-G4_AIR.svg" alt="air"> | Air around the vessel and inside the lenses | `G4_AIR` | N 75.5%, O 23.2%, Ar 1.3% | 0.0012 | 1 | - |
| <img src="images/chip-G4_WATER.svg" alt="water"> | Water tank (external mode only) | `G4_WATER` | O 88.8%, H 11.2% | 1 | 1 | 6.46×10<sup>5</sup> |

The gas, the air and the water are not radioactive sources in the standard simulation.

## Activity

Activity per kg, and the total for the whole detector. `<` is an upper limit used as the value; a dash means that no value is available and none is simulated.

| | Component | Scenario | U238 | Th232 | K40 | Unit | Total U238 / Th232 / K40, mBq | Source |
|---|---|---|---:|---:|---:|---|---|---|
| <img src="images/chip-G4_Cu.svg" alt="copper"> | Vessel | both (fixed) | 1.31×10<sup>-7</sup> | 3.40×10<sup>-8</sup> | - | Bq/kg | 0.620 / 0.161 / - | electroformed copper, thesis Table 7.1 |
| <img src="images/chip-G4_Cu.svg" alt="copper"> | Lens barrels | both (fixed) | 1.31×10<sup>-7</sup> | 3.40×10<sup>-8</sup> | - | Bq/kg | 0.727 / 0.189 / - | electroformed copper, thesis Table 7.1 |
| <img src="images/chip-G4_Cu.svg" alt="copper"> | Cathodes | both (fixed) | 1.31×10<sup>-7</sup> | 3.40×10<sup>-8</sup> | - | Bq/kg | 2.17×10<sup>-3</sup> / 5.63×10<sup>-4</sup> / - | electroformed copper, thesis Table 7.1 |
| <img src="images/chip-G4_Cu.svg" alt="copper"> | GEM copper skins | both (fixed) | 1.31×10<sup>-7</sup> | 3.40×10<sup>-8</sup> | - | Bq/kg | 2.17×10<sup>-3</sup> / 5.63×10<sup>-4</sup> / - | electroformed copper, thesis Table 7.1 |
| <img src="images/chip-PMMA.svg" alt="PMMA (acrylic)"> | GEM cores | both (fixed) | <1.36×10<sup>-5</sup> | <4.47×10<sup>-6</sup> | - | Bq/kg | 0.150 / 0.0491 / - | SNO acrylic, arXiv:0709.4524 Table 3; K40 not reported |
| <img src="images/chip-G4_Cu.svg" alt="copper"> | Field-cage strips | both (fixed) | 1.31×10<sup>-7</sup> | 3.40×10<sup>-8</sup> | - | Bq/kg | 4.13×10<sup>-3</sup> / 1.07×10<sup>-3</sup> / - | electroformed copper, thesis Table 7.1 |
| <img src="images/chip-PMMA.svg" alt="PMMA (acrylic)"> | Field-cage support | both (fixed) | 9.05×10<sup>-6</sup> | 5.05×10<sup>-6</sup> | 7.12×10<sup>-5</sup> | Bq/kg | 0.161 / 0.0900 / 1.27 | Reynolds UVT acrylic, NIM A 943 (2019) 162443 Table 1; K40 from thesis Table 7.1 |
| <img src="images/chip-ResistorFusedSilica.svg" alt="fused silica"> | Resistors | both (fixed) | 3.13×10<sup>-8</sup> | 4.77×10<sup>-9</sup> | 1.42×10<sup>-7</sup> | Bq/piece | 0.125 / 0.0191 / 0.567 | MBNL resistor, arXiv:2601.05985 Table 9 |
| <img src="images/chip-PMMA.svg" alt="PMMA (acrylic)"> | Windows | measured | 1.50×10<sup>-3</sup> | 1.00×10<sup>-3</sup> | <0.0160 | Bq/kg | 124 / 82.9 / 1326 | Sample PMMA PCI DDT113 |
| <img src="images/chip-PMMA.svg" alt="PMMA (acrylic)"> | Windows | optimistic | 9.05×10<sup>-6</sup> | 5.05×10<sup>-6</sup> | 7.12×10<sup>-5</sup> | Bq/kg | 0.750 / 0.419 / 5.90 | UVT acrylic, Reynolds Polymer, ICP-MS, NIM A 943 (2019) 162443 Table 1; retained thesis Table 7.1 Acrylic |
| <img src="images/chip-LensFusedSilica.svg" alt="fused silica"> | Lens, silica elements | measured | <6.20×10<sup>-4</sup> | <3.30×10<sup>-4</sup> | 8.00×10<sup>-3</sup> | Bq/kg | 359 / 191 / 4636 | Heraeus Spectrosil disks, HPGe GeMPI4 |
| <img src="images/chip-LensFusedSilica.svg" alt="fused silica"> | Lens, silica elements | optimistic | <1.86×10<sup>-5</sup> | <9.34×10<sup>-7</sup> | 1.68×10<sup>-5</sup> | Bq/kg | 10.8 / 0.541 / 9.72 | Heraeus quartz, NAA, arXiv:1805.11142v2 Table 6.1 |
| <img src="images/chip-PMMA.svg" alt="PMMA (acrylic)"> | Lens, PMMA elements | measured | 1.50×10<sup>-3</sup> | 1.00×10<sup>-3</sup> | <0.0160 | Bq/kg | 353 / 236 / 3769 | Sample PMMA PCI DDT113 |
| <img src="images/chip-PMMA.svg" alt="PMMA (acrylic)"> | Lens, PMMA elements | optimistic | 9.05×10<sup>-6</sup> | 5.05×10<sup>-6</sup> | 7.12×10<sup>-5</sup> | Bq/kg | 2.13 / 1.19 / 16.8 | UVT acrylic, Reynolds Polymer, ICP-MS, NIM A 943 (2019) 162443 Table 1; retained thesis Table 7.1 Acrylic |
| <img src="images/chip-G4_POLYCARBONATE.svg" alt="polycarbonate"> | Lens, polycarbonate elements | measured | 7.00×10<sup>-4</sup> | 3.00×10<sup>-4</sup> | 7.00×10<sup>-3</sup> | Bq/kg | 165 / 70.5 / 1646 | Sample TECANAT DDT8896 |
| <img src="images/chip-G4_POLYCARBONATE.svg" alt="polycarbonate"> | Lens, polycarbonate elements | optimistic | 9.05×10<sup>-6</sup> | 5.05×10<sup>-6</sup> | 7.12×10<sup>-5</sup> | Bq/kg | 2.13 / 1.19 / 16.7 | assumed equal to PMMA: UVT acrylic, Reynolds Polymer, ICP-MS, NIM A 943 (2019) 162443 Table 1; assumed equal to PMMA: retained thesis Table 7.1 Acrylic |
| <img src="images/chip-G4_Si.svg" alt="silicon"> | Sensors | both (fixed) | 2.00×10<sup>-3</sup> | 2.80×10<sup>-3</sup> | 9.00×10<sup>-3</sup> | Bq/kg | 0.572 / 0.801 / 2.57 | thesis Table 7.1 |

Full references and conversions: [radioactive sources](../docs/STUDY_SOURCES.md).
