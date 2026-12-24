#!/usr/bin/env python3
"""External campaign (or join) through the internal analysis: e-/e+ groups, fiducial cut, tables, figures."""
import argparse
import importlib.metadata
from pathlib import Path
import sys
import tempfile
if __package__ in (None,''):
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from external.study.simulate import check_campaign
from study import runtime as rt
from study.source_matrix import require


def runs(source):
    """(record, [(id, campaign, ROOT path, geometry)], generated). A join lists its verified member campaigns."""
    record=rt.read(source/'campaign.json')
    if 'external_join_version' in record:
        from external.merge.merge import verify
        record=verify(source)
        return record,[(f"{m['campaign']['identity']['config']['id']}_m{i+1}",m['campaign'],Path(m['root_path']),
                        rt.read(Path(m['path'])/'geometry.json')) for i,m in enumerate(record['members'])],record['generated_primaries']
    campaign,data=check_campaign(source)
    return campaign,[(campaign['identity']['config']['id'],campaign,data,rt.read(source/'geometry.json'))],campaign['accounting']['GeneratedPrimaries']


def analyze(source,output,step_size='64 MB'):
    import uproot
    from analysis.common.spectra import accumulate,summarize
    from analysis.common.reporting import render
    from external.analysis.io import canonical
    from study.analyze import analysis_source_state
    source,output=source.resolve(),output.resolve()
    require(not output.exists(),'Analysis output must be a new directory; previous results are never overwritten')
    require(not output.is_relative_to(source),'Analysis output must be outside the campaign')
    record,members,generated=runs(source)
    first=members[0][1];cfg=first['identity']['config']
    require(cfg.get('model')!='cygno-optics-v5',
            'Python analysis does not support cygno-optics-v5; use analysis/common_c++/AnalyzeCompactCampaign')
    category='External '+cfg['particle']
    # One flux scale for every run: pooled primaries, never a sum of normalized spectra.
    scale=first['incident_rate_s']*31536000/generated
    results,inputs,raw_reference=[],{},[]
    for run_id,campaign,data,geometry in members:
        row=dict(id=run_id,category=category)
        checksum=rt.digest(data);reference=[]
        with uproot.open(data,array_cache=None) as file:
            accounting,stream,provenance=canonical(file,campaign,geometry,step_size,reference.append)
            counts,histogram,processed=accumulate(stream,geometry)
        require(rt.digest(data)==checksum,'Data file changed during analysis')
        inputs[run_id]=dict(path=str(data),sha256=checksum,accounting=accounting,processed_groups=processed,**provenance)
        results.append((row,scale,counts,histogram))
        if reference:raw_reference.append((row,scale,reference[0][0],reference[0][1]))
        print(f'Validated and processed {run_id}: {processed} groups',flush=True)
    summary=dict(schema_version=1,stage='analysis',campaign_fingerprint=record['fingerprint'],
        campaign_identity=first['identity'],mode='external',coverage=f'{len(members)}/{len(members)}',complete_matrix=True,
        scientific_validity=cfg['scientific_status'],
        external=dict(category=category,particle=cfg['particle'],shield=cfg['shield'],runs=len(members),
                      incident_rate_s=first['incident_rate_s'],generated_primaries=generated,scale_per_year=scale,
                      normalization='scale = incident_rate_s * 31536000 / generated primaries (summed over runs)'),
        limitations=['Rates count historical e-/e+ groups (internal convention), not primaries or events.',
            'Compact groups keep only e-, e+ and alpha steps: neutron-induced nuclear recoils are not in this analysis.',
            'Historical grouping and first-position fiducialization retained; group Poisson errors are not primary-level errors.',
            'Flux, spectrum shape and shield model uncertainties are not included.'],
        inputs=inputs,python=sys.version,analysis_source=analysis_source_state(),
        packages={name:importlib.metadata.version(name) for name in ('uproot','awkward','numpy','matplotlib')},
        step_size=step_size,processing_version='event-boundaries-and-eof-v2')
    spectra=summarize(results)
    if raw_reference:
        require(len(raw_reference)==len(results),'Mixed both-mode parity coverage')
        require(summarize(raw_reference)==spectra,'Normalized raw/compact campaign mismatch')
        summary['normalized_parity']=dict(status='passed',comparison='exact',
            checks=['contribution counts/rates/variances','category sums/densities/flows'])
    output.parent.mkdir(parents=True,exist_ok=True)
    # Publish only a fully written report; failures never leave plausible final output.
    with tempfile.TemporaryDirectory(prefix='.cygno-analysis-',dir=output.parent) as directory:
        staged=Path(directory)/'report';staged.mkdir()
        rt.save(staged/'spectra.json',spectra)
        rt.save(staged/'campaign.json',record)
        render(staged,spectra,summary)
        summary['output_sha256']=rt.artifacts(staged)
        rt.save(staged/'analysis-manifest.json',summary)
        require(not output.exists(),'Analysis output appeared during processing')
        staged.rename(output)
    print(f'External analysis: {len(members)} run(s), {generated} primaries; {output}')
    return summary


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',type=Path,required=True,help='External campaign or join directory')
    p.add_argument('--output',type=Path,required=True,help='New report directory')
    p.add_argument('--step-size',default='64 MB',help='uproot memory budget per chunk (default: 64 MB)')
    a=p.parse_args()
    try:analyze(a.input,a.output,a.step_size);return 0
    except (ValueError,RuntimeError,OSError,KeyError,ImportError) as e:
        print('External analysis: '+str(e),file=sys.stderr);return 1
if __name__=='__main__':sys.exit(main())
