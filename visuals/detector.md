# The detector

[Pictures](README.md) · **Detector** · [Lens](lens.md) · [External](external.md) · [Materials](materials.md)

Colours show materials and are the same in every picture. Dimensions and formulas: [geometry](../docs/SINGLE_MODULE_GEOMETRY.md).

## The whole detector

![Outside](images/detector-outside.png)

A copper box with four lenses per module on each of its two large faces.

![Opened](images/detector-open.png)

The same view, opened in steps from right to left: vessel, last GEM, field cage, cathodes.

![Section along the drift](images/detector-side-section.png)

Cut along the drift direction through one module and its lenses. Foils, strips and cathode are drawn thicker than they are, or they would be invisible.

![Sections across the drift](images/detector-front-section.png)

Cuts across the drift direction. Left, the modules (walls drawn thicker). Right, the ports in the copper wall.

## One module

![One module](images/module.png)

One module with its 8 cameras. The vessel is hidden.

![Exploded module](images/module-exploded.png)

One half of the module, pulled apart along the drift. Only the distances between the parts are changed.

## Field cage

![Field cage](images/field-cage.png)

Copper strips inside a thin acrylic sheet, with one chain of resistors on top.

![Field-cage thicknesses](images/field-cage-section.png)

The field cage exactly as a particle leaving the drift gas meets it. The strips are meant to be 35 µm thick on every side, but the strip solid slightly overlaps the drift gas and the support, so the thickness differs from side to side. This is an old, [documented](../docs/KNOWN_ISSUES.md#unresolved-geometry-assumptions) imperfection, not a new one.

## GEMs

![GEM stack](images/gem-stack.png)

The three GEMs are continuous foils: the holes are not simulated.

## A real simulated event

![K40 decay](images/event-k40.png)

One K40 decay in a window, simulated with this geometry. It was chosen because its gamma leaves energy in the drift gas; about 1 in 10,000 of the simulated window and lens K40 decays did.

## The same detector in the standard Geant4 viewer

![Navigator and standard viewer](images/geant4-corner.png)

One corner with its cameras, seen from the same direction with the two methods.
