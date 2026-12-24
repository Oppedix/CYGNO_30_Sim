"""Small semantic oracle for compact topology; historical spectra stay unchanged.

Consumes ordered canonical Groups, buffering only one event. Unlike spectra.py,
this opt-in study requires finite stored times; legacy raw None times are errors.
"""
from itertools import groupby
import math
from analysis.common.spectra import fiducial

SELECTIONS = ('no_cut', 'fiducial_20mm', 'fiducial_20mm_prompt_single_site')


def active_volumes(group):
    """Positive TOTAL volume deposits only; a zero-energy touch is not a site."""
    return [volume for volume in group.volumes.values() if volume.energy > 0]


def box_distance(site, partner):
    """From the first position of the partner to the box of the site; 0 inside."""
    return math.sqrt(sum(max(low-p, p-high, 0.)**2 for low, p, high in
                         zip(site.low, (partner.x, partner.y, partner.z), site.high)))


def selection_decisions(groups, geometry, coincidence_ns=1., multisite_distance_mm=10.):
    """Yield (Group, three nested flags), retaining input order, including non-ER.

    A site is an active volume of a group: its first position and time (not necessarily
    of the first positive step) and the box around all its steps. The site of another ER
    group vetoes the candidate if it is prompt with one of the candidate's sites and starts
    outside all their boxes, farther than the given distance. Partners need not be
    fiducial. No MC truth is used.
    """
    if not math.isfinite(coincidence_ns) or coincidence_ns <= 0:
        raise ValueError('coincidence_ns must be positive and finite')
    if not math.isfinite(multisite_distance_mm) or multisite_distance_mm <= 0:
        raise ValueError('multisite_distance_mm must be positive and finite')
    previous_event = -1
    for event, batch in groupby(groups, lambda group: group.event):
        if event <= previous_event:
            raise ValueError('Groups must be ordered by increasing EventNumber')
        previous_event = event
        event_groups = list(batch)
        sites = []
        for group in event_groups:
            er = group.particle in ('e-', 'e+')
            if er:
                for volume in group.volumes.values():
                    values = (volume.energy, volume.x, volume.y, volume.z, volume.first_hit_time_ns)
                    if any(value is None or not math.isfinite(value) for value in values):
                        raise ValueError('Topology requires finite positions, energy and stored times')
            sites.append(active_volumes(group) if er else [])
        for i, group in enumerate(event_groups):
            er = group.particle in ('e-', 'e+')
            inside = er and fiducial(group, geometry)
            partners = [p for j, other in enumerate(sites) if j != i for p in other]
            single_site = inside and not any(
                any(abs(own.first_hit_time_ns - p.first_hit_time_ns) <= coincidence_ns for own in sites[i])
                and min(box_distance(own, p) for own in sites[i]) > multisite_distance_mm
                for p in partners)
            yield group, (er, inside, single_site)
