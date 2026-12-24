> Historical record: collaboration code and CAD inspected on 2026-10-22 for the external source and shield. Moved from the external physics page; [current page](../../external/docs/PHYSICS.md).

## Collaboration code and CAD inspected

- [CYGNO-MC at 3a7f8c088b90503a84af9d70febf1de1ee1471c2](https://github.com/CYGNUS-RD/CYGNO-MC/tree/3a7f8c088b90503a84af9d70febf1de1ee1471c2):
  `CYGNODetectorConstruction.cc` constructs four nested material boxes with an
  inner air cavity, GPS generates primaries, `CYGNODetectorLNGS.cc` describes a
  historical Hall B/rock model without concrete by default. The constructor
  explicitly warns that laboratory translations are WIP and advises NoCave.
  No cave model is imported or certified here.
- Both `CYGNOtest_surface_*.mac` files use GPS `User` energy histograms, surface
  spheres, global `iso` directions and a normalization FIXME. The new source uses
  local inward **cosine** incidence, not these historical angular settings.
- `CYGNO_surface_gamma_50Water5Cu_inputdist50Water.mac` reads
  `input_distribution/E_after_50cmWater_MeV.txt`, already downstream of 50 cm
  water, and also has a derived angular distribution. It is deliberately excluded
  from an unattenuated environmental source transported through our own water
  tank or copper. Using it here would conflate source boundaries and
  double-count attenuation.
- `config_lngs.py` / `submit_jobs_lngs.py` are Python-2/PBS-era workflows with
  hard-coded software/storage paths and destructive scratch cleanup. Their
  isolation/seed/log ideas are retained through the existing modern runtime;
  those scripts are not copied into production.
- [geometry at dbf18a370568b5e12d8562950c4a4276d819e949](https://github.com/CYGNUS-RD/geometry/tree/dbf18a370568b5e12d8562950c4a4276d819e949):
  inspected all shield STL meshes in `cygno_04_v2` and `cygno_04_v3`. v2 has the
  combined `shield_Cu` and split `shield0..3_Cu`, a camera shield, PE and water;
  v3 has `InnerShieldCu`/`OuterShieldCu`. Their mesh bounds and facet counts were
  checked, not just filenames. They are translated, detector-specific mechanical
  assemblies, not four universal 5-cm shells. None is substituted for our detector.

Numerical historical spectrum points, upstream revision, file paths and SHA256
are saved in `external/config/historical-gps-spectra.json`. Conversion of the
historical gamma heights treats the `User` points as upper-edge bins with
constant density and integrates the clipped widths before normalization. This
interpretation is explicit because the upstream weights are not certified fluxes.

