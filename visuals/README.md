# Detector pictures

What the simulation really contains. Every picture is made from the geometry that Geant4 builds, not from a separate drawing.

![The detector, opened](images/detector-open.png)

The whole detector with one corner opened: 77 modules in a copper vessel, with 616 lenses on its two faces.

| Page | What it shows |
|---|---|
| **[Detector](detector.md)** | vessel, modules, field cage, resistors, GEMs, cameras, one K40 decay |
| **[Lens](lens.md)** | the 12 lens elements, window, barrel, light path and what each camera sees |
| **[External](external.md)** | the water tank and gammas from the hall |
| **[Materials](materials.md)** | composition, mass and radioactivity of every part |

> **Design assumption: ALL copper parts (vessel, lens barrels, cathodes, GEM skins, field-cage strips) are radiopure electroformed copper (EFCu), 0.131 uBq/kg U238 and 0.034 uBq/kg Th232, from thesis Table 7.1; this is not an assay of CYGNO parts, and K40 and cosmogenic activation (e.g. Co60) are not included.**

## Two independent views of the same geometry

![Navigator and standard viewer](images/geant4-corner.png)

Left: our pictures, which follow straight lines through the geometry with the same Geant4 navigator that moves the particles. Right: the standard Geant4 viewer, same direction. They agree.

## Look at it yourself

Both commands need the Geant4 environment and a build (`BUILD`) with the [viewer](../docs/SETUP.md#interactive-viewer).

Turn, zoom and hide parts in a window (use `external` instead of `internal` for the water tank):

```bash
visuals/view.sh BUILD internal
```

Make all pictures and the materials page again (about one minute). This build also needs the [tests](../docs/VALIDATION.md#run-the-tests) (`-DBUILD_TESTING=ON`), and the [Python packages](../docs/SETUP.md#python-packages) must be active:

```bash
python3 visuals/make_visuals.py --build BUILD
```

| Made from | |
|---|---|
| Detector model | `cygno-optics-v5` |
| Geometry hash | `55853241b309dec4c1eae9bf780246b906ceb783fee6727ef5c9a133ca291ae2` |

`tests/test_visuals.py` fails if the geometry changes and the pictures are not made again.
