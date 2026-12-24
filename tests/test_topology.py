"""Detector-topology semantics and full standalone C++ campaign parity.

Synthetic geometry/data only: these checks make no background-rate prediction.
ROOT integration is skipped only when root-config is unavailable.
"""
import copy
import math
import os
import re
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest
import numpy as np
import uproot
from analysis.common.model import Group, GroupVolume
from analysis.common.topology import SELECTIONS, selection_decisions
from analysis.common.spectra import accumulate, group_energy, histogram_bin, window_flags, WINDOWS
from analysis.common.reporting import CATEGORIES
from study import runtime as rt
from fixtures import campaign_fixture
from compact_fixtures import fixture, tables_from_groups


def geometry(layout):
    count = 150 if layout == 'legacy-25x3' else 154
    return dict(gas_size_mm=[100., 100., 100.],
                gas_centers_mm={str(i): [0., 0., 0.] for i in range(count)})


def group(event=0, x=0., time=0., energy=.02, particle='e-', extra=()):
    return Group(event, particle, 'unused', 'unused',
                 volumes={0: GroupVolume(energy, x, 0., 0., time), **dict(extra)})


def track(end):
    """Starts at the origin and reaches x=end."""
    return Group(0, 'e-', 'unused', 'unused', volumes={0: GroupVolume(.02, 0., 0., 0., 0., (0.,0.,0.), (float(end),0.,0.))})


def cases():
    """A--M plus zero-active, stored-first, partner-zero and Euclidean checks."""
    yes, veto, outside, not_er = (True,)*3, (True,True,False), (True,False,False), (False,)*3
    return [
        ('A', [group()], [yes]),
        ('B', [group(extra=[(1,GroupVolume(.01,20,0,0,0))])], [yes]),
        ('C', [group(extra=[(1,GroupVolume(0,20,0,0,0))])], [yes]),
        ('D', [group(),group(x=20)], [veto,veto]),
        ('E', [group(),group(x=9)], [yes,yes]),
        ('F', [group(),group(x=10)], [yes,yes]),
        ('G', [group(),group(x=20,time=math.nextafter(1,math.inf))], [yes,yes]),
        ('H', [group(),group(x=20,time=1)], [veto,veto]),
        ('I', [group(event=0),group(event=1,x=20)], [yes,yes]),
        ('J', [group(time=100),group(x=20,time=10000)], [yes,yes]),
        ('K', [group(),group(x=40)], [veto,outside]),
        ('L', [group(),group(extra=[(1,GroupVolume(.01,20,0,0,0))])], [veto,yes]),  # partner beside one site of a crossing group
        ('M', [group(),group(x=20,particle='alpha'),group(x=20,particle='gamma')],
         [yes,not_er,not_er]),
        ('zero_active', [group(energy=0),group(x=20)], [yes,yes]),
        ('crossing', [group(extra=[(1,GroupVolume(.01,20,0,0,0))]),group(x=-20)], [veto,veto]),
        # Prompt only with the second site, but separated from both.
        ('crossing_time', [group(extra=[(1,GroupVolume(.01,20,0,0,5))]),group(x=-20,time=5)], [veto,veto]),
        # Historical fiducial uses first stored volume; the candidate's sites are its ACTIVE volumes.
        ('first_zero', [group(energy=0,extra=[(1,GroupVolume(.01,20,0,0,0))]),group()], [veto,veto]),
        ('zero_partner', [group(),group(x=40,energy=0)], [yes,outside]),
        ('positron', [group(),group(x=20,particle='e+')], [veto,veto]),
        # A deposit next to a track is not separate, however far the track started.
        ('beside_track', [track(25),group(x=30)], [yes,veto]),
        ('track_edge', [track(15),group(x=25)], [yes,veto]),
        ('beyond_track', [track(15),group(x=26)], [veto,veto]),
    ]


def synthetic_groups():
    result = []
    event = 0
    for _, batch, _ in cases():
        # Gamma cannot be produced as a compact group; oracle tests
        # explicitly cover it, while ROOT fixtures retain the producer contract.
        span = max(g.event for g in batch)+1
        for g in batch:
            if g.particle == 'gamma':
                continue
            g.event += event
            result.append(g)
        event += span
    # Every bin boundary and both adjacent floats exercise historical N.
    energies = [-1., 0., 10., math.nextafter(10.,math.inf), 400.,
                math.nextafter(400.,math.inf), 2000., 2200.]
    for i in range(1,900):
        edge = i*(2000./900)
        energies.extend([math.nextafter(edge,-math.inf),edge,math.nextafter(edge,math.inf)])
    for energy in energies:
        result.append(group(event=event,energy=energy/1000)); event += 1
    result.append(group(event=event,x=30)); event += 1
    result.append(group(event=event,x=math.nextafter(30,math.inf))); event += 1
    result.append(group(event=event,energy=1e-5,extra=[(1,GroupVolume(.123456789,0,0,0,0))]))
    return result


def oracle(groups, geom, coincidence=1.):
    counts = np.zeros((len(SELECTIONS),6),dtype=np.int64)
    hist = np.zeros((len(SELECTIONS),902),dtype=np.int64)
    for g, selected in selection_decisions(groups,geom,coincidence):
        energy = group_energy(g)
        for cut, accepted in enumerate(selected):
            if accepted:
                counts[cut] += window_flags(energy)
                hist[cut,histogram_bin(energy)] += 1
    return counts,hist


class TopologyTests(unittest.TestCase):
    def test_A_through_M_both_layouts(self):
        for layout in ('legacy-25x3','cygno-11x7-v1'):
            for name, groups, expected in cases():
                with self.subTest(layout=layout,case=name):
                    self.assertEqual([flags for _,flags in selection_decisions(groups,geometry(layout))],expected)

    def test_euclidean_and_timing_parameters(self):
        partner = group(x=6)
        partner.volumes[0].y = 8
        self.assertTrue(list(selection_decisions([group(),partner],geometry('legacy-25x3')))[0][1][-1])
        partner.volumes[0].z = 1
        self.assertFalse(list(selection_decisions([group(),partner],geometry('legacy-25x3')))[0][1][-1])
        for parameter in (0,-1,float('nan'),float('inf')):
            with self.assertRaises(ValueError): list(selection_decisions([],{},parameter))
        with self.assertRaises(ValueError):
            list(selection_decisions([group(time=None)],geometry('legacy-25x3')))
        with self.assertRaises(ValueError):
            list(selection_decisions([group(event=1),group(event=0)],geometry('legacy-25x3')))
        self.assertFalse(list(selection_decisions([group(),group(x=20,time=2)],geometry('legacy-25x3'),2))[0][1][-1])

    def test_historical_counts_and_bins_unchanged(self):
        for layout in ('legacy-25x3','cygno-11x7-v1'):
            groups=synthetic_groups(); geom=geometry(layout)
            counts,hist=oracle(groups,geom)
            old_counts,old_hist,_=accumulate(groups,geom)
            np.testing.assert_array_equal(counts[:2],old_counts)
            np.testing.assert_array_equal(hist[:2],old_hist)


def make_campaign(path, layout, model='cygno-300elj-v2', gas_bkg=False):
    config,matrix,campaign=campaign_fixture(path,model,gas_bkg)
    geom=geometry(layout)
    saved_geom=rt.read(path/'geometry.json') | geom | dict(layout=layout)
    config.update(layout=layout,output_mode='compact',output_schema_version=2,primaries_per_job=10000)
    campaign.update(schema_version=3,status='complete',coverage=f'{len(matrix["contributions"])}/{len(matrix["contributions"])}',job_records={})
    campaign['identity']['config']=config
    rt.save(path/'config.json',config); rt.save(path/'geometry.json',saved_geom)
    quantities=(path/'quantities.tsv').read_text().replace('# layout: legacy-25x3', '# layout: '+layout)
    if model == 'cygno-copper-cathode-v4':
        pieces=308 if layout=='cygno-11x7-v1' else 300
        campaign['quantities']['Lens'].update(mass_kg=.512833584772, pieces=pieces)
        quantities=quantities.replace('Lens\t2\t3\t',f'Lens\t.512833584772\t{pieces}\t')
    if gas_bkg and layout == 'cygno-11x7-v1':
        campaign['quantities']['Gas'].update(mass_kg=154e6*1e-6*.0015273872, pieces=154)
        quantities=quantities.replace('Gas\t0.22910808\t150\tCYGNO_gas\t.0015273872\t150000000',
            f'Gas\t{154e6*1e-6*.0015273872}\t154\tCYGNO_gas\t.0015273872\t154000000')
    (path/'quantities.tsv').write_text(quantities)
    expected=dict(layout=layout,model=config['model'],source_policy=config['source_policy'],geometry_hash=saved_geom['geometry_hash'])
    full=synthetic_groups()
    inputs=[]
    for index,row in enumerate(matrix['contributions']):
        # Different per-row efficiencies are essential to test weighted categories.
        groups=copy.deepcopy(full if index%3==0 or row['id']=='Gas_C14' else [group(x=40),group(event=1)] if index%3==1 else [])
        previous=-1; group_index=0
        for g in groups:
            if g.event!=previous: group_index=0
            g.group_index=group_index; g.step_count=len(g.volumes); g.track_count=1
            previous=g.event; group_index+=1
        attempt='attempt-0002' if index%2 else 'attempt-0007'
        job_path=path/'jobs'/row['id']; attempt_path=job_path/attempt
        data_path='outfiles_V2/compact_t0.root'
        fixture(attempt_path/data_path,expected,records=[],mode='compact',requested=10000,data=tables_from_groups(groups))
        job=dict(schema_version=3,contribution=row['id'],status='complete',campaign_fingerprint=campaign['fingerprint'],
                 output_mode='compact',output_schema_version=2,workers=1,attempt=attempt,data_path=data_path,
                 requested_primaries=10000,generated_primaries=10000,
                 accounting=dict(RunID=0,RequestedEvents=10000,GeneratedPrimaries=10000,ProcessedEvents=10000,AbortedEvents=0))
        rt.save(job_path/'manifest.json',job);rt.save(attempt_path/'manifest.json',job)
        campaign['job_records'][row['id']]=job
        quantity=campaign['quantities'][row['component']]['mass_kg' if row['activity_unit']=='Bq/kg' else 'pieces']
        scale=row.get('activity',0)*quantity*60*60*24*365/10000
        inputs.append((row,scale,groups))
    rt.save(path/'campaign.json',campaign)
    return geom,inputs


@unittest.skipUnless(shutil.which('root-config'),'ROOT required for standalone integration')
class CppTopologyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory(); cls.addClassCleanup(cls.tmp.cleanup)
        cls.root=Path(cls.tmp.name); cls.binary=cls.root/'analysis'
        flags=shlex.split(subprocess.check_output(['root-config','--cflags','--libs'],text=True))
        libdir=Path(subprocess.check_output(['root-config','--libdir'],text=True).strip())
        libraries=['-lRooFitHS3']
        if list(libdir.glob('libRooFitJSONInterface.*')): libraries.append('-lRooFitJSONInterface')
        cls.flags=[*flags,*libraries]
        subprocess.run(['c++','-O3','-std=c++17','-ffp-contract=off',str(rt.REPO/'analysis/common_c++/AnalyzeCompactCampaign.cpp'),
                        '-I'+str(rt.REPO),*flags,*libraries,'-o',str(cls.binary)],check=True,capture_output=True)
        source=(rt.REPO/'analysis/common_c++/AnalyzeCompactCampaign.cpp').read_text()
        sort='std::stable_sort(order.begin(), order.end(), [](const auto& a, const auto& b) { return a.first < b.first; });'
        assert source.count(sort)==1
        unsorted_source=cls.root/'unsorted.cpp'; unsorted_source.write_text(source.replace(sort,''))
        cls.unsorted=cls.root/'unsorted'
        subprocess.run(['c++','-O3','-std=c++17','-ffp-contract=off',str(unsorted_source),
                        '-I'+str(rt.REPO),*cls.flags,'-o',str(cls.unsorted)],check=True,capture_output=True)
        source=re.sub(r'        // BEGIN additional stack figures.*?        // END additional stack figures',
                      '',source,flags=re.S)
        source=re.sub(r'    // BEGIN additional overlay figures.*?    // END additional overlay figures',
                      '',source,flags=re.S)
        baseline_source=cls.root/'without_extra_figures.cpp'; baseline_source.write_text(source)
        cls.baseline=cls.root/'baseline'
        subprocess.run(['c++','-O3','-std=c++17','-ffp-contract=off',str(baseline_source),
                        '-I'+str(rt.REPO),*flags,*libraries,'-o',str(cls.baseline)],check=True,capture_output=True)


    def run_analysis(self,campaign,output,*args,binary=None):
        run=subprocess.run([str(binary or self.binary),str(campaign),str(output),*args],capture_output=True,text=True)
        self.assertEqual(run.returncode,0,run.stdout+run.stderr)

    def test_figures_leave_all_histograms_and_counters_unchanged(self):
        campaign=self.root/'figure-campaign';make_campaign(campaign,'cygno-11x7-v1')
        before=self.root/'figure-before';after=self.root/'figure-after'
        self.run_analysis(campaign,before,binary=self.baseline)
        self.run_analysis(campaign,after)
        self.check_baseline(before,after)
        self.assertEqual(len(list((after/'figures').rglob('*.png'))),8)
        self.assertEqual(len(list((after/'figures').rglob('*.pdf'))),8)

    def test_stack_order_by_displayed_annual_contribution(self):
        source=self.root/'stack_order.cpp'
        source.write_text('#define main campaignMain\n#include "'+str(rt.REPO/'analysis/common_c++/AnalyzeCompactCampaign.cpp')+'"\n#undef main\n'+r'''
#include <cassert>
#include <TLegendEntry.h>
int main() {
    categories = {"A", "Zero", "C", "Tie Z", "Tie A"};
    const double edges[] = {0., 60., 120., 2000.}; // 100 keV splits a bin.
    const double density[4][5][3] = {
        {{10,0,0}, {0,0,0}, {0,1,1}, {1,1,0}, {1,1,0}},
        {{1,0,0}, {0,0,0}, {0,.5,0}, {.25,.25,0}, {.25,.25,0}},
        {{.5,0,0}, {0,0,0}, {0,.5,0}, {.25,0,0}, {.25,0,0}},
        {{0,0,0}, {0,0,0}, {0,.05,0}, {.1,0,0}, {.1,0,0}}
    };
    const double ranges[3][2] = {{0,2000}, {0,100}, {100,2000}};
    const int expected[4][3][5] = {
        {{1,3,4,0,2}, {1,2,3,4,0}, {0,1,3,4,2}},
        {{1,2,3,4,0}, {1,2,3,4,0}, {0,1,3,4,2}},
        {{1,3,4,0,2}, {1,3,4,2,0}, {0,1,3,4,2}},
        {{0,1,2,3,4}, {0,1,2,3,4}, {0,1,3,4,2}}
    };
    for (int cut=0; cut<4; ++cut) {
        std::vector<std::unique_ptr<TH1D>> spectra, originals;
        for (int c=0; c<5; ++c) {
            auto h=std::make_unique<TH1D>(categories[c].c_str(),"",3,edges);
            h->SetDirectory(nullptr); h->SetFillColor(c+2);
            h->SetBinContent(0,1e200); h->SetBinContent(4,1e200);
            for (int bin=1; bin<=3; ++bin) {
                h->SetBinContent(bin,density[cut][c][bin-1]); h->SetBinError(bin,.125*c);
            }
            originals.emplace_back(static_cast<TH1D*>(h->Clone()));
            originals.back()->SetDirectory(nullptr); spectra.push_back(std::move(h));
        }
        for (int range=0; range<3; ++range) {
            THStack stack("test_stack",""); TLegend legend;
            addRankedCategories(stack,legend,spectra,ranges[range][0],ranges[range][1]);
            assert(stack.GetHists()->GetSize()==5 && legend.GetListOfPrimitives()->GetSize()==5);
            for (int i=0; i<5; ++i) {
                const int c=expected[cut][range][i];
                assert(stack.GetHists()->At(i)==spectra[c].get());
                auto* entry=dynamic_cast<TLegendEntry*>(legend.GetListOfPrimitives()->At(i));
                assert(entry && entry->GetObject()==spectra[c].get());
                assert(entry->GetLabel()==categories[c]);
            }
        }
        for (int c=0; c<5; ++c) {
            assert(std::string(spectra[c]->GetName())==categories[c]);
            assert(spectra[c]->GetFillColor()==originals[c]->GetFillColor());
            assert(spectra[c]->GetEntries()==originals[c]->GetEntries());
            for (int bin=0; bin<=4; ++bin) {
                assert(spectra[c]->GetBinContent(bin)==originals[c]->GetBinContent(bin));
                assert(spectra[c]->GetBinError(bin)==originals[c]->GetBinError(bin));
            }
        }
        for (const auto& h : spectra) h->Reset();
        THStack empty("empty",""); TLegend emptyLegend;
        addRankedCategories(empty,emptyLegend,spectra,0.,2000.);
        for (int c=0; c<5; ++c) assert(empty.GetHists()->At(c)==spectra[c].get());
    }
    // Equal annual contributions in different uniform bins must remain ties.
    std::vector<std::unique_ptr<TH1D>> uniform;
    for (int c=0; c<5; ++c) {
        uniform.push_back(histogram(categories[c]));
        uniform.back()->SetBinContent(1+100*c,1./binWidth);
    }
    THStack tied("tied",""); TLegend tiedLegend;
    addRankedCategories(tied,tiedLegend,uniform,0.,2000.);
    for (int c=0; c<5; ++c) assert(tied.GetHists()->At(c)==uniform[c].get());
    return 0;
}
''')
        binary=self.root/'stack_order'
        subprocess.run(['c++','-O2','-std=c++17','-ffp-contract=off',str(source),
                        '-I'+str(rt.REPO),*self.flags,'-o',str(binary)],check=True,capture_output=True)
        subprocess.run([str(binary)],check=True,capture_output=True)

    def test_stack_sort_preserves_all_numerical_outputs(self):
        campaign=self.root/'sorted-figure-campaign'
        make_campaign(campaign,'cygno-11x7-v1','cygno-copper-cathode-v4',gas_bkg=True)
        snapshots={p:p.read_bytes() for p in campaign.rglob('*') if p.is_file()}
        before=self.root/'unsorted-figures'; after=self.root/'sorted-figures'
        self.run_analysis(campaign,before,binary=self.unsorted)
        self.run_analysis(campaign,after)
        before,after=before/'with-gas',after/'with-gas'
        self.check_baseline(before,after,compare_figures=False)
        for name in ('summary.txt','cutflow.md','normalization-scenario.json'):
            self.assertEqual((before/name).read_bytes(),(after/name).read_bytes(),name)
        for name in ('no_cut_vs_final.png','fiducial_vs_final.png'):
            self.assertEqual((before/'figures/overlays'/name).read_bytes(),
                             (after/'figures/overlays'/name).read_bytes(),name)
        self.assertNotEqual((before/'figure7.5.png').read_bytes(),(after/'figure7.5.png').read_bytes())
        self.assertEqual(snapshots,{p:p.read_bytes() for p in campaign.rglob('*') if p.is_file()})

    def test_invalid_coincidence(self):
        for value in ('0','-1','nan','inf','1junk'):
            run=subprocess.run([str(self.binary),'missing','unused','--coincidence-ns',value],capture_output=True,text=True)
            self.assertNotEqual(run.returncode,0)
            self.assertIn('positive and finite',run.stderr)

    def test_full_campaign_parity_and_reports(self):
        for layout in ('legacy-25x3','cygno-11x7-v1'):
            campaign=self.root/layout; geom,inputs=make_campaign(campaign,layout)
            for coincidence in (1.,2.):
                with self.subTest(layout=layout,coincidence=coincidence):
                    output=self.root/(layout+'-'+str(coincidence))
                    args=[] if coincidence==1 else ['--coincidence-ns',str(coincidence)]
                    self.run_analysis(campaign,output,*args)
                    expected=[(row,scale,*oracle(groups,geom,coincidence)) for row,scale,groups in inputs]
                    self.check_output(output,expected,coincidence)
                    baseline=os.environ.get('CYGNO_HISTORICAL_BINARY')
                    if baseline and coincidence==1:
                        before=self.root/(layout+'-before');self.run_analysis(campaign,before,binary=baseline)
                        self.check_baseline(before,output)

    def test_acrylic_v3_parity_and_model_rejection(self):
        campaign=self.root/'acrylic-campaign'
        geom,inputs=make_campaign(campaign,'cygno-11x7-v1','cygno-acrylic-v3')
        output=self.root/'acrylic-analysis'
        snapshots={p:p.read_bytes() for p in campaign.rglob('*') if p.is_file()}
        self.run_analysis(campaign,output)
        expected=[(row,scale,*oracle(groups,geom)) for row,scale,groups in inputs]
        self.check_output(output,expected,1.)
        scenario=rt.read(output/'normalization-scenario.json')
        self.assertEqual(scenario['detector_model'],'cygno-acrylic-v3')
        self.assertEqual(scenario['scenario_id'],'cygno-300elj-radioassay-v3')
        with uproot.open(output/'analysis.root') as f:
            self.assertEqual(str(f['provenance/matrix.json']), (campaign/'matrix.json').read_text())
            self.assertEqual(f['provenance/NormalizationScenario'].member('fTitle'),scenario['scenario_id'])
        self.assertEqual(snapshots,{p:p.read_bytes() for p in snapshots})
        # Even internally consistent manifests cannot relabel v3 sources as v4 transport.
        config=rt.read(campaign/'config.json'); config['model']='cygno-copper-cathode-v4'
        rt.save(campaign/'config.json',config)
        document=rt.read(campaign/'campaign.json');document['identity']['config']=config
        rt.save(campaign/'campaign.json',document)
        rejected=self.root/'acrylic-rejected'
        run=subprocess.run([str(self.binary),str(campaign),str(rejected)],capture_output=True,text=True)
        self.assertNotEqual(run.returncode,0)
        self.assertFalse(rejected.exists())

    def test_copper_cathode_v4_parity_and_model_rejection(self):
        campaign=self.root/'v4-campaign'
        geom,inputs=make_campaign(campaign,'cygno-11x7-v1','cygno-copper-cathode-v4')
        output=self.root/'v4-analysis'
        snapshots={p:p.read_bytes() for p in campaign.rglob('*') if p.is_file()}
        self.run_analysis(campaign,output)
        expected=[(row,scale,*oracle(groups,geom)) for row,scale,groups in inputs]
        self.check_output(output,expected,1.)
        scenario=rt.read(output/'normalization-scenario.json')
        self.assertEqual(scenario['detector_model'],'cygno-copper-cathode-v4')
        self.assertEqual(scenario['scenario_id'],'cygno-radioassay-v4')
        with uproot.open(output/'analysis.root') as f:
            self.assertEqual(str(f['provenance/matrix.json']), (campaign/'matrix.json').read_text())
            self.assertEqual(f['provenance/NormalizationScenario'].member('fTitle'),scenario['scenario_id'])
        self.assertEqual(snapshots,{p:p.read_bytes() for p in snapshots})
        # Even internally consistent manifests cannot relabel v4 sources as v3 transport.
        config=rt.read(campaign/'config.json'); config['model']='cygno-acrylic-v3'
        rt.save(campaign/'config.json',config)
        document=rt.read(campaign/'campaign.json');document['identity']['config']=config
        rt.save(campaign/'campaign.json',document)
        rejected=self.root/'v4-rejected'
        run=subprocess.run([str(self.binary),str(campaign),str(rejected)],capture_output=True,text=True)
        self.assertNotEqual(run.returncode,0)
        self.assertFalse(rejected.exists())

    def test_v4_previous_activities_and_gem_k_rejected(self):
        campaign=self.root/'previous-assay-campaign'
        make_campaign(campaign,'cygno-11x7-v1','cygno-copper-cathode-v4')
        original=rt.read(campaign/'matrix.json')
        for index,(contribution,activity) in enumerate((('GEMsPolyimide_U238',.000296),
                ('GEMsPolyimide_Th232',5.69e-5),('Vessel_U238',1.364e-5),
                ('Vessel_Th232',4.466e-6),('Lens_U238',7.14798e-5),
                ('Lens_Th232',3.5885934e-6),('Lens_K40',6.4466325e-5),('extra-K',0))):
            with self.subTest(contribution=contribution):
                matrix=copy.deepcopy(original)
                if contribution=='extra-K':
                    row=copy.deepcopy(matrix['contributions'][0])
                    row.update(id='GEMsPolyimide_K40',activity=7.12e-5,
                               chain_start=dict(name='K40',Z=19,A=40))
                    matrix['contributions'].append(row)
                else:
                    next(r for r in matrix['contributions'] if r['id']==contribution)['activity']=activity
                rt.save(campaign/'matrix.json',matrix)
                document=rt.read(campaign/'campaign.json');document['identity']['matrix']=matrix
                rt.save(campaign/'campaign.json',document)
                before={p:p.read_bytes() for p in campaign.rglob('*') if p.is_file()}
                output=self.root/f'previous-assay-rejected-{index}'
                run=subprocess.run([str(self.binary),str(campaign),str(output)],capture_output=True,text=True)
                self.assertNotEqual(run.returncode,0,run.stdout+run.stderr)
                self.assertFalse(output.exists())
                self.assertEqual(before,{p:p.read_bytes() for p in campaign.rglob('*') if p.is_file()})

    def test_optics_v5_scenarios_scale_one_simulation(self):
        scenarios={n:rt.REPO/'config/study/scenarios'/f'{n}.json' for n in ('measured','optimistic')}
        for gas in (False,True):
            campaign=self.root/f'v5-campaign-{gas}'
            geom,inputs=make_campaign(campaign,'cygno-11x7-v1','cygno-optics-v5',gas)
            quantities=rt.read(campaign/'campaign.json')['quantities']
            for name,path in scenarios.items():
                output=self.root/f'v5-{name}-{gas}'
                self.run_analysis(campaign,output,'--scenario',str(path))
                if gas:self.check_gas_results(output,materials=self.root/f'v5-{name}-False')
                expected=[]
                for row,_,groups in inputs:
                    if 'activity' not in row:row=row|dict(activity=rt.read(path)['activities'][row['id']]['activity_Bq_kg'])
                    quantity=quantities[row['component']]['mass_kg' if row['activity_unit']=='Bq/kg' else 'pieces']
                    expected.append((row,row['activity']*quantity*60*60*24*365/10000,*oracle(groups,geom)))
                if gas:output=output/'with-gas'
                self.check_output(output,expected,1.)
                saved=rt.read(output/'normalization-scenario.json')
                self.assertEqual((saved['scenario_id'],saved['simulation_matrix_id'],saved['detector_model']),
                                 (name,'cygno-radioassay-v5'+('-gas-v1' if gas else ''),'cygno-optics-v5'))
                self.assertEqual((output/'scenario.json').read_bytes(),path.read_bytes())
                summary=(output/'summary.txt').read_text()
                self.assertIn('Normalization scenario: '+name+'\n',summary)
                self.assertIn(rt.read(campaign/'matrix.json')['provenance']['copper_assumption']+'\n',summary)
                with uproot.open(output/'analysis.root') as f:
                    self.assertEqual(f['provenance/NormalizationScenario'].member('fTitle'),name)
                    self.assertEqual(str(f['provenance/scenario.json']),path.read_text())
            # Both scenarios from one reading: exactly the two separate results.
            both=self.root/f'v5-both-{gas}'
            self.run_analysis(campaign,both,*(a for path in scenarios.values() for a in ('--scenario',str(path))))
            self.assertEqual({p.name for p in both.iterdir()},set(scenarios))
            for name in scenarios:
                for folder in ('with-gas','without-gas') if gas else ('.',):
                    single,several=self.root/f'v5-{name}-{gas}'/folder,both/name/folder
                    self.check_baseline(single,several)
                    for file in ('summary.txt','cutflow.md','scenario.json','normalization-scenario.json'):
                        self.assertEqual((single/file).read_bytes(),(several/file).read_bytes(),file)
        campaign=self.root/'v5-campaign-False'; rejected=self.root/'v5-rejected'
        original=rt.read(scenarios['measured'])
        def changed(change):
            document=copy.deepcopy(original); change(document['activities']); return document
        extra=dict(activity_Bq_kg=1e-6,basis='x',source='x')
        def rejects(message,*args):
            run=subprocess.run([str(self.binary),*map(str,args)],capture_output=True,text=True)
            self.assertNotEqual(run.returncode,0); self.assertIn(message,run.stderr); self.assertFalse(rejected.exists())
        for index,(message,document) in enumerate([
                ('Scenario lacks an activity for LensPC_K40',changed(lambda a:a.pop('LensPC_K40'))),
                ('not an open matrix row: Vessel_U238',changed(lambda a:a.update(Vessel_U238=extra))),
                ('not an open matrix row: Lens_U238',changed(lambda a:a.update(Lens_U238=extra))),
                ('positive value',changed(lambda a:a['LensPC_K40'].update(activity_Bq_kg=0))),
                ('scenario identity',original|dict(detector_model='cygno-copper-cathode-v4'))]):
            path=self.root/f'bad-scenario-{index}.json'; rt.save(path,document)
            rejects(message,campaign,rejected,'--scenario',path)
        rejects('needs --scenario',campaign,rejected)
        rejects('Scenario repeated: measured',campaign,rejected,*['--scenario',scenarios['measured']]*2)
        rejects('repeated',campaign,rejected,*['--coincidence-ns','2']*2)
        v4=self.root/'v4-no-scenario'; make_campaign(v4,'cygno-11x7-v1','cygno-copper-cathode-v4')
        rejects('applies only to internal cygno-optics-v5',v4,rejected,'--scenario',scenarios['measured'])
        # A campaign made with the grouping of the thesis is refused, not mixed with new ones.
        config=rt.read(v4/'config.json')|dict(output_schema_version=1); rt.save(v4/'config.json',config)
        document=rt.read(v4/'campaign.json'); document['identity']['config']=config; rt.save(v4/'campaign.json',document)
        rejects('old grouping of the thesis',v4,rejected)

    def test_gas_v4_all_selections_stacks_and_rejection(self):
        campaign=self.root/'gas-campaign'
        geom,inputs=make_campaign(campaign,'legacy-25x3','cygno-copper-cathode-v4',gas_bkg=True)
        output=self.root/'gas-analysis'
        self.run_analysis(campaign,output)
        expected=[(row,scale,*oracle(groups,geom)) for row,scale,groups in inputs]
        self.check_output(output/'without-gas',[e for e in expected if e[0]['component']!='Gas'],1.)
        output=output/'with-gas'
        self.check_output(output,expected,1.)
        self.assertEqual(rt.read(output/'normalization-scenario.json')['scenario_id'],'cygno-radioassay-v4-gas-v1')
        config=rt.read(campaign/'config.json');config.pop('gas_bkg')
        rt.save(campaign/'config.json',config)
        document=rt.read(campaign/'campaign.json');document['identity']['config']=config
        rt.save(campaign/'campaign.json',document)
        rejected=self.root/'gas-rejected'
        run=subprocess.run([str(self.binary),str(campaign),str(rejected)],capture_output=True,text=True)
        self.assertNotEqual(run.returncode,0)
        self.assertFalse(rejected.exists())

    def test_gas_chain_metadata_requires_literal_null_and_pb210(self):
        campaign=self.root/'gas-json-campaign'
        geom,inputs=make_campaign(campaign,'cygno-11x7-v1','cygno-copper-cathode-v4',gas_bkg=True)
        original=rt.read(campaign/'matrix.json')
        # Keep both snapshots consistent so rejection must come from scientific validation.
        cases=[('Gas_C14',value) for value in ({},[], '', 'null',False,0,{'Z':7,'A':14,'name':'N14'})]
        cases += [('Gas_C14','missing'),('Gas_Rn222',None),
                  ('Gas_Rn222',{'Z':82,'A':210,'name':'Bi210'})]
        for index,(contribution,value) in enumerate(cases):
            with self.subTest(contribution=contribution,value=value):
                matrix=copy.deepcopy(original)
                row=next(r for r in matrix['contributions'] if r['id']==contribution)
                if value=='missing': row.pop('stop_before')
                else: row['stop_before']=value
                rt.save(campaign/'matrix.json',matrix)
                document=rt.read(campaign/'campaign.json');document['identity']['matrix']=matrix
                rt.save(campaign/'campaign.json',document)
                output=self.root/f'gas-json-rejected-{index}'
                run=subprocess.run([str(self.binary),str(campaign),str(output)],capture_output=True,text=True)
                self.assertNotEqual(run.returncode,0,run.stdout+run.stderr)
                if contribution=='Gas_C14' and value!='missing':
                    self.assertIn('C14 must reach stable N14',run.stderr)
                self.assertFalse(output.exists())
        rt.save(campaign/'matrix.json',original)
        document['identity']['matrix']=original;rt.save(campaign/'campaign.json',document)
        snapshots={p:p.read_bytes() for p in campaign.rglob('*') if p.is_file()}
        output=self.root/'gas-json-valid'
        self.run_analysis(campaign,output)
        output=output/'with-gas'
        self.check_output(output,[(row,scale,*oracle(groups,geom)) for row,scale,groups in inputs],1.)
        with uproot.open(output/'analysis.root') as file:
            self.assertEqual(str(file['provenance/matrix.json']),(campaign/'matrix.json').read_text())
        self.assertEqual(snapshots,{p:p.read_bytes() for p in snapshots})

    def check_gas_results(self, output, materials):
        """One campaign with gas: 'without-gas' must equal a separate campaign that never had it."""
        self.assertEqual({p.name for p in output.iterdir()},{'with-gas','without-gas'})
        with uproot.open(output/'without-gas/analysis.root') as f, uproot.open(materials/'analysis.root') as g:
            for tree in ('SelectionEnergyWindows','ExactEnergyWindows','Normalization'):
                a,b=f[tree].arrays(library='np'),g[tree].arrays(library='np')
                for field in b: np.testing.assert_array_equal(a[field],b[field])
            for selection in SELECTIONS:
                np.testing.assert_array_equal(f[selection+'/total'].values(flow=True),g[selection+'/total'].values(flow=True))
                self.assertEqual(f[selection+'/categories'].keys(),g[selection+'/categories'].keys())

    def check_output(self, output, expected, coincidence):
        for name in ('figure7.5','figure7.6','figure_multisite_veto'):
            for ext in ('png','pdf'): self.assertGreater((output/(name+'.'+ext)).stat().st_size,100)
        report=(output/'cutflow.md').read_text()
        # Split only main headings, since subsection headings have three hashes.
        stages=[s for s in report.split('\n## ') if s[:1] in '123' and s[:1]]
        self.assertEqual(len(stages),len(SELECTIONS))
        with uproot.open(output/'analysis.root') as f:
            self.assertEqual(f['provenance/CoincidenceWindow_ns'].member('fVal'),coincidence)
            self.assertEqual(f['provenance/MultisiteDistance_mm'].member('fVal'),10.)
            new=f['SelectionEnergyWindows'].arrays(library='np'); old=f['ExactEnergyWindows'].arrays(library='np')
            normalization=f['Normalization'].arrays(library='np')
            self.assertEqual(len(new['Count']),len(expected)*len(SELECTIONS)*6);self.assertEqual(len(old['Count']),len(expected)*2*6)
            categories=CATEGORIES + (('Windows','Lens Barrels') if any(row['component']=='Windows' for row,*_ in expected) else ()
                ) + (('Gas C14','Gas Rn222') if any(row['component']=='Gas' for row,*_ in expected) else ())
            rates=np.zeros((len(SELECTIONS),len(categories))); raw_counts=np.zeros_like(rates)
            hist=np.zeros((len(SELECTIONS),len(categories),902)); variance=np.zeros_like(hist)
            for row,scale,counts,bins in expected:
                mask=normalization['Contribution']==row['id']
                self.assertEqual(normalization['Scale'][mask].tolist(),[scale])
                self.assertEqual(normalization['Activity'][mask].tolist(),[row['activity']])
                c=categories.index(row['category'])
                for cut,selection in enumerate(SELECTIONS):
                    np.testing.assert_array_equal(f['contributions/'+row['id']+'/raw_'+selection].values(flow=True),bins[cut])
                    for w,window in enumerate(WINDOWS):
                        mask=(new['Contribution']==row['id']) & (new['Selection']==selection) & (new['Window']==window)
                        self.assertEqual(new['Count'][mask].tolist(),[counts[cut,w]])
                        self.assertEqual(new['RatePerYear'][mask].tolist(),[counts[cut,w]*scale])
                        self.assertEqual(new['VariancePerYear2'][mask].tolist(),[counts[cut,w]*scale*scale])
                    rates[cut,c]+=counts[cut,0]*scale;raw_counts[cut,c]+=counts[cut,0]
                    hist[cut,c]+=bins[cut]*scale;variance[cut,c]+=bins[cut]*scale*scale
                    line=next(line for line in stages[cut].splitlines() if line.startswith('| '+row['id']+' |'))
                    fields=[v.strip() for v in line.split('|')[1:-1]]
                    self.assertEqual(int(fields[3]),counts[cut,0]);self.assertEqual(float(fields[4]),float(f'{counts[cut,0]*scale:.10g}'))
                    prev=counts[max(0,cut-1),0]
                    self.assertEqual(fields[5],'n/a' if prev==0 else f'{100.*(counts[cut,0]*scale)/(prev*scale):.6f}')
            widths=np.ones(902);widths[1:-1]=2000./900
            weighted_diff=False
            for cut,selection in enumerate(SELECTIONS):
                total=np.zeros(902)
                for c,category in enumerate(categories):
                    h=f[selection+'/categories/'+category]
                    np.testing.assert_array_equal(h.values(flow=True),hist[cut,c]/widths)
                    np.testing.assert_array_equal(h.errors(flow=True),np.sqrt((np.sqrt(variance[cut,c])/widths)**2))
                    total+=hist[cut,c]/widths
                    line=next(line for line in stages[cut].splitlines() if line.startswith('| '+category+' |'))
                    fields=[v.strip() for v in line.split('|')[1:-1]]
                    self.assertEqual(float(fields[1]),float(f'{rates[cut,c]:.10g}'))
                    for col,den_cut in ((2,max(0,cut-1)),(3,0)):
                        den=rates[den_cut,c]
                        self.assertEqual(fields[col],'n/a' if den==0 else f'{100.*rates[cut,c]/den:.6f}')
                    if cut and raw_counts[cut-1,c] and rates[cut-1,c]:
                        weighted_diff |= abs(rates[cut,c]/rates[cut-1,c]-raw_counts[cut,c]/raw_counts[cut-1,c])>1e-6
                np.testing.assert_array_equal(f[selection+'/total'].values(flow=True),total)
            self.assertTrue(weighted_diff,'Fixture must distinguish normalized-rate and raw-count efficiency')
            mask=np.isin(new['Selection'],SELECTIONS[:2])
            for field in ('Contribution','Category','Window','Count','RatePerYear','VariancePerYear2'):
                np.testing.assert_array_equal(old[field],new[field][mask])

    def check_baseline(self,before,after,compare_figures=True):
        if compare_figures:
            for name in ('figure7.5.png','figure7.6.png','figure_multisite_veto.png'):
                self.assertEqual((before/name).read_bytes(),(after/name).read_bytes(),name)
        with uproot.open(before/'analysis.root') as old,uproot.open(after/'analysis.root') as new:
            self.assertEqual(old.keys(recursive=True,cycle=False),new.keys(recursive=True,cycle=False))
            for key in old.keys(recursive=True,cycle=False):
                obj=old[key]
                if getattr(obj,'classname',None)=='TH1D':
                    np.testing.assert_array_equal(obj.values(flow=True),new[key].values(flow=True))
                    np.testing.assert_array_equal(obj.errors(flow=True),new[key].errors(flow=True))
                    for member in ('fEntries','fTsumw','fTsumw2','fTsumwx','fTsumwx2',
                                   'fMinimum','fMaximum','fNormFactor','fFillColor','fLineColor','fName','fTitle'):
                        self.assertEqual(obj.member(member),new[key].member(member),(key,member))
                    np.testing.assert_array_equal(obj.axis().edges(),new[key].axis().edges())
                elif getattr(obj,'classname',None)=='TTree':
                    self.assertEqual(obj.typenames(),new[key].typenames())
                    for field,values in obj.arrays(library='np').items():
                        np.testing.assert_array_equal(values,new[key][field].array(library='np'))
                elif getattr(obj,'classname','').startswith('TParameter'):
                    self.assertEqual(obj.member('fVal'),new[key].member('fVal'))
                elif getattr(obj,'classname',None)=='TObjString':
                    self.assertEqual(str(obj),str(new[key]))
                elif getattr(obj,'classname',None)=='TNamed':
                    self.assertEqual(obj.member('fTitle'),new[key].member('fTitle'))
