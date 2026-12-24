# The lens

[Pictures](README.md) · [Detector](detector.md) · **Lens** · [External](external.md) · [Materials](materials.md)

All 616 lenses are identical. Light enters from the left, through the window, and ends on the sensor.

![Section along the axis](images/lens-section.png)

Cut along the lens axis, in true proportions.

![Lens cut open](images/lens-cutaway.png)

The same lens with one quarter removed.

![The twelve elements](images/lens-elements.png)

The twelve elements, all at the same scale, with material, diameter and mass. One quarter of each is removed.

![Window and first lens](images/lens-contact.png)

Where the window meets the copper wall and the first lens.

## Light path

![Light path](images/lens-light-path.png)

Rays from five points of the GEM, bent at every surface of the simulated lens. The focal length is 24.7 mm, as expected. For a GEM at 600 mm the sharpest image falls 1.3 mm in front of the sensor; this does not affect the background simulation, where light is not simulated.

![What each camera sees](images/lens-coverage.png)

The area of the GEM seen by each of the four cameras. Together they cover the whole GEM, with some overlap.

## Where the shapes come from

| Part | Source |
|---|---|
| L1, L2, L8, L9 (silica) | Lobre manufacturing drawings |
| L3, L4, L5, L6, L7, L10, L11, L12 (plastic) | traced from the drawings in Lobre report P22-003 |
| Barrel shape | simplified, traced from the mechanical section in P22-003 |
| Barrel material | not stated by Lobre; copper is **our assumption** |

Not simulated: the L12 flange, the small retaining rings, the aperture stop and the camera electronics.

## The same lens in the standard Geant4 viewer

![Navigator and standard viewer](images/geant4-lens.png)

Side view without the barrel. The standard viewer draws curved surfaces with flat pieces; the simulation uses the smooth shapes on the left.
