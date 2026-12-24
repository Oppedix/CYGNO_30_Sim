"""Turn render_geometry output into annotated pictures. Coordinates are pixels, y down."""
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image

plt.rcParams.update({'font.family': 'sans-serif', 'font.sans-serif': ['Arial', 'Helvetica', 'DejaVu Sans']})
SS = 2  # rendered pixels per final pixel, along each axis: halve() averages them
CUT_FACE = 1 << 19
INK = '#222222'
# One colour per material, in every picture and in the tables.
MATERIALS = {
    'G4_Cu': ('copper', (190, 118, 56)),
    'LensFusedSilica': ('fused silica', (72, 134, 228)),
    'ResistorFusedSilica': ('fused silica', (72, 134, 228)),
    'PMMA': ('PMMA (acrylic)', (92, 182, 98)),
    'G4_POLYCARBONATE': ('polycarbonate', (152, 92, 194)),
    'G4_Si': ('silicon', (150, 20, 34)),
    'CYGNO_gas': ('He/CF4 gas', (252, 244, 196)),
    'G4_WATER': ('water', (172, 216, 246)),
    'G4_AIR': ('air', (255, 255, 255)),
}


def hexcolour(material):
    return '#%02x%02x%02x' % MATERIALS[material][1]


def basis(view, up=(0, 1, 0)):
    """Right and up vectors of an observer standing in direction `view`."""
    v = np.array(view, float) / np.linalg.norm(view)
    r = np.cross(up, v)
    r /= np.linalg.norm(r)
    return r, np.cross(v, r)


class Frame:
    """An orthographic picture (view or section): size, position in space and scale (mm per final pixel)."""
    def __init__(self, name, w, h, centre, right, up, scale, scale_up=None, layers=None):
        self.name, self.w, self.h, self.layers = name, int(w), int(h), layers
        self.c, self.r, self.u = (np.array(v, float) for v in (centre, right, up))
        self.scale, self.scale_up = scale, scale_up or scale

    def commands(self):
        kind = 'section' if self.layers is None else 'view'
        numbers = [*self.c, *self.r, *self.u, self.scale/SS] + ([self.scale_up/SS] if kind == 'section' else [])
        head = ' '.join([kind, self.name, str(self.w*SS), str(self.h*SS), *(repr(float(x)) for x in numbers)])
        return [head] + ([] if self.layers is None else [c for layer in self.layers for c in ['layer', *layer]] + ['end'])

    def project(self, point):
        d = np.asarray(point, float) - self.c
        return np.array([self.w/2 + d @ self.r/self.scale, self.h/2 - d @ self.u/self.scale_up])


def fit(name, w, h, view, lo, hi, layers, margin=(40, 40, 40, 40), up=(0, 1, 0)):
    """View whose projected box fills the picture inside margin = left, top, right, bottom."""
    r, u = basis(view, up)
    box = [np.array([x, y, z], float) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    a, b = np.array([p @ r for p in box]), np.array([p @ u for p in box])
    left, top, right, bottom = margin
    scale = max(np.ptp(a)/(w-left-right), np.ptp(b)/(h-top-bottom))
    mid_a, mid_b = (a.max()+a.min())/2 - (left-right)/2*scale, (b.max()+b.min())/2 + (top-bottom)/2*scale
    return Frame(name, w, h, mid_a*r + mid_b*u, r, u, scale, layers=layers)


def palette(geometry):
    return np.array([(255, 255, 255)] + [MATERIALS[v['material']][1] for v in geometry['volumes']], float)


def grow(mask, n):
    """Extend a mask by n pixels in the four directions."""
    for _ in range(n):
        out = mask.copy()
        out[1:] |= mask[:-1]; out[:-1] |= mask[1:]; out[:, 1:] |= mask[:, :-1]; out[:, :-1] |= mask[:, 1:]
        mask = out
    return mask


def differs(a, axis, test):
    n = a.shape[axis]
    d = test(np.take(a, range(1, n), axis), np.take(a, range(n-1), axis))
    pad = [(0, 0), (0, 0)]
    pad[axis] = (0, 1)
    return np.pad(d, pad)


def halve(rgb):
    h, w = rgb.shape[0]//2, rgb.shape[1]//2
    return rgb[:2*h, :2*w].reshape(h, 2, w, 2, 3).mean((1, 3))


def shade(folder, frame, geometry):
    """3D view: material colour, light from the upper left, dark lines where the part or the surface bends."""
    a = np.fromfile(f'{folder}/{frame.name}.bin', dtype=[('id', 'u4'), ('n', '3f4'), ('d', 'f4')])
    a = a.reshape(frame.h*SS, frame.w*SS)
    n, cut = a['n'], (a['id'] & CUT_FACE) > 0
    part = a['id'] & ~np.uint32(CUT_FACE)
    light = .2*frame.r + .75*frame.u + .8*np.cross(frame.r, frame.u)
    glow = .55 + .5*np.clip(n @ (light/np.linalg.norm(light)), 0, 1)
    glow[cut] = 1.08  # cut faces are bright and flat
    rgb = np.clip(palette(geometry)[part >> 20]*glow[..., None], 0, 255)
    rgb[part == 0] = 255
    edge = np.zeros(part.shape, bool)
    for axis in (0, 1):
        edge |= differs(part, axis, np.not_equal) | differs(n, axis, lambda p, q: np.sum(p*q, -1) < .85) & (part > 0)
        edge |= differs(cut, axis, np.not_equal)
    # Isolated pixels are not outlines.
    padded = np.pad(edge, 1).astype('u1')
    rgb[edge & (sum(np.roll(padded, (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1))[1:-1, 1:-1] > 2)] *= .3
    return halve(rgb)


def section(folder, frame, geometry, thicken=2, same=None):
    """Material map of a plane. Solids thinner than `thicken` final pixels are widened to be visible;
    `same` maps volumes too close to be told apart onto one."""
    shape = (frame.h*SS, frame.w*SS)
    ids = np.fromfile(f'{folder}/{frame.name}.bin', 'u4').reshape(shape)
    thin = np.fromfile(f'{folder}/{frame.name}.columns.bin', 'u4').reshape(shape)
    ids = np.where(thin > 0, thin, ids)
    volume = ids >> 20
    names = np.array([''] + [v['name'] for v in geometry['volumes']])
    for a, b in (same or {}).items():
        volume[volume == np.flatnonzero(names == a)[0]] = np.flatnonzero(names == b)[0]
    colours = palette(geometry)
    rgb = colours[volume]
    edge = np.zeros(shape, bool)
    for axis in (0, 1):
        edge |= differs(volume, axis, np.not_equal)
    # Outline only between different materials, except the gas regions that touch each other.
    gas = np.isin(names, ['VesselGas', 'GasVolume', 'Port', 'GEMTransferGas'])[volume]
    edge &= ~(gas & np.roll(gas, -1, 0) & np.roll(gas, -1, 1))
    rgb = np.where(edge[..., None], rgb*.45, rgb)
    if thicken:
        foils = [i for i, name in enumerate(names) if name in ('Cathode', 'GEMsCopper', 'GEMsPolyimide', 'RingStrip', 'RingSupport', 'Sensor')]
        for i in sorted(foils, key=lambda i: names[i] in ('RingStrip', 'GEMsCopper')):
            mask = volume == i
            if mask.any():
                rgb[grow(mask, thicken*SS//2)] = colours[i]*.85
    return halve(rgb)


class Canvas:
    problems = []

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.fig = plt.figure(figsize=(w/100, h/100), dpi=100, facecolor='white')
        self.ax = self.fig.add_axes([0, 0, 1, 1])
        self.ax.set(xlim=(0, w), ylim=(h, 0))
        self.ax.axis('off')
        self.texts = []

    def image(self, rgb, x=0, y=0, fade=0):
        rgb = np.asarray(rgb, float)
        rgb = np.clip(rgb + (255-rgb)*fade, 0, 255).astype('u1')
        self.ax.imshow(rgb, extent=(x, x+rgb.shape[1], y+rgb.shape[0], y), interpolation='nearest', zorder=1, aspect='auto')
        self.ax.set(xlim=(0, self.w), ylim=(self.h, 0))

    def line(self, points, colour, width, clip=None, z=5):
        drawn, = self.ax.plot(*np.array(points, float).T, color=colour, lw=width, zorder=z)
        if clip is not None:
            drawn.set_clip_path(clip)

    def text(self, x, y, text, size=27, ha='center', va='center_baseline', colour=INK, box=True, check=True, **kw):
        t = self.ax.text(x, y, text, fontsize=size*.72, ha=ha, va=va, color=colour, zorder=6, linespacing=1.15,
                         bbox=dict(facecolor='white', edgecolor='none', pad=2.5) if box else None, **kw)
        if check:
            self.texts.append(t)
        return t

    def label(self, text, target, at, ha='center', **kw):
        """Text at `at` with a thin line and a dot on `target` (one or several points)."""
        self.text(*at, text, ha=ha, **kw)
        for x, y in np.atleast_2d(target):
            self.ax.plot([at[0], x], [at[1], y], color=INK, lw=1.3, zorder=4)
            self.ax.plot(x, y, 'o', color=INK, ms=5, zorder=5)

    def dim(self, p, q, text, side=0, at=.5, ha='center', extend=(), size=27, colour=INK):
        """Dimension line p-q; `side` moves the text off the line; `extend` lists points joined to the ends."""
        p, q = np.array(p, float), np.array(q, float)
        length = np.linalg.norm(q-p)
        if length > 45:
            self.ax.annotate('', p, q, arrowprops=dict(arrowstyle='<|-|>', color=colour, lw=1.5, shrinkA=0, shrinkB=0,
                                                       mutation_scale=15), zorder=5)
        else:  # too short for two arrows: point at it from outside
            d = (q-p)/length
            for tip, tail in ((p, p-34*d), (q, q+34*d)):
                self.ax.annotate('', tip, tail, arrowprops=dict(arrowstyle='-|>', color=colour, lw=1.5, shrinkA=0, shrinkB=0,
                                                                mutation_scale=15), zorder=5)
        for end, start in zip((p, q), extend):
            self.ax.plot([start[0], end[0]], [start[1], end[1]], color=colour, lw=.9, ls=(0, (5, 3)), zorder=4)
        normal = np.array([-(q-p)[1], (q-p)[0]])/length
        if text:
            self.text(*(p + at*(q-p) + side*normal), text, ha=ha, size=size, colour=colour)

    def scalebar(self, x, y, mm, scale, text):
        self.ax.plot([x, x+mm/scale], [y, y], color=INK, lw=5, solid_capstyle='butt', zorder=5)
        self.text(x+mm/scale/2, y-26, text)

    def legend(self, x, y, materials, step=None, size=27, vertical=False):
        for material in materials:
            name, colour = MATERIALS[material]
            self.ax.add_patch(plt.Rectangle((x, y-14), 34, 28, facecolor=np.array(colour)/255, edgecolor='#555555', lw=1, zorder=6))
            self.text(x+46, y, name, ha='left', size=size, box=False)
            if vertical:
                y += 42
            else:
                x += step or 46+size*.56*len(name)+44

    def save(self, path):
        """Write the PNG and record texts that overlap each other or leave the picture."""
        self.fig.canvas.draw()
        boxes = [(t.get_text().replace('\n', ' '), t.get_window_extent()) for t in self.texts]
        for i, (name, b) in enumerate(boxes):
            if b.x0 < 0 or b.y0 < 0 or b.x1 > self.w or b.y1 > self.h:
                Canvas.problems.append(f'{path.name}: "{name}" leaves the picture')
            for other, c in boxes[:i]:
                if b.x0 < c.x1 and c.x0 < b.x1 and b.y0 < c.y1 and c.y0 < b.y1:
                    Canvas.problems.append(f'{path.name}: "{name}" overlaps "{other}"')
        rgb = np.asarray(self.fig.canvas.buffer_rgba())[..., :3]
        plt.close(self.fig)
        Image.fromarray(rgb).save(path, optimize=True)
