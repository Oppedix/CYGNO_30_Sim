# External v4 validation

Both modes default to `cygno-copper-cathode-v4`. `detector_v4` compares complete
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
ctest --test-dir "$CYGNO_BUILD" --output-on-failure -R 'detector_v4|external_'
python -m unittest discover -s tests -p test_external.py -v
```

Python tests cover the config default (`water-tank`), `copper20`/`none`
overrides in new campaigns, refusal to change the shield inside an existing
campaign, and `shield` in the native analyzer summary. The condor test checks
that the frozen-asset probe passes the config's shield. The runner checks model
and shield in config, probes, receipts, geometry and ROOT metadata. No internal
radioactive matrix or source jobs enter external transport.

## Executed locally

On 2026-12-04, macOS/arm64, Geant4 11.4.2, fresh build of this tree (not the
CNAF Geant4 11.3.1 target):

- CTest: 21/21 passed, including the three water-tank tests above.
- Geant4 `/geometry/test/run` (resolution 100000, tolerance 0) on
  `cygno-11x7-v1` reported no overlaps with `water-tank` or `copper20`.
- Printed `CYGNO_EXTERNAL radius_mm` for `cygno-11x7-v1`: 4567.3864287858505
  (`none`), 4567.3864287858505 (`copper20`, identical to the previous binary),
  7103.5705179572515 (`water-tank`).
- Gamma smoke through `external/study/simulate.py`, 1000 primaries, compact, for
  `water-tank` and for `--shield copper20`: both complete, 1000 generated and
  processed, 0 aborted. Python and native ROOT analyses of both report the
  saved shield, the radius above and incident rates 2916896.96 s⁻¹ (water tank)
  and 1205877.55 s⁻¹ (copper), equal to 0.46 × 4πR_cm².
- Wall time for 10⁶ gamma primaries, one worker, `cygno-11x7-v1`, compact:
  35.1 s with the water tank and 28.3 s with copper (about 3 s of each is
  initialization), i.e. about 32 µs and 25 µs per primary on this machine.

These are software checks. No water-tank production statistics, rate or
spectrum exists yet, no neutron transport was run with the water tank, and no
cluster run was made. Results and remaining production gates:
[v4 validation](../../docs/TWO_STAGE_VALIDATION.md). The
[historical execution record](../../docs/history/EXTERNAL_VALIDATION-pre-v4.md)
is retained separately; it does not qualify v4 or water-tank rates.
