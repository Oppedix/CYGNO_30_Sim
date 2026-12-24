"""Reconstruct canonical objects; never regroup compact data.

Merge the two sorted tree streams by event; validate keys, ordering, counts and
foreign keys before exposing that event. Memory is bounded by one event plus two
uproot chunks.
"""
from ctypes import c_float
from itertools import groupby
import math
from analysis.common.io import rows
from analysis.compact.io import BOX
from analysis.common.model import Group, GroupVolume
from study.source_matrix import require, LAYOUT_MODULE_COUNTS


def event_rows(tree, requested, step_size):
    last = -1
    for event, batch in groupby(rows(tree, step_size), lambda row: row['EventNumber']):
        require(last < event < requested and event >= 0, 'Invalid/out-of-order compact event')
        last = event
        yield event, list(batch)


def reconstruct(event, data, layout):
    groups = {}
    for row in data['Groups']:
        key = row['GroupIndex']
        require(key == len(groups), 'Duplicate/out-of-order GroupIndex')
        require(row['ParticleName'] in ('e-','e+','alpha'), 'Invalid group particle')
        require(row['StepCount'] >= row['TrackCount'] > 0 and
                row['StepCount'] >= row['VolumeCount'] > 0, 'Invalid group counts')
        groups[key] = Group(event, row['ParticleName'], row['Nucleus'], row['ProcessType'],
                            group_index=key, step_count=row['StepCount'], track_count=row['TrackCount'])
    previous = (-1,-1)
    for row in data['GroupVolumes']:
        key = row['GroupIndex']
        require(key in groups, 'Orphan group volume')
        group = groups[key]
        volume = row['VolumeNumber']
        order = row['VolumeOrder']
        require((key,order) > previous and order==len(group.volumes), 'Invalid VolumeOrder')
        require(volume not in group.volumes, 'Duplicate group/volume key')
        require(0 <= volume < 2*LAYOUT_MODULE_COUNTS[layout], 'Invalid compact gas copy')
        values = [row[k] for k in ('EnergyDeposit','x_first','y_first','z_first','FirstHitTime_ns')]
        require(all(math.isfinite(v) for v in values), 'Nonfinite group volume')
        box = [row[k] for k in BOX]
        require(all(a <= c_float(v).value <= b for a,v,b in zip(box[:3],values[1:4],box[3:])),
                'First position outside the group box')
        group.volumes[volume] = GroupVolume(*values, tuple(box[:3]), tuple(box[3:]))
        previous = (key,order)
    for row in data['Groups']:
        require(len(groups[row['GroupIndex']].volumes)==row['VolumeCount'], 'Group relationship count mismatch')
    return list(groups.values())


def groups(trees, requested, layout, step_size='64 MB'):
    streams = {name: iter(event_rows(tree, requested, step_size)) for name,tree in trees.items()}
    pending = {name: next(stream,None) for name,stream in streams.items()}
    while any(value is not None for value in pending.values()):
        event = min(value[0] for value in pending.values() if value is not None)
        data = {name: value[1] if value is not None and value[0]==event else []
                for name,value in pending.items()}
        yield from reconstruct(event,data,layout)
        for name,value in pending.items():
            if value is not None and value[0]==event:
                pending[name]=next(streams[name],None)
