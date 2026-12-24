# External validation

Both modes default to `cygno-optics-v5`. `external_v5_copper20` and
`external_v5_water-tank` run the shield and source checks below on it, and
`optics_v5_water` checks its optics inside the water tank. On 2026-12-24
(macOS/arm64, Geant4 11.4.2) 200,000 gammas with the water tank gave no groups and
20,000 without shield gave 82; the native analyzer completed both.
The other tests in this page run on v4. `detector_v4` compares complete
placement audits and material/mass/count exports between modes on all layouts.
It proves the single copper cathode and unchanged lens transport against the
explicit archived v3 model. Python and ROOT checks reject model mismatches and
retain read-only historical compatibility.

## Shield and source checks

`validation/external_checks LAYOUT [MODEL [SHIELD]]` builds the real geometry,
then checks the shield, the source sphere and actual GPS sampling (20000
primaries: radius, inward cosine law, uniformity, spectrum bins) and that
external ion recoils are not stopped. CTest runs:

| Test | Shield | What it checks |
|---|---|---|
| `external_<layout>`, `external_v2_<layout>` (all three layouts) | `copper20` | Four `G4_Cu` shells, 200 mm total, each face and layer thickness, no overlaps, detector and optics inside the cavity, sphere outside every copper corner |
| `external_water_cygno-5x5x3-v1`, `external_water_cygno-11x7-v1` | `water-tank` | One `WaterTank` volume of `G4_WATER`; no overlap with detector or optics (1000-point Geant4 check); detector and optics inside the cavity; sphere radius > tank rim distance sqrt(4800² + 5100²); material at world points that prove the cavity and the vertical (y) axis: centre not water, air just inside the cavity face, water just outside each cavity face, water 100 mm inside and air 100 mm outside the tank along ±y, x and z |
| `external_water_rejects_legacy-25x3` | `water-tank` | `legacy-25x3` is refused with the "does not fit inside the water tank" error |

```bash
ctest --test-dir "$CYGNO_BUILD" --output-on-failure -R 'detector_v|external_|optics_v5_water'
python -m unittest discover -s tests -p test_external.py -v
```

Python tests cover the config default (`water-tank`), `copper20`/`none`
overrides in new campaigns and refusal to change the shield inside an existing
campaign. Analysis tests (`test_external.py`, `test_external_merge.py`) use a
small hand-made event set in which every selection removes something: they check
that the production C++ accumulator groups external steps like the Python
internal grouping (a fluorine recoil makes no group), the internal analysis on
raw/compact/both, the flux scale, one external category without published
references, zero-hit campaigns, refusal of retired per-track files, identical
Python and native ROOT windows and bins, all four native selections, and that a
join keeps its members' events apart. The condor test checks
that the frozen-asset probe passes the config's shield. The runner checks model
and shield in config, probes, receipts, geometry and ROOT metadata. No internal
radioactive matrix or source jobs enter external transport.

## Executed locally

On 2026-12-05, macOS/arm64, Geant4 11.4.2, ROOT 6.40.04, fresh build of this
tree (not the CNAF Geant4 11.3.1 target), supplied gamma config:

- CTest: 21/21 passed, including the three water-tank tests above.
- `--shield none`, 2,000,000 primaries, `both`: 10,782 e-/e+ groups. Python
  (raw/compact parity passed) and native ROOT give identical counts, rates and
  every bin. All energies: no cut 10,782, 20 mm fiducial 6,315; ROOT single
  volume 5,893, prompt single site 5,649. 10 < E ≤ 400 keV: 8,948, 5,227, 4,868,
  4,709. Incident rate 1,205,877.55 s⁻¹, so 2×10⁶ primaries are 1.66 s of hall
  exposure.
- Default `water-tank`, 200,000 primaries, `both`: no groups; both analyzers
  complete with zero rates.
- A join of the 2×10⁶ campaign with a second 500,000-primary campaign
  (seed 17424): two contributions, 2.5×10⁶ pooled primaries, Python and ROOT
  identical.
- A complete campaign written by the previous per-track transport is refused by
  both analyzers.

Geometry checks from 2026-12-04 still apply because detector and shield
geometry are unchanged: Geant4 `/geometry/test/run` (resolution 100000,
tolerance 0) on `cygno-11x7-v1` found no overlaps with `water-tank` or
`copper20`; `CYGNO_EXTERNAL radius_mm` 4567.3864287858505 (`none`, `copper20`)
and 7103.5705179572515 (`water-tank`); about 32 µs (water tank) and 25 µs
(copper) per gamma primary on this machine.

These are software checks. No water-tank production statistics, rate or
spectrum exists yet, no neutron transport was run with the water tank, and no
cluster run was made. Results and remaining production gates:
[v4 validation](../../docs/TWO_STAGE_VALIDATION.md). The
[historical execution record](../../docs/history/EXTERNAL_VALIDATION-pre-v4.md)
is retained separately; it does not qualify v4 or water-tank rates.
