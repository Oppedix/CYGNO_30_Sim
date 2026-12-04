#pragma once
// Set once by main, before geometry, actions or workers exist.
#include <stdexcept>
#include <string>
namespace cygno::simulation {
inline bool external = false;
inline std::string shield = "none"; // none, copper20 or water-tank
inline constexpr const char* defaultDetectorModel = "cygno-copper-cathode-v4";
inline bool acrylicCore = true;
inline bool copperCathode = true;
inline const char* DetectorModel() { return copperCathode ? "cygno-copper-cathode-v4" : acrylicCore ? "cygno-acrylic-v3" : "cygno-300elj-v2"; }
inline void Configure(const std::string& mode, const std::string& shield,
                      const std::string& model = defaultDetectorModel) {
  if (mode != "internal" && mode != "external") throw std::invalid_argument("Invalid simulation mode");
  if (shield != "none" && shield != "copper20" && shield != "water-tank") throw std::invalid_argument("Invalid shielding");
  if (mode == "internal" && shield != "none") throw std::invalid_argument("Shielding belongs to external mode");
  if (model != "cygno-300elj-v2" && model != "cygno-acrylic-v3" && model != "cygno-copper-cathode-v4")
    throw std::invalid_argument("Invalid detector model");
  copperCathode = model == "cygno-copper-cathode-v4";
  acrylicCore = copperCathode || model == "cygno-acrylic-v3";
  external = mode == "external";
  cygno::simulation::shield = shield;
}
inline const char* Physics() { return external ? "QGSP_BIC_HP_EMZ" : "QGSP_BIC_EMZ"; }
inline const char* SourcePolicy() { return external ? "environmental-surface-v1" : "uniform-volume-v1"; }
inline const char* Processing() { return external ? "external-track-volumes-v1" : "event-boundaries-and-eof-v2"; }
}
