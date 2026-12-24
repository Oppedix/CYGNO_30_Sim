#ifndef CYGNO_DETECTOR_GEOMETRY_HH
#define CYGNO_DETECTOR_GEOMETRY_HH

// Shared by Geant4 and ROOT: no dependency on either library.
// All lengths in this file are millimetres. Geant4 consumers multiply by mm;
// ROOT hit coordinates are already stored in mm. Do not duplicate these values.
#include <algorithm>
#include <stdexcept>
#include <string>
#include <vector>

namespace cygno {
namespace geometry {
inline constexpr const char* sourcePolicy = "uniform-volume-v1";
constexpr double millimetre = 1.0;
constexpr double centimetre = 10.0 * millimetre;

struct ModuleDimensions {
  double cathodeX = 50 * centimetre;
  double cathodeY = 80 * centimetre;
  // Historical sandwich dimensions preserve the 60 um external envelope in v4.
  double cathodePolyimideThickness = 0.050 * millimetre;
  double cathodeCopperThickness = 0.005 * millimetre;
  double cathodeTotalThickness = cathodePolyimideThickness + 2*cathodeCopperThickness;
  double cathodeHalfThickness = cathodeTotalThickness/2;
  double gemX = 50 * centimetre;
  double gemY = 80 * centimetre;
  double gemPolyimideThickness = 0.050 * millimetre;
  double gemCopperThickness = 0.005 * millimetre;
  double gemThickness = gemPolyimideThickness + 2*gemCopperThickness;
  int gemLayers = 3;
  double gemClearGap = 2.000 * millimetre; // clear gas, not centre pitch
  double driftLength = 50 * centimetre;
  double supportThickness = 0.075 * millimetre;
  double stripThickness = 0.035 * millimetre;
  double stripLengthZ = 10 * millimetre;
  double stripGapZ = 10 * millimetre;
  double stripEndpointGapZ = 5 * millimetre;
  int stripCount = 25;
  double stripShiftFractionX = 0.26; // v2-v4 only
  double booleanCutExtension = 0.5 * centimetre;
  double resistorX = 1.6 * millimetre;
  double resistorY = 0.55 * millimetre;
  double resistorZ = 3.2 * millimetre;
  double lensRadius = 1 * centimetre; // previously called LensDiameter
  double lensThickness = 2 * millimetre;
  double lensDistanceFromGEMs = 57.6 * centimetre;
  double verticalLensSpacing = 38 * centimetre; // offsets are +/- spacing/4
  double sensorX = 10.6 * millimetre;
  double sensorY = 18.8 * millimetre;
  double sensorZ = 1 * millimetre;
  double sensorDistanceFromLens = 6 * centimetre;
};
constexpr ModuleDimensions module{};
constexpr double GasOffsetZ() { return module.cathodeHalfThickness + module.driftLength/2; }
constexpr double StripCentreFromGasStart(int i) {
  return module.stripEndpointGapZ + module.stripLengthZ/2
       + i*(module.stripLengthZ+module.stripGapZ);
}
constexpr double StripCentreZ(int i) { return module.cathodeHalfThickness + StripCentreFromGasStart(i); }
constexpr double ResistorCentreFromGasStart(int i) {
  return i == 0 ? module.stripEndpointGapZ/2
       : i == module.stripCount ? module.driftLength-module.stripEndpointGapZ/2
       : StripCentreFromGasStart(i-1)+module.stripLengthZ/2+module.stripGapZ/2;
}
constexpr double ResistorCentreZ(int i) { return module.cathodeHalfThickness+ResistorCentreFromGasStart(i); }
static_assert(2*module.stripEndpointGapZ+module.stripCount*module.stripLengthZ
              +(module.stripCount-1)*module.stripGapZ == module.driftLength, "Cage must span drift");
static_assert(module.stripCount*module.stripLengthZ/module.driftLength == 0.5, "Copper fill must be 50%");
constexpr double GEMCentrePitch() { return module.gemThickness + module.gemClearGap; }
constexpr double GEMStackThickness() {
  return module.gemLayers*module.gemThickness + (module.gemLayers-1)*module.gemClearGap;
}
constexpr double GEMInnerFaceZ() { return module.cathodeHalfThickness + module.driftLength; }
constexpr double GEMCentreZ(int layer) {
  return GEMInnerFaceZ() + module.gemThickness/2 + layer*GEMCentrePitch();
}
constexpr double GEMOuterFaceZ() { return GEMInnerFaceZ() + GEMStackThickness(); }
constexpr double LensOffsetZ() { return GEMOuterFaceZ() + module.lensDistanceFromGEMs; }
constexpr double SensorOffsetZ() { return LensOffsetZ()+module.sensorDistanceFromLens; }

// cygno-optics-v5: four Lobre lenses per side (LensPrescription.hh), one window each.
// The vessel ends at the window, whose outer face touches the lens front vertex.
struct OpticsDimensions {
  double cameraX = 125 * millimetre; // offsets are +/-, one camera per GEM quadrant
  double cameraY = 200 * millimetre;
  double lensDistanceFromGEMs = 600 * millimetre; // to the L1 front vertex
  double portRadius = 55 * millimetre;
  double windowRadius = 60 * millimetre;
  double windowThickness = 10 * millimetre;
  double sensorDistanceFromLens = 350.45 * millimetre; // L1 front vertex to sensor front face
};
constexpr OpticsDimensions optics{};
constexpr double LensFrontZ() { return GEMOuterFaceZ() + optics.lensDistanceFromGEMs; }
constexpr double OpticsVesselHalfZ() { return LensFrontZ() - optics.windowThickness; }
constexpr double OpticsSensorZ() { return LensFrontZ() + optics.sensorDistanceFromLens + module.sensorZ/2; }

struct Point { double x, y, z; };
struct Bounds { Point min, max; };
// Complete module envelope, excluding the single shared vessel. Extremal parts
// are the translated support (-X,-Y), resistor (+Y), and sensors (+/-Z).
// validation/check_geometry.py verifies these bounds against every placed solid.
constexpr Bounds moduleEnvelope{
  {-module.gemX/2-module.supportThickness-2*module.stripThickness,
   -module.gemY/2-module.supportThickness-1.5*module.stripThickness,
   -SensorOffsetZ()-module.sensorZ/2},
  {module.gemX/2+module.supportThickness,
   module.cathodeY/2+module.supportThickness+module.stripThickness+module.resistorY,
   SensorOffsetZ()+module.sensorZ/2}
};
// v5: the field cage is centred on the gas, and the sensors move outwards.
constexpr Bounds opticsModuleEnvelope{
  {-module.gemX/2-module.stripThickness-module.supportThickness,
   -module.gemY/2-module.stripThickness-module.supportThickness, -OpticsSensorZ()-module.sensorZ/2},
  {module.gemX/2+module.stripThickness+module.supportThickness,
   moduleEnvelope.max.y, OpticsSensorZ()+module.sensorZ/2}
};

// Baseline current-layout constants. All profiles use the SAME module above.
// All modules have the same orientation; X/Y retain the 4 mm nominal cathode gap.
constexpr int modulesX = 5;
constexpr int modulesY = 5;
constexpr int modulesZ = 3;
constexpr int moduleCount = modulesX*modulesY*modulesZ;
constexpr double moduleGapXY = 4 * millimetre;
constexpr double moduleGapZ = 4 * millimetre;
constexpr double modulePitchX = module.cathodeX + moduleGapXY;
constexpr double modulePitchY = module.cathodeY + moduleGapXY;
constexpr double modulePitchZ = moduleEnvelope.max.z-moduleEnvelope.min.z+moduleGapZ;
static_assert(modulesX > 0 && modulesY > 0 && modulesZ > 0, "Positive module counts required");
static_assert(modulePitchX > moduleEnvelope.max.x-moduleEnvelope.min.x, "X module envelopes overlap");
static_assert(modulePitchY > moduleEnvelope.max.y-moduleEnvelope.min.y, "Y module envelopes overlap");
static_assert(modulePitchZ > moduleEnvelope.max.z-moduleEnvelope.min.z, "Z module envelopes overlap");

struct ModulePlacement {
  int id;
  int ix, iy, iz; // zero-based grid indices; legacy has iz=0, Y varies fastest
  Point center;  // millimetres, translated without any rotation
};
enum class LayoutId { Current5x5x3, Legacy25x3, Cygno11x7 };
inline const char* LayoutName(LayoutId id) {
  switch (id) {
    case LayoutId::Current5x5x3: return "cygno-5x5x3-v1";
    case LayoutId::Legacy25x3: return "legacy-25x3";
    case LayoutId::Cygno11x7: return "cygno-11x7-v1";
  }
  throw std::invalid_argument("Unknown layout ID");
}
inline LayoutId ParseLayoutId(const std::string& name) {
  if (name == "cygno-5x5x3-v1") return LayoutId::Current5x5x3;
  if (name == "legacy-25x3") return LayoutId::Legacy25x3;
  if (name == "cygno-11x7-v1") return LayoutId::Cygno11x7;
  throw std::invalid_argument("Unknown layout: " + name +
      ". Choose legacy-25x3, cygno-5x5x3-v1 or cygno-11x7-v1");
}
constexpr int ModuleId(int ix, int iy, int iz) { return (ix*modulesY+iy)*modulesZ+iz; }
inline std::vector<ModulePlacement> BuildModuleLayout(LayoutId id = LayoutId::Current5x5x3) {
  LayoutName(id); // Reject invalid enum values rather than silently using current.
  std::vector<ModulePlacement> layout;
  layout.reserve(id == LayoutId::Cygno11x7 ? 77 : moduleCount);
  if (id == LayoutId::Cygno11x7) {
    // Single plane, Y fastest. X retains the short module dimension; no rotation.
    for (int ix=0; ix<11; ++ix)
      for (int iy=0; iy<7; ++iy)
        layout.push_back({ix*7+iy, ix,iy,0,
                          {(ix-5)*modulePitchX,(iy-3)*modulePitchY,0}});
    return layout;
  }
  if (id == LayoutId::Legacy25x3) {
    // Samuele 26ddbdb: outer X loop -12..12, inner Y loop -1..1, all Z=0.
    // Gas counter follows this order on +Z first, then on -Z (copies 75..149).
    for (int i=-12; i<13; ++i)
      for (int j=-1; j<2; ++j)
        layout.push_back({3*(i+12)+(j+1), i+12,j+1,0,
                          {i*modulePitchX,j*modulePitchY,0}});
    return layout;
  }
  for (int ix=0; ix<modulesX; ++ix)
    for (int iy=0; iy<modulesY; ++iy)
      for (int iz=0; iz<modulesZ; ++iz)
        layout.push_back({ModuleId(ix,iy,iz), ix,iy,iz,
          {(ix-(modulesX-1)/2.0)*modulePitchX,
           (iy-(modulesY-1)/2.0)*modulePitchY,
           (iz-(modulesZ-1)/2.0)*modulePitchZ}});
  return layout;
}
// side=0 is local +Z, side=1 is local -Z (not necessarily global +/-Z).
constexpr int GasCopyNumber(int moduleId, int side, int count = moduleCount) {
  return side*count+moduleId;
}
inline Point GasCenter(const ModulePlacement& placement, int side) {
  return {placement.center.x, placement.center.y,
          placement.center.z+(side == 0 ? GasOffsetZ() : -GasOffsetZ())};
}

// One shared electroformed-copper (G4_Cu) vessel, with a 5 mm wall and
// 5 mm nominal inner clearance around the outer drift/GEM array. Middle-layer
// optics now lie inside this common shell; outer-facing optics remain outside.
constexpr double vesselWall = 0.5 * centimetre;
constexpr Point moduleCenterHalfSpan{
  (modulesX-1)*modulePitchX/2, (modulesY-1)*modulePitchY/2, (modulesZ-1)*modulePitchZ/2};
constexpr Point vesselOuterHalfSize{
  moduleCenterHalfSpan.x+module.cathodeX/2+2*vesselWall,
  moduleCenterHalfSpan.y+module.cathodeY/2+2*vesselWall,
  moduleCenterHalfSpan.z+GEMOuterFaceZ()+2*vesselWall};
constexpr double worldMargin = 50 * centimetre;
// Enlarge only as needed; retain the previous minimum World half sizes.
inline Point WorldHalfSize(const Point& vessel = vesselOuterHalfSize,
                           const Point& span = moduleCenterHalfSpan,
                           const Bounds& envelope = moduleEnvelope) {
  return {std::max(7000.0, std::max(vessel.x,
            span.x+std::max(-envelope.min.x,envelope.max.x))+worldMargin),
          std::max(1500.0, std::max(vessel.y,
            span.y+std::max(-envelope.min.y,envelope.max.y))+worldMargin),
          std::max(1500.0, std::max(vessel.z,
            span.z+envelope.max.z)+worldMargin)};
}

// Runtime profile data, with no Geant4/ROOT dependency and no source policy.
// ModulePlacement plus GasCenter/GasCopyNumber supplies reconstruction inputs.
struct LayoutProfile {
  LayoutId id;
  const char* name;
  int expectedModuleCount;
  std::vector<ModulePlacement> modules;
  Bounds occupiedEnvelope;
  Point vesselOuterHalfSize;
  Point worldHalfSize;
};
inline LayoutProfile BuildLayoutProfile(LayoutId id = LayoutId::Current5x5x3, bool opticsV5 = false) {
  if (opticsV5 && id == LayoutId::Current5x5x3)
    throw std::invalid_argument("cygno-optics-v5 requires a single-plane layout "
        "(cygno-11x7-v1 or legacy-25x3); cygno-5x5x3-v1 has modules in front of the lenses");
  const Bounds& envelope = opticsV5 ? opticsModuleEnvelope : moduleEnvelope;
  LayoutProfile profile{id, LayoutName(id), moduleCount, BuildModuleLayout(id), {}, {}, {}};
  profile.expectedModuleCount = static_cast<int>(profile.modules.size());
  const auto first = profile.modules.front().center;
  Bounds centers{first,first};
  for (const auto& placement : profile.modules) {
    const auto c = placement.center;
    centers.min = {std::min(centers.min.x,c.x), std::min(centers.min.y,c.y), std::min(centers.min.z,c.z)};
    centers.max = {std::max(centers.max.x,c.x), std::max(centers.max.y,c.y), std::max(centers.max.z,c.z)};
  }
  profile.occupiedEnvelope = {
    {centers.min.x+envelope.min.x, centers.min.y+envelope.min.y, centers.min.z+envelope.min.z},
    {centers.max.x+envelope.max.x, centers.max.y+envelope.max.y, centers.max.z+envelope.max.z}};
  // All supported layouts are centered and symmetric. Preserve baseline
  // arithmetic order for the common shell and World, including optical clearance.
  const Point span{centers.max.x, centers.max.y, centers.max.z};
  profile.vesselOuterHalfSize = {
    span.x+module.cathodeX/2+2*vesselWall,
    span.y+module.cathodeY/2+2*vesselWall,
    opticsV5 ? OpticsVesselHalfZ() : span.z+GEMOuterFaceZ()+2*vesselWall};
  profile.worldHalfSize = WorldHalfSize(profile.vesselOuterHalfSize,span,envelope);
  return profile;
}
} // namespace geometry
} // namespace cygno
#endif
