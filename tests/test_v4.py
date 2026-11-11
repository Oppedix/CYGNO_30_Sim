"""Current detector contract: copper cathode and physical-lens per-piece activity."""
import copy
import csv
from decimal import Decimal
import os
import re
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from study import runtime as rt, simulate
from study.source_matrix import (read_matrix, validate_matrix, validate_matrix_model,
                                read_quantities, quantity_for, LENS_PROVENANCE, GEM_PROVENANCE, VESSEL_PROVENANCE, assay_activity)
from analysis.common.normalization import scale_for

MODEL = 'cygno-copper-cathode-v4'
MATRIX = 'cygno-radioassay-v4'


class V4SpecificationTests(unittest.TestCase):
    def test_sources_lens_units_and_exact_conversion(self):
        matrix=read_matrix(rt.REPO/'config/study'/f'{MATRIX}.json')
        self.assertEqual(len(matrix['contributions']),22)
        self.assertEqual(matrix['provenance']['lens'],LENS_PROVENANCE)
        self.assertEqual(LENS_PROVENANCE['source'],'nEXO-1805.11142v2-table6.1-Heraeus-quartz')
        self.assertEqual(LENS_PROVENANCE['reference_mass_kg_per_piece'],1.)
        self.assertEqual(LENS_PROVENANCE['mass_source'],'Lens mass  measured from cygno team')
        expected={'U238':('1.86e-5','1.86e-5'), 'Th232':('9.338e-7','9.338e-7'),
                  'K40':('1.6775e-5','1.6775e-5')}
        quantities={'Lens':dict(mass_kg=.512833584772,pieces=308)}
        for row in matrix['contributions']:
            self.assertNotIn(row['component'],('CathodesPolyimide','CathodesCopper'))
            if row['component']=='Lens':
                specific,activity=expected[row['chain_start']['name']]
                self.assertEqual(Decimal(specific)*Decimal('1'),Decimal(activity))
                self.assertEqual(row['activity'],float(activity))
                self.assertEqual(row['activity_unit'],'Bq/piece')
                self.assertEqual(quantity_for(row,quantities),308)
                scale=scale_for(row,quantities,100)
                self.assertEqual(scale,row['activity']*308*60*60*24*365/100)
                quantities['Lens']['mass_kg']*=1000
                self.assertEqual(scale_for(row,quantities,100),scale)
                for key,value in [('activity_unit','Bq/kg'),
                                  ('activity',row['activity']*3.843),('provenance','other')]:
                    bad=copy.deepcopy(matrix)
                    next(r for r in bad['contributions'] if r['id']==row['id'])[key]=value
                    with self.assertRaises(ValueError):validate_matrix(bad)
            if row['component']=='Cathode':
                self.assertEqual(row['assay_material'],'EFCu')
                self.assertEqual(row['activity_unit'],'Bq/kg')
        validate_matrix_model(matrix,MODEL)
        old=read_matrix(rt.REPO/'config/study/cygno-300elj-radioassay-v3.json')
        with self.assertRaisesRegex(ValueError,'matrix/transport'):validate_matrix_model(old,MODEL)
        for version in ('cygno-acrylic-v3','cygno-300elj-v2'):
            with self.assertRaisesRegex(ValueError,'matrix/transport'):validate_matrix_model(matrix,version)
        for name in ('samuele','smoke-A','smoke-B','cygno-11x7-v4'):
            self.assertEqual(rt.load_config(rt.REPO/'config/study'/f'{name}.json')['model'],MODEL)
        args=simulate.parser().parse_args(['--list'])
        with patch('builtins.print') as printed: self.assertEqual(simulate.run(args),0)
        self.assertEqual(printed.call_count,22)

    def test_combined_assays_limits_omission_and_documentation(self):
        matrix=read_matrix(rt.REPO/'config/study'/f'{MATRIX}.json')
        rows={r['id']:r for r in matrix['contributions']}
        self.assertNotIn('GEMsPolyimide_K40',rows)
        self.assertNotIn('Vessel_K40',rows)
        self.assertEqual(matrix['provenance']['gem_core'],GEM_PROVENANCE)
        self.assertEqual(matrix['provenance']['vessel'],VESSEL_PROVENANCE)
        for isotope in ('U238','Th232'):
            row=rows['GEMsPolyimide_'+isotope]
            vessel=rows['Vessel_'+isotope]
            self.assertEqual(vessel['assay_material'],'SNOAcrylic')
            self.assertEqual(vessel['activity'],row['activity'])
            self.assertEqual(vessel['provenance'],row['provenance'])
            self.assertAlmostEqual(row['activity'],assay_activity(isotope,1.1),places=18)
            self.assertTrue(GEM_PROVENANCE[isotope]['upper_limit'])
            self.assertEqual(GEM_PROVENANCE[isotope]['confidence_level'],.95)
            self.assertEqual(LENS_PROVENANCE[isotope]['confidence_level'],.90)
        self.assertFalse(GEM_PROVENANCE['K40']['measured'])
        self.assertEqual(GEM_PROVENANCE['K40']['assumed_activity_Bq_kg'],0.)
        self.assertEqual(Decimal('.04')*Decimal('1e-6')*Decimal('30.5')*Decimal('1'),
                         Decimal(str(LENS_PROVENANCE['activity_uncertainty_Bq_piece']['K40'])))
        for section in ('gem_core','vessel','lens'):
            bad=copy.deepcopy(matrix)
            bad['provenance'][section]['U238']['confidence_level']=.68
            with self.assertRaisesRegex(ValueError,'provenance'):validate_matrix(bad)
        for mass,source in [(3.843,LENS_PROVENANCE['mass_source']),(1.,'unspecified')]:
            bad=copy.deepcopy(matrix)
            bad['provenance']['lens'].update(reference_mass_kg_per_piece=mass,mass_source=source)
            with self.assertRaisesRegex(ValueError,'per-lens provenance'):validate_matrix(bad)
        bad=copy.deepcopy(matrix)
        next(r for r in bad['contributions'] if r['id']=='Vessel_U238')['activity']=1.31e-7
        with self.assertRaisesRegex(ValueError,'activity'):validate_matrix(bad)
        for isotope,value in [('U238',.000296),('Th232',5.69e-5)]:
            bad=copy.deepcopy(matrix)
            next(r for r in bad['contributions'] if r['id']=='GEMsPolyimide_'+isotope)['activity']=value
            with self.assertRaisesRegex(ValueError,'activity'):validate_matrix(bad)
        doc=(rt.REPO/'docs/STUDY_SOURCES.md').read_text()
        for component in {r['component'] for r in rows.values()}:
            self.assertIn('| '+component+' |',doc)
        self.assertIn('**22 material',doc)
        self.assertIn('**24 contributions**',doc)
        for row in rows.values():
            # Every active nominal activity must appear in the at-a-glance table.
            table_line=next(line for line in doc.splitlines() if line.startswith('| '+row['component']+' |'))
            cell=table_line.split('|')[4+('U238','Th232','K40').index(row['chain_start']['name'])]
            nominal=re.sub(r'\s*±[^)]*','',cell).translate(str.maketrans('','','<() '))
            self.assertEqual(Decimal(nominal),Decimal(str(row['activity'])))

    def test_previous_v4_matrix_cannot_be_reweighted_or_resumed(self):
        from fixtures import campaign_fixture
        from study.campaign import validate_campaign
        from study.analyze import analyze
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);output=root/'campaign'
            config,matrix,campaign=campaign_fixture(output,MODEL)
            # A self-consistent earlier v4 matrix still cannot acquire the new assay.
            matrix['provenance'].pop('gem_core')
            campaign['identity']['matrix']=matrix
            campaign['fingerprint']=rt.object_digest(campaign['identity'])
            rt.save(output/'matrix.json',matrix)
            campaign['snapshots']['matrix.json']=rt.digest(output/'matrix.json')
            rt.save(output/'campaign.json',campaign)
            before={p:p.read_bytes() for p in output.rglob('*') if p.is_file()}
            with self.assertRaisesRegex(ValueError,'SNO acrylic provenance'):validate_campaign(output)
            report=root/'report'
            with self.assertRaisesRegex(ValueError,'SNO acrylic provenance'):analyze(output,report)
            self.assertFalse(report.exists())
            build=root/'build';build.mkdir()
            for name in ('rdecay01','geometry_quantities'):(build/name).touch()
            args=simulate.parser().parse_args(['--build',str(build),'--output',str(output)])
            with patch.object(rt,'invoke',side_effect=AssertionError('Must not launch')):
                with self.assertRaisesRegex(ValueError,'identity changed'):simulate.run(args)
            self.assertEqual(before,{p:p.read_bytes() for p in output.rglob('*') if p.is_file()})

    def test_old_campaign_rejected_before_writes_or_transport(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);output=root/'campaign';output.mkdir();build=root/'build';build.mkdir()
            for name in ('rdecay01','geometry_quantities'):(build/name).touch()
            rt.save(output/'campaign.json',dict(identity=dict(config=dict(model='cygno-acrylic-v3'))))
            before={p:p.read_bytes() for p in output.rglob('*') if p.is_file()}
            args=simulate.parser().parse_args(['--build',str(build),'--output',str(output)])
            with patch.object(rt,'invoke',side_effect=AssertionError('Must not launch')):
                with self.assertRaisesRegex(ValueError,'new physics'):simulate.run(args)
            self.assertEqual(before,{p:p.read_bytes() for p in output.rglob('*') if p.is_file()})
            from external.study import simulate as ext
            from types import SimpleNamespace
            args=SimpleNamespace(config=rt.REPO/'external/config/hall-c-gamma-2026-proxy.json',
                build=build, output=output, model=None, primaries=None, seed=None,
                shield=None, output_mode=None, dry_run=False, retry_failed=False)
            with patch.object(rt,'invoke',side_effect=AssertionError('Must not launch')):
                with self.assertRaisesRegex(ValueError,'new physics'):ext.run(args)
            self.assertEqual(before,{p:p.read_bytes() for p in output.rglob('*') if p.is_file()})


@unittest.skipUnless(os.environ.get('CYGNO_ACRYLIC_BUILD'),'Set CYGNO_ACRYLIC_BUILD for constructed geometry')
class V4GeometryTests(unittest.TestCase):
    def test_constructed_geometry_export_and_unchanged_optics(self):
        build=Path(os.environ['CYGNO_ACRYLIC_BUILD'])
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for layout,count in [('legacy-25x3',75),('cygno-5x5x3-v1',75),('cygno-11x7-v1',77)]:
                exports={};audits={}
                for mode,model in [('internal','cygno-acrylic-v3'),('internal',MODEL),('external',MODEL)]:
                    stem=root/f'{layout}-{mode}-{model}';table=stem.with_suffix('.tsv');geometry=stem.with_suffix('.json')
                    flags=['--model',model,'--mode',mode]
                    subprocess.run([str(build/'geometry_quantities'),str(table),layout,str(geometry),*flags],
                                   check=True,capture_output=True,text=True)
                    with table.open() as f:
                        rows={r['component']:r for r in csv.DictReader((l for l in f if not l.startswith('#')),delimiter='\t')}
                    exports[mode,model]=rows
                    audit=stem.with_suffix('.audit.tsv')
                    subprocess.run([str(build/'validation/geometry_audit'),str(audit),'--layout',layout,*flags],
                                   check=True,capture_output=True,text=True)
                    with audit.open() as f:audits[mode,model]=list(csv.DictReader(f,delimiter='\t'))
                    if model!=MODEL:continue
                    d=rt.read(geometry)
                    if mode=='internal':
                        read_quantities(table,layout=layout,model=model,geometry_hash=d['geometry_hash'])
                    counts=dict(Cathode=count,GEMsPolyimide=6*count,GEMsCopper=12*count,RingSupports=2*count,
                                RingStrips=50*count,Resistors=52*count,Lens=4*count,Sensors=4*count,Vessel=1)
                    self.assertEqual({k:int(v['pieces']) for k,v in rows.items()},counts)
                    self.assertEqual(rows['Cathode']['geometry_material'],'G4_Cu')
                    self.assertAlmostEqual(float(rows['Cathode']['mass_kg']),count*.4*60e-6*8960,places=10)
                    self.assertAlmostEqual(float(rows['Cathode']['volume_mm3']),count*500*800*.060,places=7)
                    self.assertEqual(rows['GEMsPolyimide']['geometry_material'],'PMMA')
                    self.assertEqual(rows['Vessel']['geometry_material'],'PMMA')
                    self.assertAlmostEqual(float(rows['Vessel']['density_g_cm3']),1.190)
                    self.assertAlmostEqual(float(rows['GEMsPolyimide']['mass_kg']),6*count*.0238,places=10)
                    for row in rows.values():
                        self.assertAlmostEqual(float(row['volume_mm3'])*float(row['density_g_cm3'])*1e-6,
                                               float(row['mass_kg']),places=9)
                self.assertEqual(exports['internal',MODEL],exports['external',MODEL])
                self.assertEqual([r for r in audits['internal',MODEL] if r['logical']!='World'],
                                 [r for r in audits['external',MODEL] if r['logical']!='World'])
                old=audits['internal','cygno-acrylic-v3'];new=audits['internal',MODEL]
                self.assertEqual(len(new),count*137+2)
                self.assertFalse(any(r['logical'] in ('CathodesPolyimide','CathodesCopper') for r in new))
                cathodes=[r for r in new if r['logical']=='Cathode']
                self.assertEqual(len(cathodes),count)
                self.assertTrue(all(abs(float(r['zmax'])-.030)<1e-12 for r in cathodes))
                self.assertEqual([r for r in old if r['logical'] not in ('CathodesPolyimide','CathodesCopper','Vessel')],
                                 [r for r in new if r['logical'] not in ('Cathode','Vessel')])
                old_vessel=exports['internal','cygno-acrylic-v3']['Vessel']
                vessel=exports['internal',MODEL]['Vessel']
                self.assertEqual(vessel['volume_mm3'],old_vessel['volume_mm3'])
                self.assertAlmostEqual(float(vessel['mass_kg'])/float(old_vessel['mass_kg']),1.190/8.96)
                old_wall=next(r for r in old if r['logical']=='Vessel')
                new_wall=next(r for r in new if r['logical']=='Vessel')
                self.assertEqual(old_wall | {'material':'PMMA'},new_wall)
                self.assertEqual(exports['internal','cygno-acrylic-v3']['Lens'],exports['internal',MODEL]['Lens'])

if __name__=='__main__':unittest.main()
