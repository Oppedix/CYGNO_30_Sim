"""One group per electron: the independent Python version of CompactAccumulator.hh.

A group is one e-, e+ or alpha plus every electron it knocks out, directly or through
other electrons. docs/ANALYSIS.md compares this with the grouping rule of the thesis.
"""
from itertools import groupby
from analysis.common.model import Group

FIELDS = ('EventNumber', 'ParticleName', 'Nucleus', 'ProcessType', 'VolumeNumber',
          'EnergyDeposit', 'x_hits', 'y_hits', 'z_hits', 'ParticleID', 'ParentID')


def steps(chunks):
    for chunk in chunks:
        times = chunk['GlobalTime_ns'] if 'GlobalTime_ns' in chunk else [None]*len(chunk['EventNumber'])
        yield from zip(*(chunk[f] for f in FIELDS), times)


def groups(chunks):
    for event, rows in groupby(steps(chunks), lambda row: row[0]):
        found = []
        by_track = {}   # track -> its group
        by_parent = {}  # parent without a group -> group of the electrons it knocked out
        by_start = {}   # (parent, process, point) -> group of the electrons made together there
        for _, particle, nucleus, process, volume, energy, x, y, z, track, parent, time in rows:
            if particle not in ('e-', 'e+', 'alpha'):
                continue
            group = by_track.get(track)
            if group is None:
                start = (parent, process, x, y, z)
                ionization = process.endswith('Ioni')
                if ionization:
                    group = by_track.get(parent) or by_parent.get(parent)
                elif particle != 'alpha':
                    group = by_start.get(start)
                if group is None:
                    group = Group(int(event), str(particle), str(nucleus), str(process), group_index=len(found))
                    found.append(group)
                    if ionization:
                        by_parent[parent] = group
                    elif particle != 'alpha':
                        by_start[start] = group
                by_track[track] = group
            group.add(int(volume), float(energy), float(x), float(y), float(z),
                      None if time is None else float(time), int(track))
        yield from found
