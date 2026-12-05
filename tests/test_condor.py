"""Offline contract tests with explicitly synthetic site responses; never a CNAF submission."""
import io
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch
from study import runtime as rt
from condor.campaign_transfer import pack,restore
from test_external_merge import completed
from fixtures import campaign_fixture, fake_invoke


class CondorTests(unittest.TestCase):
    def test_frozen_source_provenance_checks_and_dataset_relocation(self):
        from condor.assets import comparable,freeze_source
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve();source=root/'source';source.mkdir();(source/'driver.py').write_text('synthetic source')
            (source/'alias.py').symlink_to('driver.py')
            state=dict(revision='a'*40,branch='main',status='',files_sha256={'driver.py':rt.digest(source/'driver.py'),'directory-alias':'missing','alias.py':rt.digest(source/'driver.py')})
            rt.save(source/'.frozen-source.json',state)
            with patch.object(rt,'REPO',source):
                self.assertEqual(rt.source_state(),state)
                destination=root/'snapshot';destination.mkdir();freeze_source(destination,state)
                self.assertEqual((destination/'alias.py').read_bytes(),(source/'driver.py').read_bytes())
                self.assertFalse((destination/'alias.py').is_symlink())
                self.assertFalse((destination/'directory-alias').exists())
                (source/'driver.py').write_text('changed')
                with self.assertRaisesRegex(ValueError,'snapshot mismatch'):rt.source_state()
        a=dict(environment={'geant4':'synthetic','G4LEDATA':'/prepare/data'},source_radius_mm=1,
               datasets={'G4LEDATA':dict(path='/prepare/data',files=2,content_sha256='synthetic')})
        b=dict(environment={'geant4':'synthetic','G4LEDATA':'/worker/data'},source_radius_mm=1,
               datasets={'G4LEDATA':dict(path='/worker/data',files=2,content_sha256='synthetic')})
        self.assertEqual(comparable(a),comparable(b))
        b['datasets']['G4LEDATA']['content_sha256']='different'
        self.assertNotEqual(comparable(a),comparable(b))

    def test_shell_syntax_and_exact_site_interface(self):
        for script in (rt.REPO/'condor').glob('*.sh'):
            subprocess.run(['bash','-n',str(script)],check=True)
        text=(rt.REPO/'condor/subber_geant4.sh').read_text()
        self.assertIn('source /cvmfs/sft-cygno.infn.it/config/lib/subcreator.sh',text)
        self.assertIn('source /cvmfs/sft-cygno.infn.it/config/cygno_htc -s "$CONFOUTPATH/sub" "$CE"',text)
        self.assertNotIn('condor_submit',text)
        self.assertFalse(list((rt.REPO/'condor').glob('*.sub')))
        for particle,config in [('gamma','hall-c-gamma-2026-proxy.json'),('neutron','hall-c-neutron-wulandari-proxy.json')]:
            dry=subprocess.run([os.sys.executable,str(rt.REPO/'external/study/simulate.py'),'--config',str(rt.REPO/'external/config'/config),
                                '--primaries','1000000000','--seed','730000001','--dry-run'],capture_output=True,text=True)
            self.assertEqual(dry.returncode,0,dry.stderr);self.assertIn('/run/beamOn 1000000000',dry.stdout)

    def test_complete_transfer_roundtrip_no_overwrite_tamper_and_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);source=base/'campaign';completed(source)
            archive=base/'sample.tar';pack(source,archive)
            before={str(p.relative_to(source)):rt.digest(p) for p in source.rglob('*') if p.is_file()}
            target=base/'restored';restore(archive,target)
            self.assertEqual(before,{str(p.relative_to(target)):rt.digest(p) for p in target.rglob('*') if p.is_file()})
            with self.assertRaises(ValueError):restore(archive,target)
            with archive.open('ab') as f:f.write(b'tampered')
            with self.assertRaises(ValueError):restore(archive,base/'bad')
            evil=base/'evil.tar'
            with tarfile.open(evil,'w') as f:
                member=tarfile.TarInfo('campaign/../../escaped');member.size=1;f.addfile(member,io.BytesIO(b'x'))
            evil.with_name(evil.name+'.sha256').write_text(rt.digest(evil)+'  '+evil.name+'\n')
            with self.assertRaises(ValueError):restore(evil,base/'unsafe')
            self.assertFalse((base/'escaped').exists())

    def setup_site(self,base):
        scripts=base/'repo/condor';scripts.mkdir(parents=True);assets=base/'assets';assets.mkdir()
        (assets/'worker-assets.tar').write_bytes(b'synthetic-asset-not-a-worker')
        (assets/'worker-assets.tar.sha256').write_text(rt.digest(assets/'worker-assets.tar')+'  worker-assets.tar\n')
        (assets/'run_geant4_worker.sh').write_text('# synthetic worker fixture\n')
        (assets/'submission-assets.sha256').write_text((assets/'worker-assets.tar.sha256').read_text()+rt.digest(assets/'run_geant4_worker.sh')+'  run_geant4_worker.sh\n')
        creator=base/'subcreator.sh'
        creator.write_text('''[[ $BACKET == cygno-sim && $ENDPOINT_URL == https://s3.cr.cnaf.infn.it:7480/ ]]
printf '%s %s %s %s\\n' "$BATCHNAME" "$ARGUMENTS" "$TAG" "$CE" >> "$TEST_CALLS"
printf 'CPUs=%s|IMAGE=%s|EXECUTEPATH=%s|EXECUTE=%s|OTHERFILE=%s|FILENAMES=%s\\n' "$CPUs" "$IMAGE" "$EXECUTEPATH" "$EXECUTE" "$OTHERFILE" "${FILENAMES[*]}" >> "$TEST_CALLS.env"
pwd -P >> "$TEST_CALLS.cwd"
export CONFOUTPATH=/synthetic
''')
        submit=base/'cygno_htc'
        submit.write_text('''[[ $1 == -s && $2 == /synthetic/sub ]]
if [[ $BATCHNAME == *r03 && ${TEST_FAIL:-0} == 1 ]]; then echo 'SYNTHETIC ambiguous failure' >&2; return 19; fi
echo 'SYNTHETIC job identifier 123.0'
''')
        for name in ('subber_geant4.sh','submit_replicas.sh'):
            text=(rt.REPO/'condor'/name).read_text().replace('/cvmfs/sft-cygno.infn.it/config/lib/subcreator.sh',str(creator)).replace('/cvmfs/sft-cygno.infn.it/config/cygno_htc',str(submit))
            (scripts/name).write_text(text)
        env=os.environ | dict(CYGNO_ASSETS=str(assets),CYGNO_SUBMISSIONS=str(base/'state'),TEST_CALLS=str(base/'calls'),SINGULARITY='true')
        return scripts,env

    def test_submission_refused_outside_tier1_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);scripts,env=self.setup_site(base);del env['SINGULARITY']
            r=subprocess.run(['bash',str(scripts/'subber_geant4.sh'),'internal','smoke','1000'],env=env,capture_output=True,text=True)
            self.assertEqual(r.returncode,1);self.assertIn('Tier1 mode is off',r.stderr)
            self.assertFalse((base/'state').exists())

    def test_nine_independent_requests_ids_seeds_destinations_and_retry_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);scripts,env=self.setup_site(base)
            command=['bash',str(scripts/'submit_replicas.sh'),'gamma','9','1000000000','2']
            r=subprocess.run(command,env=env,capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            calls=(base/'calls').read_text().splitlines();self.assertEqual(len(calls),9)
            self.assertEqual(r.stdout.count('SYNTHETIC job identifier'),9)
            for i,line in enumerate(calls,1):
                self.assertIn(str(730000000+i),line);self.assertIn(f'r{i:02}',line)
            retry=subprocess.run(command,env=env,capture_output=True,text=True)
            self.assertNotEqual(retry.returncode,0);self.assertIn('already reserved',retry.stderr)
            self.assertEqual((base/'calls').read_text().splitlines(),calls)

    def test_partial_failure_preserves_reservations_and_reports_uncertainty(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);scripts,env=self.setup_site(base);env['TEST_FAIL']='1'
            r=subprocess.run(['bash',str(scripts/'submit_replicas.sh'),'gamma','9','1000000000','3'],env=env,capture_output=True,text=True)
            self.assertNotEqual(r.returncode,0);self.assertIn('STOPPED at replica 3/9',r.stderr)
            self.assertIn('FAILED/UNCERTAIN',r.stderr)
            self.assertEqual(len((base/'calls').read_text().splitlines()),3)
            self.assertEqual(len(list((base/'state/seeds').iterdir())),3)
            self.assertFalse(list((base/'state').glob('*r04')))

    def test_environment_probe_uses_config_shield(self):
        from condor.assets import probe
        for shield in ('water-tank','copper20'):
            with self.subTest(shield=shield),tempfile.TemporaryDirectory() as tmp, \
                 patch.object(rt,'invoke',side_effect=RuntimeError('stop after command')) as invoke:
                with self.assertRaises(RuntimeError):probe(Path(tmp),Path(tmp)/'probe',dict(model='cygno-copper-cathode-v4',shield=shield))
                command=invoke.call_args[0][0]
                self.assertEqual(command[command.index('--shield')+1],shield)

    def test_corrupt_worker_asset_fails_before_unpack(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'worker-assets.tar').write_bytes(b'corrupted')
            r=subprocess.run(['bash',str(rt.REPO/'condor/run_geant4_worker.sh'),'0'*64,'gamma','sample','2','42'],cwd=root,capture_output=True,text=True)
            self.assertNotEqual(r.returncode,0);self.assertFalse((root/'runtime').exists())

    def interface(self,base,assets,cpus,files):
        return (f'CPUs={cpus}|IMAGE=/cvmfs/sft-cygno.infn.it/dockers/images/cygno-wn_v2.4.sif|EXECUTEPATH={assets}|'
                f'EXECUTE=run_geant4_worker.sh|OTHERFILE={assets}/worker-assets.tar|FILENAMES={files}')

    def test_external_request_exports_unchanged_interface(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);scripts,env=self.setup_site(base);sha=rt.digest(base/'assets/worker-assets.tar')
            r=subprocess.run(['bash',str(scripts/'subber_geant4.sh'),'gamma','ext-r01','1000000000','730000001'],env=env,capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            self.assertRegex((base/'calls').read_text(),rf'^G4_ext-r01 {sha} gamma ext-r01 1000000000 730000001 Users/goppedis/SolarNu/ext-r01/[0-9a-f]{{32}} 2\n$')
            self.assertEqual((base/'calls.env').read_text(),self.interface(base,base/'assets',1,'ext-r01.tar ext-r01.tar.sha256')+'\n')
            self.assertTrue((base/'state/seeds/730000001').is_dir())
            self.assertEqual((base/'calls.cwd').read_text(),f"{(base/'state/ext-r01').resolve()}\n")
            self.assertIn('seed=730000001 primaries=1000000000 CE=2',(base/'state/ext-r01/request.txt').read_text())
            # Internal argument shape is not an external request.
            bad=subprocess.run(['bash',str(scripts/'subber_geant4.sh'),'gamma','ext-r02','1000'],env=env,capture_output=True,text=True)
            self.assertEqual(bad.returncode,2);self.assertFalse((base/'state/ext-r02').exists())

    def test_internal_request_one_campaign_job_and_retry_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);scripts,env=self.setup_site(base);sha=rt.digest(base/'assets/worker-assets.tar')
            command=['bash',str(scripts/'subber_geant4.sh'),'internal','int-smoke','1000']
            r=subprocess.run(command,env=env,capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            self.assertRegex((base/'calls').read_text(),rf'^G4_int-smoke {sha} internal int-smoke 1000 8 Users/goppedis/SolarNu/int-smoke/[0-9a-f]{{32}} 2\n$')
            self.assertEqual((base/'calls.env').read_text(),self.interface(base,base/'assets',8,'int-smoke.tar.gz int-smoke.tar.gz.sha256')+'\n')
            self.assertFalse((base/'state/seeds').exists())
            self.assertEqual((base/'calls.cwd').read_text(),f"{(base/'state/int-smoke').resolve()}\n")
            inside=subprocess.run(command[:3]+['int-inside','10'],env=env|dict(CYGNO_SUBMISSIONS=str(scripts/'ledger')),capture_output=True,text=True)
            self.assertNotEqual(inside.returncode,0);self.assertIn('outside the checkout',inside.stderr)
            retry=subprocess.run(command,env=env,capture_output=True,text=True)
            self.assertNotEqual(retry.returncode,0);self.assertIn('already reserved',retry.stderr)
            self.assertEqual(len((base/'calls').read_text().splitlines()),1)
            r=subprocess.run(['bash',str(scripts/'subber_geant4.sh'),'internal','int-prod','3000000','3'],env=env|dict(CYGNO_CPUS='16'),capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            self.assertRegex((base/'calls').read_text().splitlines()[1],rf' internal int-prod 3000000 16 \S+ 3$')
            self.assertTrue((base/'calls.env').read_text().splitlines()[1].startswith('CPUs=16|'))
            for cpus in ('0','x','-1'):
                bad=subprocess.run(['bash',str(scripts/'subber_geant4.sh'),'internal','int-bad','10'],env=env|dict(CYGNO_CPUS=cpus),capture_output=True,text=True)
                self.assertEqual(bad.returncode,2,cpus);self.assertFalse((base/'state/int-bad').exists())
            bad=subprocess.run(['bash',str(scripts/'subber_geant4.sh'),'internal','int-bad','10','730000001','2'],env=env,capture_output=True,text=True)
            self.assertEqual(bad.returncode,2)
            self.assertEqual(len((base/'calls').read_text().splitlines()),2)

    def run_worker(self,base,status=0,old_python=False,**extra):
        # Fake python3/ldd on PATH: exercises only the shell contract, never Geant4.
        job=base/'job';job.mkdir();shims=base/'bin';shims.mkdir();runtime=base/'runtime'
        (runtime/'build').mkdir(parents=True)
        for name in ('rdecay01','geometry_quantities'):(runtime/'build'/name).write_text('synthetic')
        with tarfile.open(job/'worker-assets.tar','w') as tar:tar.add(runtime/'build',arcname='build')
        (shims/'ldd').write_text('#!/usr/bin/env bash\necho "linux-vdso.so.1 (0x0)"\n')
        (shims/'python3').write_text('''#!/usr/bin/env bash
if [[ $1 == -c ]]; then [[ $TEST_OLD_PYTHON == 0 ]] || exit 1; [[ $2 == *print* ]] && echo 3.11.0; exit 0; fi
printf '%s | PYTHONPATH=%s G4LEDATA=%s G4NEUTRONXSDATA=%s\\n' "$*" "${PYTHONPATH-unset}" "${G4LEDATA-unset}" "${G4NEUTRONXSDATA-unset}" >> "$TEST_CALLS"
if [[ $* == *study/simulate.py* ]]; then
  echo synthetic > int-smoke.tar.gz; sha256sum int-smoke.tar.gz > int-smoke.tar.gz.sha256
  exit "$TEST_STATUS"
fi
''')
        for shim in shims.iterdir():shim.chmod(0o755)
        env=os.environ|dict(PATH=f'{shims}:{os.environ["PATH"]}',TEST_CALLS=str(base/'calls'),TEST_STATUS=str(status),
                            TEST_OLD_PYTHON=str(int(old_python)),PYTHONPATH='/lcg/python',G4LEDATA='/lcg/G4EMLOW',G4NEUTRONXSDATA='/lcg/G4NEUTRONXS')|extra
        r=subprocess.run(['bash',str(rt.REPO/'condor/run_geant4_worker.sh'),rt.digest(job/'worker-assets.tar'),'internal','int-smoke','1000','8'],
                         cwd=job,env=env,capture_output=True,text=True)
        calls=(base/'calls').read_text().splitlines() if (base/'calls').exists() else []
        return r,job,calls

    def test_internal_worker_runs_whole_campaign_in_clean_python(self):
        with tempfile.TemporaryDirectory() as tmp:
            r,job,calls=self.run_worker(Path(tmp))
            self.assertEqual(r.returncode,0,r.stdout+r.stderr);self.assertIn('SUCCESS: int-smoke.tar.gz',r.stdout)
            self.assertIn('Using Python '+str(Path(tmp)/'bin/python3'),r.stdout)
            clean=f' | PYTHONPATH=unset G4LEDATA={job.resolve()}/runtime/datasets/G4LEDATA G4NEUTRONXSDATA=unset'
            self.assertEqual(calls,[f'runtime/source/condor/assets.py check {job.resolve()}/runtime'+clean,
                                    'runtime/source/study/simulate.py --config runtime/source/config/study/cygno-11x7-v4.json --build runtime/build '
                                    '--output int-smoke --primaries 1000 --jobs 8 --output-mode compact --archive'+clean])

    def test_internal_worker_failures_leave_no_declared_output(self):
        for status,extra,message in [(1,{},'WORKER FAILED'),(2,{},'WORKER FAILED'),(0,dict(CYGNO_MAX_ARCHIVE_BYTES='5'),'ARCHIVE TOO LARGE')]:
            with self.subTest(status=status,extra=extra),tempfile.TemporaryDirectory() as tmp:
                r,job,calls=self.run_worker(Path(tmp),status,**extra)
                self.assertNotEqual(r.returncode,0,r.stdout+r.stderr);self.assertNotIn('SUCCESS',r.stdout);self.assertIn(message,r.stderr)
                self.assertFalse(list(job.glob('int-smoke.tar*')))

    @unittest.skipIf(subprocess.run(['/usr/bin/python3','-c','import sys; sys.exit(sys.version_info < (3, 10))'],capture_output=True).returncode==0
                     if Path('/usr/bin/python3').exists() else False, 'this host has /usr/bin/python3 >= 3.10, so the fallback would succeed')
    def test_worker_refuses_old_python_before_running(self):
        with tempfile.TemporaryDirectory() as tmp:
            r,job,calls=self.run_worker(Path(tmp),old_python=True)
            self.assertEqual(r.returncode,1,r.stdout+r.stderr);self.assertIn('No Python >= 3.10',r.stderr)
            self.assertIn('Python candidate '+str(Path(tmp)/'bin/python3')+': unusable',r.stdout);self.assertEqual(calls,[])

    def test_internal_archive_restores_only_complete_campaigns(self):
        from study import simulate
        from study.archive import package
        from study.campaign import validate_campaign
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);root=base/'int-smoke';cfg,matrix,campaign=campaign_fixture(root)
            with patch.object(rt,'invoke',side_effect=fake_invoke):
                for row in matrix['contributions']:simulate.run_job(root,row,cfg,campaign,'fixture')
            simulate.update_campaign(root,campaign,matrix)
            archive=package(root)
            restore(archive,base/'restored')
            self.assertEqual(len(validate_campaign(base/'restored')),len(matrix['contributions']))
            with self.assertRaises(ValueError):restore(archive,base/'restored')
