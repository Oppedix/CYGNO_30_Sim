// Pictures of the constructed detector: every pixel is an answer of G4Navigator on the
// real DetectorConstruction, so nothing here can differ from what is simulated.
// Usage: render_geometry none|water-tank OUTDIR PROCESSES < views.txt      (written by make_visuals.py)
//
//   export                                    OUTDIR/geometry.json: volumes, materials, header dimensions
//   path NAME x y z dx dy dz length           appended to OUTDIR/paths.tsv: exact boundaries along a line
//   section NAME w h  cx cy cz  rx ry rz  ux uy uz  mm_per_pixel [mm_per_pixel_up]   volume at each pixel of a plane
//   view    NAME w h  cx cy cz  rx ry rz  ux uy uz  mm_per_pixel       orthographic 3D view, then:
//     layer                                   what follows applies to this layer; the nearest hit wins
//     shift dx dy dz                          draw the layer displaced (exploded views; geometry untouched)
//     keep x0 y0 z0 x1 y1 z1                  draw only what is inside this box
//     module ID                               draw only this module's parts
//     show|hide A,B,...                       logical volumes ("Lens*" matches a prefix)
//     cut A,B,...|* nx ny nz d [nx ny nz d]   remove the region where n.p > d for all the planes
//   end
#include "BuildInfo.hh"
#include "common/ExternalGeometry.hh"
#include "common/LensPrescription.hh"
#include "common/SimulationMode.hh"
#include "cygno/geometry/DetectorConstruction.hh"
#include "G4Element.hh"
#include "G4GeometryManager.hh"
#include "G4LogicalVolume.hh"
#include "G4LogicalVolumeStore.hh"
#include "G4Material.hh"
#include "G4Navigator.hh"
#include "G4PhysicalVolumeStore.hh"
#include "G4SystemOfUnits.hh"
#include "G4VSolid.hh"
#include "G4Version.hh"
#include "Randomize.hh"
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>
#include <algorithm>
#include <atomic>
#include <cmath>
#include <fstream>
#include <functional>
#include <iomanip>
#include <iostream>
#include <limits>
#include <map>
#include <sstream>
#include <stdexcept>
#include <vector>
namespace geo = cygno::geometry;
namespace lens = cygno::lens;
using V3 = G4ThreeVector;
constexpr double inf = std::numeric_limits<double>::infinity();

void require(bool ok, const std::string& message) { if (!ok) throw std::runtime_error(message); }

struct Plane { V3 n; double d; };
struct Cut { std::vector<bool> applies; std::vector<Plane> planes; };
struct Layer {
  V3 shift, min, max;
  int module = -1;
  std::vector<bool> visible;
  std::vector<Cut> cuts;
};
struct Frame { std::string name; int w, h; V3 centre, right, up; double scale, scaleUp; };
// id = (volume index + 1) << 20 | cut-face bit << 19 | copy number; 0 is empty.
struct Pixel { uint32_t id; float nx, ny, nz, depth; };
constexpr uint32_t cutFace = 1u<<19;

class Tool {
public:
  Tool(const std::string& shield, std::string out, int processes)
    : fOut(std::move(out)), fProcesses(processes), fDetector(geo::LayoutId::Cygno11x7), fShield(shield) {
    fWorld=fDetector.Construct();
    fModules=fDetector.GetLayoutProfile().expectedModuleCount;
    G4GeometryManager::GetInstance()->CloseGeometry(true);
    fNavigator.SetWorldVolume(fWorld);
    for (auto* logical : *G4LogicalVolumeStore::GetInstance()) {
      fIndex[logical]=fVolumes.size();
      fVolumes.push_back(logical);
    }
    fWorldHalf=V3(fDetector.GetWorldSizeX(),fDetector.GetWorldSizeY(),fDetector.GetWorldSizeZ())/2-V3(1e-3,1e-3,1e-3);
  }

  void Run(std::istream& input) {
    std::ofstream(fOut+"/paths.tsv") << "path\tvolume\tmaterial\tstart_mm\tend_mm\n";
    std::string line, word;
    Frame frame;
    std::vector<Layer> layers;
    bool inView=false;
    while (std::getline(input,line)) {
      std::istringstream in(line);
      if (!(in >> word)) continue;
      if (word=="export") Export();
      else if (word=="path") {
        std::string name; double length;
        in >> name; const V3 from=Vector(in), to=Vector(in); in >> length;
        Path(name,from,to.unit(),length);
      } else if (word=="section") { frame=ReadFrame(in); Section(frame); }
      else if (word=="view") { frame=ReadFrame(in); layers.clear(); inView=true; }
      else if (word=="end") { View(frame,layers); inView=false; }
      else if (word=="layer") {
        layers.push_back({{},-fWorldHalf,fWorldHalf,-1,std::vector<bool>(fVolumes.size(),true),{}});
        SetVisible(layers.back(),"World,VesselGas,Port,GasVolume,GEMTransferGas",false);
      } else {
        require(inView && !layers.empty(),"Command outside a layer: "+line);
        auto& layer=layers.back();
        std::string names;
        if (word=="shift") layer.shift=Vector(in);
        else if (word=="keep") { layer.min=Vector(in); layer.max=Vector(in); }
        else if (word=="module") in >> layer.module;
        else if (word=="hide") { in >> names; SetVisible(layer,names,false); }
        else if (word=="show") {
          in >> names;
          layer.visible.assign(fVolumes.size(),false);
          SetVisible(layer,names,true);
        } else if (word=="cut") {
          in >> names;
          Cut cut{Match(names),{}};
          for (double x; in >> x;) { double y,z,d; require(bool(in >> y >> z >> d),"Bad cut: "+line); cut.planes.push_back({V3(x,y,z),d}); }
          require(!cut.planes.empty(),"Cut without planes: "+line);
          layer.cuts.push_back(cut);
          continue;
        } else throw std::runtime_error("Unknown command: "+line);
      }
      require(!in.fail(),"Bad command: "+line);
    }
  }

private:
  static V3 Vector(std::istream& in) { double x,y,z; in >> x >> y >> z; return {x,y,z}; }
  static Frame ReadFrame(std::istream& in) {
    Frame f; in >> f.name >> f.w >> f.h; f.centre=Vector(in); f.right=Vector(in).unit(); f.up=Vector(in).unit(); in >> f.scale;
    if (!(in >> f.scaleUp)) { in.clear(); f.scaleUp=f.scale; }
    require(std::abs(f.right.dot(f.up))<1e-9,"Right and up are not orthogonal: "+f.name);
    return f;
  }
  std::vector<bool> Match(const std::string& names) const {
    std::vector<bool> result(fVolumes.size(),names=="*");
    std::istringstream list(names);
    for (std::string name; names!="*" && std::getline(list,name,',');) {
      bool found=false;
      const bool prefix=name.back()=='*';
      if (prefix) name.pop_back();
      for (size_t i=0; i<fVolumes.size(); ++i) {
        const std::string candidate=fVolumes[i]->GetName();
        if (prefix ? candidate.rfind(name,0)==0 : candidate==name) result[i]=found=true;
      }
      require(found,"No logical volume called "+name);
    }
    return result;
  }
  void SetVisible(Layer& layer, const std::string& names, bool value) const {
    const auto match=Match(names);
    for (size_t i=0; i<match.size(); ++i) if (match[i]) layer.visible[i]=value;
  }
  // Volumes shared by all modules; every other copy number is localCopy*modules + module id.
  bool Shared(const G4VPhysicalVolume* v) const {
    const auto* mother=v->GetMotherLogical();
    const std::string name=v->GetLogicalVolume()->GetName();
    return !mother || name=="Vessel" || name=="VesselGas" || name=="WaterTank";
  }
  bool Visible(const Layer& layer, const G4VPhysicalVolume* v) const {
    return layer.visible[fIndex.at(v->GetLogicalVolume())] &&
           (layer.module<0 || Shared(v) || v->GetCopyNo()%fModules==layer.module);
  }
  uint32_t Id(const G4VPhysicalVolume* v) const { return (fIndex.at(v->GetLogicalVolume())+1)<<20 | v->GetCopyNo(); }

  static bool Slab(const V3& p, const V3& dir, const V3& lo, const V3& hi, double& t0, double& t1, V3& normal) {
    t0=-inf; t1=inf;
    for (int i=0; i<3; ++i) {
      if (dir[i]==0) { if (p[i]<lo[i] || p[i]>hi[i]) return false; continue; }
      const double a=(lo[i]-p[i])/dir[i], b=(hi[i]-p[i])/dir[i];
      if (std::min(a,b)>t0) { t0=std::min(a,b); normal=V3(); normal[i]=dir[i]>0 ? -1 : 1; }
      t1=std::min(t1,std::max(a,b));
    }
    return t0<t1;
  }

  // First visible surface of one layer along the ray, if nearer than the hit already found.
  void March(const Layer& layer, V3 origin, const V3& dir, Pixel& hit) {
    origin-=layer.shift;
    double t, end;
    V3 normal;
    if (!Slab(origin,dir,layer.min,layer.max,t,end,normal)) return;
    end=std::min(end,double(hit.depth));
    if (t>=end) return;
    // Each cut is convex: the ray is inside it on one interval [in,out].
    struct Span { const Cut* cut; double in, out; V3 face; };
    std::vector<Span> spans;
    for (const auto& cut : layer.cuts) {
      Span s{&cut,-inf,inf,{}};
      for (const auto& p : cut.planes) {
        const double speed=p.n.dot(dir), gap=p.d-p.n.dot(origin);
        if (speed==0) { if (gap>=0) s.out=-inf; }
        else if (speed>0) s.in=std::max(s.in,gap/speed);
        else if (gap/speed<s.out) { s.out=gap/speed; s.face=p.n; }
      }
      if (s.in<s.out) spans.push_back(s);
    }
    bool face=true; // the first surface is a face of the "keep" box
    V3 point=origin+t*dir;
    auto* volume=fNavigator.LocateGlobalPointAndSetup(point,&dir,false,false);
    for (int step=0; volume && t<end; ++step) {
      require(step<20000,"Ray does not end");
      G4double safety=0;
      const double length=fNavigator.ComputeStep(point,dir,kInfinity,safety);
      const double next=t+length;
      if (length>0 && Visible(layer,volume)) {
        double a=t; bool cut=face; V3 n=normal;
        const int index=fIndex.at(volume->GetLogicalVolume());
        for (bool moved=true; moved && a<next;) {
          moved=false;
          for (const auto& s : spans) if (s.cut->applies[index] && a>=s.in-1e-9 && a<s.out-1e-9) { a=s.out; n=s.face; cut=moved=true; }
        }
        if (a<std::min(next,end)) {
          if (n.dot(dir)>0) n=-n;
          hit={Id(volume)|(cut ? cutFace : 0),float(n.x()),float(n.y()),float(n.z()),float(a)};
          return;
        }
      }
      if (length>1e9) return;
      G4bool valid=false;
      normal=fNavigator.GetGlobalExitNormal(point+length*dir,&valid);
      face=false;
      fNavigator.SetGeometricallyLimitedStep();
      point+=length*dir; t=next;
      volume=fNavigator.LocateGlobalPointAndSetup(point,&dir,true);
      if (volume && (!valid || fNavigator.EnteredDaughterVolume())) { // the exit normal is another part's where field-cage parts overlap
        const auto& local=fNavigator.GetGlobalToLocalTransform();
        normal=local.InverseTransformAxis(volume->GetLogicalVolume()->GetSolid()->SurfaceNormal(local.TransformPoint(point)));
      }
    }
  }

  // Volumes along a line as exact intervals; `visit` receives (volume, start, end).
  void Walk(V3 point, const V3& dir, double length, const std::function<void(const G4VPhysicalVolume*,double,double)>& visit) {
    double t0, t1; V3 unused;
    if (!Slab(point,dir,-fWorldHalf,fWorldHalf,t0,t1,unused)) return;
    double t=std::max(0.,t0);
    const double end=std::min(length,t1);
    point+=t*dir;
    auto* volume=fNavigator.LocateGlobalPointAndSetup(point,&dir,false,false);
    while (volume && t<end) {
      G4double safety=0;
      const double step=fNavigator.ComputeStep(point,dir,kInfinity,safety);
      if (step>0) visit(volume,t,std::min(t+step,end));
      if (step>1e9) return;
      fNavigator.SetGeometricallyLimitedStep();
      point+=step*dir; t+=step;
      volume=fNavigator.LocateGlobalPointAndSetup(point,&dir,true);
    }
  }

  void Path(const std::string& name, const V3& from, const V3& dir, double length) {
    std::ofstream out(fOut+"/paths.tsv",std::ios::app);
    out << std::setprecision(12);
    Walk(from,dir,length,[&](const G4VPhysicalVolume* v, double a, double b) {
      out << name << '\t' << v->GetLogicalVolume()->GetName() << '\t' << v->GetLogicalVolume()->GetMaterial()->GetName()
          << '\t' << a << '\t' << b << '\n';
    });
  }

  // Forked workers share the constructed geometry and one memory-mapped image.
  template <class T, class F> void Render(const std::string& name, size_t count, int tasks, F&& work) {
    const size_t bytes=count*sizeof(T)+64;
    void* memory=mmap(nullptr,bytes,PROT_READ|PROT_WRITE,MAP_SHARED|MAP_ANON,-1,0);
    require(memory!=MAP_FAILED,"Cannot allocate image");
    auto* next=new (memory) std::atomic<int>(0);
    auto* image=reinterpret_cast<T*>(static_cast<char*>(memory)+64);
    std::cout.flush();
    std::vector<pid_t> children;
    for (int p=0; p<fProcesses; ++p) {
      const pid_t pid=fork();
      require(pid>=0,"Cannot fork");
      if (pid==0) {
        int status=0;
        try { for (int task; (task=(*next)++)<tasks;) work(task,image); }
        catch (const std::exception& e) { std::cerr << name << ": " << e.what() << '\n'; status=1; }
        _exit(status);
      }
      children.push_back(pid);
    }
    bool ok=true;
    for (const auto pid : children) { int status; waitpid(pid,&status,0); ok=ok && WIFEXITED(status) && WEXITSTATUS(status)==0; }
    require(ok,"Rendering failed: "+name);
    std::ofstream out(fOut+"/"+name+".bin",std::ios::binary);
    out.write(reinterpret_cast<const char*>(image),count*sizeof(T));
    require(bool(out),"Cannot write "+name);
    munmap(memory,bytes);
    std::cout << "RENDERED " << name << std::endl;
  }

  void View(const Frame& f, const std::vector<Layer>& layers) {
    const V3 dir=f.up.cross(f.right);
    Render<Pixel>(f.name,size_t(f.w)*f.h,f.h,[&](int row, Pixel* image) {
      for (int column=0; column<f.w; ++column) {
        const V3 origin=f.centre+(column+.5-f.w/2.)*f.scale*f.right+(f.h/2.-row-.5)*f.scale*f.up;
        Pixel hit{0,0,0,0,std::numeric_limits<float>::max()};
        for (const auto& layer : layers) March(layer,origin,dir,hit);
        image[size_t(row)*f.w+column]=hit;
      }
    });
  }

  // Rows fill every pixel. A solid thinner than a pixel is still drawn on the pixel that
  // contains it, from the rows and from the columns, so that no foil can disappear.
  void Section(const Frame& f) {
    const V3 corner=f.centre-(f.w/2.)*f.scale*f.right+(f.h/2.)*f.scaleUp*f.up;
    const auto solid=[](const G4VPhysicalVolume* v) { return v->GetLogicalVolume()->GetMaterial()->GetDensity()>0.1*g/cm3; };
    const auto line=[&](const V3& from, const V3& dir, int count, double scale, bool fill, const std::function<void(int,uint32_t)>& set) {
      Walk(from,dir,count*scale,[&](const G4VPhysicalVolume* v, double a, double b) {
        const int first=std::ceil(a/scale-.5), last=std::ceil(b/scale-.5);
        if (first<last) { if (fill) for (int i=first; i<std::min(last,count); ++i) set(i,Id(v)); }
        else if (!fill && solid(v)) set(std::min(count-1,int((a+b)/2/scale)),Id(v));
      });
    };
    Render<uint32_t>(f.name,size_t(f.w)*f.h,f.h,[&](int row, uint32_t* image) {
      for (const bool fill : {true,false})
        line(corner-(row+.5)*f.scaleUp*f.up,f.right,f.w,f.scale,fill,[&](int i, uint32_t id) { image[size_t(row)*f.w+i]=id; });
    });
    Render<uint32_t>(f.name+".columns",size_t(f.w)*f.h,f.w,[&](int column, uint32_t* image) {
      line(corner+(column+.5)*f.scale*f.right,-f.up,f.h,f.scaleUp,false,[&](int i, uint32_t id) { image[size_t(i)*f.w+column]=id; });
    });
  }

  void Export() {
    std::ofstream out(fOut+"/geometry.json");
    out << std::setprecision(12);
    const auto& d=geo::module; const auto& o=geo::optics;
    const auto& profile=fDetector.GetLayoutProfile();
    const auto point=[&](const char* name, const geo::Point& p) { out << ",\n\"" << name << "\":[" << p.x << ',' << p.y << ',' << p.z << ']'; };
    out << "{\"model\":\"" << cygno::simulation::DetectorModel() << "\",\"layout\":\"" << profile.name
        << "\",\"geometry_hash\":\"" << cygno::build::geometryHash << "\",\"external_geometry_hash\":\""
        << cygno::build::externalGeometryHash << "\",\"geant4\":\"" << G4Version << "\",\"shield\":\"" << fShield << "\",\n\"dimensions\":{";
    const std::vector<std::pair<const char*,double>> values{
      {"modules",fModules},{"cathodeX",d.cathodeX},{"cathodeY",d.cathodeY},{"cathodeThickness",d.cathodeTotalThickness},
      {"drift",d.driftLength},{"gemX",d.gemX},{"gemY",d.gemY},{"gemCore",d.gemPolyimideThickness},{"gemSkin",d.gemCopperThickness},
      {"gemThickness",d.gemThickness},{"gemGap",d.gemClearGap},{"gemInnerZ",geo::GEMInnerFaceZ()},{"gemOuterZ",geo::GEMOuterFaceZ()},
      {"support",d.supportThickness},{"strip",d.stripThickness},{"stripLength",d.stripLengthZ},{"stripGap",d.stripGapZ},
      {"stripCount",d.stripCount},{"firstStripZ",geo::StripCentreZ(0)},{"resistorX",d.resistorX},{"resistorY",d.resistorY},{"resistorZ",d.resistorZ},
      {"wall",geo::vesselWall},{"vesselZ",geo::OpticsVesselHalfZ()},{"lensFrontZ",geo::LensFrontZ()},{"sensorCentreZ",geo::OpticsSensorZ()},
      {"cameraX",o.cameraX},{"cameraY",o.cameraY},{"lensDistance",o.lensDistanceFromGEMs},{"portRadius",o.portRadius},
      {"windowRadius",o.windowRadius},{"windowThickness",o.windowThickness},{"sensorDistance",o.sensorDistanceFromLens},
      {"sensorX",d.sensorX},{"sensorY",d.sensorY},{"sensorZ",d.sensorZ},{"pitchX",geo::modulePitchX},{"pitchY",geo::modulePitchY},
      {"tankRadius",geo::waterTankRadiusMm},{"tankHalfHeight",geo::waterTankHalfHeightMm},{"sourceRadius",geo::SourceRadiusMm(profile,"water-tank")}};
    for (size_t i=0; i<values.size(); ++i) out << (i ? "," : "") << '"' << values[i].first << "\":" << values[i].second;
    out << '}';
    point("vessel_half",profile.vesselOuterHalfSize);
    point("cavity_half",geo::ShieldInnerHalfSize(profile));
    point("world_half",{fDetector.GetWorldSizeX()/2,fDetector.GetWorldSizeY()/2,fDetector.GetWorldSizeZ()/2});
    point("occupied_max",profile.occupiedEnvelope.max);
    out << ",\n\"module_centres\":[";
    for (const auto& m : profile.modules) out << (m.id ? "," : "") << '[' << m.center.x << ',' << m.center.y << ',' << m.center.z << ']';
    out << "],\n\"lens\":[";
    for (const auto& e : lens::elements)
      out << (&e==lens::elements ? "" : ",\n") << "{\"id\":\"" << e.id << "\",\"component\":\"" << e.component << "\",\"z\":" << e.z
          << ",\"thickness\":" << e.thickness << ",\"rFront\":" << e.rFront << ",\"rBack\":" << e.rBack << ",\"diameter\":" << e.diameter
          << ",\"dishFront\":" << e.dishFront << ",\"dishBack\":" << e.dishBack << ",\"frontPlane\":" << lens::FrontPlane(e)
          << ",\"backPlane\":" << lens::BackPlane(e) << '}';
    out << "],\n\"barrel\":[";
    for (const auto& s : lens::barrel) out << (&s==lens::barrel ? "" : ",") << '[' << s.zStart << ',' << s.zEnd << ',' << s.innerRadius << ',' << s.outerRadius << ']';
    std::map<const G4LogicalVolume*,int> pieces;
    for (auto* p : *G4PhysicalVolumeStore::GetInstance()) ++pieces[p->GetLogicalVolume()];
    out << "],\n\"components\":{";
    bool first=true;
    for (const auto& [name,mass] : fDetector.GetComponentMasses()) { out << (first ? "" : ",") << '"' << name << "\":" << mass/kg; first=false; }
    // Volumes and masses are totals over all pieces. Daughters are subtracted from the
    // vessel gas and the air, so these are the actual fillings.
    out << "},\n\"volumes\":[";
    for (size_t i=0; i<fVolumes.size(); ++i) {
      auto* v=fVolumes[i];
      double volume=fDetector.GetSourceVolume(v);
      if (v->GetName()=="VesselGas" || v->GetName()=="World")
        for (size_t k=0; k<v->GetNoDaughters(); ++k) {
          const auto* daughter=v->GetDaughter(k)->GetLogicalVolume();
          volume-=daughter->GetName()=="Vessel" ? daughter->GetSolid()->GetCubicVolume() : fDetector.GetSourceVolume(daughter);
        }
      out << (i ? ",\n" : "") << "{\"name\":\"" << v->GetName() << "\",\"material\":\"" << v->GetMaterial()->GetName()
          << "\",\"pieces\":" << pieces[v] << ",\"volume_mm3\":" << pieces[v]*volume/mm3 << ",\"mass_kg\":" << pieces[v]*volume*v->GetMaterial()->GetDensity()/kg << '}';
    }
    out << "],\n\"materials\":{";
    std::map<std::string,const G4Material*> used;
    for (auto* v : fVolumes) used[v->GetMaterial()->GetName()]=v->GetMaterial();
    first=true;
    for (const auto& [name,m] : used) {
      out << (first ? "" : ",\n") << '"' << name << "\":{\"density_g_cm3\":" << m->GetDensity()/(g/cm3) << ",\"elements\":{";
      std::map<std::string,double> fractions;
      for (size_t i=0; i<m->GetNumberOfElements(); ++i) fractions[(*m->GetElementVector())[i]->GetSymbol()]+=m->GetFractionVector()[i];
      for (auto it=fractions.begin(); it!=fractions.end(); ++it) out << (it==fractions.begin() ? "" : ",") << '"' << it->first << "\":" << it->second;
      out << "}}";
      first=false;
    }
    out << "}}\n";
    require(bool(out),"Cannot write geometry.json");
  }

  std::string fOut;
  int fProcesses;
  DetectorConstruction fDetector;
  std::string fShield;
  G4VPhysicalVolume* fWorld=nullptr;
  int fModules=0;
  G4Navigator fNavigator;
  std::vector<G4LogicalVolume*> fVolumes;
  std::map<const G4LogicalVolume*,int> fIndex;
  V3 fWorldHalf;
};

int main(int argc, char** argv) try {
  require(argc==4,"Usage: render_geometry none|water-tank OUTDIR PROCESSES < views.txt");
  const std::string shield=argv[1];
  cygno::simulation::Configure(shield=="none" ? "internal" : "external",shield,"cygno-optics-v5");
  CLHEP::HepRandom::setTheSeed(17423);
  Tool(shield,argv[2],std::stoi(argv[3])).Run(std::cin);
  return 0;
} catch (const std::exception& e) { std::cerr << "render_geometry: " << e.what() << '\n'; return 1; }
