//
// ********************************************************************
// * License and Disclaimer                                           *
// *                                                                  *
// * The  Geant4 software  is  copyright of the Copyright Holders  of *
// * the Geant4 Collaboration.  It is provided  under  the terms  and *
// * conditions of the Geant4 Software License,  included in the file *
// * LICENSE and available at  http://cern.ch/geant4/license .  These *
// * include a list of copyright holders.                             *
// *                                                                  *
// * Neither the authors of this software system, nor their employing *
// * institutes,nor the agencies providing financial support for this *
// * work  make  any representation or  warranty, express or implied, *
// * regarding  this  software system or assume any liability for its *
// * use.  Please see the license in the file  LICENSE  and URL above *
// * for the full disclaimer and the limitation of liability.         *
// *                                                                  *
// * This  code  implementation is the result of  the  scientific and *
// * technical work of the GEANT4 collaboration.                      *
// * By using,  copying,  modifying or  distributing the software (or *
// * any work based  on the software)  you  agree  to acknowledge its *
// * use  in  resulting  scientific  publications,  and indicate your *
// * acceptance of all terms of the Geant4 Software license.          *
// ********************************************************************
//
// Exact bulk sampling: direct for boxes, cylinders and rectangular shells, by
// rejection for the v5 lens elements, barrels and vessel.
#include "cygno/source/RadioactiveSourceSampler.hh"
#include "cygno/geometry/DetectorConstruction.hh"
#include "G4BooleanSolid.hh"
#include "G4Box.hh"
#include "G4DisplacedSolid.hh"
#include "G4LogicalVolume.hh"
#include "G4Polycone.hh"
#include "G4VPhysicalVolume.hh"
#include "G4SubtractionSolid.hh"
#include "G4Tubs.hh"
#include "G4Exception.hh"
#include "Randomize.hh"
#include "common/LensPrescription.hh"
#include <cassert>
#include <stdexcept>

namespace {
struct Slab {
  G4ThreeVector lo, hi;
  double Volume() const { const auto size=hi-lo; return size.x()*size.y()*size.z(); }
  G4ThreeVector Sample() const {
    return {lo.x()+(hi.x()-lo.x())*G4UniformRand(),
            lo.y()+(hi.y()-lo.y())*G4UniformRand(),
            lo.z()+(hi.z()-lo.z())*G4UniformRand()};
  }
};
Slab BoxBounds(G4VSolid* solid) {
  if (auto* displaced=dynamic_cast<G4DisplacedSolid*>(solid)) {
    if (!displaced->GetObjectRotation().isIdentity() ||
        !dynamic_cast<G4Box*>(displaced->GetConstituentMovedSolid()))
      throw std::runtime_error("Uniform frame sampler requires translated, axis-aligned boxes");
  } else if (!dynamic_cast<G4Box*>(solid)) {
    throw std::runtime_error("Uniform frame sampler requires box operands");
  }
  Slab bounds;
  solid->BoundingLimits(bounds.lo,bounds.hi);
  return bounds;
}
}

G4ThreeVector RadioactiveSourceSampler::SampleLocal(G4VSolid* solid) {
  G4ThreeVector point;
  if (dynamic_cast<G4Box*>(solid)) {
    point=BoxBounds(solid).Sample();
  } else if (auto* lens=dynamic_cast<G4Tubs*>(solid)) {
    const double r0=lens->GetInnerRadius(), r1=lens->GetOuterRadius();
    const double radius=std::sqrt(r0*r0+(r1*r1-r0*r0)*G4UniformRand());
    const double phi=lens->GetStartPhiAngle()+lens->GetDeltaPhiAngle()*G4UniformRand();
    point={radius*std::cos(phi),radius*std::sin(phi),
           (2*G4UniformRand()-1)*lens->GetZHalfLength()};
  } else if (auto* frame=dynamic_cast<G4SubtractionSolid*>(solid);
             frame && dynamic_cast<G4Box*>(frame->GetConstituentSolid(0))) {
    const auto outer=BoxBounds(frame->GetConstituentSolid(0));
    auto inner=BoxBounds(frame->GetConstituentSolid(1));
    for (int axis=0; axis<3; ++axis) {
      inner.lo[axis]=std::max(outer.lo[axis],inner.lo[axis]);
      inner.hi[axis]=std::min(outer.hi[axis],inner.hi[axis]);
      if (inner.lo[axis]>=inner.hi[axis]) throw std::runtime_error("Empty rectangular frame cut");
    }
    // Peel two slabs per axis. Later slabs are restricted to the preceding
    // inner bounds, so all six pieces are disjoint, including frame corners.
    std::vector<Slab> pieces;
    Slab remaining=outer;
    double volume=0;
    for (int axis=0; axis<3; ++axis) {
      auto lower=remaining, upper=remaining;
      lower.hi[axis]=inner.lo[axis]; upper.lo[axis]=inner.hi[axis];
      for (const auto& slab : {lower,upper}) if (slab.Volume()>0) {
        pieces.push_back(slab); volume+=slab.Volume();
      }
      remaining.lo[axis]=inner.lo[axis]; remaining.hi[axis]=inner.hi[axis];
    }
    if (pieces.empty()) throw std::runtime_error("Empty source frame");
    double choice=G4UniformRand()*volume;
    const Slab* selected=&pieces.back();
    for (const auto& slab : pieces) {
      choice-=slab.Volume();
      if (choice<0) { selected=&slab; break; }
    }
    point=selected->Sample();
  } else if (dynamic_cast<G4BooleanSolid*>(solid) || dynamic_cast<G4Polycone*>(solid)) {
    // Lens elements and barrels are axially symmetric: use the bounding cylinder.
    G4ThreeVector lo, hi;
    solid->BoundingLimits(lo,hi);
    do {
      const double radius=hi.x()*std::sqrt(G4UniformRand()), phi=CLHEP::twopi*G4UniformRand();
      point={radius*std::cos(phi),radius*std::sin(phi),lo.z()+(hi.z()-lo.z())*G4UniformRand()};
    } while (solid->Inside(point)==kOutside);
  } else {
    throw std::runtime_error("Unsupported uniform-volume source solid: "+solid->GetName());
  }
  assert(solid->Inside(point)!=kOutside);
  return point;
}

SourcePoint RadioactiveSourceSampler::Sample(const G4String& component) {
  std::vector<G4String> elements;
  if (component=="Cathode") elements=fDetector->GetCathodeList();
  else if (component=="CathodesPolyimide") elements=fDetector->GetCathodesPolyimideList();
  else if (component=="CathodesCopper") elements=fDetector->GetCathodesCopperList();
  else if (component=="GEMsPolyimide") elements=fDetector->GetGEMsPolyimideList();
  else if (component=="GEMsCopper") elements=fDetector->GetGEMsCopperList();
  else if (component=="RingSupports") elements=fDetector->GetRingsSupportList();
  else if (component=="RingStrips") elements=fDetector->GetRingStripstList();
  else if (component=="Resistors") elements=fDetector->GetResistorList();
  else if (component=="Lens") elements=fDetector->GetLensList();
  else if (component=="Sensors") elements=fDetector->GetSensorsList();
  else if (component=="Vessel") elements={"Vessel"};
  else if (component=="Gas") elements=fDetector->GetGasList();
  else if (fDetector->GetOpticsLists().count(component)) elements=fDetector->GetOpticsLists().at(component);
  if (elements.empty()) {
    G4ExceptionDescription message;
    message << "Unknown or empty radioactive component: " << component;
    G4Exception("RadioactiveSourceSampler::Sample", "CYGNO_SOURCE", FatalException, message);
    return {};
  }
  // Placements within a run are identical, so a uniform choice is uniform in mass.
  // A lens component has one run per element: choose the element by its volume first.
  std::vector<double> volumes;
  double total=0;
  for (const auto& element : cygno::lens::elements)
    if (component==element.component) { volumes.push_back(cygno::lens::Volume(element)); total+=volumes.back(); }
  size_t run=0, runSize=elements.size();
  if (!volumes.empty()) {
    runSize/=volumes.size();
    double choice=G4UniformRand()*total;
    while (run+1<volumes.size() && (choice-=volumes[run])>=0) ++run;
  }
  const auto name=elements.at(run*runSize+static_cast<size_t>(G4UniformRand()*runSize));
  auto* volume=fDetector->GetVolumeStored()->GetVolume(name);
  auto* logical=volume->GetLogicalVolume();
  const auto insideDaughter=[logical](const G4ThreeVector& point) {
    for (size_t i=0; i<logical->GetNoDaughters(); ++i) {
      const auto* daughter=logical->GetDaughter(i);
      if (daughter->GetLogicalVolume()->GetSolid()->Inside(
            daughter->GetObjectRotationValue().inverse()*(point-daughter->GetObjectTranslation()))!=kOutside)
        return true;
    }
    return false;
  };
  // Only the v5 vessel has daughters (gas and ports); they are not vessel copper.
  G4ThreeVector local;
  do local=SampleLocal(logical->GetSolid()); while (insideDaughter(local));
  // Every mother is World or centred on it without rotation, so Geant4's OBJECT
  // transform maps local to world coordinates, including any placement rotation.
  return {volume->GetObjectRotationValue()*local+volume->GetObjectTranslation(),volume};
}
