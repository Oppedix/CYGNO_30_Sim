"""v5 detector contract: Lobre lenses, open optics activities and scenario files."""
import copy
import csv
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from study import runtime as rt, simulate
from study.source_matrix import (read_matrix, validate_matrix, validate_matrix_model, read_quantities,
                                 with_gas_backgrounds, SCENARIO_COMPONENTS, COPPER_ASSUMPTION, LENS_ACTIVITIES, PMMA_ACTIVITIES)

MODEL = 'cygno-optics-v5'
STUDY = rt.REPO/'config/study'
ISOTOPES = ('U238','Th232','K40')


class V5SpecificationTests(unittest.TestCase):
    def test_matrix_leaves_exactly_the_optics_open(self):
        matrix=read_matrix(STUDY/'cygno-radioassay-v5.json')
        rows={r['id']:r for r in matrix['contributions']}
        self.assertEqual(len(rows),33)
        self.assertEqual({i for i,r in rows.items() if 'activity' not in r},
                         {f'{c}_{i}' for c in SCENARIO_COMPONENTS for i in ISOTOPES})
        old={r['id']:r for r in read_matrix(STUDY/'cygno-radioassay-v4.json')['contributions'] if r['component']!='Lens'}
        self.assertEqual(old,{i:rows[i] for i in old})
        for isotope in ('U238','Th232'):
            barrel,vessel=rows['LensBarrel_'+isotope],rows['Vessel_'+isotope]
            self.assertEqual(barrel|dict(id=vessel['id'],component='Vessel',category='Vessel'),vessel)
        self.assertEqual({rows[c+'_K40']['category'] for c in ('LensSilica','LensPMMA','LensPC')},{'Camera Lenses'})
        self.assertEqual((rows['Windows_K40']['category'],rows['LensBarrel_U238']['category']),('Windows','Lens Barrels'))
        gas=with_gas_backgrounds(matrix)
        self.assertEqual((len(validate_matrix(gas)['contributions']),gas['matrix_id']),(35,'cygno-radioassay-v5-gas-v1'))
        validate_matrix_model(matrix,MODEL)
        with self.assertRaisesRegex(ValueError,'matrix/transport'):validate_matrix_model(matrix,'cygno-copper-cathode-v4')
        for contribution,change in [('LensPC_U238',dict(activity=1e-6)),('LensBarrel_U238',dict(activity=1e-6)),
                                    ('Windows_K40',dict(activity_basis='table-value'))]:
            bad=copy.deepcopy(matrix)
            next(r for r in bad['contributions'] if r['id']==contribution).update(change)
            with self.assertRaises(ValueError):validate_matrix(bad)
        for name in ('samuele','cygno-11x7-v5'):self.assertEqual(rt.load_config(STUDY/f'{name}.json')['model'],MODEL)
        with patch('builtins.print') as printed:self.assertEqual(simulate.run(simulate.parser().parse_args(['--list'])),0)
        self.assertEqual(printed.call_count,33)

    def test_scenarios_fill_the_open_rows(self):
        scenarios={n:rt.read(STUDY/'scenarios'/f'{n}.json') for n in ('measured','optimistic')}
        expected={'measured':dict(LensSilica=(6.2e-4,3.3e-4,8e-3),LensPMMA=(1.5e-3,1e-3,1.6e-2),
                                  LensPC=(7e-4,3e-4,7e-3),Windows=(1.5e-3,1e-3,1.6e-2)),
                  'optimistic':dict.fromkeys(('LensPMMA','LensPC','Windows'),tuple(PMMA_ACTIVITIES[i] for i in ISOTOPES))|
                               dict(LensSilica=tuple(LENS_ACTIVITIES[i] for i in ISOTOPES))}
        for name,document in scenarios.items():
            self.assertEqual((document['scenario_id'],document['detector_model']),(name,MODEL))
            self.assertEqual({k:v['activity_Bq_kg'] for k,v in document['activities'].items()},
                             {f'{c}_{i}':a for c,values in expected[name].items() for i,a in zip(ISOTOPES,values)})
            for value in document['activities'].values():
                self.assertTrue(value['basis'] and value['source'] and type(value['upper_limit']) is bool)
        self.assertEqual({k for k,v in scenarios['measured']['activities'].items() if v['upper_limit']},
                         {'LensSilica_U238','LensSilica_Th232','LensPMMA_K40','Windows_K40'})
        for isotope in ISOTOPES:
            self.assertIn('ASSUMPTION',scenarios['optimistic']['activities']['LensPC_'+isotope]['basis'])

    def test_python_analysis_refuses_v5(self):
        from fixtures import campaign_fixture
        from study.analyze import analyze
        from test_external import fixture
        from external.analysis.analyze import analyze as analyze_external
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            campaign_fixture(root/'internal',MODEL)
            fixture(root/'external',model=MODEL)
            for run,name in ((analyze,'internal'),(analyze_external,'external')):
                with self.assertRaisesRegex(ValueError,'does not support cygno-optics-v5'):run(root/name,root/'report')
                self.assertFalse((root/'report').exists())

    def test_documented_sources(self):
        doc=(rt.REPO/'docs/SOURCES.md').read_text()
        for row in read_matrix(STUDY/'cygno-radioassay-v5.json')['contributions']:
            self.assertIn('| '+row['component']+' |',doc)
            if 'activity' in row:
                line=next(l for l in doc.splitlines() if l.startswith('| '+row['component']+' |'))
                cell=line.split('|')[4+ISOTOPES.index(row['chain_start']['name'])]
                self.assertEqual(float(cell.replace('<','')),row['activity'],row['id'])
        self.assertIn('**33 material',doc)
        self.assertIn('**35 contributions**',doc)
        self.assertEqual(read_matrix(STUDY/'cygno-radioassay-v5.json')['provenance']['copper_assumption'],COPPER_ASSUMPTION)
        for name in ('README.md','internal/README.md','docs/SOURCES.md','docs/KNOWN_ISSUES.md'):
            self.assertIn(COPPER_ASSUMPTION,(rt.REPO/name).read_text(),name)


@unittest.skipUnless(os.environ.get('CYGNO_ACRYLIC_BUILD'),'Set CYGNO_ACRYLIC_BUILD for constructed geometry')
class V5GeometryTests(unittest.TestCase):
    def test_interior_and_layout_rules(self):
        build=Path(os.environ['CYGNO_ACRYLIC_BUILD'])
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for layout,count in [('legacy-25x3',75),('cygno-11x7-v1',77)]:
                audits={};geometries={}
                for model in ('cygno-copper-cathode-v4',MODEL):
                    stem=str(root/f'{layout}-{model}');table,geometry,audit=(Path(stem+s) for s in ('.tsv','.json','.audit'))
                    subprocess.run([str(build/'geometry_quantities'),str(table),layout,str(geometry),'--model',model,'--gas-bkg','yes'],
                                   check=True,capture_output=True)
                    subprocess.run([str(build/'validation/geometry_audit'),str(audit),'--layout',layout,'--model',model],
                                   check=True,capture_output=True)
                    geometries[model]=rt.read(geometry)
                    with audit.open() as f:audits[model]=list(csv.DictReader(f,delimiter='\t'))
                quantities=read_quantities(table,layout=layout,model=MODEL,geometry_hash=rt.geometry_hash(),gas_bkg=True)
                self.assertEqual({k:v['pieces'] for k,v in quantities.items()},dict(Cathode=count,GEMsPolyimide=6*count,
                    GEMsCopper=12*count,RingSupports=2*count,RingStrips=50*count,Resistors=52*count,Vessel=1,Sensors=8*count,
                    LensSilica=32*count,LensPMMA=40*count,LensPC=24*count,LensBarrel=8*count,Windows=8*count,Gas=2*count))
                outside=('World','Vessel','VesselGas','Port','Window','Lens','LensBarrel','Sensor',*(f'LensL{i}' for i in range(1,13)))
                old,new=([r for r in audits[m] if r['logical'] not in outside] for m in ('cygno-copper-cathode-v4',MODEL))
                # Same interior as v4, except that the field cage is centred on the gas.
                cage=lambda r:r['logical'] in ('RingStrip','RingSupport')
                self.assertEqual([r for r in old if not cage(r)],[r for r in new if not cage(r)])
                moved=('x','y','shape')
                self.assertEqual(*([{k:v for k,v in r.items() if k not in moved} for r in rows if cage(r)] for rows in (old,new)))
                centres={int(r['copy']):(r['x'],r['y']) for r in new if r['logical']=='Cathode'}
                for r in new:
                    if cage(r):self.assertEqual((r['x'],r['y']),centres[int(r['copy'])%count],r['name'])
                self.assertEqual(geometries[MODEL]|dict(model=0),geometries['cygno-copper-cathode-v4']|dict(model=0))
            for command in (['rdecay01','--layout','cygno-5x5x3-v1'],['geometry_quantities',str(root/'x.tsv'),'cygno-5x5x3-v1']):
                result=subprocess.run([str(build/command[0]),*command[1:]],capture_output=True,text=True)
                self.assertNotEqual(result.returncode,0)
                self.assertIn('cygno-optics-v5 requires a single-plane layout',result.stderr)
            (root/'probe.mac').write_text('/control/echo PROBE\n')
            log=subprocess.run([str(build/'rdecay01'),'probe.mac'],cwd=root,check=True,capture_output=True,text=True).stdout
            self.assertIn('CYGNO layout=cygno-11x7-v1 detector_model=cygno-optics-v5',log)

if __name__=='__main__':unittest.main()
