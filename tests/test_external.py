"""External campaigns through the internal grouping, cuts and reports; flux normalization; old data refused."""
import copy
import json
import math
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import numpy as np
import uproot
from study import runtime as rt
from external.study.config import load,validate,macro,rate,PHYSICS
from external.study.simulate import check_campaign,run
from external.analysis.io import canonical,SIMULATION_SCHEMA,RETIRED_PROCESSING
from external.analysis.analyze import analyze
from analysis.common.io import FORMAT_SCHEMA,TIMING_DEFINITION
from analysis.common.topology import SELECTIONS
from analysis.raw.preprocess import groups as raw_groups
from compact_fixtures import fixture as compact_fixture,timed_chunk
from fixtures import environment,log_for

CONFIG=rt.REPO/'external/config/hall-c-gamma-2026-proxy.json'
PRIMARIES=6
# Gas copy i is centred at x=600*i in the fixture geometry (500 x 800 x 500 mm), so the
# 20 mm fiducial box of copy i is |x-600*i| <= 230 mm.
# Per selection (all windows 10<E<=400 keV): no cut 5, fiducial 4, prompt single site 2.
def records(shift=0.):
    rows=[(0,1,'gamma','',0,0.,0.),          # ignored: only e-/e+/alpha steps form groups
          (0,2,'e-','compt',0,.050,0.),        # group: fiducial ...
          (0,3,'e-','phot',1,.200,700.),       # ... but this prompt group 700 mm away vetoes both at the last cut
          (1,1,'e-','eIoni',0,.300,240.),      # first position outside the fiducial box
          (2,1,'neutron','',0,0.,0.),
          (2,2,'F19','hadElastic',0,.004,0.),  # nuclear recoil: never a compact group
          (3,1,'e-','compt',0,.100,0.),        # one group in two gas volumes: survives every selection
          (3,1,'e-','compt',1,.100,600.),
          (5,1,'e-','phot',2,.080,1200.+shift)]  # survives every selection; event 4 is empty
    return [dict(EventNumber=e,ParticleID=t,ParticleName=p,ParentID=0,ParticleTag={'e-':0,'e+':1,'gamma':2,'alpha':3}.get(p,-1),
                 EnergyDeposit=d,ProcessType=process,Nucleus='',GlobalTime_ns=1.,VolumeNumber=v,x_hits=x)
            for e,t,p,process,v,d,x in rows]


def geometry(layout,env):
    return dict(layout=layout,geometry_hash=env['geometry_hash'],source_hash=env['source_hash'],gas_size_mm=[500,800,500],
                gas_centers_mm={str(i):[600.*i,0,0] for i in range(154 if layout=='cygno-11x7-v1' else 150)})


def fixture(folder,mode='both',layout='cygno-11x7-v1',model='cygno-acrylic-v3',particle='gamma',shield=None,rows=None):
    folder.mkdir();attempt=folder/'attempt-0002';attempt.mkdir()
    config=CONFIG if particle=='gamma' else rt.REPO/'external/config/hall-c-neutron-wulandari-proxy.json'
    cfg=load(config)|dict(primaries=PRIMARIES,output_mode=mode,layout=layout)
    if shield:cfg['shield']=shield
    if model is None:cfg.pop('model') # original pre-model v2 campaign
    else:cfg['model']=model
    actual_model=cfg.get('model','cygno-300elj-v2')
    env=environment()|dict(physics=PHYSICS+'+G4RadioactiveDecayPhysics')
    identity=dict(config=cfg,environment=env,source_radius_mm=1000.,external_geometry_hash='fixture-shield',source={'files_sha256':{}})
    c=dict(external_campaign_version=1,status='complete',identity=identity,fingerprint=rt.object_digest(identity),
           attempt=attempt.name,data_path='outfiles_V2/'+mode+'.root',incident_rate_s=rate(cfg,1000.),
           accounting=dict(RunID=0,RequestedEvents=PRIMARIES,GeneratedPrimaries=PRIMARIES,ProcessedEvents=PRIMARIES,AbortedEvents=0))
    expected=dict(geometry_hash=env['geometry_hash'],layout=cfg['layout'],model=actual_model,source_policy='environmental-surface-v1')
    data=attempt/c['data_path']
    canonical_groups,tables=compact_fixture(data,expected,records() if rows is None else rows,mode,PRIMARIES)
    with uproot.update(data) as f:
        f.mktree('SimulationMetadata',SIMULATION_SCHEMA)
        f['SimulationMetadata'].extend({k:np.array([v],dtype='float64') if k=='SourceRadius_mm' else [v] for k,v in dict(Mode='external',Shielding=cfg['shield'],PhysicsList=PHYSICS,SourceHash=env['source_hash'],ExternalGeometryHash=identity['external_geometry_hash'],SourceRadius_mm=1000.).items()})
    rt.save(folder/'config.json',cfg)
    rt.save(folder/'geometry.json',geometry(cfg['layout'],env)|dict(model=actual_model))
    (folder/'quantities.tsv').write_text('# fixture\n')
    c['geometry_sha256']=rt.digest(folder/'geometry.json')
    (attempt/'run.mac').write_text(macro(cfg))
    (attempt/'simulation.log').write_text(log_for(env,PRIMARIES)+f"CYGNO layout={cfg['layout']} detector_model={actual_model} source_model=environmental-surface-v1\nCYGNO_EXTERNAL radius_mm 1000\nCYGNO_EXTERNAL geometry_hash fixture-shield\n")
    rt.save(attempt/'simulation.command.json',dict(returncode=0,command=['rdecay01','--model',actual_model]))
    c['artifacts']=rt.artifacts(attempt)
    rt.save(attempt/'manifest.json',c);rt.save(folder/'campaign.json',c)
    return c,data,canonical_groups,tables


def retire(folder,c,data,processing=RETIRED_PROCESSING):
    """Rewrite a fixture as if made with an older grouping."""
    with uproot.update(data) as f:
        del f['OutputMetadata']
        f.mktree('OutputMetadata',FORMAT_SCHEMA)
        f['OutputMetadata'].extend(dict(OutputFormat=[c['identity']['config']['output_mode']],OutputSchemaVersion=np.array([1],dtype='int32'),
                                        TimingDefinition=[TIMING_DEFINITION],CompactProcessingVersion=[processing]))
    c['artifacts']=rt.artifacts(folder/c['attempt'])
    rt.save(folder/c['attempt']/'manifest.json',c);rt.save(folder/'campaign.json',c)


def windows(spectra,cut):
    return {w['window']:w['count'] for w in spectra['totals'] if w['fiducial']==cut}


class ExternalTests(unittest.TestCase):
    def test_models_and_archived_v2_are_checked_without_relabeling(self):
        with tempfile.TemporaryDirectory() as tmp:
            for model in (None,'cygno-300elj-v2','cygno-acrylic-v3','cygno-copper-cathode-v4','cygno-optics-v5'):
                root=Path(tmp)/str(model)
                campaign,data,expected,_=fixture(root,model=model)
                geom=rt.read(root/'geometry.json')
                before={p.relative_to(root):rt.digest(p) for p in root.rglob('*') if p.is_file()}
                check_campaign(root)
                with uproot.open(data) as file:
                    self.assertEqual(list(canonical(file,campaign,geom)[1]),expected)
                    wrong=copy.deepcopy(campaign)
                    wrong['identity']['config']['model']='cygno-300elj-v2' if model=='cygno-acrylic-v3' else 'cygno-acrylic-v3'
                    with self.assertRaisesRegex(ValueError,'identity'):list(canonical(file,wrong,geom)[1])
                    wrong=copy.deepcopy(campaign);wrong['identity']['config']['shield']='copper20'
                    with self.assertRaisesRegex(ValueError,'External transport metadata'):canonical(file,wrong,geom)
                self.assertEqual(before,{p.relative_to(root):rt.digest(p) for p in root.rglob('*') if p.is_file()})

    def test_config_and_flux_conventions(self):
        cfg=load(CONFIG)
        self.assertEqual(cfg['model'],'cygno-optics-v5')
        self.assertEqual(cfg['shield'],'water-tank')
        for shield in ('water-tank','copper20','none'):self.assertEqual(validate(cfg|dict(shield=shield))['shield'],shield)
        missing=cfg.copy();missing.pop('model')
        with self.assertRaises(ValueError):validate(missing)
        self.assertEqual(validate(missing,historical=True),missing)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'original-config.json';rt.save(path,missing)
            with self.assertRaises(ValueError):load(path)
            self.assertEqual(load(path,model='cygno-300elj-v2')['model'],'cygno-300elj-v2')
            self.assertEqual(rt.read(path),missing)
        self.assertAlmostEqual(rate(cfg,10),.46*4*math.pi)
        self.assertAlmostEqual(rate(cfg|dict(flux_convention='scalar'),10),.46*math.pi)
        self.assertIn('/gps/hist/point 0.057000000000000002 0',macro(cfg))
        self.assertNotIn('RadElement',macro(cfg))
        n=load(rt.REPO/'external/config/hall-c-neutron-wulandari-proxy.json')
        self.assertAlmostEqual(sum(n['bin_probabilities']),1)
        for cfg,name in [(cfg,'gamma.mac'),(n,'neutron.mac')]:
            self.assertEqual((rt.REPO/'external/macros'/name).read_text().split('\n',1)[1],macro(cfg))
        cfg=load(CONFIG)
        for key,value in [('model','unknown'),('primaries',0),('id','../bad'),('scientific_status','proxy\n/run/beamOn 1'),('flux_cm2_s',float('nan')),('flux_convention','unknown'),('energy_edges_MeV',[2,1]),('bin_probabilities',[1,1]),('shield','water')]:
            with self.subTest(key=key),self.assertRaises(ValueError):validate(cfg|{key:value})

    def test_internal_analysis_on_every_output_mode(self):
        expected=None
        with tempfile.TemporaryDirectory() as tmp:
            for mode in ('raw','compact','both'):
                root=Path(tmp)/mode;c,path,_,tables=fixture(root,mode)
                summary=analyze(root,Path(tmp)/('analysis-'+mode))
                out=Path(tmp)/('analysis-'+mode);spectra=rt.read(out/'spectra.json')
                if expected is None:expected=spectra
                self.assertEqual(spectra,expected)
                # Counts are e-/e+ groups (internal convention); the F19 recoil and the gamma make none.
                self.assertEqual(windows(spectra,0),dict(all=5,gt10=5,gt10_le400=5,underflow=0,in_range=5,overflow=0))
                self.assertEqual(windows(spectra,1)['all'],4)
                scale=c['incident_rate_s']*31536000/PRIMARIES
                self.assertEqual(summary['external']['scale_per_year'],scale)
                self.assertEqual({w['category'] for w in spectra['categories']},{'External gamma'})
                self.assertEqual([w['rate_per_year'] for w in spectra['totals'] if w['fiducial']==1 and w['window']=='all'],[4*scale])
                for name in ('figure7.5.png','figure7.5.pdf','figure7.6.png','figure7.6.pdf','table7.2.csv','table7.3.csv',
                             'tables.json','tables.txt','spectra.json','campaign.json','analysis-manifest.json'):
                    self.assertGreater((out/name).stat().st_size,0,name)
                self.assertFalse((out/'normalization-scenario.json').exists())
                text=(out/'tables.txt').read_text()
                self.assertIn('EXTERNAL gamma | shield water-tank',text)
                self.assertNotIn('published',(out/'table7.2.csv').read_text()+(out/'table7.3.csv').read_text())
                self.assertNotIn('370000',text) # Table 7.2 internal reference
                self.assertEqual(rt.read(out/'tables.json')['table7_3'][0]['category'],'External gamma')
                if mode=='both':self.assertEqual(summary['normalized_parity']['status'],'passed')
                if mode!='raw':
                    self.assertEqual({g['ParticleName'] for g in tables['Groups']},{'e-'})
                # Repeating a completed check is read-only; altered bytes fail the integrity gate.
                check_campaign(root)
                with path.open('ab') as f:f.write(b'changed')
                with self.assertRaises(ValueError):check_campaign(root)

    def test_zero_hit_campaign(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'empty';fixture(root,'both',rows=[])
            analyze(root,Path(tmp)/'out')
            self.assertEqual(windows(rt.read(Path(tmp)/'out/spectra.json'),0)['all'],0)
            self.assertGreater((Path(tmp)/'out/figure7.5.png').stat().st_size,0)

    def test_retired_per_track_campaign_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            for mode in ('raw','compact'):
                root=Path(tmp)/mode;c,data,_,_=fixture(root,mode);retire(root,c,data)
                with self.assertRaisesRegex(ValueError,'fresh external campaign'):analyze(root,Path(tmp)/('out-'+mode))
                self.assertFalse((Path(tmp)/('out-'+mode)).exists())
                root=Path(tmp)/(mode+'-thesis');c,data,_,_=fixture(root,mode);retire(root,c,data,'event-boundaries-and-eof-v2')
                with self.assertRaisesRegex(ValueError,'old grouping'):analyze(root,Path(tmp)/('out-'+mode))

    def test_runner_failure_retry_and_reuse_without_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);build=root/'build';build.mkdir()
            for name in ('rdecay01','geometry_quantities'):(build/name).write_bytes(b'fixture')
            cfg=load(CONFIG)|dict(primaries=5);config=root/'config.json';rt.save(config,cfg)
            args=SimpleNamespace(config=config,build=build,output=root/'campaign',primaries=None,seed=None,
                                 shield=None,output_mode=None,model=None,dry_run=False,retry_failed=False)
            env=environment()|dict(physics=PHYSICS+'+G4RadioactiveDecayPhysics',source_hash='fixture')
            shield_hash=rt.digest(rt.REPO/'common/ExternalGeometry.hh')
            text=log_for(env,5)+f"CYGNO layout={cfg['layout']} detector_model={cfg['model']} source_model=environmental-surface-v1\n"+f'CYGNO_EXTERNAL radius_mm 1000\nCYGNO_EXTERNAL geometry_hash {shield_hash}\n'
            calls=[]
            def invoke(command,cwd,label,timeout,**kwargs):
                rt.save(cwd/(label+'.command.json'),dict(returncode=0,command=list(map(str,command))))
                transport_text=text.replace('detector_model='+cfg['model'],'detector_model='+(args.model or cfg['model']))
                (cwd/(label+'.log')).write_text(transport_text)
                if label=='geometry':
                    Path(command[1]).write_text('diagnostic quantities')
                    self.assertEqual(command[-2:],['--model',args.model or cfg['model']])
                    rt.save(Path(command[3]),dict(source_hash='fixture',model=cfg['model'],layout=cfg['layout'],geometry_hash=env['geometry_hash'],source_policy='environmental-surface-v1'))
                if label=='simulation':
                    calls.append(cwd)
                    folder=cwd/'outfiles_V2';folder.mkdir();(folder/'compact.root').write_bytes(b'fixture')
                    if len(calls)==1:raise ValueError('synthetic transport failure')
                self.assertEqual(command[-2:],['--model',args.model or cfg['model']])
                if label!='geometry':self.assertEqual(command[command.index('--shield')+1],args.shield or 'water-tank')
                return transport_text
            with patch.object(rt,'invoke',side_effect=invoke),patch.object(rt,'source_state',return_value={'files_sha256':{}}), \
                 patch.object(rt,'dataset_state',return_value={}),patch.object(rt,'compiled_source_hash',return_value='fixture'):
                with self.assertRaises(ValueError):run(args)
                self.assertEqual(rt.read(args.output/'campaign.json')['status'],'failed')
                with self.assertRaises(ValueError):run(args)
                args.retry_failed=True;self.assertEqual(run(args),0)
                self.assertEqual(rt.read(args.output/'campaign.json')['attempt'],'attempt-0002')
                self.assertNotIn('error',rt.read(args.output/'campaign.json'))
                self.assertEqual(rt.read(args.output/'attempt-0001/manifest.json')['status'],'failed')
                self.assertTrue((args.output/'attempt-0001/outfiles_V2/compact.root').is_file())
                self.assertEqual(run(args),0);self.assertEqual(len(calls),2)
                args.model='cygno-300elj-v2'
                with self.assertRaises(ValueError):run(args)
                args.model=None
                args.primaries=6
                with self.assertRaises(ValueError):run(args)
                args.primaries=None;args.shield='copper20'  # copper still selectable, but only in a new campaign
                with self.assertRaises(ValueError):run(args)
                args.output=root/'copper-campaign';args.retry_failed=False;calls.clear()
                with self.assertRaises(ValueError):run(args)  # first synthetic transport fails again
                args.retry_failed=True;self.assertEqual(run(args),0)
                self.assertEqual(rt.read(args.output/'campaign.json')['identity']['config']['shield'],'copper20')

    def test_production_accumulator_groups_external_steps_like_internal(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe=Path(tmp)/'accumulate'
            subprocess.run(['c++','-std=c++17','-I'+str(rt.REPO/'include'),str(rt.REPO/'validation/compact_accumulator.cc'),'-o',str(exe)],check=True,capture_output=True)
            rows=records()
            payload='\n'.join(f'{r["EventNumber"]} {r["ParticleID"]} {r["ParticleTag"]} {r["ParentID"]} {r["VolumeNumber"]} "{r["ParticleName"]}" "" "{r["ProcessType"]}" {r["x_hits"]} 0 0 {r["EnergyDeposit"]} 1' for r in rows)+'\n'
            emitted=[shlex.split(line) for line in subprocess.check_output([str(exe)],input=payload,text=True).splitlines()]
            python=list(raw_groups([timed_chunk(rows)]))
            groups=[r for r in emitted if r[0]=='G']
            self.assertEqual([(int(r[1]),int(r[2]),r[3]) for r in groups],[(g.event,g.group_index,g.particle) for g in python])
            self.assertEqual(len(groups),5)
            self.assertNotIn('F19',[r[3] for r in groups])


def native_binary(directory):
    exe=Path(directory)/'AnalyzeCompactCampaign'
    flags=shlex.split(subprocess.check_output(['root-config','--cflags','--libs'],text=True))
    command=['c++','-O2','-std=c++17','-ffp-contract=off',str(rt.REPO/'analysis/common_c++/AnalyzeCompactCampaign.cpp'),'-I'+str(rt.REPO),*flags,'-lRooFitHS3']
    libdir=Path(subprocess.check_output(['root-config','--libdir'],text=True).strip())
    if any(libdir.glob('libRooFitJSONInterface.*')):command+=['-lRooFitJSONInterface']
    subprocess.run([*command,'-o',str(exe)],check=True,capture_output=True)
    return exe


def assert_native_matches_python(test,native,python):
    """Exact equality: per-run window counts/rates/variances and every category density bin."""
    spectra=rt.read(python/'spectra.json')
    with uproot.open(native/'analysis.root') as f:
        rows=f['ExactEnergyWindows'].arrays(library='np')
        got={(str(c),str(w),int(cut)):(int(n),float(r),float(v)) for c,w,cut,n,r,v in zip(rows['Contribution'],rows['Window'],rows['Fiducial'],rows['Count'],rows['RatePerYear'],rows['VariancePerYear2'])}
        test.assertEqual(got,{(w['contribution'],w['window'],w['fiducial']):(w['count'],w['rate_per_year'],w['variance_per_year2']) for w in spectra['windows']})
        for d in spectra['density']:
            h=f[SELECTIONS[d['fiducial']]+'/categories/'+d['category']]
            test.assertEqual(h.values(flow=True).tolist(),[d['underflow_per_year']]+[b['counts_per_keV_year'] for b in d['bins']]+[d['overflow_per_year']])
        return f['SelectionEnergyWindows'].arrays(library='np')


def final_count(selections):
    return int(selections['Count'][(selections['Selection']==SELECTIONS[-1]) & (selections['Window']=='all')].sum())


@unittest.skipUnless(shutil.which('root-config'),'ROOT is not installed')
class ExternalRootTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.exe=native_binary(cls.tmp.name)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()

    def native(self,campaign,output,*args):
        return subprocess.run([str(self.exe),str(campaign),str(output),*args],capture_output=True,text=True)

    def test_native_root_matches_python_and_rejects_mixed_identity(self):
        cases=[('legacy-25x3','compact',None,'gamma','copper20'),
               ('cygno-11x7-v1','both','cygno-acrylic-v3','gamma','none'),
               ('cygno-5x5x3-v1','compact','cygno-300elj-v2','gamma','copper20')]
        cases += [('cygno-11x7-v1',mode,'cygno-copper-cathode-v4',particle,None)
                  for mode in ('compact','both') for particle in ('gamma','neutron')]
        for layout,mode,model,particle,shield in cases:
            with self.subTest(layout=layout,mode=mode,model=model,particle=particle,shield=shield),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);c,data,_,_=fixture(root/'campaign',mode,layout,model,particle,shield)
                analyze(root/'campaign',root/'python')
                result=self.native(root/'campaign',root/'cpp')
                self.assertEqual(result.returncode,0,result.stderr)
                selections=assert_native_matches_python(self,root/'cpp',root/'python')
                self.assertEqual(final_count(selections),2)
                for name in ('figure7.5','figure7.6','figure_multisite_veto'):
                    for ext in ('png','pdf'):self.assertGreater((root/'cpp'/(name+'.'+ext)).stat().st_size,0)
                summary=(root/'cpp/summary.txt').read_text()
                self.assertIn('incident_rate_s * 31536000 / generated primaries',summary)
                cutflow=(root/'cpp/cutflow.md').read_text()
                self.assertIn('| External '+particle+' |',cutflow)
                self.assertNotIn('Camera Lenses',cutflow)
                self.assertFalse((root/'cpp/normalization-scenario.json').exists())
                c['identity']['config']['shield']='water-tank' if c['identity']['config']['shield']!='water-tank' else 'none'
                rt.save(root/'campaign/config.json',c['identity']['config'])
                c['fingerprint']=rt.object_digest(c['identity']);rt.save(root/'campaign/campaign.json',c)
                rt.save(root/'campaign'/c['attempt']/'manifest.json',c)
                result=self.native(root/'campaign',root/'invalid')
                self.assertNotEqual(result.returncode,0)
                self.assertIn('External transport metadata mismatch',result.stderr)
                self.assertFalse((root/'invalid').exists())

    def test_optics_v5_is_native_only_and_has_no_scenario(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);fixture(root/'campaign','compact',model='cygno-optics-v5')
            result=self.native(root/'campaign',root/'cpp')
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn('Detector model: cygno-optics-v5',(root/'cpp/summary.txt').read_text())
            result=self.native(root/'campaign',root/'refused','--scenario',str(rt.REPO/'config/study/scenarios/measured.json'))
            self.assertNotEqual(result.returncode,0)
            self.assertIn('--scenario applies only to internal',result.stderr)
            self.assertFalse((root/'refused').exists())

    def test_coincidence_option_zero_hits_and_retired_campaign(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);fixture(root/'campaign','compact')
            result=self.native(root/'campaign',root/'wide','--coincidence-ns','2')
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn('**2 ns**',(root/'wide/cutflow.md').read_text())
            fixture(root/'empty','both',rows=[])
            result=self.native(root/'empty',root/'empty-out')
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn('no_cut all: count=0',(root/'empty-out/summary.txt').read_text())
            c,data,_,_=fixture(root/'retired','compact');retire(root/'retired',c,data)
            result=self.native(root/'retired',root/'retired-out')
            self.assertNotEqual(result.returncode,0)
            self.assertIn('fresh external campaign',result.stderr)
            self.assertFalse((root/'retired-out').exists())
            c,data,_,_=fixture(root/'thesis','compact');retire(root/'thesis',c,data,'event-boundaries-and-eof-v2')
            result=self.native(root/'thesis',root/'thesis-out')
            self.assertNotEqual(result.returncode,0)
            self.assertIn('old grouping of the thesis',result.stderr)
