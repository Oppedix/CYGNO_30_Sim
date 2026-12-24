"""External identity checks, then the internal raw/compact reader and grouping."""
import math
from analysis.common.inputs import canonical_input
from analysis.common.io import OUTPUT_SCHEMA_VERSION, tree
from external.study.config import PHYSICS
from study.source_matrix import require

SIMULATION_SCHEMA=dict.fromkeys(('Mode','Shielding','PhysicsList','SourceHash','ExternalGeometryHash'),'string')|{'SourceRadius_mm':'float64'}
# Written by external transport before it used the internal grouping.
RETIRED_PROCESSING='external-track-volumes-v1'


def refuse_retired(file):
    if 'OutputMetadata' in file:
        values=file['OutputMetadata'].arrays(library='np')
        require('CompactProcessingVersion' not in values or values['CompactProcessingVersion'][0]!=RETIRED_PROCESSING,
                'this external campaign uses the retired per-track grouping (external-track-volumes-v1); '
                'run a fresh external campaign with the current build')


def canonical(file,campaign,geometry,step_size='64 MB',reference_sink=None):
    """Same return as analysis.common.inputs.canonical_input: (accounting, groups, provenance)."""
    refuse_retired(file)
    identity=campaign['identity'];cfg=identity['config']
    expected=dict(layout=cfg['layout'],model=cfg.get('model','cygno-300elj-v2'),source_policy='environmental-surface-v1',
                  geometry_hash=identity['environment']['geometry_hash'])
    result=canonical_input(file,expected,cfg['primaries'],geometry,step_size,cfg['output_mode'],OUTPUT_SCHEMA_VERSION,reference_sink)
    values=tree(file,'SimulationMetadata',SIMULATION_SCHEMA,one=True).arrays(library='np')
    expected_sim=dict(Mode='external',Shielding=cfg['shield'],PhysicsList=PHYSICS,SourceHash=identity['environment']['source_hash'],
                      ExternalGeometryHash=identity['external_geometry_hash'],SourceRadius_mm=identity['source_radius_mm'])
    require(all(values[k][0]==v for k,v in expected_sim.items()),'External transport metadata mismatch')
    require(math.isfinite(identity['source_radius_mm']) and identity['source_radius_mm']>0,'Invalid source surface')
    require(result[0]==campaign['accounting'],'ROOT/manifest accounting mismatch')
    return result
