# Physics of the external simulation

What the hall gammas and neutrons are, where they start, which shield they cross
and how a number of simulated particles becomes an exposure time. How to run it
is in the [external guide](../README.md).

## Source sphere and exposure time

Each event is one gamma or neutron. It starts at a random point of an **imaginary
sphere** centred on the detector, uniform over the surface, and flies inward with a
cosine law: p(μ) = 2μ, where μ is the cosine of the angle to the inward normal. This is
exactly how an isotropic field crosses a closed surface. Nothing is aimed at the
detector, and particles that miss it stay in the count.

With sphere radius R, area S = 4πR² and flux Φ, the number of particles per second is

- Φ × S if the flux is an **inward current** (the gamma config);
- Φ × S / 4 if it is a **scalar flux** (the neutron config).

N simulated particles are therefore N / rate seconds of exposure. For the gamma flux
Φ = 0.46 cm⁻² s⁻¹ and `cygno-11x7-v1`:

| Shield | R [mm] | S [cm²] | Gammas per second | Exposure of 10⁹ gammas |
|---|---|---|---|---|
| water tank | 7103.57 | 6.341 × 10⁶ | 2.917 × 10⁶ | 342.8 s |
| copper box, or none | 4672.48 | 2.743 × 10⁶ | 1.262 × 10⁶ | 792.4 s |

The radius encloses the whole shield plus 100 mm; without shield it is the copper-box
radius, so the two have the same number of gammas per second. Between the sphere and the shield there is only
air. The analyzer reads the radius from the campaign.

## Gamma spectrum and flux

- **Flux**: 0.46 ± 0.06 ± 0.03 cm⁻² s⁻¹ in 57–2800 keV, measured in Hall C
  ([Luzzi et al., PRD 114 (2026)](https://doi.org/10.1103/rm39-mmyk),
  [manuscript](https://arxiv.org/html/2605.09835v3)). Its Eq. 8 divides by the full
  sphere area with inward cosine directions, so it is an inward current: **no extra
  factor 1/4**. The uncertainty is not propagated by our analysis.
- **Shape**: an older one, from `CYGNOtest_surface_gamma.mac` of
  [CYGNO-MC](https://github.com/CYGNUS-RD/CYGNO-MC/tree/3a7f8c088b90503a84af9d70febf1de1ee1471c2),
  cut to the same energy range. The 2026 paper does not tabulate its continuum. Ask its
  authors for it before you claim a prediction with the 2026 spectrum. The line fluxes
  alone cannot replace it.
- We read the old points as bins with constant density, each point being the upper edge,
  and integrate over the bin width. The original points and their checksum are in
  [`historical-gps-spectra.json`](../config/historical-gps-spectra.json).

Do not use these inputs as if they were general:

- The flux depends on the position in the hall and on radon.
- Hall C comes from a [preliminary CYGNO-30 concept](https://agenda.infn.it/event/41250/contributions/230475/attachments/118947/172261/Baracchini_CYGNO_LNGS_SC_April_2024_closed.pdf).
  The real position is **not confirmed**. Neither flux is valid for Hall F (the CYGNO-04 site).
- [Malczewski et al. (2013)](https://doi.org/10.1007/s10967-012-1990-9) give about
  0.25 cm⁻² s⁻¹ as a laboratory mean, in another energy band and with another
  efficiency treatment. The older value 0.56 is history only.
- `CYGNO_surface_gamma_50Water5Cu_inputdist50Water.mac` of CYGNO-MC starts **after** 50 cm
  of water. With our shield it would count the attenuation twice, so we do not use it.

## Neutrons

The config uses the Hall C "dry" values of
[Wulandari et al. (2004)](https://doi.org/10.1016/j.astropartphys.2004.07.005)
([text](https://arxiv.org/pdf/hep-ex/0312050), Table 8), for neutrons from
radioactivity in the rock:

| Energy up to [MeV] | 5×10⁻⁸ | 10⁻³ | 2.5 | 5 | 10 | sum |
|---|---|---|---|---|---|---|
| Flux [10⁻⁶ cm⁻² s⁻¹] | 0.24 | 0.93 | 0.91 | 0.15 | 0.03 | 2.26 |

- They are **calculated**, with scattering in the hall, not measured, and depend on the humidity of the rock.
- They are totals per bin. We take a constant density inside each wide bin, which
  describes thermal neutrons and their capture in copper poorly.
- The paper does not say if the flux is scalar or a surface current. We assume
  **scalar**. If this is wrong, the rate changes by a **factor 4**.
- Neutrons made by muons are not included and need their own config. The old CYGNO-MC
  neutron macro reaches 2 GeV with unclear units, so we do not use it.
- **We do not run neutrons with the water tank.** About 2 m of water should slow down
  and capture nearly all of them, so a direct simulation would give no hits. This is an
  expectation, not a result. An estimate needs biasing or a simulation in stages. The
  copper box is a poor neutron moderator.
- Nuclear recoils are in raw output but not in compact output, so they are not in any
  analysed spectrum. Only electrons, for example from capture gammas, are counted.

## Physics list

`QGSP_BIC_HP_EMZ` plus radioactive decay. It includes high-precision neutron transport
(needs the G4NDL data) and does not stop recoil nuclei, unlike the
[internal mode](../../docs/SOURCES.md#decay-settings). Not checked: thermal neutron
scattering on bound atoms, recoil production thresholds, capture cascades, delayed
activation. Geant4 warns that some isotopes, such as Ar in air, use substitute data.

## Shields

The dimensions are in [`common/ExternalGeometry.hh`](../../common/ExternalGeometry.hh).
Pictures: [visuals/external.md](../../visuals/external.md).

The **cavity** is a box of air around the vessel and the cameras, 10 mm larger than them
on each side: half-size 2790 × 2832 × 1465.66 mm for `cygno-11x7-v1`.

- **Water tank**: the size of the XENONnT tank ([arXiv:1708.07051](https://arxiv.org/abs/1708.07051)),
  a `G4_WATER` cylinder 9.6 m across and 10.2 m high, with a vertical axis (Y).
  Water around the cavity: 2.27 m above and below, 2.01 m at the sides, 3.33 m in front
  and behind, and at least **1.65 m** at the four vertical edges.
- **Copper box**: four closed `G4_Cu` shells of 5 cm around the same cavity, 20 cm in all;
  outer half-size 2990 × 3032 × 1665.66 mm.
- `legacy-25x3` is 12.6 m long and does not fit in the tank; the program refuses it.

**Not modelled**: the wall between cavity and water, the steel tank, floor, roof, supports,
cable openings, the hall and the rock; a muon veto, muons and what they produce;
radioactivity of water, steel or copper box, and radon in the cavity. Every particle has
weight 1 (no biasing).
