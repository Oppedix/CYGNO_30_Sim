"""Refraction of real rays through the window and the 12 lens elements of common/LensPrescription.hh."""
import numpy as np

# Optical inputs: not part of the simulation, which has no optical photons.
INDEX = {'LensSilica': 1.457, 'LensPMMA': 1.490, 'LensPC': 1.582}  # near 620 nm
STOP_Z, STOP_RADIUS = 236.7, 33.7  # aperture stop, from the L1 vertex; not built in Geant4


class LightPath:
    """z runs from the L1 vertex towards the sensor; the lens axis is x = y = 0."""
    def __init__(self, geometry):
        d = geometry['dimensions']
        self.gem = -d['lensDistance']
        self.sensor = d['sensorDistance']
        self.surfaces = [(-d['windowThickness'], 0, 1.0, INDEX['LensPMMA'], d['windowRadius']),
                         (0, 0, INDEX['LensPMMA'], 1.0, d['windowRadius'])]
        for e in geometry['lens']:
            n, half = INDEX[e['component']], e['diameter']/2
            self.surfaces += [(e['z'], e['rFront'], 1.0, n, e['dishFront'] or half),
                              (e['z']+e['thickness'], e['rBack'], n, 1.0, e['dishBack'] or half)]

    def trace(self, p, d, end=None, stop=True):
        """Points (rays, crossings, 3) from p along d up to the plane z=end; NaN once a ray is lost."""
        p, d = np.array(p, float), np.array(d, float)
        d /= np.linalg.norm(d, axis=-1, keepdims=True)
        end = self.sensor if end is None else end
        path, stopped = [p], not stop
        plane = lambda p, d, z: p + ((z-p[:, 2])/d[:, 2])[:, None]*d
        for z, radius, n1, n2, clear in self.surfaces:
            if z > end:
                break
            if not stopped and z > STOP_Z:
                at_stop = plane(p, d, STOP_Z)
                p = np.where((np.hypot(at_stop[:, 0], at_stop[:, 1]) > STOP_RADIUS)[:, None], np.nan, p)
                stopped = True
            with np.errstate(invalid='ignore'):
                if radius == 0:
                    p, normal = plane(p, d, z), np.array([0, 0, -1.])
                else:
                    q = p - [0, 0, z+radius]
                    b = np.sum(q*d, -1)
                    p = p + (-b - np.sign(radius)*np.sqrt(b*b-np.sum(q*q, -1)+radius**2))[:, None]*d
                    normal = (p - [0, 0, z+radius])/radius
                p = np.where((np.hypot(p[:, 0], p[:, 1]) > clear)[:, None], np.nan, p)
                eta, c = n1/n2, -np.sum(d*normal, -1, keepdims=True)
                d = eta*d + (eta*c - np.sqrt(1-eta**2*(1-c**2)))*normal
            path.append(p)
        path.append(plane(p, d, end))
        self.direction = d
        return np.stack(path, 1)

    def aim(self, height, at_stop):
        """Slopes dy/dz of the rays from GEM height `height` that cross the stop plane at height `at_stop`."""
        height, at_stop = np.broadcast_arrays(np.asarray(height, float), at_stop)
        start = np.stack([0*height, height, 0*height+self.gem], -1)
        lo, hi = (-height-47)/600, (-height+47)/600
        for _ in range(50):
            mid = (lo+hi)/2
            y = self.trace(start, np.stack([0*mid, mid, 0*mid+1], -1), end=STOP_Z, stop=False)[:, -1, 1]
            # A lost ray left through the rim on the side it was heading to.
            y = np.where(np.isnan(y), np.where(mid > -height/650, np.inf, -np.inf), y)
            lo, hi = np.where(y < at_stop, mid, lo), np.where(y < at_stop, hi, mid)
        return (lo+hi)/2

    def fan(self, height, at_stop):
        slope = self.aim(height, at_stop)
        height = np.broadcast_to(height, slope.shape)
        return self.trace(np.stack([0*slope, height, 0*slope+self.gem], -1), np.stack([0*slope, slope, 0*slope+1], -1))

    def focal_length(self):
        self.trace([[0, .01, self.gem]], [[0, 0, 1]], stop=False)
        return -.01*self.direction[0, 2]/self.direction[0, 1]

    def focus(self):
        """Distance from the L1 vertex where paraxial light from the GEM centre is focused."""
        p = self.trace([[0, 0, self.gem]], [[0, 1e-5, 1]], stop=False)[0, -1]
        return self.sensor - p[1]*self.direction[0, 2]/self.direction[0, 1]

    def seen_heights(self):
        """(height on the sensor, height on the GEM) of the central ray, for heights 0..420 mm."""
        gem = np.linspace(0, 420, 211)
        return np.abs(self.fan(gem, 0.)[:, -1, 1]), gem
