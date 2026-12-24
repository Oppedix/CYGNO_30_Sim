#pragma once
// Pure C++ grouping: no Geant4, ROOT, random calls, or run-sized buffers.
// One group = one electron, positron or alpha plus every electron it knocks out,
// directly or through other electrons. docs/ANALYSIS.md compares it with the thesis rule.
#include "cygno/output/StepRecord.hh"
#include <algorithm>
#include <array>
#include <functional>
#include <map>
#include <set>
#include <vector>
#include <limits>
#include <stdexcept>
namespace cygno::output {
struct GroupVolume {
  int volumeNumber;
  double energy, x, y, z, firstTime; // Position and time of the first step.
  std::array<float,3> low, high;     // Smallest box around the starts of all its steps.
};
struct GroupRecord {
  int eventNumber=-1, groupIndex=0, stepCount=0;
  int parentID=0; // Of the particle that starts the group.
  std::string particleName, nucleus, processType;
  std::vector<GroupVolume> volumes;
  std::map<int,std::size_t> volumeIndex;
  std::set<int> tracks;
};
class CompactAccumulator {
public:
  using GroupSink=std::function<void(const GroupRecord&)>;
  explicit CompactAccumulator(GroupSink groupSink) : emitGroup(std::move(groupSink)) {}
  void Add(const StepRecord& s) {
    if (event!=s.eventNumber) { EndEvent(); event=s.eventNumber; }
    if (s.particleName!="e-" && s.particleName!="e+" && s.particleName!="alpha") return;
    auto& group=groups[GroupOf(s)];
    if (group.stepCount==std::numeric_limits<int>::max()) throw std::overflow_error("Group StepCount overflow");
    ++group.stepCount;
    group.tracks.insert(s.particleID);
    const auto inserted=group.volumeIndex.emplace(s.volumeNumber,group.volumes.size());
    const std::array<float,3> point{static_cast<float>(s.x),static_cast<float>(s.y),static_cast<float>(s.z)};
    if (inserted.second) {
      group.volumes.push_back({s.volumeNumber,s.energyDeposit,s.x,s.y,s.z,s.globalTimeNs,point,point});
      return;
    }
    auto& volume=group.volumes[inserted.first->second];
    volume.energy+=s.energyDeposit;
    for (int i=0; i<3; ++i) {
      volume.low[i]=std::min(volume.low[i],point[i]); volume.high[i]=std::max(volume.high[i],point[i]);
    }
  }
  // Groups leave in the order in which they started.
  void EndEvent() {
    for (const auto& group : groups) emitGroup(group);
    groups.clear(); trackGroup.clear(); absentParent.clear(); event=-1;
  }
private:
  std::size_t GroupOf(const StepRecord& s) {
    const auto known=trackGroup.find(s.particleID);
    if (known!=trackGroup.end()) return known->second;
    std::size_t index=groups.size();
    const auto& process=s.processType; // eIoni, ionIoni, hIoni, ...
    if (process.size()>=4 && process.compare(process.size()-4,4,"Ioni")==0) {
      // Geant4 finishes a parent before its secondaries. One without a group never entered
      // the gas (or is no e-/e+/alpha): the electrons it knocked out share a group.
      const auto parent=trackGroup.find(s.parentID);
      index=parent!=trackGroup.end() ? parent->second : absentParent.emplace(s.parentID,index).first->second;
    } else if (s.particleName!="alpha") {
      // Electrons made together at one point (photoelectron + Auger, pair) are one group.
      for (std::size_t i=0; i<groups.size(); ++i) {
        const auto& g=groups[i];
        const auto& start=g.volumes.front();
        if (g.parentID==s.parentID && g.processType==process && g.particleName!="alpha" &&
            start.x==s.x && start.y==s.y && start.z==s.z) { index=i; break; }
      }
    }
    if (index==groups.size()) {
      GroupRecord group;
      group.eventNumber=event; group.groupIndex=static_cast<int>(index); group.parentID=s.parentID;
      group.particleName=s.particleName; group.nucleus=s.nucleus; group.processType=process;
      groups.push_back(std::move(group));
    }
    trackGroup.emplace(s.particleID,index);
    return index;
  }
  GroupSink emitGroup;
  int event=-1;
  std::vector<GroupRecord> groups;
  std::map<int,std::size_t> trackGroup, absentParent;
};
}
