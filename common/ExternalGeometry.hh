#pragma once
#include "common/DetectorGeometry.hh"
#include <cmath>
#include <string>
namespace cygno::geometry {
constexpr int shieldingLayers = 4;
constexpr double shieldingLayerMm = 50.;
constexpr double shieldingClearanceMm = 10.;
inline Point ShieldInnerHalfSize(const LayoutProfile& p) {
  return {std::max({p.vesselOuterHalfSize.x, -p.occupiedEnvelope.min.x, p.occupiedEnvelope.max.x})+shieldingClearanceMm,
          std::max({p.vesselOuterHalfSize.y, -p.occupiedEnvelope.min.y, p.occupiedEnvelope.max.y})+shieldingClearanceMm,
          std::max({p.vesselOuterHalfSize.z, -p.occupiedEnvelope.min.z, p.occupiedEnvelope.max.z})+shieldingClearanceMm};
}
inline Point ShieldBoundary(const LayoutProfile& p, int layer) {
  if (layer < 0 || layer > shieldingLayers) throw std::invalid_argument("Invalid shielding boundary");
  const auto h = ShieldInnerHalfSize(p);
  return {h.x+layer*shieldingLayerMm, h.y+layer*shieldingLayerMm, h.z+layer*shieldingLayerMm};
}
// Water tank: XENON1T/nT tank envelope (arXiv:1708.07051), 9.6 m diameter x 10.2 m,
// centred on the detector with its axis along y. The air cavity is ShieldInnerHalfSize.
constexpr double waterTankRadiusMm = 4800.;
constexpr double waterTankHalfHeightMm = 5100.;
inline void RequireShieldFits(const LayoutProfile& p, const std::string& shield) {
  if (shield != "water-tank") return;
  const auto h = ShieldInnerHalfSize(p);
  if (h.y >= waterTankHalfHeightMm || std::sqrt(h.x*h.x+h.z*h.z) >= waterTankRadiusMm)
    throw std::invalid_argument(std::string("Layout ")+p.name+": air cavity half-size "+std::to_string(h.x)+" x "+
        std::to_string(h.y)+" x "+std::to_string(h.z)+" mm does not fit inside the water tank (radius 4800 mm, half-height 5100 mm along y)");
}
inline double SourceRadiusMm(const LayoutProfile& p, const std::string& shield) {
  RequireShieldFits(p, shield);
  if (shield == "water-tank")
    return std::sqrt(waterTankRadiusMm*waterTankRadiusMm+waterTankHalfHeightMm*waterTankHalfHeightMm)+100.;
  // none and copper20 share the sphere enclosing every copper corner.
  const auto h = ShieldBoundary(p, shieldingLayers);
  return std::sqrt(h.x*h.x+h.y*h.y+h.z*h.z)+100.;
}
}
