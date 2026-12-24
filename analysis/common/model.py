"""The only analysis group model. Times/provenance never select canonical spectra."""
from dataclasses import dataclass, field

@dataclass
class GroupVolume:
    energy: float
    x: float
    y: float
    z: float
    first_hit_time_ns: float | None = None

@dataclass
class Group:
    event: int
    particle: str
    nucleus: str
    process: str
    group_index: int = 0
    volumes: dict[int, GroupVolume] = field(default_factory=dict)
    step_count: int = 0
    track_count: int = 0
    tracks: set[int] = field(default_factory=set, compare=False, repr=False)  # only while grouping raw steps

    def add(self, volume, energy, x, y, z, time=None, track=None):
        self.step_count += 1
        if track is not None:
            self.tracks.add(track)
            self.track_count = len(self.tracks)
        if volume in self.volumes:
            self.volumes[volume].energy += energy
        else:
            self.volumes[volume] = GroupVolume(energy, x, y, z, time)
