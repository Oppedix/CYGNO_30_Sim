// cygno-optics-v5: overlaps, masses, light path and source sampling of the complete detector.
// Usage: optics_checks LAYOUT [none|water-tank [OVERLAP_POINTS]]
#include "common/ExternalGeometry.hh"
#include "common/LensPrescription.hh"
#include "common/SimulationMode.hh"
#include "cygno/geometry/DetectorConstruction.hh"
#include "cygno/source/RadioactiveSourceSampler.hh"
#include "G4GeometryManager.hh"
#include "G4LogicalVolume.hh"
#include "G4Material.hh"
#include "G4Navigator.hh"
#include "G4PhysicalVolumeStore.hh"
#include "G4SystemOfUnits.hh"
#include "G4VSolid.hh"
#include "Randomize.hh"
#include <cmath>
#include <iomanip>
#include <iostream>
#include <map>
#include <stdexcept>
#include <vector>
namespace geo = cygno::geometry;
namespace lens = cygno::lens;
void require(bool ok, const std::string& message) { if (!ok) throw std::runtime_error(message); }
bool near(double value, double expected, double tolerance) { return std::abs(value/expected-1)<tolerance; }

struct Crossing { std::string material, volume; };
// Volumes crossed by a straight line, up to the first volume whose name starts with `stop`.
std::vector<Crossing> Trace(G4Navigator& navigator, G4ThreeVector point, const G4ThreeVector& direction,
                            const std::string& stop) {
  std::vector<Crossing> path;
  auto* volume=navigator.LocateGlobalPointAndSetup(point,&direction,false,false);
  for (int step=0; volume && step<200; ++step) {
    const std::string name=volume->GetLogicalVolume()->GetName();
    if (path.empty() || path.back().volume!=name)
      path.push_back({volume->GetLogicalVolume()->GetMaterial()->GetName(),name});
    if (name.rfind(stop,0)==0) return path;
    G4double safety=0;
    point+=navigator.ComputeStep(point,direction,kInfinity,safety)*direction;
    navigator.SetGeometricallyLimitedStep();
    volume=navigator.LocateGlobalPointAndSetup(point,&direction,true);
  }
  throw std::runtime_error("Line of sight does not reach "+stop);
}

int main(int argc, char** argv) try {
  require(argc>=2 && argc<=4,"Usage: optics_checks LAYOUT [none|water-tank [OVERLAP_POINTS]]");
  const std::string shield=argc>=3 ? argv[2] : "none";
  const int overlapPoints=argc==4 ? std::stoi(argv[3]) : 100;
  cygno::simulation::Configure(shield=="none" ? "internal" : "external",shield,"cygno-optics-v5");
  CLHEP::HepRandom::setTheEngine(new CLHEP::RanecuEngine);
  CLHEP::HepRandom::setTheSeed(17423);
  DetectorConstruction detector(geo::ParseLayoutId(argv[1]));
  geo::RequireShieldFits(detector.GetLayoutProfile(),shield);
  auto* world=detector.Construct();
  const int cameras=8*detector.GetLayoutProfile().expectedModuleCount;
  std::cout << std::setprecision(8);

  // Masses and counts, against numbers written here independently of the prescription header.
  const std::map<std::string,double> elementGrams{{"L1",474.1},{"L2",264.3},{"L3",161.4},{"L4",239.4},
    {"L5",134.2},{"L6",61.6},{"L7",111.7},{"L8",69.1},{"L9",133.3},{"L10",16.9},{"L11",30.7},{"L12",8.24}};
  auto* store=G4PhysicalVolumeStore::GetInstance();
  for (const auto& e : lens::elements) {
    const auto* logical=store->GetVolume(G4String("Lens")+e.id+"_0")->GetLogicalVolume();
    const double exact=detector.GetSourceVolume(logical), grams=exact*logical->GetMaterial()->GetDensity()/g;
    // Geant4 estimates a boolean by random points; its own value is only a cross-check.
    const double estimate=logical->GetSolid()->EstimateCubicVolume(4000000,.001);
    std::cout << "ELEMENT " << e.id << ' ' << logical->GetMaterial()->GetName() << ' ' << grams
              << " g; Geant4 estimate/analytic " << estimate/exact << '\n';
    require(near(grams,elementGrams.at(e.id),.001),std::string("Wrong lens element mass: ")+e.id);
    require(near(estimate,exact,.005),std::string("Constructed lens solid differs from its prescription: ")+e.id);
  }
  const auto* barrel=store->GetVolume("LensBarrel_0")->GetLogicalVolume();
  require(near(barrel->GetSolid()->GetCubicVolume(),detector.GetSourceVolume(barrel),1e-9),"Wrong barrel volume");
  const std::map<std::string,double> gramsPerCamera{{"LensSilica",940.8},{"LensPMMA",382.4},{"LensPC",381.7},
    {"LensBarrel",9006.6},{"Windows",134.59}};
  const auto& masses=detector.GetComponentMasses();
  for (const auto& [component,grams] : gramsPerCamera) {
    std::cout << "MASS " << component << ' ' << masses.at(component)/kg << " kg, "
              << masses.at(component)/g/cameras << " g per camera\n";
    require(near(masses.at(component)/g/cameras,grams,.001),"Wrong component mass: "+component);
  }
  std::cout << "MASS Vessel " << masses.at("Vessel")/kg << " kg\n";
  if (detector.GetLayoutProfile().id==geo::LayoutId::Cygno11x7) {
    require(near(masses.at("Vessel")/kg,4734,.001),"Wrong vessel mass");
    const auto cavity=geo::ShieldInnerHalfSize(detector.GetLayoutProfile());
    require(std::abs(cavity.x-2790)<1e-9 && std::abs(cavity.y-2832)<1e-9 && std::abs(cavity.z-1465.66)<1e-9,"Wrong shield cavity");
    std::cout << "WATER minimum " << geo::waterTankRadiusMm-std::hypot(cavity.x,cavity.z) << " mm\n";
  }
  std::map<std::string,int> counts;
  for (auto* volume : *store) ++counts[volume->GetLogicalVolume()->GetName()];
  for (const std::string name : {"Window","Port","Sensor","LensBarrel","LensL1","LensL12"})
    require(counts[name]==cameras,"Wrong number of "+name);
  std::cout << "COUNT cameras " << cameras << ", placements " << store->size() << '\n';

  // The field cage is unchanged from v2-v4 and keeps its known strip/support/gas
  // overlaps (docs/KNOWN_ISSUES.md). Everything else must be free of overlaps.
  int overlaps=0, inherited=0;
  for (auto* volume : *store) if (volume!=world && volume->CheckOverlaps(overlapPoints,0.,false,1)) {
    const std::string name=volume->GetLogicalVolume()->GetName();
    ++(name=="RingStrip" || name=="RingSupport" || name=="GasVolume" ? inherited : overlaps);
  }
  std::cout << "OVERLAPS " << overlaps << " in " << store->size()-1 << " placements, " << overlapPoints
            << " points each; " << inherited << " inherited field-cage volumes excluded\n";
  require(overlaps==0,"Overlapping volumes");

  G4GeometryManager::GetInstance()->CloseGeometry(true);
  G4Navigator navigator;
  navigator.SetWorldVolume(world);

  // Light path: every camera sees its own GEM quadrant through gas and window only.
  constexpr int linesPerCamera=200;
  int lines=0;
  for (const auto& module : detector.GetLayoutProfile().modules) for (int side : {1,-1}) for (int camera=0; camera<4; ++camera) {
    const double sx=camera%2 ? 1 : -1, sy=camera/2 ? 1 : -1;
    for (int n=0; n<linesPerCamera; ++n) {
      // First four lines start at the quadrant corners and cross to the opposite lens edge.
      const double u=n<4 ? n%2 : G4UniformRand(), v=n<4 ? n/2 : G4UniformRand();
      const double r=n<4 ? 40 : 40*std::sqrt(G4UniformRand());
      const double phi=n<4 ? std::atan2(sy*(2*v-1)*200,sx*(2*u-1)*125) : 2*lens::pi*G4UniformRand();
      const G4ThreeVector from(module.center.x+sx*250*u,module.center.y+sy*400*v,side*(geo::GEMOuterFaceZ()+1e-3));
      const G4ThreeVector to(module.center.x+sx*125+r*std::cos(phi),module.center.y+sy*200+r*std::sin(phi),
                             side*(geo::LensFrontZ()+lens::Sag(lens::elements[0].rFront,r)));
      const auto path=Trace(navigator,from*mm,(to-from).unit(),"LensL1");
      // The flat window touches the convex lens only at its vertex: off axis a thin air wedge remains.
      size_t i=0;
      while (i<path.size() && path[i].material=="CYGNO_gas") ++i;
      require(i>0 && path[i].volume=="Window","Light path blocked by "+path[i].volume+" ("+path[i].material+")");
      if (path[++i].material=="G4_AIR") ++i;
      require(i+1==path.size() && path[i].volume=="LensL1","Light path blocked behind the window by "+path[i].volume);
      ++lines;
    }
    const G4ThreeVector vertex(module.center.x+sx*125,module.center.y+sy*200,side*(geo::GEMOuterFaceZ()+1e-3));
    int elements=0;
    for (const auto& c : Trace(navigator,vertex*mm,G4ThreeVector(0,0,side),"Sensor")) {
      if (c.volume.rfind("LensL",0)==0) ++elements;
      require(c.volume=="Sensor" || c.material=="CYGNO_gas" || c.material=="PMMA" || c.material=="LensFusedSilica" ||
              c.material=="G4_POLYCARBONATE" || c.material=="G4_AIR","Lens axis blocked by "+c.volume);
    }
    require(elements==12,"Lens axis does not cross 12 elements");
  }
  std::cout << "LIGHT " << lines << " GEM-to-lens lines and " << cameras << " lens axes clear\n";

  // Sampling: right volume and material, elements and vessel faces weighted by mass.
  RadioactiveSourceSampler sampler(&detector);
  constexpr int samples=200000;
  const std::map<std::string,std::string> materials{{"LensSilica","LensFusedSilica"},{"LensPMMA","PMMA"},
    {"LensPC","G4_POLYCARBONATE"},{"LensBarrel","G4_Cu"},{"Windows","PMMA"},{"Vessel","G4_Cu"}};
  for (const auto& entry : materials) {
    const auto &component=entry.first, &material=entry.second;
    std::map<std::string,int> hits;
    int faceZ=0, positive=0;
    for (int n=0; n<samples; ++n) {
      const auto sample=sampler.Sample(component);
      const auto* found=navigator.LocateGlobalPointAndSetup(sample.position,nullptr,false,true);
      require(found==sample.volume,component+" point lies in "+found->GetName()+" instead of "+sample.volume->GetName());
      require(found->GetLogicalVolume()->GetMaterial()->GetName()==material,component+" point in wrong material");
      ++hits[found->GetLogicalVolume()->GetName()];
      faceZ+=std::abs(sample.position.z())>geo::OpticsVesselHalfZ()-geo::vesselWall;
      positive+=sample.position.z()>0;
    }
    const auto agrees=[&](const std::string& name, int count, double fraction) {
      std::cout << "SAMPLE " << component << ' ' << name << ' ' << double(count)/samples << " expected " << fraction << '\n';
      require(std::abs(double(count)/samples-fraction)<5*std::sqrt(fraction*(1-fraction)/samples),"Wrong sampled fraction: "+name);
    };
    agrees("z>0",positive,.5);
    double total=0;
    for (const auto& e : lens::elements) if (component==e.component) total+=lens::Volume(e);
    for (const auto& e : lens::elements) if (component==e.component)
      agrees(e.id,hits[std::string("Lens")+e.id],lens::Volume(e)/total);
    if (component=="Vessel") {
      const auto h=detector.GetLayoutProfile().vesselOuterHalfSize;
      const double volume=masses.at("Vessel")/store->GetVolume("Vessel")->GetLogicalVolume()->GetMaterial()->GetDensity()/mm3;
      agrees("z walls",faceZ,(8*h.x*h.y-cameras*lens::pi*55*55)*5/volume);
    }
  }
  std::cout << "PASS optics " << argv[1] << ' ' << shield << std::endl;

  // The v4 camera must be blind: rebuild it last, because the volume stores are global.
  if (shield=="none") {
    G4GeometryManager::GetInstance()->OpenGeometry();
    cygno::simulation::Configure("internal","none","cygno-copper-cathode-v4");
    DetectorConstruction v4(geo::ParseLayoutId(argv[1]));
    navigator.SetWorldVolume(v4.Construct());
    G4GeometryManager::GetInstance()->CloseGeometry(true);
    int blocked=0;
    for (int n=0; n<1000; ++n) {
      const G4ThreeVector from(500*G4UniformRand()-250,400*G4UniformRand(),geo::GEMOuterFaceZ()+1e-3), to(0,95,geo::LensOffsetZ()-1);
      for (const auto& c : Trace(navigator,from*mm,(to-from).unit(),"Lens")) if (c.volume=="Vessel") { ++blocked; break; }
    }
    std::cout << "LIGHT v4 lines blocked by copper: " << blocked << " / 1000\n";
    require(blocked==1000,"v4 light path should be blocked by its vessel");
  }
  return 0;
} catch (const std::exception& e) { std::cerr << "optics_checks: " << e.what() << '\n'; return 1; }
