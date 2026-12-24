#include "cygno/output/CompactOutput.hh"
#include "G4AnalysisManager.hh"
#include "G4Exception.hh"
namespace cygno::output {
namespace {
constexpr int groups=4, volumes=5;
void Book(int expected,const char* name,std::initializer_list<std::pair<const char*,char>> columns) {
  auto* m=G4AnalysisManager::Instance();
  const auto id=m->CreateNtuple(name,name);
  if (id!=expected) G4Exception("BookCompact","CYGNO_SCHEMA",FatalException,"Unexpected compact ntuple ID");
  for(const auto& c:columns) {
    if(c.second=='I') m->CreateNtupleIColumn(id,c.first);
    else if(c.second=='D') m->CreateNtupleDColumn(id,c.first);
    else if(c.second=='F') m->CreateNtupleFColumn(id,c.first);
    else m->CreateNtupleSColumn(id,c.first);
  }
  m->FinishNtuple(id);
}
}
void BookCompact() {
  Book(groups,"Groups",{{"EventNumber",'I'},{"GroupIndex",'I'},{"ParticleName",'S'},
    {"Nucleus",'S'},{"ProcessType",'S'},{"StepCount",'I'},{"TrackCount",'I'},{"VolumeCount",'I'}});
  Book(volumes,"GroupVolumes",{{"EventNumber",'I'},{"GroupIndex",'I'},{"VolumeOrder",'I'},
    {"VolumeNumber",'I'},{"EnergyDeposit",'D'},{"x_first",'D'},{"y_first",'D'},{"z_first",'D'},{"FirstHitTime_ns",'D'},
    {"x_min",'F'},{"y_min",'F'},{"z_min",'F'},{"x_max",'F'},{"y_max",'F'},{"z_max",'F'}});
}
void WriteGroup(const GroupRecord& g) {
  auto* m=G4AnalysisManager::Instance();
  m->FillNtupleIColumn(groups,0,g.eventNumber); m->FillNtupleIColumn(groups,1,g.groupIndex);
  m->FillNtupleSColumn(groups,2,g.particleName); m->FillNtupleSColumn(groups,3,g.nucleus);
  m->FillNtupleSColumn(groups,4,g.processType); m->FillNtupleIColumn(groups,5,g.stepCount);
  m->FillNtupleIColumn(groups,6,g.tracks.size()); m->FillNtupleIColumn(groups,7,g.volumes.size());
  m->AddNtupleRow(groups);
  int order=0;
  for (const auto& v:g.volumes) {
    m->FillNtupleIColumn(volumes,0,g.eventNumber); m->FillNtupleIColumn(volumes,1,g.groupIndex);
    m->FillNtupleIColumn(volumes,2,order++); m->FillNtupleIColumn(volumes,3,v.volumeNumber);
    m->FillNtupleDColumn(volumes,4,v.energy); m->FillNtupleDColumn(volumes,5,v.x);
    m->FillNtupleDColumn(volumes,6,v.y); m->FillNtupleDColumn(volumes,7,v.z);
    m->FillNtupleDColumn(volumes,8,v.firstTime);
    for (int i=0; i<3; ++i) { m->FillNtupleFColumn(volumes,9+i,v.low[i]); m->FillNtupleFColumn(volumes,12+i,v.high[i]); }
    m->AddNtupleRow(volumes);
  }
}
}
