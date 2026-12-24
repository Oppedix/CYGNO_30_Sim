#ifndef CYGNO_LENS_PRESCRIPTION_HH
#define CYGNO_LENS_PRESCRIPTION_HH

// Lobre low-radioactivity 12-element lens and barrel, used by cygno-optics-v5.
// Like DetectorGeometry.hh: no Geant4/ROOT dependency, all lengths in mm.
//
// Provenance: L1, L2, L8 and L9 come from Lobre manufacturing drawings. The eight
// plastic elements and the barrel were read from the layout and the mechanical
// section (Fig. 3) in Lobre report P22-003 (15/10/2025). The same tracing applied to
// the four silica elements recovers their radii within about 3% and their drawing
// masses within 1%; a paraxial trace of the 12 elements gives f = 24.7 (nominal 25).
// Barrel material is NOT stated by Lobre: copper is our design assumption.
// Omitted: L12 flange, small retaining rings, aperture stop.
#include <cmath>

namespace cygno {
namespace lens {
// Source component of each element, which also fixes its material.
inline constexpr const char* silica = "LensSilica";
inline constexpr const char* pmma = "LensPMMA";
inline constexpr const char* polycarbonate = "LensPC";

// z: front vertex, measured from the L1 front vertex towards the sensor.
// Radius > 0: centre of curvature towards the sensor; 0: flat face.
// dish: radius of a concave face; beyond it the face is a flat annulus at rim height.
struct Element {
  const char* id;
  const char* component;
  double z, thickness, rFront, rBack, diameter, dishFront, dishBack;
};
inline constexpr Element elements[] = {
  {"L1",  silica,          0.00, 23.0,     149.093,   46.568, 95.0,  0.00, 35.0},
  {"L2",  silica,         44.60,  6.7145, -102.276,   78.178, 95.0, 33.65, 35.0},
  {"L3",  pmma,           91.60, 25.0,     221.3,   -173.6,   95.0,  0.00,  0.0},
  {"L4",  polycarbonate, 159.00, 25.0,      88.1,     56.6,   95.0,  0.00, 38.5},
  {"L5",  pmma,          192.20, 25.0,      94.1,   -202.4,   95.0,  0.00,  0.0},
  {"L6",  pmma,          237.50, 21.6,      70.5,    -79.1,   75.0,  0.00,  0.0},
  {"L7",  polycarbonate, 260.60, 12.0,     -78.1,     83.3,   75.0, 37.50, 37.5},
  {"L8",  silica,        273.70, 12.03,     84.23,  -587.319, 75.0,  0.00,  0.0},
  {"L9",  silica,        287.30, 22.4166,   58.282, -163.032, 75.0,  0.00,  0.0},
  {"L10", pmma,          310.70, 12.3,      34.3,      0.0,   50.0,  0.00,  0.0},
  {"L11", polycarbonate, 326.40,  4.2,    -125.3,     19.6,   52.0, 26.00, 15.9},
  {"L12", pmma,          333.80, 10.8,      24.7,     91.3,   31.8,  0.00, 15.2}};

struct BarrelSection { double zStart, zEnd, innerRadius, outerRadius; };
inline constexpr BarrelSection barrel[] = {
  {  2.1,  59.7, 47.6, 52.5}, { 59.7,  64.7, 42.5, 52.5}, { 64.7,  96.0, 44.7, 52.5},
  { 96.0, 110.9, 47.6, 52.5}, {110.9, 171.0, 44.7, 52.5}, {171.0, 213.8, 47.6, 52.5},
  {213.8, 240.0, 40.0, 52.5}, {240.0, 318.0, 37.6, 52.5}, {318.0, 328.6, 26.1, 52.5},
  {328.6, 347.1, 26.1, 49.3}};

inline constexpr double pi = 3.14159265358979323846;
// Height of a spherical face above its vertex plane at radius r, signed like R.
inline double Sag(double R, double r) {
  return R == 0 ? 0 : std::copysign(std::abs(R)-std::sqrt(R*R-r*r), R);
}
inline double CapVolume(double R, double r) {
  const double h = std::abs(Sag(R,r));
  return pi*h*h*(3*std::abs(R)-h)/3;
}
// Extreme planes of an element, measured from its own front vertex.
inline double FrontPlane(const Element& e) { return e.rFront < 0 ? Sag(e.rFront,e.dishFront) : 0; }
inline double BackPlane(const Element& e) {
  return e.thickness + (e.rBack > 0 ? Sag(e.rBack,e.dishBack) : 0);
}
// Exact: bounding cylinder, minus the material outside a convex face, minus a concave dish.
inline double Volume(const Element& e) {
  const double a = e.diameter/2;
  const auto outsideConvex = [a](double R) { return pi*a*a*std::abs(Sag(R,a))-CapVolume(R,a); };
  return pi*a*a*(BackPlane(e)-FrontPlane(e))
    - (e.rFront < 0 ? CapVolume(e.rFront,e.dishFront) : outsideConvex(e.rFront))
    - (e.rBack > 0 ? CapVolume(e.rBack,e.dishBack) : outsideConvex(e.rBack));
}
inline double BarrelVolume() {
  double volume = 0;
  for (const auto& s : barrel)
    volume += pi*(s.outerRadius*s.outerRadius-s.innerRadius*s.innerRadius)*(s.zEnd-s.zStart);
  return volume;
}
} // namespace lens
} // namespace cygno
#endif
