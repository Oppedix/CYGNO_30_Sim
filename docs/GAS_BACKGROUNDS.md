# Radioactivity of the gas: C14 and Rn222

How we estimate the background from the He/CF4 gas itself. It is off by default. To include it,
add `--gas-bkg yes` when you start an [internal campaign](../internal/README.md):

```bash
python3 study/simulate.py --config config/study/cygno-11x7-v5.json --gas-bkg yes \
  --build "$CYGNO_BUILD" --output "$CYGNO_RUNS/internal-gas" \
  --primaries 10000000 --output-mode compact --jobs 16
```

This adds two contributions, `Gas_C14` and `Gas_Rn222`: 35 instead of 33. The analysis finds them by
itself and gives **two results, `with-gas` and `without-gas`**. The first one has two more categories, `Gas C14` and
`Gas Rn222`. You do not need a second campaign without gas: every contribution is simulated on its own, so the
result `without-gas` is exactly the one of a campaign that never had it.

**These activities are optimistic assumptions taken from other experiments.** They are not CYGNO
measurements and not upper limits. Replace them when there are measurements of the gas and
of a detector with recirculation.

| Isotope | Assumption | Activity per kg of He/CF4 | Taken from |
|---|---|---:|---|
| C14 | C14/C12 = 1.94 × 10⁻¹⁸ in the carbon of CF4 | 4.716324681686152e-5 Bq/kg | Borexino scintillator |
| Rn222 | constant 1 µBq/kg | 1e-6 Bq/kg | XENONnT, liquid xenon |

- **C14.** [Alimonti et al. 1998](https://doi.org/10.1016/S0370-2693(97)01565-7) measured
  (1.94 ± 0.09) × 10⁻¹⁸ in a very pure liquid scintillator. The ratio in CF4 depends on the raw
  material, the production, contact with air and cosmic rays; chemical purification does not
  lower it. The electron spectrum ends at about 156 keV.
- **Rn222.** [Aprile et al. 2025](https://doi.org/10.1103/zc1w-88p6) report
  0.90 ± 0.02 (stat) ± 0.07 (syst) µBq/kg after material selection and continuous distillation. We round to 1 µBq
  per kg **of gas mixture**. This is ambitious: radon comes out of the materials and surfaces, so it
  does not simply scale with the gas mass. It corresponds to 1.53 µBq/m³. Borexino reached about
  1 µBq/m³ in purified nitrogen ([Alimonti et al. 2002](https://doi.org/10.1016/S0927-6505(01)00110-4)),
  but that is the supply gas, not the gas inside a detector.

## From the isotope ratio to Bq/kg

The simulated mixture is 60% He and 40% CF4 with a density of
0.6 × 162.488 + 0.4 × 3574.736 = 1527.3872 g/m³. The mass fraction of carbon is

    wC = (0.4 × 3574.736 / 1527.3872) × 12.0107 / (12.0107 + 4 × 18.998) = 0.1277694840552402

and the activity, with a half-life of 5730 years of 365 days and 98.93% of C12,

    a = ln 2 / (5730 × 31536000 s) × 6.02214076e23 × (1000 / 12.0107) × wC × 0.9893 × 1.94e-18
      = 4.716324681686152e-5 Bq per kg of mixture

For `cygno-11x7-v1` the drift gas is 30.8 m³, 47.0435 kg, with 6.01 kg of carbon:

| Isotope | Activity in the detector [Bq] | Decays per year |
|---|---:|---:|
| C14 | 2.2187 × 10⁻³ | 69,970 |
| Rn222 | 4.7044 × 10⁻⁵ | 1,484 |

These are decays, not detected electrons. Both activities refer to the mass of the **whole
mixture**: do not multiply by the carbon mass again. For radon, do not multiply by the
number of daughters, because one simulated event already contains the chain.

## Which gas is a source

Decays start uniformly in the 154 drift volumes. **The other gas is not a source**: 56.6 kg around the
modules in v5, 0.4 kg between the GEMs, and the gas in the ports.

- For C14 this matters little: about 56 kg are behind the GEMs, whose three foils stop its electrons.
  The rest, between the foils and beside the field cage, is neglected.
- For Rn222 the gammas and energetic electrons from this gas are **missing**, although it is more gas than in the drift volumes.

Pipes and gas tanks are not in the geometry.

## What happens in a decay

- C14 decays to stable N14, with the spectrum of the Geant4 data.
- Rn222 → Po218 → Pb214 → Bi214 → Po214 → Pb210. The chain **stops before Pb210**: with its 22 years
  it does not reach equilibrium with fresh radon. So Pb210, Bi210 and Po210 are missing.
- The radon concentration is constant, with its short-lived daughters in equilibrium. A start-up
  phase or a build-up over years is not described.
- Daughters decay where they are born. Drift of the ions, deposition on the cathode, and
  removal by the circulation are not simulated; they can increase or reduce the background. Radon
  daughters are a known problem in gas TPCs
  ([Battat et al. 2014](https://doi.org/10.1088/1748-0221/9/11/P11004)).
- Radon coming out of the detector materials is not computed. The U238 in the materials stays in full
  equilibrium, and no radon is moved from there to the gas.

## Status

One complete campaign has been run, at CNAF with v4 and 1 million decays per contribution (10,000 ns):

| Groups per year | No cut | 20 mm fiducial | Old final cut |
|---|---:|---:|---:|
| C14 | 71,400 | 57,500 | 55,600 |
| Rn222 | 4,600 | 3,690 | 2,270 |

These use the [grouping of the thesis](ANALYSIS.md#difference-from-the-thesis). The old final cut also required a [single gas volume](ANALYSIS.md#cuts).

None has been run with v5. On a Mac, Rn222 stops with [PART122](KNOWN_ISSUES.md#radioactive-decay-stops-on-macos-part122).
