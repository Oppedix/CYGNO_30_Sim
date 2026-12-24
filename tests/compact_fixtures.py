"""Tiny synthetic fixtures. Production writers are exercised separately by C++ replay."""
import numpy as np
import uproot
from fixtures import chunk, raw_fixture
from analysis.raw.io import HITS_SCHEMA
from analysis.raw.preprocess import groups
from analysis.common.io import FORMAT_SCHEMA, TIMING_DEFINITION, PROCESSING_VERSION, OUTPUT_SCHEMA_VERSION
from analysis.compact.io import BOX, SCHEMAS


def difficult_rows():
    """Steps in Geant4 order; the comment gives the group each one belongs to."""
    rows=[]
    def add(event,track,parent,particle,process='RadioactiveDecay',nucleus='A',**kw):
        rows.append(dict(EventNumber=event,ParticleID=track,ParentID=parent,ParticleName=particle,
            ParticleTag={'e-':0,'e+':1,'gamma':2,'alpha':3}.get(particle,-1),
            ProcessType=process,Nucleus=nucleus,GlobalTime_ns=17.,**kw))
    add(0,1,0,'gamma');add(0,2,0,'nu_e')             # ignored
    add(0,3,0,'alpha',EnergyDeposit=0,x_hits=40)      # 0
    add(0,3,0,'alpha',VolumeNumber=1)                 # 0
    add(0,4,0,'e-',EnergyDeposit=.002)                # 1: an electron ...
    add(0,20,3,'e-','ionIoni','B')                    # 0: knocked out by the alpha
    add(0,9,8,'e-','phot','C',x_hits=50)              # 2: photon absorbed elsewhere
    add(0,11,9,'e+','eIoni',x_hits=51)                # 2
    add(0,5,4,'e-','eIoni',x_hits=99,EnergyDeposit=0) # 1: ... whose track goes on after the photon
    add(0,6,5,'e-','eIoni','D',VolumeNumber=1)        # 1: knocked out by a knocked-out electron
    add(0,10,8,'e-','phot','C',x_hits=50)             # 2: Auger electron of the same absorption
    add(0,13,1,'e-','compt',x_hits=10)                # 3: one gamma scattering twice ...
    add(0,14,1,'e-','compt',x_hits=20)                # 4: ... makes two groups
    add(0,4,0,'e-',x_hits=7)                          # 1: a track that comes back
    add(1,1,0,'gamma')
    add(1,2,7,'e-','eIoni')                           # 0: the parent never entered the gas ...
    add(1,3,7,'e-','eIoni','B',x_hits=30)             # 0: ... but both have the same one
    add(1,4,9,'e-','eIoni')                           # 1: another absent parent
    add(1,5,1,'e+','conv',x_hits=5);add(1,6,1,'e-','conv',x_hits=5) # 2: pair
    add(1,8,1,'alpha','conv',x_hits=5)                # 3: never merged with electrons
    add(2,1,0,'gamma') # event without groups
    add(3,1,0,'alpha') # last event of the file
    return rows


def timed_chunk(records):
    return chunk(records) | {'GlobalTime_ns': np.array([r.get('GlobalTime_ns',17.) for r in records])}


def tables_from_groups(canonical):
    data={name:[] for name in SCHEMAS}
    for g in canonical:
        data['Groups'].append(dict(EventNumber=g.event,GroupIndex=g.group_index,ParticleName=g.particle,
            Nucleus=g.nucleus,ProcessType=g.process,StepCount=g.step_count,TrackCount=g.track_count,VolumeCount=len(g.volumes)))
        for order,(number,v) in enumerate(g.volumes.items()):
            data['GroupVolumes'].append(dict(EventNumber=g.event,GroupIndex=g.group_index,VolumeOrder=order,
                VolumeNumber=number,EnergyDeposit=v.energy,x_first=v.x,y_first=v.y,z_first=v.z,FirstHitTime_ns=v.first_hit_time_ns,
                **dict(zip(BOX,v.low+v.high))))
    return data


def fixture(path,expected,records=None,mode='both',requested=4,data=None):
    records=difficult_rows() if records is None else records
    canonical=list(groups([timed_chunk(records)]))
    data=tables_from_groups(canonical) if data is None else data
    raw_fixture(path,expected,requested=requested)
    with uproot.update(path) as f:
        del f['Hits']
        if mode!='compact':
            f.mktree('Hits',HITS_SCHEMA)
            if records: f['Hits'].extend(timed_chunk(records))
        if mode!='raw':
            for name,schema in SCHEMAS.items():
                f.mktree(name,schema)
                if data[name]:
                    f[name].extend({k:np.array([r[k] for r in data[name]],dtype=object if kind=='string' else kind)
                                    for k,kind in schema.items()})
        f.mktree('OutputMetadata',FORMAT_SCHEMA)
        f['OutputMetadata'].extend(dict(OutputFormat=[mode],OutputSchemaVersion=np.array([OUTPUT_SCHEMA_VERSION],dtype='int32'),
            TimingDefinition=[TIMING_DEFINITION],CompactProcessingVersion=[PROCESSING_VERSION]))
    return canonical,data
