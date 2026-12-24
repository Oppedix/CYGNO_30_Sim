// Post-process step rows without changing the simulation. The grouping is the one
// of the simulation, not the original one of the thesis (docs/ANALYSIS.md).
#include "Analysis.hh"
#include "BuildInfo.hh"
#include "cygno/output/CompactAccumulator.hh"
#include "TFile.h"
#include "TTree.h"
#include "TLeaf.h"
#include "TLeafC.h"
#include "TNamed.h"
#include <array>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

namespace cygno::analysis {
void ProcessEvents(const std::string& input, const std::string& output,
                   const std::string& assumedLayout, const std::string& assumedModel) {
  std::unique_ptr<TFile> source(TFile::Open(input.c_str()));
  if (!source || source->IsZombie()) throw std::runtime_error("Cannot open input " + input);
  const auto identity = RequireGeometry(*source, assumedLayout, assumedModel);
  auto* tree=dynamic_cast<TTree*>(source->Get("Hits"));
  if (!tree) throw std::runtime_error("Missing Hits tree");
  // Read variable-length /C leaves using ROOT's managed buffers, avoiding the
  // former fixed 20-byte arrays (excited nucleus labels can exceed that size).
  const std::array<std::pair<const char*,const char*>,12> schema{{
    {"EventNumber","Int_t"},{"ParticleName","Char_t"},{"ParticleID","Int_t"},
    {"ParticleTag","Int_t"},{"ParentID","Int_t"},{"x_hits","Double_t"},
    {"y_hits","Double_t"},{"z_hits","Double_t"},{"EnergyDeposit","Double_t"},
    {"VolumeNumber","Int_t"},{"Nucleus","Char_t"},{"ProcessType","Char_t"}}};
  for(const auto& column:schema) {
    auto* leaf=tree->GetLeaf(column.first);
    if(!leaf || std::string(leaf->GetTypeName())!=column.second)
      throw std::runtime_error(std::string("Missing/wrong Hits field: ")+column.first);
  }
  const auto number=[&](const char* name){return tree->GetLeaf(name)->GetValue();};
  const auto text=[&](const char* name){return std::string(static_cast<TLeafC*>(tree->GetLeaf(name))->GetValueString());};
  TFile destination(output.c_str(),"RECREATE");
  if(destination.IsZombie()) throw std::runtime_error("Cannot create " + output);
  const auto gasCount = 2*geometry::BuildModuleLayout(geometry::ParseLayoutId(identity.layout)).size();
  int event=-1;
  std::string particle, nucleus;
  std::vector<double> energies, volumes, x, y, z;
  TTree result("elabHits","elabHits");
  result.Branch("evNumber",&event);
  result.Branch("PartName",&particle);
  result.Branch("EDep_Out",&energies);
  result.Branch("VolNnum_Out",&volumes);
  result.Branch("Nucleus",&nucleus);
  result.Branch("X_Vertex",&x);
  result.Branch("Y_Vertex",&y);
  result.Branch("Z_Vertex",&z);
  output::CompactAccumulator groups([&](const output::GroupRecord& group) {
    event=group.eventNumber; particle=group.particleName; nucleus=group.nucleus;
    for (auto* values : {&energies,&volumes,&x,&y,&z}) values->clear();
    for (const auto& v : group.volumes) {
      energies.push_back(v.energy); volumes.push_back(v.volumeNumber);
      x.push_back(v.x); y.push_back(v.y); z.push_back(v.z);
    }
    result.Fill();
  });
  for(Long64_t entry=0;entry<tree->GetEntries();++entry) {
    tree->GetEntry(entry);
    const auto integer=[&](const char* name){return static_cast<int>(number(name));};
    const int volume=integer("VolumeNumber");
    if(volume<0 || static_cast<std::size_t>(volume)>=gasCount) throw std::runtime_error("Invalid gas copy number");
    groups.Add({integer("EventNumber"),integer("ParticleID"),integer("ParticleTag"),integer("ParentID"),volume,
                text("ParticleName"),text("Nucleus"),text("ProcessType"),
                number("x_hits"),number("y_hits"),number("z_hits"),number("EnergyDeposit"),0.});
  }
  groups.EndEvent();
  destination.cd(); result.Write(); CopyMetadata(*source,destination,identity);
  TNamed("ProcessingVersion",output::processingVersion).Write();
  // The stack-allocated tree is destroyed before the file; do not close early.
}
}
