// Standalone ER analysis of a completed, unpacked compact campaign: internal, or external (single or joined).
// From the repository root (ROOT built with RooFit/HS3 JSON support):
//   g++ -O3 -std=c++17 -ffp-contract=off analysis/common_c++/AnalyzeCompactCampaign.cpp \
//       -I. $(root-config --cflags --libs) -lRooFitHS3 -lRooFitJSONInterface \
//       -o analysis/common_c++/AnalyzeCompactCampaign
//   analysis/common_c++/AnalyzeCompactCampaign CAMPAIGN_DIR NEW_OUTPUT_DIR [--coincidence-ns VALUE] [--scenario FILE]...
// --scenario is required for internal cygno-optics-v5 campaigns and refused for all others. Repeat it to
// scale one reading of the data to several scenarios, each in NEW_OUTPUT_DIR/<scenario_id>.
// A campaign with gas gives two results, in the directories with-gas and without-gas.
// Do not use -ffast-math: the order of floating-point operations is scientific input.
// ROOT 6.40 builds without libRooFitJSONInterface: omit that library (see README).
// ROOT's own JSON reader avoids an external JSON dependency. No Geant4 is needed.

#include <RooFit/Detail/JSONInterface.h>
#include <TCanvas.h>
#include <TColor.h>
#include <TFile.h>
#include <TH1D.h>
#include <THStack.h>
#include <TLeaf.h>
#include <TLeafC.h>
#include <TLegend.h>
#include <TNamed.h>
#include <TObjString.h>
#include <TParameter.h>
#include <TPaveText.h>
#include <TROOT.h>
#include <TStyle.h>
#include <TTree.h>

#include <algorithm>
#include <array>
#include <cmath>
#include <cstring>
#include <filesystem>
#include <functional>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <map>
#include <memory>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

#ifdef __FAST_MATH__
#error "Fast math changes the canonical summation semantics; compile without it."
#endif

namespace fs = std::filesystem;
using RooFit::Detail::JSONNode;
using RooFit::Detail::JSONTree;
constexpr int bins = 900;
constexpr double maximumEnergy = 2000.;
constexpr double binWidth = maximumEnergy / bins;
// Presentation order only; physical contribution membership comes from matrix.json.
std::vector<std::string> categories = {
    "Camera Lenses", "Vessel", "Camera Sensors", "Cathodes", "Resistors", "GEMs", "Field Cage"};
const std::array<const char*, 6> windows = {
    "all", "gt10", "gt10_le400", "underflow", "in_range", "overflow"};
constexpr int selectionCount = 3;
const std::array<const char*, selectionCount> selections = {
    "no_cut", "fiducial_20mm", "fiducial_20mm_prompt_single_site"};
const std::array<const char*, selectionCount> stageTitles = {
    "No cut", "20 mm fiducial", "Fiducial + prompt spatial multi-site veto"};
// Feasibility assumptions, not a complete CYGNO timing/reconstruction model.
struct TopologyParameters {
    double coincidenceNs = 1.; // Explicit default; can be overridden on the command line.
    double distanceMm = 10.; // Strict separation > 10 mm: equality survives.
};

// Small file/ROOT operations live here; the complete analysis follows in main.
void require(bool condition, const std::string& message) {
    if (!condition) throw std::runtime_error(message);
}
std::string readText(const fs::path& path) {
    std::ifstream input(path);
    require(bool(input), "Cannot read " + path.string());
    std::ostringstream text;
    text << input.rdbuf();
    require(!input.bad(), "Read failed: " + path.string());
    return text.str();
}
std::unique_ptr<JSONTree> readJson(const fs::path& path) {
    try { return JSONTree::create(readText(path)); }
    catch (const std::exception& error) {
        throw std::runtime_error(path.string() + ": " + error.what());
    }
}
std::string jsonText(const JSONNode& node) {
    std::ostringstream text;
    node.writeJSON(text);
    return text.str();
}
double number(const JSONNode& node) {
    // has_val() works in ROOT 6.30 and 6.40. val_double() checks the numeric type
    // directly, without the precision loss of converting through val() strings.
    require(node.has_val(), "Expected JSON number: " + node.key());
    const double value = node.val_double();
    require(std::isfinite(value), "Nonfinite number: " + node.key());
    return value;
}
int integer(const JSONNode& node) {
    const double value = number(node);
    require(value >= 0 && value <= std::numeric_limits<int>::max() && value == std::floor(value),
            "Invalid nonnegative int32: " + node.key());
    return static_cast<int>(value);
}
bool within(const fs::path& path, const fs::path& parent) {
    auto relative = path.lexically_relative(parent);
    return !relative.empty() && *relative.begin() != "..";
}
fs::path inside(const fs::path& parent, const std::string& name) {
    const fs::path relative(name);
    require(!name.empty() && !relative.is_absolute() && name.find('\\') == std::string::npos,
            "Invalid campaign-relative path: " + name);
    for (const auto& part : relative) require(part != "..", "Parent traversal in " + name);
    const auto path = fs::canonical(parent / relative);
    require(within(path, fs::canonical(parent)), "Path escapes campaign: " + name);
    return path;
}
TTree& tree(TFile& file, const char* name, bool oneRow = false) {
    auto* result = dynamic_cast<TTree*>(file.Get(name));
    require(result && (!oneRow || result->GetEntries() == 1), std::string("Missing/invalid tree: ") + name);
    // Disable everything, then activate only the branches actually used below.
    result->SetBranchStatus("*", false);
    return *result;
}
TLeaf* branch(TTree& tree, const char* name, const char* type, void* address = nullptr) {
    auto* leaf = tree.GetLeaf(name);
    require(leaf && std::string(leaf->GetTypeName()) == type && !leaf->GetLeafCount() &&
            (std::string(type) == "Char_t" || leaf->GetLenStatic() == 1),
            std::string("Missing/wrong branch: ") + tree.GetName() + "." + name);
    tree.SetBranchStatus(name, true);
    if (address) require(tree.SetBranchAddress(name, address) >= 0, std::string("Cannot bind ") + name);
    return leaf;
}
std::string stringField(TTree& tree, const char* name) {
    auto* leaf = branch(tree, name, "Char_t");
    require(tree.GetEntry(0) > 0, "Cannot read metadata row");
    // Geant4 writes ROOT character leaves, not std::string object branches.
    // ROOT owns the string buffer; no fixed-size character array is needed.
    return static_cast<TLeafC*>(leaf)->GetValueString();
}
std::unique_ptr<TH1D> histogram(const std::string& name) {
    auto result = std::make_unique<TH1D>(name.c_str(), name.c_str(), bins, 0., maximumEnergy);
    // TH1D is a double-precision histogram. Detach it from the current TFile so
    // closing an input file cannot delete a histogram we still need.
    result->SetDirectory(nullptr);
    return result;
}
int histogramBin(double energy) {
    if (energy < 0.) return 0;
    if (energy >= maximumEnergy) return bins + 1;
    // Exactly analysis/common/spectra.py (ROOT 6.40 uniform-edge corrections).
    // Explicit indexing also preserves this convention on older ROOT releases.
    const int approximate = static_cast<int>(energy / binWidth);
    return 1 + approximate - (energy < binWidth * approximate)
           + (binWidth * (approximate + 1) <= energy);
}

// Fixed-size spectra/counters per contribution; event objects are discarded below.
struct Contribution {
    std::string id, component, category, unit, path;
    double activity = 0., quantity = 0., scale = 0.;
    int generated = 0;
    Long64_t processed = 0;
    std::array<std::array<Long64_t, 6>, selectionCount> counts{};
    std::array<std::unique_ptr<TH1D>, selectionCount> raw;
};

// Display copies keep axis ranges/styles independent of saved numerical objects.
void addRankedCategories(THStack& stack, TLegend& legend,
                         const std::vector<std::unique_ptr<TH1D>>& spectra,
                         double low, double high) {
    std::vector<std::pair<double, std::size_t>> order;
    for (std::size_t c = 0; c < spectra.size(); ++c) {
        const auto& h = *spectra[c];
        double annual = 0.;
        for (int bin = 1; bin <= h.GetNbinsX(); ++bin) {
            const double left = h.GetXaxis()->GetBinLowEdge(bin), width = h.GetBinWidth(bin);
            const double overlap = std::clamp(high - left, 0., width) - std::clamp(low - left, 0., width);
            annual += h.GetBinContent(bin) * overlap;
        }
        order.emplace_back(annual, c);
    }
    // Equal contributions, including zeros, retain the canonical category order.
    std::stable_sort(order.begin(), order.end(), [](const auto& a, const auto& b) { return a.first < b.first; });
    for (const auto& entry : order) {
        const auto c = entry.second;
        stack.Add(spectra[c].get());
        legend.AddEntry(spectra[c].get(), categories[c].c_str(), "f");
    }
}
void saveFigure(TCanvas& canvas, const fs::path& stem) {
    fs::create_directories(stem.parent_path());
    for (const char* extension : {"png", "pdf"}) {
        const auto file=stem.string()+"."+extension;
        canvas.SaveAs(file.c_str());
        require(fs::exists(file) && fs::file_size(file)>0, "Figure export failed: "+file);
    }
}
void exportRangeStack(const fs::path& stem, const std::vector<std::unique_ptr<TH1D>>& spectra,
                      const char* title, double low, double high) {
    TCanvas canvas("range_stack",title,1200,750);
    canvas.SetLeftMargin(.12); canvas.SetRightMargin(.04); canvas.SetBottomMargin(.12);
    THStack stack("range_categories",title);
    TLegend legend(.72,.57,.95,.84);
    legend.SetBorderSize(0); legend.SetFillStyle(0); legend.SetTextSize(.028);
    std::vector<std::unique_ptr<TH1D>> copies;
    double minimum=std::numeric_limits<double>::infinity(), maximum=0.;
    for (int bin=1; bin<=bins; ++bin) {
        if (spectra[0]->GetXaxis()->GetBinUpEdge(bin)<=low ||
            spectra[0]->GetXaxis()->GetBinLowEdge(bin)>=high) continue;
        double total=0.;
        for (const auto& h : spectra) {
            const auto value=h->GetBinContent(bin);
            if (value>0) minimum=std::min(minimum,value);
            total+=value;
        }
        maximum=std::max(maximum,total);
    }
    for (int c=0; c<static_cast<int>(categories.size()); ++c) {
        copies.emplace_back(static_cast<TH1D*>(spectra[c]->Clone()));
        copies.back()->SetDirectory(nullptr);
    }
    addRankedCategories(stack, legend, copies, low, high);
    const bool nonempty=std::isfinite(minimum);
    canvas.SetLogy(nonempty);
    stack.SetMinimum(nonempty ? minimum*.25 : 0.);
    stack.SetMaximum(nonempty ? maximum*20. : 1.);
    stack.Draw("HIST");
    stack.GetXaxis()->SetTitle("Deposited energy [keV]");
    stack.GetYaxis()->SetTitle("counts / keV / year");
    stack.GetXaxis()->SetRangeUser(low,high);
    legend.Draw();
    saveFigure(canvas,stem);
}
void exportOverlay(const fs::path& stem, const TH1D& initial, const TH1D& final,
                   const char* initialLabel, const std::string& title) {
    std::unique_ptr<TH1D> first(static_cast<TH1D*>(initial.Clone("overlay_initial")));
    std::unique_ptr<TH1D> last(static_cast<TH1D*>(final.Clone("overlay_final")));
    first->SetDirectory(nullptr); last->SetDirectory(nullptr);
    TCanvas canvas("total_overlay","Total normalized spectra",1200,750);
    canvas.SetLeftMargin(.12); canvas.SetRightMargin(.04); canvas.SetBottomMargin(.12);
    double minimum=std::numeric_limits<double>::infinity();
    for (int bin=1; bin<=bins; ++bin) for (const auto* h : {first.get(),last.get()})
        if (h->GetBinContent(bin)>0) minimum=std::min(minimum,h->GetBinContent(bin));
    const bool nonempty=std::isfinite(minimum);
    canvas.SetLogy(nonempty);
    first->SetTitle((title + ": total normalized spectrum").c_str());
    first->GetXaxis()->SetTitle("Deposited energy [keV]");
    first->GetYaxis()->SetTitle("counts / keV / year");
    first->SetFillStyle(0); first->SetLineColor(TColor::GetColor("#0072B2")); first->SetLineWidth(2);
    last->SetFillStyle(0); last->SetLineColor(TColor::GetColor("#D55E00")); last->SetLineWidth(3); last->SetLineStyle(2);
    first->SetMinimum(nonempty ? minimum*.25 : 0.);
    first->SetMaximum(nonempty ? std::max(first->GetMaximum(),last->GetMaximum())*20. : 1.);
    first->Draw("HIST"); last->Draw("HIST SAME");
    TLegend legend(.49,.72,.95,.86);
    legend.SetBorderSize(0); legend.SetFillStyle(0); legend.SetTextSize(.028);
    legend.AddEntry(first.get(),initialLabel,"l");
    legend.AddEntry(last.get(),"Final: fiducial + prompt single site","l");
    legend.Draw();
    saveFigure(canvas,stem);
}

// A group is one electron or positron with every electron it knocks out. It is one
// detector candidate if it passes the cuts.
struct Site {
    double x, y, z, timeNs; // First step.
    std::array<float, 3> low, high; // Box around all steps.
};
struct ERGroup {
    double energyKeV = 0.;
    bool fiducial = false;
    std::vector<Site> activeSites; // One per gas volume with TOTAL deposit > 0.
};

// Only other ER groups in THIS Geant4 event can veto a candidate. A partner
// need not be fiducial. No process/track/ancestry labels enter.
// The distance goes from the start of the partner to the whole candidate, one box per
// volume: a deposit next to the track is not separated from it, wherever the track started.
// A candidate without active sites cannot be vetoed.
bool separatedPartner(const ERGroup& candidate, const Site& partner, const TopologyParameters& parameters) {
    bool prompt = false;
    for (const auto& site : candidate.activeSites) {
        const auto outside = [&](int axis, double value) {
            return std::max({site.low[axis] - value, value - site.high[axis], 0.});
        };
        const double dx = outside(0, partner.x), dy = outside(1, partner.y), dz = outside(2, partner.z);
        if (!(std::sqrt(dx * dx + dy * dy + dz * dz) > parameters.distanceMm)) return false;
        prompt |= std::abs(site.timeNs - partner.timeNs) <= parameters.coincidenceNs;
    }
    return prompt;
}
void fillEvent(const std::vector<ERGroup>& eventGroups, Contribution& result,
               const TopologyParameters& parameters) {
    for (size_t i = 0; i < eventGroups.size(); ++i) {
        const auto& candidate = eventGroups[i];
        bool promptSingleSite = candidate.fiducial;
        for (size_t j = 0; j < eventGroups.size() && promptSingleSite; ++j) {
            if (i == j) continue; // A group's own sites never serve as partners.
            for (const auto& partner : eventGroups[j].activeSites)
                if (separatedPartner(candidate, partner, parameters)) {
                    promptSingleSite = false;
                    break;
                }
        }
        const std::array<bool, selectionCount> selected = {true, candidate.fiducial, promptSingleSite};
        const double energy = candidate.energyKeV;
        const std::array<bool, 6> flags = {true, energy > 10., energy > 10. && energy <= 400.,
            energy < 0., energy >= 0. && energy < maximumEnergy, energy >= maximumEnergy};
        const int bin = histogramBin(energy);
        for (int cut = 0; cut < selectionCount; ++cut) {
            if (!selected[cut]) continue;
            result.raw[cut]->AddBinContent(bin);
            for (int w = 0; w < 6; ++w) if (flags[w]) ++result.counts[cut][w];
        }
    }
}

std::string efficiency(double selected, double denominator) {
    if (denominator == 0.) return "n/a";
    std::ostringstream text;
    text << std::fixed << std::setprecision(6) << 100. * selected / denominator;
    return text.str();
}

// Rates, not summed MC counts, determine category efficiencies: matrix rows
// have different activities, masses/pieces and therefore different scales.
void writeCutflow(const fs::path& path, const std::vector<Contribution>& results,
                  const TopologyParameters& parameters) {
    std::ofstream report(path);
    require(bool(report), "Cannot create cutflow.md");
    report << std::setprecision(17)
           << "# Detector-topology cut flow\n\n"
           << "A group is one electron or positron with every electron it knocks out, directly or through others. "
           << "This is not the grouping rule of the thesis (docs/ANALYSIS.md). "
           << "One Geant4 event can contain several groups; each selected ER group is a detector candidate.\n\n"
           << "Three nested selections: all final e-/e+ groups; first-position 20 mm fiducial cut; "
           << "then no prompt spatially separated site in another ER group. "
           << "A site is a gas volume with total deposited energy > 0; zero-energy touches do not veto.\n\n"
           << "Coincidence window: **" << parameters.coincidenceNs << " ns** (inclusive dt <= window; default 1 ns). "
           << "Spatial threshold: **" << parameters.distanceMm << " mm** (strict distance > threshold from the start of the other group to the box around the whole track; equality survives). "
           << "Only other e-/e+ groups in the SAME EventNumber supply partner sites, even if those groups fail "
           << "the fiducial cut. Alpha/gamma groups are neither ER candidates nor partners.\n\n"
           << "FirstHitTime_ns is event-relative, with no absolute timing relation between independent primaries. "
           << "This is an idealized prompt-coincidence feasibility study, not a complete CYGNO timing/reconstruction model. "
           << "Low expected background rates motivate neglecting accidental coincidences between independent physical events. "
           << "Prompt spatial multi-site / Compton-like topology does not establish a Compton interaction. The groups use "
           << "which electron knocked out which, the cuts use no MC truth.\n\n"
           << "Compact stores the first position/time and the box around all steps for each group × gas volume. "
           << "A deposit inside the box of a long track counts as next to it.\n\n"
           << "A group that crosses modules counts once and is kept, as if the reconstruction joined its tracks. "
           << "The coincidence cut must be evaluated on signal: a recoil electron can make X-rays or bremsstrahlung.\n\n"
           << "Tables use the full `all` energy window, including histogram flows. Expected events/year keep the "
           << "ER-group counting convention, not unique primary-event counts. Step efficiency = selected annual rate / "
           << "previous-stage annual rate; cumulative efficiency = selected annual rate / no-cut annual rate. "
           << "No-cut efficiencies are 100% for nonzero denominators; zero denominators are n/a. "
           << "Contribution count/rate efficiencies agree; category/TOTAL efficiencies use normalized annual rates, "
           << "NEVER cross-contribution MC count ratios. Rates below are rounded to 10 significant digits; "
           << "summary.txt and ROOT retain full precision.\n\n";
    report << std::setprecision(10); // Readable rates; ROOT and summary retain full precision.
    std::array<std::vector<double>, selectionCount> categoryRates;
    for (auto& rates : categoryRates) rates.resize(categories.size());
    std::array<std::array<double, 6>, selectionCount> totalRates{};
    for (const auto& result : results) {
        const int c = std::find(categories.begin(), categories.end(), result.category) - categories.begin();
        for (int cut = 0; cut < selectionCount; ++cut) {
            categoryRates[cut][c] += result.counts[cut][0] * result.scale;
            for (int w = 0; w < 6; ++w) totalRates[cut][w] += result.counts[cut][w] * result.scale;
        }
    }
    for (int cut = 0; cut < selectionCount; ++cut) {
        const int previous = cut == 0 ? 0 : cut - 1;
        report << "## " << cut + 1 << ". " << stageTitles[cut] << "\n\n`" << selections[cut] << "`\n\n"
               << "### Contributions\n\n"
               << "| Contribution | Physical component | Thesis category | Selected MC ER groups | Expected events/year | Step efficiency [%] | Cumulative efficiency [%] |\n"
               << "|---|---|---|---:|---:|---:|---:|\n";
        for (const auto& result : results) {
            const double rate = result.counts[cut][0] * result.scale;
            report << "| " << result.id << " | " << result.component << " | " << result.category
                   << " | " << result.counts[cut][0] << " | " << rate << " | "
                   << efficiency(rate, result.counts[previous][0] * result.scale) << " | "
                   << efficiency(rate, result.counts[0][0] * result.scale) << " |\n";
        }
        report << "\n### Thesis categories\n\n"
               << "| Thesis category | Expected events/year | Step efficiency [%] | Cumulative efficiency [%] |\n"
               << "|---|---:|---:|---:|\n";
        for (int c = 0; c < static_cast<int>(categories.size()); ++c)
            report << "| " << categories[c] << " | " << categoryRates[cut][c] << " | "
                   << efficiency(categoryRates[cut][c], categoryRates[previous][c]) << " | "
                   << efficiency(categoryRates[cut][c], categoryRates[0][c]) << " |\n";
        report << "| TOTAL | " << totalRates[cut][0] << " | "
               << efficiency(totalRates[cut][0], totalRates[previous][0]) << " | "
               << efficiency(totalRates[cut][0], totalRates[0][0]) << " |\n\n";
    }
    report << "## Total annual rates in exact energy windows\n\n"
           << "| Selection | all | E > 10 keV | 10 < E <= 400 keV |\n|---|---:|---:|---:|\n";
    for (int cut = 0; cut < selectionCount; ++cut)
        report << "| " << selections[cut] << " | " << totalRates[cut][0] << " | "
               << totalRates[cut][1] << " | " << totalRates[cut][2] << " |\n";
    report.close();
    require(bool(report), "Cut-flow write failure");
}

// One compact ROOT file into one contribution: identity, accounting,
// e-/e+ groups and the three nested selections. The caller sets the scale.
struct FileIdentity {
    std::string layout, geometryHash, model, policy, outputFormat;
};
const std::array<const char*, 5> accountingNames = {
    "RunID", "RequestedEvents", "GeneratedPrimaries", "ProcessedEvents", "AbortedEvents"};
void processFile(const fs::path& dataPath, const FileIdentity& expected, Contribution& result,
                 const std::vector<std::array<double, 3>>& gasCenters, const std::array<double, 3>& gasSize,
                 const TopologyParameters& parameters,
                 const std::function<void(const std::array<int, 5>&)>& checkAccounting) {
    // TFile opens a ROOT container. A TTree is its column-oriented table.
    TFile input(dataPath.c_str(), "READ");
    require(!input.IsZombie() && !input.TestBit(TFile::kRecovered), "Cannot open intact ROOT file: " + result.path);
    auto& metadata = tree(input, "RunMetadata", true);
    require(stringField(metadata, "Layout") == expected.layout && stringField(metadata, "GeometryHash") == expected.geometryHash &&
            stringField(metadata, "DetectorModel") == expected.model && stringField(metadata, "SourcePolicy") == expected.policy,
            "ROOT/campaign scientific identity mismatch: " + result.id);
    auto& outputMetadata = tree(input, "OutputMetadata", true);
    require(stringField(outputMetadata, "CompactProcessingVersion") != "event-boundaries-and-eof-v2",
            "This campaign has the old grouping of the thesis (docs/ANALYSIS.md): analyse it with commit dfa2d6f, or simulate it again");
    require(stringField(outputMetadata, "OutputFormat") == expected.outputFormat &&
            stringField(outputMetadata, "CompactProcessingVersion") == "one-group-per-electron-v3" &&
            stringField(outputMetadata, "TimingDefinition") ==
                "pre-step global time / ns; Geant4 event-relative, not inter-event time",
            "Unsupported ROOT compact format");
    int schema = 0;
    branch(outputMetadata, "OutputSchemaVersion", "Int_t", &schema);
    require(outputMetadata.GetEntry(0) > 0 && schema == 2, "Unsupported ROOT schema");
    auto& accounting = tree(input, "RunAccounting", true);
    std::array<int, 5> actual{};
    for (size_t i = 0; i < actual.size(); ++i) branch(accounting, accountingNames[i], "Int_t", &actual[i]);
    require(accounting.GetEntry(0) > 0, "Cannot read primary accounting");
    checkAccounting(actual);
    result.generated = actual[2];
    require(actual[0] == 0 && actual[1] > 0 && actual[1] == actual[2] && actual[2] == actual[3] && actual[4] == 0,
            "Invalid/incomplete generated-primary accounting");

    auto& groups = tree(input, "Groups");
    auto& volumes = tree(input, "GroupVolumes");
    int event = 0, groupIndex = 0, volumeCount = 0;
    branch(groups, "EventNumber", "Int_t", &event);
    branch(groups, "GroupIndex", "Int_t", &groupIndex);
    branch(groups, "VolumeCount", "Int_t", &volumeCount);
    auto* particle = branch(groups, "ParticleName", "Char_t");
    int volumeEvent = 0, volumeGroup = 0, order = 0, volumeNumber = 0;
    double depositedMeV = 0., x = 0., y = 0., z = 0., firstTimeNs = 0.;
    branch(volumes, "EventNumber", "Int_t", &volumeEvent);
    branch(volumes, "GroupIndex", "Int_t", &volumeGroup);
    branch(volumes, "VolumeOrder", "Int_t", &order);
    branch(volumes, "VolumeNumber", "Int_t", &volumeNumber);
    branch(volumes, "EnergyDeposit", "Double_t", &depositedMeV);
    branch(volumes, "x_first", "Double_t", &x);
    branch(volumes, "y_first", "Double_t", &y);
    branch(volumes, "z_first", "Double_t", &z);
    branch(volumes, "FirstHitTime_ns", "Double_t", &firstTimeNs);
    std::array<float, 3> low{}, high{};
    for (int axis = 0; axis < 3; ++axis) {
        const std::string name(1, "xyz"[axis]);
        branch(volumes, (name + "_min").c_str(), "Float_t", &low[axis]);
        branch(volumes, (name + "_max").c_str(), "Float_t", &high[axis]);
    }
    for (auto* table : {&groups, &volumes}) {
        table->SetCacheSize(16 * 1024 * 1024); // Bounded read-ahead for selected branches.
        for (int i = 0; i < table->GetListOfBranches()->GetEntries(); ++i) {
            const auto* b = table->GetListOfBranches()->At(i);
            if (table->GetBranchStatus(b->GetName())) table->AddBranchToCache(b->GetName(), true);
        }
        table->StopCacheLearningPhase();
    }
    for (int cut = 0; cut < selectionCount; ++cut) result.raw[cut] = histogram(result.id + "_" + selections[cut]);
    const Long64_t volumeEntries = volumes.GetEntries();
    Long64_t nextVolume = 0;
    int previousEvent = -1, previousGroup = -1;
    std::vector<ERGroup> eventGroups; // At most ONE event, never a run-sized map.
    // A fixed, tiny stamp array checks duplicate gas copies without allocating
    // a container for every group.
    std::vector<Long64_t> seenGas(gasCenters.size(), -1);
    for (Long64_t entry = 0; entry < groups.GetEntries(); ++entry) {
        // GetEntry reads this row's activated branches into the bound variables.
        require(groups.GetEntry(entry) > 0, "Cannot read Groups entry");
        ++result.processed; // Includes alpha groups.
        require(event >= 0 && event < result.generated && event >= previousEvent &&
                groupIndex == (event == previousEvent ? previousGroup + 1 : 0), "Invalid group identity/order");
        if (event != previousEvent) {
            fillEvent(eventGroups, result, parameters);
            eventGroups.clear(); // Timing has no meaning between independent primaries.
        }
        previousEvent = event;
        previousGroup = groupIndex;
        require(volumeCount > 0 && volumeCount <= static_cast<int>(gasCenters.size()) &&
                volumeCount <= volumeEntries - nextVolume, "Invalid VolumeCount/volume consumption");
        const char* name = static_cast<TLeafC*>(particle)->GetValueString();
        const bool accepted = std::strcmp(name, "e-") == 0 || std::strcmp(name, "e+") == 0;
        if (!accepted) {
            // The simulation already made the groups. Skip the consecutive volume rows.
            nextVolume += volumeCount;
            continue;
        }

        // ------------------------------------------------------------
        // 4. Reconstruct each stored group energy
        // ------------------------------------------------------------
        ERGroup reconstructed;
        double& energy = reconstructed.energyKeV;
        bool& fiducial = reconstructed.fiducial;
        for (int v = 0; v < volumeCount; ++v) {
            require(volumes.GetEntry(nextVolume++) > 0, "Cannot read GroupVolumes entry");
            require(volumeEvent == event && volumeGroup == groupIndex && order == v,
                    "GroupVolumes key/order mismatch");
            require(volumeNumber >= 0 && volumeNumber < static_cast<int>(gasCenters.size()), "Invalid gas copy ID");
            require(seenGas[volumeNumber] != entry, "Repeated gas copy within group");
            seenGas[volumeNumber] = entry;
            require(std::isfinite(depositedMeV) && std::isfinite(x) && std::isfinite(y) && std::isfinite(z) &&
                    std::isfinite(firstTimeNs),
                    "Nonfinite group volume");
            const std::array<double, 3> first{x, y, z};
            for (int axis = 0; axis < 3; ++axis)
                require(low[axis] <= static_cast<float>(first[axis]) && static_cast<float>(first[axis]) <= high[axis],
                        "First position outside the group box");
            // Multiply EACH MeV deposit before addition, in stored VolumeOrder.
            // No sum-in-MeV-then-convert, reassociation, or fused multiply-add.
            energy += depositedMeV * 1000.;
            // A zero-energy touch is not a detectable site. Use the
            // stored first position/time, even if the first step deposited zero.
            if (depositedMeV > 0.) reconstructed.activeSites.push_back({x, y, z, firstTimeNs, low, high});

            // ------------------------------------------------------------
            // 5. Apply the 20 mm fiducial cut
            // ------------------------------------------------------------
            if (v == 0) {
                const auto& center = gasCenters[volumeNumber];
                fiducial = std::abs(x - center[0]) <= gasSize[0] / 2. - 20. &&
                           std::abs(y - center[1]) <= gasSize[1] / 2. - 20. &&
                           std::abs(z - center[2]) <= gasSize[2] / 2. - 20.;
            }
        }
        require(std::isfinite(energy), "Nonfinite summed group energy");
        eventGroups.push_back(std::move(reconstructed));
    }
    // 5b. Apply the coincidence cut after collecting all ER groups of an event.
    fillEvent(eventGroups, result, parameters); // Flush the final event, including EOF.
    require(nextVolume == volumeEntries, "Unconsumed/orphan GroupVolumes rows");
    for (int cut = 0; cut < selectionCount; ++cut) {
        result.raw[cut]->ResetStats();
        result.raw[cut]->SetEntries(result.counts[cut][0]);
    }
}

// Report identity: everything the shared report needs besides the contributions.
struct ReportIdentity {
    fs::path campaignPath, outputPath;
    std::string layout, fingerprint, coverage, title, caption, scaleConvention;
    std::array<std::string, selectionCount> figureTitles;
    std::string scenarioId, model; // Empty scenario: no radioassay normalization scenario (external).
    std::string matrixId; // Differs from scenarioId only in v5, where a scenario file adds activities.
    std::string scenarioText; // Exact v5 scenario file, copied into the output; empty otherwise.
    std::string copperAssumption; // v5 matrix provenance, stated in the summary; empty otherwise.
    std::vector<std::string> provenanceFiles;
};

// Sum categories, write ROOT/text/figures, publish atomically.
int writeReport(const ReportIdentity& report, const std::vector<Contribution>& results,
                const TopologyParameters& parameters, const std::string& topologyCaptionText) {
    std::ostringstream topologyCaption;
    topologyCaption << topologyCaptionText;
    const fs::path& campaignPath = report.campaignPath;
    const fs::path& outputPath = report.outputPath;
    const std::string& layout = report.layout;
    const std::string& coverage = report.coverage;
    const std::string& scenarioId = report.scenarioId;
    const std::string& model = report.model;
    // ------------------------------------------------------------
    // 7. Sum categories and produce the final spectra
    // ------------------------------------------------------------
    std::array<std::vector<std::unique_ptr<TH1D>>, selectionCount> categoryHistograms;
    for (auto& histograms : categoryHistograms) histograms.resize(categories.size());
    std::array<std::vector<std::array<double, bins + 2>>, selectionCount> variances;
    for (auto& values : variances) values.resize(categories.size());
    for (int cut = 0; cut < selectionCount; ++cut)
        for (int c = 0; c < static_cast<int>(categories.size()); ++c) categoryHistograms[cut][c] = histogram(categories[c]);
    for (const auto& result : results) {
        const int category = std::find(categories.begin(), categories.end(), result.category) - categories.begin();
        for (int cut = 0; cut < selectionCount; ++cut)
            for (int bin = 0; bin <= bins + 1; ++bin) {
                const double count = result.raw[cut]->GetBinContent(bin);
                // Each contribution has its OWN activity/quantity/denominator.
                // Normalize before addition; a category cannot use one common scale.
                categoryHistograms[cut][category]->AddBinContent(bin, count * result.scale);
                variances[cut][category][bin] += count * result.scale * result.scale;
            }
    }

    // Only publish a directory after every input and every output has succeeded.
    // A failure during output leaves an explicitly named .partial directory.
    const fs::path staged = outputPath.string() + ".partial";
    fs::create_directories(outputPath.parent_path());
    require(fs::create_directory(staged), "Staging directory already exists: " + staged.string());
    TFile output((staged / "analysis.root").c_str(), "CREATE");
    require(!output.IsZombie(), "Cannot create analysis.root");
    std::ofstream summary(staged / "summary.txt");
    require(bool(summary), "Cannot create summary.txt");
    summary << std::setprecision(17) << "Campaign: " << campaignPath << "\nLayout: " << layout
            << "\nFingerprint: " << report.fingerprint << "\nCoverage: " << coverage << "\n"
            << report.scaleConvention << "\n"
            << "Windows: all; E>10; 10<E<=400; E<0; 0<=E<2000; E>=2000 (keV)\n"
            << "Errors: Poisson group counts; no assay/geometry uncertainty.\n"
            << "Trusted completed campaign: no artifact hashing or track relationship validation.\n\n";
    summary << "Grouping: one group per electron (one-group-per-electron-v3), not the rule of the thesis.\n"
            << "Topology: " << topologyCaption.str()
            << "; idealized prompt spatial multi-site / Compton-like topology, ER partners only.\n"
            << "Site: gas volume with total deposit > 0; a group may have several.\n"
            << "Distance: from the start of the other group to the box around the whole track.\n\n";
    auto* provenance = output.mkdir("provenance");
    provenance->cd();
    TNamed("CampaignPath", campaignPath.c_str()).Write();
    TNamed("Layout", layout.c_str()).Write();
    TNamed("CampaignFingerprint", report.fingerprint.c_str()).Write();
    if (!scenarioId.empty()) TNamed("NormalizationScenario", scenarioId.c_str()).Write();
    TNamed("DetectorModel", model.c_str()).Write();
    if (!scenarioId.empty()) {
        const std::string normalizationScenario = "{\"schema_version\":1,\"scenario_id\":\"" + scenarioId +
            "\",\"detector_model\":\"" + model + "\",\"simulation_matrix_id\":\"" + report.matrixId + "\",\"interpretation\":\"" +
            (report.scenarioText.empty() ? "simulation-matrix-activities-on-matching-transport"
                                         : "simulation-matrix-plus-scenario-activities-on-matching-transport") + "\"}\n";
        TObjString(normalizationScenario.c_str()).Write("normalization-scenario.json");
        std::ofstream scenarioFile(staged / "normalization-scenario.json");
        scenarioFile << normalizationScenario;
        scenarioFile.close();
        require(bool(scenarioFile), "Normalization scenario write failure");
        summary << "Normalization scenario: " << scenarioId << "\n";
        if (!report.scenarioText.empty()) {
            TObjString(report.scenarioText.c_str()).Write("scenario.json");
            std::ofstream copy(staged / "scenario.json");
            copy << report.scenarioText;
            copy.close();
            require(bool(copy), "Scenario copy failure");
            summary << "Source matrix: " << report.matrixId << "; scenario file copied to scenario.json\n"
                    << report.copperAssumption << "\n";
        }
    }
    summary << "Detector model: " << model << "\n\n";
    TNamed("ROOTVersion", gROOT->GetVersion()).Write();
    TParameter<double>("CoincidenceWindow_ns", parameters.coincidenceNs).Write();
    TParameter<double>("MultisiteDistance_mm", parameters.distanceMm).Write();
    TNamed("TopologyConvention", (topologyCaption.str() +
        "; same-event other ER groups only; active volume deposit > 0; from the start of the partner to the box of the candidate; "
        "idealized feasibility cut, no truth-process veto").c_str()).Write();
    TNamed("HistogramConvention", "900 bins [0,2000); category regular bins counts/keV/year; flows counts/year").Write();
    for (const auto& name : report.provenanceFiles)
        TObjString(readText(campaignPath / name).c_str()).Write(name.c_str());
    output.cd();

    // Small TTrees preserve exact integer counts independently of binning and
    // weighted rates. The strings below are output object branches owned by us.
    TTree exact("ExactEnergyWindows", "Unbinned contribution counts and annual rates");
    exact.SetDirectory(nullptr);
    std::string id, category, window;
    int cut = 0, generated = 0;
    Long64_t count = 0, processed = 0;
    double rate = 0., variance = 0., scale = 0., activity = 0., quantity = 0.;
    std::string unit, path;
    exact.Branch("Contribution", &id); exact.Branch("Category", &category);
    exact.Branch("Window", &window); exact.Branch("Fiducial", &cut);
    exact.Branch("Count", &count); exact.Branch("RatePerYear", &rate);
    exact.Branch("VariancePerYear2", &variance);
    std::string selection;
    TTree selectionWindows("SelectionEnergyWindows", "All nested selections, exact unbinned windows");
    selectionWindows.SetDirectory(nullptr);
    selectionWindows.Branch("Contribution", &id); selectionWindows.Branch("Category", &category);
    selectionWindows.Branch("Selection", &selection); selectionWindows.Branch("Window", &window);
    selectionWindows.Branch("Count", &count); selectionWindows.Branch("RatePerYear", &rate);
    selectionWindows.Branch("VariancePerYear2", &variance);
    TTree normalization("Normalization", "Measured denominators and contribution scales");
    normalization.SetDirectory(nullptr);
    normalization.Branch("Contribution", &id); normalization.Branch("Category", &category);
    normalization.Branch("Activity", &activity); normalization.Branch("ActivityUnit", &unit);
    normalization.Branch("Quantity", &quantity); normalization.Branch("GeneratedPrimaries", &generated);
    normalization.Branch("Scale", &scale); normalization.Branch("ProcessedGroups", &processed);
    normalization.Branch("InputPath", &path);
    auto* contributionsDirectory = output.mkdir("contributions");
    std::array<std::array<Long64_t, 6>, selectionCount> totalCounts{};
    std::array<std::array<double, 6>, selectionCount> totalRates{}, totalVariances{};
    for (const auto& result : results) {
        id = result.id; category = result.category; activity = result.activity; unit = result.unit;
        quantity = result.quantity; generated = result.generated; scale = result.scale;
        processed = result.processed; path = result.path;
        normalization.Fill();
        summary << id << " [" << category << "]\n  file=" << path << "\n  activity=" << activity << ' ' << unit
                << " quantity=" << quantity << " generated=" << generated << " scale=" << scale
                << " processed_groups=" << processed << '\n';
        auto* directory = contributionsDirectory->mkdir(id.c_str());
        directory->cd();
        for (cut = 0; cut < selectionCount; ++cut) {
            // Raw histograms make exact equivalence inspectable without dividing
            // normalized floating-point results back by a scale.
            result.raw[cut]->Write((std::string("raw_") + selections[cut]).c_str());
            for (int w = 0; w < 6; ++w) {
                window = windows[w]; count = result.counts[cut][w];
                rate = count * scale; variance = count * scale * scale;
                if (cut < 2) exact.Fill(); // Preserve the historical two-selection contract.
                selection = selections[cut];
                selectionWindows.Fill();
                totalCounts[cut][w] += count;
                totalRates[cut][w] += rate;
                totalVariances[cut][w] += variance;
                summary << "  " << selections[cut] << ' ' << window << ": count=" << count
                        << " rate/year=" << rate << '\n';
            }
        }
    }
    output.cd(); exact.Write(); selectionWindows.Write(); normalization.Write();
    summary << "\nExact totals (sum individually normalized contributions):\n";
    for (cut = 0; cut < selectionCount; ++cut)
        for (int w = 0; w < 6; ++w)
            summary << selections[cut] << ' ' << windows[w] << ": count=" << totalCounts[cut][w]
                    << " rate/year=" << totalRates[cut][w] << " variance/year^2=" << totalVariances[cut][w] << '\n';

    const std::array<const char*, 11> colors = {
        "#0072B2", "#999999", "#56B4E9", "#E69F00", "#CC79A7", "#D55E00", "#009E73", "#332288", "#882255",
        "#F0E442", "#117733"};
    std::array<std::unique_ptr<TH1D>,selectionCount> totalSpectra;
    for (cut = 0; cut < selectionCount; ++cut) {
        auto* directory = output.mkdir(selections[cut]);
        auto* categoryDirectory = directory->mkdir("categories");
        auto total = histogram("total");
        double minimumPositive = std::numeric_limits<double>::infinity();
        for (int c = 0; c < static_cast<int>(categories.size()); ++c) {
            auto& h = *categoryHistograms[cut][c];
            for (int bin = 0; bin <= bins + 1; ++bin) {
                // Sum in counts/bin/year FIRST, then divide regular bins by the
                // canonical width. Flow bins stay counts/year, as in common.
                const double width = bin >= 1 && bin <= bins ? binWidth : 1.;
                h.SetBinContent(bin, h.GetBinContent(bin) / width);
                h.SetBinError(bin, std::sqrt(variances[cut][c][bin]) / width);
                if (bin >= 1 && bin <= bins && h.GetBinContent(bin) > 0.)
                    minimumPositive = std::min(minimumPositive, h.GetBinContent(bin));
            }
            h.ResetStats();
            h.SetFillColor(TColor::GetColor(colors[c]));
            h.SetLineColor(h.GetFillColor());
            h.GetXaxis()->SetTitle("Deposited energy [keV]");
            h.GetYaxis()->SetTitle("counts / keV / year");
            categoryDirectory->cd(); h.Write();
            total->Add(&h); // Total uses exactly the category spectra drawn below.
        }
        directory->cd(); total->Write();
        const std::array<const char*, selectionCount> figures = {
            "figure7.5", "figure7.6", "figure_multisite_veto"};
        const char* figure = figures[cut];
        const char* title = report.figureTitles[cut].c_str();
        TCanvas canvas(figure, title, 1200, 750);
        canvas.SetLeftMargin(.12); canvas.SetRightMargin(.04); canvas.SetBottomMargin(.12); canvas.SetTopMargin(.14);
        if (cut >= 2) canvas.SetTopMargin(.19); // Space for the added topology caption.
        THStack stack("categories", title);
        const double top = cut < 2 ? .84 : .79; // Below the upper edge of the frame.
        TLegend legend(.72, top - .27, .95, top);
        legend.SetBorderSize(0); legend.SetFillStyle(0); legend.SetTextSize(.028);
        addRankedCategories(stack, legend, categoryHistograms[cut], 0., maximumEnergy);
        const bool nonempty = std::isfinite(minimumPositive);
        canvas.SetLogy(nonempty);
        stack.SetMinimum(nonempty ? minimumPositive * .25 : 0.);
        stack.SetMaximum(nonempty ? total->GetMaximum() * 20. : 1.);
        stack.Draw("HIST");
        stack.GetXaxis()->SetTitle("Deposited energy [keV]");
        stack.GetYaxis()->SetTitle("counts / keV / year");
        stack.GetXaxis()->SetLimits(0., maximumEnergy);
        legend.Draw();
        TPaveText caption(.12, cut < 2 ? .875 : .835, .96, cut < 2 ? .925 : .875, "NDC");
        caption.SetFillStyle(0); caption.SetBorderSize(0); caption.SetTextFont(42); caption.SetTextSize(.022);
        caption.AddText(report.caption.c_str());
        caption.Draw();
        TPaveText topologyNote(.12, .885, .96, .925, "NDC");
        if (cut >= 2) {
            topologyNote.SetFillStyle(0); topologyNote.SetBorderSize(0);
            topologyNote.SetTextFont(42); topologyNote.SetTextSize(.020);
            topologyNote.AddText((topologyCaption.str() + " | idealized prompt coincidence").c_str());
            topologyNote.Draw();
        }
        for (const char* extension : {"png", "pdf"}) {
            const auto file = staged / (std::string(figure) + "." + extension);
            canvas.SaveAs(file.c_str());
            require(fs::exists(file) && fs::file_size(file) > 0, "Figure export failed: " + file.string());
        }
        // BEGIN additional stack figures (presentation only)
        const std::string shortName=cut==2 ? "final" : selections[cut];
        exportRangeStack(staged / "figures/stacks" / (shortName+"_0_100keV"),
                         categoryHistograms[cut],title,0.,100.);
        exportRangeStack(staged / "figures/stacks" / (shortName+"_100_2000keV"),
                         categoryHistograms[cut],title,100.,2000.);
        // END additional stack figures
        totalSpectra[cut]=std::move(total);
    }
    // BEGIN additional overlay figures (presentation only)
    exportOverlay(staged / "figures/overlays/no_cut_vs_final",*totalSpectra[0],*totalSpectra[2],"No cut",report.title);
    exportOverlay(staged / "figures/overlays/fiducial_vs_final",*totalSpectra[1],*totalSpectra[2],"20 mm fiducial",report.title);
    // END additional overlay figures
    writeCutflow(staged / "cutflow.md", results, parameters);
    output.Close();
    require(!output.TestBit(TFile::kWriteError), "ROOT output write failure");
    summary << "\nOutputs: analysis.root, figure7.5.png, figure7.5.pdf, figure7.6.png, figure7.6.pdf, figure_multisite_veto.png/pdf, figures/stacks/* (6 PNG/PDF pairs), figures/overlays/* (2 PNG/PDF pairs), summary.txt, cutflow.md\nCOMPLETE\n";
    summary.close();
    require(bool(summary), "Summary write failure");
    require(!fs::exists(outputPath), "Output appeared during analysis; refusing overwrite");
    fs::rename(staged, outputPath);
    std::cout << "Complete: " << outputPath << std::endl;
    return 0;
}

// External campaign, or a join of external campaigns made by external/merge/merge.py.
// Each independent run (ROOT file) is one contribution, so groups and topology cuts never
// mix events of two runs. One category from the primary particle. Every run uses the same
// scale: incident_rate_s * 31536000 / generated primaries summed over all runs.
int analyzeExternal(const fs::path& campaignPath, const fs::path& outputPath, const JSONNode& campaign,
                    const TopologyParameters& parameters, const std::string& topologyCaption) {
    const bool joined = campaign.has_child("external_join_version");
    require(!joined || (integer(campaign["external_join_version"]) == 1 && campaign["status"].val() == "complete"),
            "Expected a completed external join");
    std::vector<std::pair<fs::path, std::unique_ptr<JSONTree>>> runs; // Campaign directory, its campaign.json.
    if (joined) {
        for (const auto& member : campaign["members"].children()) {
            const fs::path path = fs::canonical(member["path"].val());
            runs.emplace_back(path, readJson(path / "campaign.json"));
            require(jsonText(runs.back().second->rootnode()) == jsonText(member["campaign"]),
                    "Join member changed since the join was made: " + path.string());
        }
        require(runs.size() >= 2, "A join needs at least two campaigns");
    } else runs.emplace_back(campaignPath, readJson(campaignPath / "campaign.json"));

    const auto& first = runs.front().second->rootnode();
    const auto& firstConfig = first["identity"]["config"];
    const std::string layout = firstConfig["layout"].val(), particle = firstConfig["particle"].val();
    const std::string shield = firstConfig["shield"].val();
    // Campaigns written before the model field existed were always built as v2.
    const std::string model = firstConfig.has_child("model") ? firstConfig["model"].val() : "cygno-300elj-v2";
    const double incident = number(first["incident_rate_s"]);
    require(model == "cygno-optics-v5" || model == "cygno-copper-cathode-v4" || model == "cygno-acrylic-v3" || model == "cygno-300elj-v2",
            "Unknown detector model");
    require(particle == "gamma" || particle == "neutron", "Unknown external primary");
    require(shield == "none" || shield == "copper20" || shield == "water-tank", "Unknown shield");
    require(incident > 0., "Invalid incident rate");
    const auto geometryDocument = readJson(runs.front().first / "geometry.json");
    const auto& geometry = geometryDocument->rootnode();
    std::array<double, 3> gasSize{};
    require(geometry["gas_size_mm"].num_children() == 3, "Invalid gas dimensions");
    for (int axis = 0; axis < 3; ++axis) {
        gasSize[axis] = number(geometry["gas_size_mm"].child(axis));
        require(gasSize[axis] > 40., "Gas dimensions must exceed the two 20 mm insets");
    }
    const auto& centers = geometry["gas_centers_mm"];
    require(centers.is_map() && centers.num_children() > 0, "Missing gas centers");
    std::vector<std::array<double, 3>> gasCenters(centers.num_children());
    for (size_t volume = 0; volume < gasCenters.size(); ++volume) {
        const auto& center = centers[std::to_string(volume)];
        require(center.num_children() == 3, "Invalid gas center");
        for (int axis = 0; axis < 3; ++axis) gasCenters[volume][axis] = number(center.child(axis));
    }

    categories = {"External " + particle};
    std::vector<Contribution> results;
    Long64_t generated = 0;
    for (size_t i = 0; i < runs.size(); ++i) {
        const auto& directory = runs[i].first;
        const auto& c = runs[i].second->rootnode();
        const auto& identity = c["identity"];
        const auto& config = identity["config"];
        const auto& environment = identity["environment"];
        require(integer(c["external_campaign_version"]) == 1 && c["status"].val() == "complete",
                "Expected a completed external campaign: " + directory.string());
        require(jsonText(readJson(directory / "config.json")->rootnode()) == jsonText(config), "Config snapshot mismatch");
        require(config["layout"].val() == layout && config["particle"].val() == particle && config["shield"].val() == shield &&
                (config.has_child("model") ? config["model"].val() : "cygno-300elj-v2") == model &&
                number(c["incident_rate_s"]) == incident, "Join members disagree on layout/model/particle/shield/flux");
        const std::string outputFormat = config["output_mode"].val();
        require(outputFormat == "compact" || outputFormat == "both",
                "Native analysis reads compact groups: output_mode must be compact or both");
        const auto runGeometry = readJson(directory / "geometry.json");
        const auto& g = runGeometry->rootnode();
        require(g["geometry_hash"].val() == environment["geometry_hash"].val() && g["source_hash"].val() == environment["source_hash"].val() &&
                g["layout"].val() == layout && g["model"].val() == model && jsonText(g["gas_size_mm"]) == jsonText(geometry["gas_size_mm"]) &&
                jsonText(g["gas_centers_mm"]) == jsonText(centers), "Geometry snapshot mismatch");
        const auto attempt = inside(directory, c["attempt"].val());
        require(jsonText(readJson(attempt / "manifest.json")->rootnode()) == jsonText(c), "Attempt/campaign manifest mismatch");
        const auto dataPath = inside(attempt, c["data_path"].val());
        // The incident rate is the flux on the source sphere; recompute it from the recorded radius.
        const double radius = number(identity["source_radius_mm"]) / 10.;
        const auto convention = config["flux_convention"].val();
        require(convention == "scalar" || convention == "inward_current", "Ambiguous flux convention");
        const double expected = number(config["flux_cm2_s"]) * (4 * std::acos(-1.) * (radius * radius)) / (convention == "scalar" ? 4. : 1.);
        require(std::abs(incident - expected) < 1e-12 * expected, "Flux normalization mismatch");

        Contribution result;
        result.id = config["id"].val() + (joined ? "_m" + std::to_string(i + 1) : "");
        result.component = "hall " + particle + ", shield " + shield;
        result.category = categories.front();
        result.unit = "incident primaries/s";
        result.activity = incident;
        result.quantity = 1.;
        result.path = joined ? dataPath.string() : dataPath.lexically_relative(campaignPath).string();
        std::cout << "[" << i + 1 << "/" << runs.size() << "] " << result.id << ": " << result.path << std::endl;
        {
            TFile input(dataPath.c_str(), "READ");
            require(!input.IsZombie() && !input.TestBit(TFile::kRecovered), "Cannot open intact ROOT file: " + result.path);
            auto& format = tree(input, "OutputMetadata", true);
            require(stringField(format, "CompactProcessingVersion") != "external-track-volumes-v1",
                    "this external campaign uses the retired per-track grouping (external-track-volumes-v1); "
                    "run a fresh external campaign with the current build");
            auto& simulation = tree(input, "SimulationMetadata", true);
            double sourceRadius = 0.;
            branch(simulation, "SourceRadius_mm", "Double_t", &sourceRadius);
            require(stringField(simulation, "Mode") == "external" && stringField(simulation, "Shielding") == shield &&
                    stringField(simulation, "PhysicsList") == "QGSP_BIC_HP_EMZ" &&
                    stringField(simulation, "SourceHash") == environment["source_hash"].val() &&
                    stringField(simulation, "ExternalGeometryHash") == identity["external_geometry_hash"].val() &&
                    sourceRadius == number(identity["source_radius_mm"]) && sourceRadius > 0.,
                    "External transport metadata mismatch: " + result.id);
        }
        processFile(dataPath, {layout, environment["geometry_hash"].val(), model, "environmental-surface-v1", outputFormat},
                    result, gasCenters, gasSize, parameters, [&](const std::array<int, 5>& actual) {
            for (size_t k = 0; k < actual.size(); ++k)
                require(actual[k] == integer(c["accounting"][accountingNames[k]]), "ROOT/manifest accounting mismatch");
            require(actual[1] == integer(config["primaries"]), "Invalid/incomplete generated-primary accounting");
        });
        generated += result.generated;
        std::cout << "  groups=" << result.processed << ", ER=" << result.counts[0][0]
                  << ", fiducial=" << result.counts[1][0] << ", generated=" << result.generated << std::endl;
        results.push_back(std::move(result));
    }
    require(!joined || number(campaign["generated_primaries"]) == static_cast<double>(generated),
            "Join primary total disagrees with its members");
    // Pooled primaries; identical to external/analysis/analyze.py.
    const double scale = incident * 31536000 / static_cast<double>(generated);
    require(std::isfinite(scale), "Nonfinite normalization scale");
    for (auto& result : results) result.scale = scale;

    const std::string title = "External " + particle + ", shield " + shield;
    const std::string coverage = std::to_string(runs.size()) + "/" + std::to_string(runs.size());
    std::ostringstream scaleText;
    scaleText << std::setprecision(17) << "Scale = incident_rate_s * 31536000 / generated primaries summed over runs = "
              << incident << " * 31536000 / " << generated << " = " << scale << " per group per year";
    std::vector<std::string> provenance = {"campaign.json"};
    if (!joined) provenance.insert(provenance.end(), {"config.json", "geometry.json", "quantities.tsv"});
    return writeReport({campaignPath, outputPath, layout, campaign["fingerprint"].val(), coverage, title,
                        layout + " | external " + particle + " | shield " + shield + " | " + std::to_string(runs.size()) +
                            " run(s), " + std::to_string(generated) + " primaries | physics unvalidated",
                        scaleText.str(),
                        {title + ": no fiducial cut", title + ": 20 mm fiducial cut",
                         title + ": 20 mm fiducial + prompt multi-site veto"},
                        "", model, "", "", "", provenance},
                       results, parameters, topologyCaption);
}

int main(int argc, char** argv) try {
    require(argc >= 3 && argc % 2 == 1,
            "Usage: AnalyzeCompactCampaign CAMPAIGN_DIR NEW_OUTPUT_DIR [--coincidence-ns VALUE] [--scenario FILE]... "
            "(default 1 ns; scenarios are required for internal cygno-optics-v5 campaigns only)");
    TopologyParameters parameters;
    std::vector<std::string> scenarioPaths;
    bool windowGiven = false;
    for (int i = 3; i < argc; i += 2) {
        const std::string option = argv[i];
        if (option == "--scenario") { scenarioPaths.push_back(argv[i + 1]); continue; }
        require(option == "--coincidence-ns" && !windowGiven, "Unknown or repeated analysis option");
        windowGiven = true;
        size_t used = 0;
        parameters.coincidenceNs = std::stod(argv[i + 1], &used);
        require(used == std::strlen(argv[i + 1]) && std::isfinite(parameters.coincidenceNs) &&
                parameters.coincidenceNs > 0., "--coincidence-ns must be positive and finite");
    }
    std::ostringstream topologyCaption;
    topologyCaption << std::setprecision(17) << "dt <= " << parameters.coincidenceNs
                    << " ns, separation > " << parameters.distanceMm << " mm";
    gROOT->SetBatch(true); // Save plots without opening a graphical desktop window.
    gStyle->SetOptStat(0);

    // ------------------------------------------------------------
    // 1. Read the campaign
    // ------------------------------------------------------------
    const fs::path campaignPath = fs::canonical(argv[1]);
    const fs::path outputPath = fs::weakly_canonical(fs::absolute(argv[2]));
    require(fs::is_directory(campaignPath), "Input must be an unpacked campaign directory");
    require(!fs::exists(outputPath) && !within(outputPath, campaignPath),
            "Output must be a NEW directory outside the simulation campaign");
    const auto campaignDocument = readJson(campaignPath / "campaign.json");
    if (campaignDocument->rootnode().has_child("external_campaign_version") ||
        campaignDocument->rootnode().has_child("external_join_version")) {
        require(scenarioPaths.empty(), "--scenario applies only to internal cygno-optics-v5 campaigns");
        return analyzeExternal(campaignPath, outputPath, campaignDocument->rootnode(), parameters, topologyCaption.str());
    }
    const auto configDocument = readJson(campaignPath / "config.json");
    const auto matrixDocument = readJson(campaignPath / "matrix.json");
    const auto geometryDocument = readJson(campaignPath / "geometry.json");
    const JSONNode& campaign = campaignDocument->rootnode();
    const JSONNode& config = configDocument->rootnode();
    const JSONNode& matrix = matrixDocument->rootnode();
    const JSONNode& geometry = geometryDocument->rootnode();
    const auto& environment = campaign["identity"]["effective_environment"];
    require(integer(campaign["schema_version"]) == 3 && campaign["stage"].val() == "simulation" &&
            campaign["status"].val() == "complete" ,
            "Expected a completed schema-3, source-matrix simulation campaign");
    require(integer(config["output_schema_version"]) != 1,
            "This campaign has the old grouping of the thesis (docs/ANALYSIS.md): analyse it with commit dfa2d6f, or simulate it again");
    require(config["output_mode"].val() == "compact" && integer(config["output_schema_version"]) == 2,
            "This analysis requires output_mode=compact, schema 2");
    require(jsonText(config) == jsonText(campaign["identity"]["config"]) &&
            jsonText(matrix) == jsonText(campaign["identity"]["matrix"]), "Campaign snapshot disagreement");
    const std::string layout = config["layout"].val();
    const std::string model = config["model"].val();
    const std::string policy = config["source_policy"].val();
    const std::string geometryHash = environment["geometry_hash"].val();
    const bool v4 = model == "cygno-copper-cathode-v4";
    const bool v5 = model == "cygno-optics-v5";
    const bool copperCathode = v4 || v5;
    const bool acrylic = copperCathode || model == "cygno-acrylic-v3";
    require((model == "cygno-300elj-v2" || acrylic) && policy == "uniform-volume-v1", "Unsupported model/source policy");
    require(geometry["model"].val() == model && geometry["source_policy"].val() == policy &&
            geometry["layout"].val() == layout && geometry["geometry_hash"].val() == geometryHash &&
            geometry["source_hash"].val() == environment["source_hash"].val(), "Geometry snapshot mismatch");
    const bool gasBkg = config.has_child("gas_bkg") && config["gas_bkg"].val() == "yes";
    require(!config.has_child("gas_bkg") || config["gas_bkg"].val() == "yes" || config["gas_bkg"].val() == "no",
            "Invalid gas flag");
    require(!gasBkg || copperCathode, "Gas backgrounds require v4 or v5");
    require(scenarioPaths.empty() != v5, v5
            ? "cygno-optics-v5 needs --scenario FILE (for example config/study/scenarios/measured.json)"
            : "--scenario applies only to internal cygno-optics-v5 campaigns");
    if (v5) { categories.push_back("Windows"); categories.push_back("Lens Barrels"); }
    if (gasBkg) { categories.push_back("Gas C14"); categories.push_back("Gas Rn222"); }
    const std::string matrixId = v5 ? (gasBkg ? "cygno-radioassay-v5-gas-v1" : "cygno-radioassay-v5") :
        gasBkg ? "cygno-radioassay-v4-gas-v1" : v4 ? "cygno-radioassay-v4" : acrylic ? "cygno-300elj-radioassay-v3" : "cygno-300elj-radioassay-v2";
    require(integer(matrix["schema_version"]) == 1 && matrix["matrix_id"].val() == matrixId &&
            integer(matrix["seconds_per_year"]) == 31536000 &&
            matrix["quantity_policy"].val() == "constructed-component-mass-kg-or-placement-count",
            "Unsupported matrix/year/quantity convention");
    const auto& rows = matrix["contributions"];
    std::map<std::string,std::vector<std::string>> sourceIsotopes{
        {"GEMsPolyimide",{"U238","Th232","K40"}}, {"GEMsCopper",{"U238","Th232","K40"}},
        {"CathodesPolyimide",{"U238","Th232","K40"}}, {"CathodesCopper",{"U238","Th232","K40"}},
        {"RingSupports",{"U238","Th232","K40"}}, {"RingStrips",{"U238","Th232"}},
        {"Vessel",{"U238","Th232"}}, {"Lens",{"U238","Th232","K40"}},
        {"Sensors",{"U238","Th232","K40"}}, {"Resistors",{"U238","Th232","K40"}}};
    if (acrylic) {
        sourceIsotopes["GEMsCopper"] = {"U238","Th232"};
        sourceIsotopes["CathodesCopper"] = {"U238","Th232"};
        const auto& reference = matrix["provenance"][v5 ? "v5_layers" : v4 ? "v4_layers" : "historical_layers"];
        require(reference["reference_matrix_id"].val() == "thesis-table7.1-v1" &&
                reference["reference_matrix_sha256"].val() ==
                    "de7eddc44076f0697d36a693894eb0d927da964770dc9762f684b34eb0a65836",
                "Missing Table 7.1 layer provenance");
    }
    if (copperCathode) {
        sourceIsotopes.erase("CathodesPolyimide");
        sourceIsotopes.erase("CathodesCopper");
        sourceIsotopes["Cathode"] = {"U238","Th232"};
        sourceIsotopes["GEMsPolyimide"] = {"U238","Th232"};
    }
    // Rows without an activity in the v5 matrix, with their constructed material.
    const std::map<std::string,std::string> scenarioMaterials = v5 ? std::map<std::string,std::string>{
        {"LensSilica","LensFusedSilica"}, {"LensPMMA","PMMA"}, {"LensPC","G4_POLYCARBONATE"}, {"Windows","PMMA"}}
        : std::map<std::string,std::string>{};
    if (v5) {
        sourceIsotopes.erase("Lens");
        for (const auto& [component,material] : scenarioMaterials) sourceIsotopes[component] = {"U238","Th232","K40"};
        sourceIsotopes["LensBarrel"] = {"U238","Th232"};
    }
    if (v4) {
        const auto& lens = matrix["provenance"]["lens"];
        require(lens["source"].val() == "nEXO-1805.11142v2-table6.1-Heraeus-quartz" &&
                number(lens["reference_mass_kg_per_piece"]) == 1.0 &&
                lens["mass_source"].val() == "Lens mass  measured from cygno team",
                "Missing physical-lens provenance");
    }
    if (gasBkg) sourceIsotopes["Gas"] = {"C14","Rn222"};
    require(matrix["provenance"].has_child("gas") == gasBkg, "Gas provenance/flag mismatch");
    std::set<std::string> expectedContributions;
    for (const auto& [component,isotopes] : sourceIsotopes)
        for (const auto& isotope : isotopes) expectedContributions.insert(component+"_"+isotope);
    const auto contributionCount=expectedContributions.size();
    const std::string coverage=std::to_string(contributionCount)+"/"+std::to_string(contributionCount);
    require(rows.is_seq() && rows.num_children() == contributionCount &&
            campaign["job_records"].num_children() == contributionCount && campaign["coverage"].val() == coverage,
            "Expected all canonical matrix contributions and job records");

    // A scenario supplies exactly the activities the matrix leaves open, never a fixed one.
    struct Scenario {
        std::string id, text;
        std::map<std::string, double> activities;
    };
    std::vector<Scenario> scenarios;
    std::string copperAssumption;
    if (v5) {
        copperAssumption = matrix["provenance"]["copper_assumption"].val();
        require(!copperAssumption.empty(), "v5 matrix lacks its copper assumption");
    } else scenarios.push_back({matrixId, "", {}});
    for (const auto& path : scenarioPaths) {
        Scenario item;
        item.text = readText(path);
        const auto document = readJson(path);
        const auto& scenario = document->rootnode();
        item.id = scenario["scenario_id"].val();
        require(integer(scenario["schema_version"]) == 1 && scenario["detector_model"].val() == model &&
                !item.id.empty() && item.id.find_first_not_of(
                "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-") == std::string::npos,
                "Invalid activity scenario identity: " + path);
        for (const auto& other : scenarios) require(other.id != item.id, "Scenario repeated: " + item.id);
        for (const auto& entry : scenario["activities"].children()) {
            const double activity = number(entry["activity_Bq_kg"]);
            require(activity > 0. && !entry["basis"].val().empty() && !entry["source"].val().empty(),
                    "Scenario activity needs a positive value, basis and source: " + entry.key());
            require(item.activities.emplace(entry.key(), activity).second, "Repeated scenario activity: " + entry.key());
        }
        std::set<std::string> open;
        for (const auto& row : rows.children()) if (!row.has_child("activity")) open.insert(row["id"].val());
        for (const auto& [id,activity] : item.activities)
            require(open.erase(id) == 1, "Scenario activity is not an open matrix row: " + id);
        require(open.empty(), "Scenario lacks an activity for " + (open.empty() ? "" : *open.begin()));
        scenarios.push_back(std::move(item));
    }

    // ------------------------------------------------------------
    // 2. Read constructed quantities and contribution information
    // ------------------------------------------------------------
    // This export comes from the actual constructed geometry. Read columns by
    // name; masses and resistor piece counts are never compiled into this code.
    std::map<std::string, std::array<double, 2>> quantities;
    std::map<std::string, std::string> quantityHeaders;
    std::map<std::string, size_t> columns;
    std::istringstream quantityInput(readText(campaignPath / "quantities.tsv"));
    std::string line;
    while (std::getline(quantityInput, line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (line.empty()) continue;
        if (line.rfind("# ", 0) == 0) {
            const auto colon = line.find(':');
            require(colon != std::string::npos, "Invalid quantity metadata");
            const auto start = line.find_first_not_of(" \t", colon + 1);
            require(start != std::string::npos && quantityHeaders.emplace(
                line.substr(2, colon - 2), line.substr(start)).second, "Invalid/duplicate quantity header");
            continue;
        }
        std::vector<std::string> fields;
        std::istringstream input(line);
        std::string field;
        while (std::getline(input, field, '\t')) fields.push_back(field);
        if (columns.empty()) {
            for (size_t i = 0; i < fields.size(); ++i)
                require(columns.emplace(fields[i], i).second, "Duplicate quantity column");
            continue;
        }
        require(fields.size() == columns.size(), "Malformed quantity row");
        const auto component = fields.at(columns.at("component"));
        if (acrylic && (component == "GEMsPolyimide" || component == "CathodesPolyimide"))
            require(fields.at(columns.at("geometry_material")) == "PMMA", "Acrylic core transport must be PMMA");
        require(sourceIsotopes.count(component), "Unknown constructed component");
        if (component == "Gas") {
            require(fields.at(columns.at("geometry_material")) == "CYGNO_gas" &&
                    std::abs(std::stod(fields.at(columns.at("density_g_cm3")))/.0015273872 - 1.) < 1e-12 &&
                    std::abs(std::stod(fields.at(columns.at("mass_kg")))/
                        (std::stod(fields.at(columns.at("volume_mm3")))*1e-6*.0015273872) - 1.) < 1e-12,
                    "Gas mixture/material mismatch");
        }
        if (copperCathode && (component == "Cathode" || component == "Vessel" || component == "LensBarrel"))
            require(fields.at(columns.at("geometry_material")) == "G4_Cu", component + " must be copper");
        if (scenarioMaterials.count(component))
            require(fields.at(columns.at("geometry_material")) == scenarioMaterials.at(component), "Wrong optics material: " + component);
        size_t usedMass = 0, usedPieces = 0;
        const auto& massText = fields.at(columns.at("mass_kg"));
        const auto& piecesText = fields.at(columns.at("pieces"));
        const double mass = std::stod(massText, &usedMass);
        const double pieces = std::stod(piecesText, &usedPieces);
        require(usedMass == massText.size() && usedPieces == piecesText.size() &&
                std::isfinite(mass) && mass > 0. && std::isfinite(pieces) && pieces > 0. &&
                pieces == std::floor(pieces), "Invalid constructed quantities: " + component);
        require(quantities.emplace(component, std::array<double, 2>{mass, pieces}).second,
                "Duplicate constructed component");
        const auto& saved = campaign["quantities"][component];
        require(mass == number(saved["mass_kg"]) && pieces == number(saved["pieces"]) &&
                fields.at(columns.at("geometry_material")) == saved["geometry_material"].val(),
                "Constructed quantities disagree with campaign: " + component);
    }
    require(quantityHeaders.at("layout") == layout && quantityHeaders.at("detector-model") == model &&
            quantityHeaders.at("source-policy") == policy && quantityHeaders.at("geometry-hash") == geometryHash &&
            quantityHeaders.at("compiled-source-hash") == environment["source_hash"].val() &&
            !quantityHeaders.at("provenance").empty() && quantities.size() == campaign["quantities"].num_children() && quantities.size() == sourceIsotopes.size(),
            "Quantity export identity mismatch");

    // geometry.json is the runner's export of common/DetectorGeometry.hh.
    // Use its gas sizes and centers directly, without a second coordinate table
    // or a dependency on today's local geometry header/build/Geant4 installation.
    std::array<double, 3> gasSize{};
    require(geometry["gas_size_mm"].num_children() == 3, "Invalid gas dimensions");
    for (int axis = 0; axis < 3; ++axis) {
        gasSize[axis] = number(geometry["gas_size_mm"].child(axis));
        require(gasSize[axis] > 40., "Gas dimensions must exceed the two 20 mm insets");
    }
    const auto& centers = geometry["gas_centers_mm"];
    require(centers.is_map() && centers.num_children() > 0, "Missing gas centers");
    std::vector<std::array<double, 3>> gasCenters(centers.num_children());
    for (size_t volume = 0; volume < gasCenters.size(); ++volume) {
        const auto& center = centers[std::to_string(volume)];
        require(center.num_children() == 3, "Invalid gas center");
        for (int axis = 0; axis < 3; ++axis) gasCenters[volume][axis] = number(center.child(axis));
    }

    if (gasBkg) require(quantities.at("Gas")[1] == gasCenters.size(), "Gas placement count mismatch");

    // The only persistent analysis data are source-matrix sets of three 902-bin histograms and
    // their exact counters. ROOT streams the large event trees through its cache.
    std::vector<Contribution> results;
    std::set<std::string> contributionIds, categoryNames;
    std::map<std::string, std::string> componentCategories, componentUnits;

    // ------------------------------------------------------------
    // 3. Loop over the source-matrix compact ROOT files
    // ------------------------------------------------------------
    for (const auto& row : rows.children()) {
        Contribution result;
        result.id = row["id"].val();
        require(expectedContributions.erase(result.id)==1 && result.id == row["component"].val()+"_"+
                row["chain_start"]["name"].val(), "Unexpected canonical source/isotope");
        const std::string component = row["component"].val();
        result.component = component;
        result.category = row["category"].val();
        result.unit = row["activity_unit"].val();
        require(!result.id.empty() && result.id.find_first_not_of(
            "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-") == std::string::npos &&
            contributionIds.insert(result.id).second, "Invalid/duplicate contribution ID");
        require(std::find(categories.begin(), categories.end(), result.category) != categories.end(),
                "Unknown reporting category: " + result.category);
        categoryNames.insert(result.category);
        if (componentCategories.count(component) && component != "Gas")
            require(componentCategories.at(component) == result.category && componentUnits.at(component) == result.unit,
                    "Inconsistent component category/unit");
        componentCategories[component] = result.category;
        componentUnits[component] = result.unit;
        require(result.unit == "Bq/kg" || result.unit == "Bq/piece", "Unsupported activity unit");
        const bool open = scenarioMaterials.count(component) > 0;
        require(row.has_child("activity") != open, "Unexpected fixed or missing matrix activity: " + result.id);
        if (open) require(row["activity_basis"].val() == "scenario", "Wrong scenario row basis: " + result.id);
        result.activity = open ? scenarios.front().activities.at(result.id) : number(row["activity"]);
        if (acrylic && (result.category == "GEMs" || result.category == "Cathodes" ||
                        (copperCathode && component == "Vessel") || component == "LensBarrel")) {
            const bool core = component == "GEMsPolyimide" || component == "CathodesPolyimide";
            const std::map<std::string,double> activities = core
                ? (copperCathode ? std::map<std::string,double>{{"U238",1.364e-5},{"Th232",4.466e-6}}
                      : std::map<std::string,double>{{"U238",.000296},{"Th232",5.69e-5},{"K40",7.12e-5}})
                : std::map<std::string,double>{{"U238",1.31e-7},{"Th232",3.4e-8}};
            require(result.unit == "Bq/kg" && result.activity == activities.at(row["chain_start"]["name"].val()) &&
                    row["assay_material"].val() == (core ? (copperCathode ? "SNOAcrylic" : "Acrylic") : "EFCu") &&
                    row["activity_basis"].val() == (core ? "upper-limit-used-as-value" : "table-value"),
                    "Changed layer activity/basis");
            if (copperCathode && core)
                require(row["provenance"].val() == "Leonard-0709.4524v2-table3-row38-SNO-acrylic",
                        "Changed SNO acrylic source");
        }
        if (copperCathode) {
            const bool perPiece = component == "Lens" || component == "Resistors";
            require(result.unit == (perPiece ? "Bq/piece" : "Bq/kg"), "Wrong v4/v5 activity unit");
            if (component == "Lens") {
                const std::map<std::string,double> activities{
                    {"U238",1.86e-5},{"Th232",9.338e-7},{"K40",1.6775e-5}};
                require(result.activity == activities.at(row["chain_start"]["name"].val()) &&
                        row["assay_material"].val() == "HeraeusQuartz" &&
                        row["activity_basis"].val() == "reference-physical-lens-per-piece" &&
                        row["provenance"].val() == "nEXO-1805.11142v2-table6.1-Heraeus-quartz",
                        "Changed physical-lens activity/basis");
            }
        }
        if (component == "Gas") {
            const auto isotope = row["chain_start"]["name"].val();
            const bool carbon = isotope == "C14";
            const double carbonFraction = (3574.736*.4)/(162.488*.6+3574.736*.4)*12.0107/(12.0107+4*18.998);
            const double carbonActivity = std::log(2.)/(5730.*31536000)*6.02214076e23*1000/12.0107*carbonFraction*.9893*1.94e-18;
            require(result.category == "Gas " + isotope && result.unit == "Bq/kg" &&
                    result.activity == (carbon ? carbonActivity : 1e-6) &&
                    integer(row["chain_start"]["Z"]) == (carbon ? 6 : 86) &&
                    integer(row["chain_start"]["A"]) == (carbon ? 14 : 222) &&
                    row["assay_material"].val() == "CYGNO_gas" &&
                    row["activity_basis"].val() == "optimistic-extrapolation" &&
                    row["full_chain"].val_bool() && row["equilibrium_daughters"].num_children() == 0 &&
                    row["chain_policy"].val() == (carbon ? "single-parent" : "short-chain-to-Pb210"),
                    "Changed gas activity/chain assumption");
            // writeJSON is available in ROOT 6.30; distinguish null from empty containers/strings.
            if (carbon) require(row.has_child("stop_before") && jsonText(row["stop_before"]) == "null",
                                "C14 must reach stable N14");
            else require(integer(row["stop_before"]["Z"]) == 82 && integer(row["stop_before"]["A"]) == 210 &&
                         row["stop_before"]["name"].val() == "Pb210", "Radon must stop before Pb210");
            const auto& provenance = matrix["provenance"]["gas"][isotope];
            require(number(provenance["activity_Bq_kg_mixture"]) == result.activity &&
                    provenance["doi"].val() == (carbon ? "10.1016/S0370-2693(97)01565-7" : "10.1103/zc1w-88p6"),
                    "Changed gas provenance");
        }
        result.quantity = quantities.at(component)[result.unit == "Bq/kg" ? 0 : 1];
        require(result.activity > 0., "Activity must be positive");
        const auto directory = inside(campaignPath, "jobs/" + result.id);
        const auto jobDocument = readJson(directory / "manifest.json");
        const JSONNode& job = jobDocument->rootnode();
        require(job["contribution"].val() == result.id && job["status"].val() == "complete" &&
                job["campaign_fingerprint"].val() == campaign["fingerprint"].val() &&
                jsonText(job) == jsonText(campaign["job_records"][result.id]), "Incomplete/mixed job: " + result.id);
        require(integer(job["schema_version"]) == 3 && job["output_mode"].val() == "compact" &&
                integer(job["output_schema_version"]) == 2 && integer(job["workers"]) == 1,
                "Invalid compact job contract: " + result.id);
        const auto attempt = inside(directory, job["attempt"].val());
        const auto attemptDocument = readJson(attempt / "manifest.json");
        require(jsonText(attemptDocument->rootnode()) == jsonText(job), "Active attempt manifest mismatch");
        // Never guess attempt-0001 or select the newest file by filename.
        const auto dataPath = inside(attempt, job["data_path"].val());
        result.path = dataPath.lexically_relative(campaignPath).string();
        std::cout << "[" << results.size() + 1 << "/" << contributionCount << "] " << result.id << ": " << result.path << std::endl;

        processFile(dataPath, {layout, geometryHash, model, policy, "compact"}, result, gasCenters, gasSize, parameters,
                    [&](const std::array<int, 5>& actual) {
            for (size_t i = 0; i < actual.size(); ++i)
                require(actual[i] == integer(job["accounting"][accountingNames[i]]), "ROOT/manifest accounting mismatch");
            require(actual[1] == integer(job["requested_primaries"]) && actual[1] == integer(config["primaries_per_job"]) &&
                    actual[2] == integer(job["generated_primaries"]), "Invalid/incomplete generated-primary accounting");
        });

        std::cout << "  groups=" << result.processed << ", ER=" << result.counts[0][0]
                  << ", fiducial=" << result.counts[1][0] << ", generated=" << result.generated << std::endl;
        results.push_back(std::move(result));
    }
    require(categoryNames.size() == categories.size(), "Missing reporting category");

    const auto writeScenarios = [&](const std::string& folder, const std::string& title, const std::string& sources) {
        for (const auto& scenario : scenarios) {
            // ------------------------------------------------------------
            // 6. Normalize each contribution
            // ------------------------------------------------------------
            // Left-to-right multiplication is identical to common/normalization.py.
            // The denominator is measured accounting, never an assumed run request.
            for (auto& result : results) {
                const auto open = scenario.activities.find(result.id);
                if (open != scenario.activities.end()) result.activity = open->second;
                result.scale = result.activity * result.quantity * 60 * 60 * 24 * 365 / result.generated;
                require(std::isfinite(result.scale), "Nonfinite normalization scale");
            }
            fs::path path = outputPath;
            if (scenarios.size() > 1) path /= scenario.id;
            if (!folder.empty()) path /= folder;
            writeReport({campaignPath, path, layout, campaign["fingerprint"].val(), sources, title,
                         layout + " | " + config["mode"].val() + " | " + sources + " contributions | physics unvalidated" +
                             (v5 ? " | scenario " + scenario.id : acrylic ? " | " + scenario.id : ""),
                         "Scale = activity * quantity * 60 * 60 * 24 * 365 / actual generated primaries",
                         {title + ": no fiducial cut", title + ": 20 mm fiducial cut",
                          title + ": 20 mm fiducial + prompt multi-site veto"},
                         scenario.id, model, matrixId, scenario.text, copperAssumption,
                         {"campaign.json", "config.json", "matrix.json", "geometry.json", "quantities.tsv"}},
                        results, parameters, topologyCaption.str());
        }
    };
    const std::string title = "Internal radioactivity";
    if (!gasBkg) {
        writeScenarios("", title, coverage);
        return 0;
    }
    // Every contribution is simulated on its own, so leaving the gas out of the sum
    // gives exactly the result of a campaign without gas.
    writeScenarios("with-gas", title + " with gas", coverage);
    const auto isGas = [](const Contribution& result) { return result.component == "Gas"; };
    results.erase(std::remove_if(results.begin(), results.end(), isGas), results.end());
    categories.resize(categories.size() - 2); // The two gas categories are the last ones.
    writeScenarios("without-gas", title + " without gas", std::to_string(results.size()) + "/" + std::to_string(contributionCount));
    return 0;
} catch (const std::exception& error) {
    std::cerr << "AnalyzeCompactCampaign: " << error.what() << '\n';
    return 1;
}
