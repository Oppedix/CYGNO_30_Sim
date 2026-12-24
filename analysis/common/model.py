"""The only analysis group model. Times/provenance never select canonical spectra."""
from ctypes import c_float
from dataclasses import dataclass, field

@dataclass
class GroupVolume:
    energy: float
    x: float
    y: float
    z: float
    first_hit_time_ns: float | None = None
    # Smallest box around the starts of all steps, in single precision like the files.
    low: tuple[float, float, float] | None = None
    high: tuple[float, float, float] | None = None

    def __post_init__(self):
        if self.low is None:
            self.low = self.high = tuple(c_float(v).value for v in (self.x, self.y, self.z))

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
            known = self.volumes[volume]
            known.energy += energy
            point = tuple(c_float(v).value for v in (x, y, z))
            known.low = tuple(map(min, known.low, point))
            known.high = tuple(map(max, known.high, point))
        else:
            self.volumes[volume] = GroupVolume(energy, x, y, z, time)
