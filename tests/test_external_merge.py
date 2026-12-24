"""Synthetic software validation only: no transport or CNAF worker compatibility evidence."""
import copy
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
import uproot
import test_external
from external.merge import merge as join
from external.study.config import macro
from external.study.simulate import check_campaign
from external.analysis.analyze import analyze
from study import runtime as rt
from fixtures import environment


def completed(path, seed=730000001, primaries=1000000000, rows=None):
    env = environment() | dict(source_hash=rt.compiled_source_hash())
    with patch.object(test_external, 'environment', return_value=env):
        c, data, canonical, _ = test_external.fixture(path, mode='compact', model='cygno-copper-cathode-v4', rows=rows)
    c['identity']['config'].update(seed=seed, primaries=primaries)
    c['identity']['executable_sha256'] = rt.object_digest('synthetic-executable')
    files = join.build_files({str(p.relative_to(rt.REPO)):rt.digest(p) for p in rt.REPO.rglob('*') if p.is_file() and '.git' not in p.parts})
    c['identity']['source'] = dict(revision='synthetic', files_sha256=files)
    c['identity']['datasets'] = {k:dict(path='/synthetic/'+k, version_directory=k, files=1,
                                         content_sha256=rt.object_digest(k)) for k in rt.ENV_KEYS}
    for name in files:
        target = path/'source'/name; target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(rt.REPO/name, target)
    a = c['accounting']; a.update(RequestedEvents=primaries, GeneratedPrimaries=primaries, ProcessedEvents=primaries)
    with uproot.update(data) as f:
        del f['RunAccounting']; f.mktree('RunAccounting', {k:'int32' for k in a})
        f['RunAccounting'].extend({k:np.array([v],dtype='int32') for k,v in a.items()})
    attempt = data.parent.parent
    log = (attempt/'simulation.log').read_text()
    log = '\n'.join('CYGNO_ACCOUNTING '+json.dumps(a) if line.startswith('CYGNO_ACCOUNTING ') else line for line in log.splitlines())+'\n'
    (attempt/'simulation.log').write_text(log)
    (attempt/'run.mac').write_text(macro(c['identity']['config']))
    save(path,c)
    return c,data,canonical


def save(path, c):
    c['fingerprint'] = rt.object_digest(c['identity'])
    rt.save(path/'config.json', c['identity']['config'])
    c['artifacts'] = rt.artifacts(path/c['attempt'])
    rt.save(path/c['attempt']/'manifest.json', c); rt.save(path/'campaign.json', c)


class MergeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name); self.a=self.base/'a'; self.b=self.base/'b'
        self.ca,self.da,self.canonical=completed(self.a)
        # Replica b's surviving group sits 50 mm from replica a's (same event number and time):
        # mixing the two replicas' events would make the prompt multi-site cut veto both.
        self.cb,self.db,_=completed(self.b,seed=730000002,primaries=1500000000,rows=test_external.records(shift=50.))

    def test_logical_join_read_only_large_total_and_tampering(self):
        before = {str(p):rt.digest(p) for d in (self.a,self.b) for p in d.rglob('*') if p.is_file()}
        out=self.base/'joined'; c=join.merge(out,[self.a,self.b])
        self.assertEqual(c['generated_primaries'],2500000000)
        self.assertEqual(join.verify(out,full=True),c)
        self.assertEqual(list(out.iterdir()),[out/'campaign.json'])
        self.assertEqual(before,{str(p):rt.digest(p) for d in (self.a,self.b) for p in d.rglob('*') if p.is_file()})
        with self.assertRaises(ValueError): join.merge(out,[self.a,self.b])
        with self.db.open('ab') as f:f.write(b'tampered')
        with self.assertRaises(ValueError): join.verify(out)

    def test_duplicates_seed_physics_failed_and_unknown_binary(self):
        with self.assertRaisesRegex(ValueError,'duplicated'):join.merge(self.base/'bad',[self.a,self.a])
        for mutation in ('seed','physics','failed','binary','datasets','source'):
            with self.subTest(mutation=mutation):
                c=copy.deepcopy(self.cb)
                if mutation=='seed':c['identity']['config']['seed']=self.ca['identity']['config']['seed']
                if mutation=='physics':c['identity']['config']['flux_cm2_s']*=2
                if mutation=='failed':c['status']='failed'
                if mutation=='binary':c['identity']['executable_sha256']='b'*64
                if mutation=='datasets':c['identity']['datasets']['G4LEDATA']['content_sha256']='c'*64
                if mutation=='source':c['identity']['source']['files_sha256']={}
                (self.b/c['attempt']/'run.mac').write_text(macro(c['identity']['config']))
                save(self.b,c)
                with self.assertRaises(ValueError):join.merge(self.base/'bad',[self.a,self.b])
        (self.b/self.cb['attempt']/'run.mac').write_text(macro(self.cb['identity']['config']));save(self.b,self.cb)

    def test_git_analysis_changes_are_harmless_and_transport_changes_rejected(self):
        self.cb['identity']['source']['revision']='a-different-analysis-commit'
        save(self.b,self.cb);join.merge(self.base/'ok',[self.a,self.b])
        self.cb['identity']['environment']['geometry_hash']='different'
        save(self.b,self.cb)
        with self.assertRaises(ValueError):join.merge(self.base/'bad',[self.a,self.b])

    def test_analysis_only_compiled_change_requires_verified_build_evidence(self):
        # Synthetic provenance, never a claim about an actual executable or worker.
        c=copy.deepcopy(self.cb)
        name=next(n for n in c['identity']['source']['files_sha256'] if n.startswith('analysis/') and n.endswith('.cpp'))
        snapshot=self.b/'source'/name
        snapshot.write_text(snapshot.read_text()+'\n// synthetic analysis-only change\n')
        c['identity']['source']['files_sha256'][name]=rt.digest(snapshot)
        compiled=join.build_files(c['identity']['source']['files_sha256'])
        import hashlib
        source_hash=hashlib.sha256(''.join(f'{n}:{h}\n' for n,h in sorted(compiled.items())).encode()).hexdigest()
        old_hash=c['identity']['environment']['source_hash']
        c['identity']['environment']['source_hash']=source_hash
        c['identity']['executable_sha256']='d'*64
        geometry=rt.read(self.b/'geometry.json');geometry['source_hash']=source_hash
        rt.save(self.b/'geometry.json',geometry);c['geometry_sha256']=rt.digest(self.b/'geometry.json')
        log=self.b/c['attempt']/'simulation.log';log.write_text(log.read_text().replace(old_hash,source_hash))
        with uproot.open(self.db) as f: values=f['SimulationMetadata'].arrays(library='np')
        with uproot.update(self.db) as f:
            del f['SimulationMetadata']
            values['SourceHash']=np.array([source_hash],dtype=object)
            f.mktree('SimulationMetadata',test_external.SIMULATION_SCHEMA);f['SimulationMetadata'].extend(values)
        save(self.b,c)
        with self.assertRaisesRegex(ValueError,'compiler/ABI'):join.merge(self.base/'rejected',[self.a,self.b])
        evidence=dict(machine='synthetic',geant4_config_sha256='a'*64,libraries={'libG4synthetic.so':'b'*64},compiler='synthetic',flags=[])
        self.ca['identity']['source']['worker_build']=evidence;save(self.a,self.ca)
        c['identity']['source']['worker_build']=evidence;save(self.b,c)
        joined=join.merge(self.base/'accepted',[self.a,self.b])
        self.assertNotEqual(joined['members'][0]['campaign']['identity']['environment']['source_hash'],
                            joined['members'][1]['campaign']['identity']['environment']['source_hash'])

    def test_accounting_receipt_and_manifest_corruption(self):
        for field in ('AbortedEvents','GeneratedPrimaries'):
            c=copy.deepcopy(self.cb);c['accounting'][field]+=1;save(self.b,c)
            with self.assertRaises(ValueError):join.merge(self.base/'bad',[self.a,self.b])
        save(self.b,self.cb)
        receipt=self.b/self.cb['attempt']/'simulation.command.json'
        rt.save(receipt,dict(returncode=1,command=['rdecay01','--model','cygno-copper-cathode-v4']))
        save(self.b,self.cb)
        with self.assertRaises(ValueError):join.merge(self.base/'bad',[self.a,self.b])


    def test_join_analysis_pools_primaries_and_keeps_runs_apart(self):
        joined=self.base/'joined';join.merge(joined,[self.a,self.b])
        summary=analyze(joined,self.base/'analysis')
        spectra=rt.read(self.base/'analysis/spectra.json')
        scale=self.ca['incident_rate_s']*31536000/2500000000
        self.assertEqual(summary['external']['scale_per_year'],scale)
        self.assertEqual(summary['external']['runs'],2)
        ids=['hall-c-gamma-2026-proxy_m1','hall-c-gamma-2026-proxy_m2']
        for item in spectra['windows']:
            self.assertIn(item['contribution'],ids)
            self.assertEqual(item['rate_per_year'],item['count']*scale)
        total={(w['window'],w['fiducial']):w for w in spectra['totals']}
        self.assertEqual(total[('all',0)]['count'],10);self.assertEqual(total[('all',1)]['count'],8)
        self.assertEqual(total[('all',1)]['rate_per_year'],4*scale+4*scale)
        with self.db.open('ab') as f:f.write(b'tampered')
        with self.assertRaises(ValueError):analyze(joined,self.base/'tampered')
        self.assertFalse((self.base/'tampered').exists())


@unittest.skipUnless(shutil.which('root-config'),'ROOT is not installed')
class JoinedRootTests(unittest.TestCase):
    setUp = MergeTests.setUp
    @classmethod
    def setUpClass(cls):
        cls.binary_dir=tempfile.TemporaryDirectory();cls.exe=test_external.native_binary(cls.binary_dir.name)
    @classmethod
    def tearDownClass(cls):cls.binary_dir.cleanup()

    def test_native_join_matches_python_and_keeps_runs_apart(self):
        joined=self.base/'joined';join.merge(joined,[self.a,self.b])
        analyze(joined,self.base/'python')
        result=subprocess.run([str(self.exe),str(joined),str(self.base/'native')],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr+result.stdout)
        selections=test_external.assert_native_matches_python(self,self.base/'native',self.base/'python')
        self.assertEqual(test_external.final_count(selections),4)  # two survivors per replica; 2 if mixed
        self.assertIn('/ 2500000000 =',(self.base/'native/summary.txt').read_text())
        for name in ('figure7.5.png','figure_multisite_veto.png','cutflow.md'):
            self.assertGreater((self.base/'native'/name).stat().st_size,0)
        self.ca['status']='failed';save(self.a,self.ca)
        invalid=subprocess.run([str(self.exe),str(joined),str(self.base/'invalid')],capture_output=True,text=True)
        self.assertNotEqual(invalid.returncode,0);self.assertFalse((self.base/'invalid').exists())
