#!/usr/bin/env python3
"""Regenerate every picture and generated page of visuals/ from a build directory.

    python3 visuals/make_visuals.py --build BUILD [--only NAME,...] [--work DIR]

Needs the project build (render_geometry, rdecay01 with WITH_GEANT4_UIVIS=ON), the Geant4
environment and matplotlib. All dimensions come from geometry.json, exported by the C++ code.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import csv
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path[:0] = [str(HERE), str(REPO)]
import materials
from drawing import Canvas, Frame, INK, MATERIALS, fit, halve, plt, section, shade
from external.study import config as external
from light_path import INDEX, STOP_RADIUS, STOP_Z, LightPath
from study import runtime

IMAGES = HERE/'images'
M = 38  # the central module, at x = y = 0
FRONT = (-.75, .45, 1)  # direction from the detector to the observer
K40_SEEDS, K40_DECAY = (10006, 20006), 1607  # see k40_macro
GAMMAS, GAMMA_SEEDS = 100, (1805957041, 1261716800)


# ---------------------------------------------------------------- pictures to render

def box(lo, hi):
    return 'keep ' + ' '.join(str(float(v)) for v in (*lo, *hi))


def explosion(D):
    """Layers of the exploded half module, front to back: (parts, z range, gap before)."""
    z = D['gemInnerZ']
    step = D['gemThickness'] + D['gemGap']
    foil = lambda i: (z+i*step-.5, z+i*step+D['gemThickness']+.5)
    front = D['lensFrontZ']
    return [('Cathode', (-1, 1), 0), ('RingStrip', (1, z), 90), ('RingSupport,Resistor', (.02, z+.01), 150),
            ('GasVolume', (.02, z), 150), ('GEMsCopper,GEMsPolyimide', foil(0), 150), ('GEMsCopper,GEMsPolyimide', foil(1), 100),
            ('GEMsCopper,GEMsPolyimide', foil(2), 100), ('Vessel', (D['vesselZ']-D['wall'], D['vesselZ']+.01), 170),
            ('Window', (front-D['windowThickness']-.01, front), 130), ('LensBarrel,Lens*', (front, front+D['sensorDistance']-.1), 130),
            ('Sensor', (front+D['sensorDistance']-.05, front+D['sensorDistance']+2), 110)]


def frames(g):
    """Every rendered picture, by shield."""
    D = g['dimensions']
    vx, vy, vz = g['vessel_half']
    top = D['sensorCentreZ'] + D['sensorZ']/2
    front, wall = D['lensFrontZ'], D['vesselZ']-D['wall']
    cx, cy = D['cameraX'], D['cameraY']
    px, py = D['pitchX'], D['pitchY']
    hx, hy = D['cathodeX']/2, D['cathodeY']/2
    none, tank = [], []
    whole = ((-vx, -vy, -top), (vx, vy, top))
    none.append(fit('outside', 2000, 1640, FRONT, *whole, [[]], (60, 60, 60, 60)))
    x1, x2 = -3.5*px, -.5*px
    none.append(fit('open', 2000, 1640, FRONT, *whole, [[
        f'cut * -1 0 0 {-x1} 0 0 1 {D["cathodeThickness"]/2+.001}', f'cut Vessel -1 0 0 {-x2} 0 0 1 {D["cathodeThickness"]/2+.001}']],
        (60, 60, 60, 60)))
    corner = (vx-1.05*px, vy-1.05*py, front)
    none.append(fit('corner', 960, 800, (1, .6, 1), corner, (vx, vy, top), [[]], (30, 60, 30, 60)))
    # Sections through the lens axes and through the drift volume and the copper wall.
    none.append(Frame('side', 2200, 640, (cx, 0, .3), (0, 0, 1), (0, 1, 0), 2*(top+30)/2200))
    s = 2*(vy+30)/1000
    none.append(Frame('front_drift', 1000, 1000, (0, 0, D['firstStripZ']+12*20), (1, 0, 0), (0, 1, 0), s))
    none.append(Frame('front_wall', 1000, 1000, (0, 0, wall+D['wall']/2), (1, 0, 0), (0, 1, 0), s))
    # One module.
    none.append(fit('module', 2200, 1150, (-1, .42, .5), (-hx, -hy, -top), (hx, hy, top),
                    [[f'module {M}', 'hide Vessel', box((-px/2, -py/2, -top-1), (px/2, py/2+1, top+1)), 'cut RingSupport 0 0 1 0']], (40, 150, 40, 130)))
    layers, z, parts = [], 0, explosion(D)
    ends = []
    for name, (a, b), gap in parts:
        z += gap
        layers.append([f'module {M}', f'show {name}', box((-px/2, -py/2, a), (px/2, py/2+1, b)), f'shift 0 0 {z-a}'])
        if name.startswith('LensBarrel'):  # open the nearest barrel
            layers[-1].append(f'cut LensBarrel -1 0 0 {cx} 0 1 0 {cy}')
        ends.append((z, z+b-a))
        z += b-a
    none.append(fit('exploded', 2200, 1250, (-1, .42, .5), (-hx, -hy, 0), (hx, hy, z), layers, (50, 190, 50, 170)))
    # Field cage: one drift side, and the corner of the frame with the resistors.
    none.append(fit('cage', 900, 1000, (-.8, .5, .75), (-hx, -hy, 0), (hx, hy, D['drift']),
                    [[f'module {M}', 'hide Cathode,GEMs*,Lens*,Window,Sensor,Vessel', box((-px/2, -py/2, 0), (px/2, py/2+1, D['gemInnerZ'])),
                      'cut RingSupport 0 0 1 -1']], (40, 120, 40, 90)))
    lo, hi = (-13, hy-14, .03), (12, hy+.7, 48)
    none.append(fit('cage_zoom', 1240, 1000, (-.55, .75, .6), lo, hi,
                    [[f'module {M}', 'show RingSupport,RingStrip,Resistor,Cathode', box((lo[0], lo[1], -.03), hi),
                      'cut RingSupport -1 0 0 4']], (150, 130, 60, 90)))
    # Scanned from the drift gas outwards, like the four walls below; turned upright when drawn.
    none.append(Frame('cage_along', 420, 2000, (0, hy+.33, 31), (0, 1, 0), (0, 0, 1), 1.15/420, 62/2000))
    z = D['firstStripZ'] + 4*(D['stripLength']+D['stripGap'])
    for name, direction, up in (('px', (1, 0, 0), (0, 1, 0)), ('mx', (-1, 0, 0), (0, 1, 0)), ('py', (0, 1, 0), (1, 0, 0)), ('my', (0, -1, 0), (1, 0, 0))):
        half = hx if direction[0] else hy
        centre = np.array(direction)*(half+.05) + np.array([0, 100, z] if direction[0] else [100, 0, z])
        none.append(Frame('wall_'+name, 460, 300, centre, direction, up, .28/460))
    # GEMs.
    gz = D['gemInnerZ']
    none.append(Frame('gem', 2000, 380, (cx, cy, (gz+D['gemOuterZ'])/2), (0, 0, 1), (0, 1, 0), 5.8/2000))
    none.append(Frame('foil', 2000, 380, (cx, cy, gz+D['gemThickness']/2), (0, 0, 1), (0, 1, 0), .1/2000))
    # Lens.
    none.append(Frame('lens', 2100, 700, (cx, cy, (wall-20+top+26)/2), (0, 0, 1), (0, 1, 0), (top-wall+46)/2100))
    region = box((cx-75, cy-75, wall), (cx+75, cy+75, top+.1))
    quarter = f'-1 0 0 {-cx} 0 1 0 {cy}'
    none.append(fit('lens_open', 2100, 820, (-1, .5, -.45), (cx-60, cy-60, wall), (cx+60, cy+60, top),
                    [[region, f'cut Vessel,Window,LensBarrel -1 0 0 {-cx} 0 1 0 {cy}', f'cut Lens* {quarter}']], (50, 90, 50, 90)))
    for row in (0, 1):
        layers = []
        for i, e in enumerate(g['lens'][6*row:6*row+6]):
            a, b = front+e['z']+e['frontPlane'], front+e['z']+e['backPlane']
            layers.append([f'module {M}', f'show Lens{e["id"]}', box((cx-60, cy-60, a-.01), (cx+60, cy+60, b+.01)),
                           f'cut * {quarter}', f'shift 0 0 {130*(i-2.5)-(a+b)/2}'])
        view = np.array([-1, .4, -.62])
        level = np.cross(view, (0, 0, 1) - view*view[2]/(view @ view))  # keeps the lens axis horizontal in the picture
        none.append(fit(f'elements{row+1}', 2100, 400, view, (cx-47.5, cy-47.5, -340), (cx+47.5, cy+47.5, 340), layers, (10, 10, 10, 10), level))
    side = (-(g['module_centres'][-1][0]+cx), g['module_centres'][-1][1]+cy)
    none.append(fit('lens_side', 1040, 420, (-1, 0, 0), (side[0], side[1]-60, front-20), (side[0], side[1]+60, top+5), [['hide Vessel,LensBarrel']], (20, 20, 20, 20)))
    none.append(Frame('contact', 1300, 1150, (cx, cy+27, wall+33), (0, 0, 1), (0, 1, 0), 80/1300))
    none.append(Frame('path', 2100, 880, (cx, 200, (gz+top)/2), (0, 0, 1), (0, 1, 0), (top-gz+30)/2100))
    # Event display backgrounds.
    none.append(Frame('k40_top', 1240, 700, (0, 2000, 0), (1, 0, 0), (0, 0, -1), 2*(vx+60)/1240))
    none.append(Frame('k40_zoom', 860, 700, (-504, 2000, -370), (1, 0, 0), (0, 0, -1), 1.16))
    # External.
    R, H = D['tankRadius'], D['tankHalfHeight']
    tank.append(fit('tank', 1700, 1640, (-.62, .5, 1), (-R, -H, -R), (R, H, R), [[
        'cut WaterTank 0 0 1 0']], (60, 60, 60, 60)))
    s = 2*(D['sourceRadius']+100)/1080
    tank.append(Frame('tank_top', 1080, 1080, (0, 0, 0), (1, 0, 0), (0, 0, -1), s))
    tank.append(Frame('tank_side', 1080, 1080, (0, 0, 0), (0, 0, 1), (0, 1, 0), s))
    return {'none': none, 'water-tank': tank}


def lines(g):
    """Straight lines whose exact volume boundaries are measured with the navigator."""
    D = g['dimensions']
    x, y, z = D['cameraX'], D['cameraY'], D['firstStripZ']+80
    cavity = g['cavity_half']
    common = [f'path axis {x} {y} 0 0 0 1 1500', f'path wedge {x} {y+40} 1000 0 0 1 200',
              f'path wall_px 0 100 {z} 1 0 0 251', f'path wall_mx 0 100 {z} -1 0 0 251',
              f'path wall_py 100 0 {z} 0 1 0 401', f'path wall_my 100 0 {z} 0 -1 0 401',
              f'path strips 100 {D["cathodeY"]/2+.01} 0 0 0 1 {D["drift"]}', f'path resistor 0 399 {z+10} 0 1 0 2',
              f'path outside 0 {y} 1000 0 1 0 3000', f'path barrel {x} {y} {D["lensFrontZ"]+130} 0 1 0 60']
    return {'none': common, 'water-tank': [f'path tank_corner 0 0 0 {cavity[0]} 0 {cavity[2]} 6000', 'path tank_up 0 0 0 0 1 0 6000',
                                          'path tank_x 0 0 0 1 0 0 6000', 'path tank_z 0 0 0 0 0 1 6000']}


def render(build, folder, shield, commands, pictures=(), processes=5):
    """Run the navigator tool; a picture already rendered in this folder with the same commands is kept."""
    folder.mkdir(parents=True, exist_ok=True)
    tool = str((build/'validation/render_geometry').stat().st_mtime_ns)
    wanted = {f.name: '\n'.join(f.commands()) for f in pictures}
    missing = [n for n, text in wanted.items() if not (folder/f'{n}.txt').exists() or (folder/f'{n}.txt').read_text() != tool+text]
    commands = commands + [wanted[n] for n in missing]
    (folder/'views.txt').write_text('\n'.join(commands)+'\n')
    with open(folder/'views.txt') as views, open(folder/'render.log', 'w') as log:
        process = subprocess.run([build/'validation/render_geometry', shield, folder, str(processes)], stdin=views, stdout=log, stderr=subprocess.STDOUT)
    if process.returncode:
        raise RuntimeError(f'render_geometry failed, see {folder}/render.log')
    for n in missing:
        (folder/f'{n}.txt').write_text(tool+wanted[n])


def read_paths(folder):
    paths = {}
    for row in csv.DictReader(open(folder/'paths.tsv'), delimiter='\t'):
        paths.setdefault(row['path'], []).append((row['volume'], float(row['start_mm']), float(row['end_mm'])))
    return paths


def cross_check(g, paths):
    """Navigator measurements against the header values: (what, measured, header)."""
    D = g['dimensions']
    thick = lambda path, volume, n=0: [b-a for v, a, b in paths[path] if v == volume][n]
    edge = lambda path, volume, end=1, n=0: [(a, b) for v, a, b in paths[path] if v == volume][n][end]
    rows = [('drift length', thick('axis', 'GasVolume'), D['drift']), ('GEM gap', thick('axis', 'GEMTransferGas'), D['gemGap']),
            ('GEM core', thick('axis', 'GEMsPolyimide'), D['gemCore']), ('GEM copper skin', thick('axis', 'GEMsCopper'), D['gemSkin']),
            ('last GEM to L1', edge('axis', 'LensL1', 0)-edge('axis', 'GEMsCopper', 1, 5), D['lensDistance']),
            ('copper wall (port length)', thick('axis', 'Port'), D['wall']), ('window thickness', thick('axis', 'Window'), D['windowThickness']),
            ('L1 to sensor', edge('axis', 'Sensor', 0)-edge('axis', 'LensL1', 0), D['sensorDistance']),
            ('strip length', thick('strips', 'RingStrip', 3), D['stripLength']), ('resistor height', thick('resistor', 'Resistor'), D['resistorY']),
            ('vessel side wall', thick('outside', 'Vessel', -1), D['wall']),
            ('water above the cavity', thick('tank_up', 'WaterTank'), D['tankHalfHeight']-g['cavity_half'][1]),
            ('minimum water', thick('tank_corner', 'WaterTank'), D['tankRadius']-np.hypot(g['cavity_half'][0], g['cavity_half'][2]))]
    rows += [(f'{e["id"]} on the axis', thick('axis', 'Lens'+e['id']), e['thickness']) for e in g['lens']]
    for what, measured, header in rows:
        if abs(measured-header) > 1e-6:
            raise RuntimeError(f'{what}: the navigator finds {measured} mm, the header says {header} mm')
    return rows


# ---------------------------------------------------------------- Geant4 runs

VIEWER = ['/vis/open TSG_OFFSCREEN', '/vis/viewer/set/autoRefresh false', '/vis/drawVolume', '/control/execute macros/style.mac',
          '/vis/tsg/offscreen/set/format zb_png']


def geant4(build, folder, macro, options, viewer=False):
    """Start rdecay01 in its own folder. In viewer mode the application itself executes vis.mac."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder/'outfiles_V2').mkdir(exist_ok=True)
    name = 'vis.mac' if viewer else 'run.mac'
    (folder/name).write_text('\n'.join(macro)+'\n')
    if viewer and not (folder/'macros').exists():
        (folder/'macros').symlink_to(HERE/'macros')
    environment = {k: v for k, v in os.environ.items() if k not in ('G4UI_USE_QT', 'G4UI_USE_XM')} | {'G4UI_USE_TCSH': '1'}
    with open(folder/'log', 'w') as log:
        process = subprocess.Popen([build/'rdecay01', *([] if viewer else ['run.mac', '1']), '--layout', 'cygno-11x7-v1', *options],
                                   cwd=folder, env=environment, stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT)
    if viewer:
        process.stdin.write(b'exit\n')
    process.stdin.close()
    return process


def viewpoint(frame, name):
    """Standard-viewer commands for the direction, centre and scale of a navigator picture."""
    v = np.cross(frame.r, frame.u)
    return ['/vis/tsg/offscreen/set/size %d %d' % (frame.w, frame.h), '/vis/viewer/set/upVector 0 1 0',
            '/vis/viewer/set/viewpointVector %r %r %r' % tuple(map(float, v)), '/vis/viewer/set/targetPoint %r %r %r mm' % tuple(map(float, frame.c)),
            f'/vis/tsg/offscreen/set/file {name}.png', '/vis/viewer/rebuild', '/vis/viewer/flush']


def k40_macro():
    """K40 decays in the windows; decay number K40_DECAY was chosen because its gamma reaches a drift volume."""
    return ['/process/had/rdm/thresholdForVeryLongDecayTime 1.0e+60 year', '/run/verbose 0', '/event/verbose 0', '/run/printProgress 1000000',
            '/random/setSeeds %d %d' % K40_SEEDS, '/output/OutFile compact', '/detector/RadElement Windows', '/isotope/AtomicNumber 19',
            '/isotope/MassNumber 40', '/rdecay01/fullChain true', '/tracking/verbose 1', f'/run/beamOn {K40_DECAY+1}']


def gamma_macro():
    config = external.load(REPO/'external/config/hall-c-gamma-2026-proxy.json') | {'primaries': GAMMAS}
    lines = [line for line in external.macro(config).splitlines() if not line.startswith(('#', '/random/setSeeds'))]
    lines.insert(0, '/random/setSeeds %d %d' % GAMMA_SEEDS)
    return lines[:-1] + ['/tracking/verbose 1'] + lines[-1:]


UNITS = dict(fm=1e-12, Ang=1e-7, nm=1e-6, um=1e-3, mm=1, cm=10, m=1e3, km=1e6, meV=1e-6, eV=1e-3, keV=1, MeV=1e3, GeV=1e6)


def events(log):
    """Tracks printed by /tracking/verbose 1: lists of dicts with particle, parent, points (mm), energies (keV)..."""
    event = None
    for line in open(log):
        line = line.replace('G4WT0 > ', '')
        start = re.match(r'\* G4Track Information:\s+Particle = (\S+),\s+Track ID = (\d+),\s+Parent ID = (\d+)', line)
        words = line.split()
        if start:
            if start[2] == '1':
                if event:
                    yield event
                event = []
            event.append(dict(particle=start[1], id=int(start[2]), parent=int(start[3]), points=[], energy=[], volume=[], process=[], deposit=0))
        elif event and len(words) == 17 and words[0].isdigit():
            value = [float(words[i])*UNITS[words[i+1]] for i in range(1, 14, 2)]
            track = event[-1]
            track['points'].append(value[:3]); track['energy'].append(value[3])
            track['volume'].append(words[15].split('_')[0]); track['process'].append(words[16])
            if words[15].startswith('GasVolume'):
                track['deposit'] += value[4]
    if event:
        yield event


# ---------------------------------------------------------------- figures: internal

class Pictures:
    """Everything the figures need; each public method draws one file of images/."""
    def __init__(self, work, g, frames, paths):
        self.work, self.g, self.D, self.paths = work, g, g['dimensions'], paths
        self.frames = {f.name: (shield, f) for shield, group in frames.items() for f in group}

    def frame(self, name):
        return self.frames[name][1]

    def draw(self, name, **options):
        shield, f = self.frames[name]
        g = json.loads((self.work/shield/'geometry.json').read_text())  # volume order differs with the shield
        return section(self.work/shield, f, g, **options) if f.layers is None else shade(self.work/shield, f, g)

    def at(self, name, x, y):
        f = self.frame(name)
        return lambda *p: f.project(p) + [x, y]

    def detector_outside(self):
        f, D = self.frame('outside'), self.D
        vx, vy, vz = self.g['vessel_half']
        c = Canvas(f.w, f.h+120)
        c.image(self.draw('outside'), 0, 40)
        P = self.at('outside', 0, 40)
        cameras = 8*int(D['modules'])
        c.dim(P(-vx, -vy, vz)+[0, 0], P(vx, -vy, vz), f'{2*vx/1000:.2f} m', side=-52)
        c.dim(P(-vx, -vy, vz)-[0, 0], P(-vx, vy, vz), f'{2*vy/1000:.2f} m', at=.5)
        c.dim(P(-vx, vy, -vz)-[0, 24], P(-vx, vy, vz)-[0, 24], f'{2*vz/1000:.2f} m', side=-30, ha='right')
        c.label('Copper vessel\n5 mm wall', P(-900, vy, -200), (520, 100))
        top = max(self.g['module_centres'], key=lambda m: m[0]+m[1])
        lens = P(top[0]-D['cameraX'], top[1]+D['cameraY'], D['lensFrontZ']+250)
        c.label(f'Lens in its copper barrel\n{cameras} in total, {cameras//2} on each face', lens, (1560, 110))
        c.legend(60, f.h+80, ['G4_Cu', 'PMMA', 'LensFusedSilica', 'G4_POLYCARBONATE', 'G4_Si'])
        return c

    def detector_open(self):
        f, D = self.frame('open'), self.D
        vx, vy, vz = self.g['vessel_half']
        px, py = D['pitchX'], D['pitchY']
        c = Canvas(f.w, f.h+120)
        c.image(self.draw('open'), 0, 40)
        P = self.at('open', 0, 40)
        c.label('Cathodes\n(gas and front half\nof the modules removed)', [P(-5*px, 2.2*py, 0), P(-4*px, 1.2*py, 0)], (180, 200))
        c.label('Last GEM of each module\n(vessel removed)', P(-2.7*px, 3.3*py, D['gemOuterZ']), (560, 100))
        c.label('Copper vessel', P(2*px, vy, 200), (1240, 60))
        c.label('Four lenses per module\nand per side', P(-2*px+D['cameraX'], -3*py+D['cameraY'], D['lensFrontZ']+300), (300, 1600))
        c.label('Field cage', P(-3.5*px, -.7*py, 260), (190, 1330))
        c.legend(700, f.h+80, ['G4_Cu', 'PMMA', 'LensFusedSilica', 'G4_POLYCARBONATE', 'G4_Si'])
        return c

    def detector_side_section(self):
        f, D = self.frame('side'), self.D
        c = Canvas(f.w, 1010)
        y0 = 190
        c.image(self.draw('side'), 0, y0)
        P = self.at('side', 0, y0)
        x = D['cameraX']
        z = lambda value: P(x, 0, value)[0]
        top, bottom = y0-26, y0+f.h+34
        half = D['cathodeY']/2
        for value in (0, D['gemInnerZ'], D['gemOuterZ'], D['lensFrontZ'], D['lensFrontZ']+D['sensorDistance']):
            c.ax.plot([z(value)]*2, [y0+f.h, bottom+8], color=INK, lw=.9, ls=(0, (5, 3)))
        c.dim((z(0), bottom), (z(D['gemInnerZ']), bottom), f'drift {D["drift"]:.0f} mm', side=32)
        c.dim((z(D['gemOuterZ']), bottom), (z(D['lensFrontZ']), bottom), f'last GEM to lens {D["lensDistance"]:.0f} mm', side=32)
        c.dim((z(D['lensFrontZ']), bottom), (z(D['lensFrontZ']+D['sensorDistance']), bottom), f'lens to sensor\n{D["sensorDistance"]:.2f} mm', side=48)
        c.dim((z(-D['vesselZ']), bottom), (z(0), bottom), f'half vessel {D["vesselZ"]:.2f} mm', side=32)
        c.dim((z(-250), P(x, -half, 0)[1]), (z(-250), P(x, half, 0)[1]), f'{D["cathodeY"]:.0f} mm')
        lens = D['lensFrontZ']+170
        c.label('Cathode', P(x, half-30, 0), (z(0), 90))
        c.label('Three GEMs', P(x, half-30, D['gemOuterZ']), (z(480), 90))
        c.label('Copper wall, 5 mm', P(x, half-20, D['vesselZ']-2), (z(860), 90))
        c.label('Window', P(x, D['cameraY']+45, D['lensFrontZ']-5), (z(1150), 150))
        c.label('Lens', P(x, D['cameraY']+30, lens), (z(1250), 90))
        c.label('Sensor', P(x, D['cameraY'], D['sensorCentreZ']), (z(1420), 90))
        c.label('Field-cage strips', P(x, half, -D['firstStripZ']-240), (z(-250), 90))
        c.text(z(250), P(x, 100, 0)[1], 'drift gas\n(sensitive)', box=False)
        c.text(z(800), P(x, 100, 0)[1], 'same gas,\nnot sensitive', box=False)
        c.text(z(-800), P(x, 0, 0)[1], 'the other side\nis the mirror image', box=False)
        c.legend(60, 960, ['G4_Cu', 'PMMA', 'LensFusedSilica', 'G4_POLYCARBONATE', 'G4_Si', 'CYGNO_gas', 'G4_AIR'])
        return c

    def detector_front_section(self):
        D = self.D
        vx, vy, _ = self.g['vessel_half']
        c = Canvas(2220, 1220)
        for name, x0, title in (('front_drift', 130, 'Through the drift gas: 11 × 7 modules'),
                                ('front_wall', 1190, 'Through the copper wall: 4 ports per module')):
            c.image(self.draw(name, same={'RingSupport': 'RingStrip'} if name == 'front_drift' else None), x0, 80)
            c.text(x0+500, 40, title, size=30, weight='bold')
            P = self.at(name, x0, 80)
            if name == 'front_drift':
                c.dim(P(-vx, -vy, 0)+[0, 34], P(vx, -vy, 0)+[0, 34], f'vessel {2*vx:.0f} mm', side=32)
                c.dim(P(-vx, -vy, 0)-[34, 0], P(-vx, vy, 0)-[34, 0], f'{2*vy:.0f} mm', at=.5)
                px, py = D['pitchX'], D['pitchY']
                c.dim(P(-px/2, py*.5, 0)-[0, 40], P(px/2, py*.5, 0)-[0, 40], f'pitch\n{px:.0f} mm', side=-46)
                c.dim(P(px*.72, -py/2, 0), P(px*.72, py/2, 0), f'pitch\n{py:.0f} mm', side=-80)
            else:
                x, y = D['cameraX'], D['cameraY']
                px, py = D['pitchX'], D['pitchY']
                c.ax.add_patch(plt.Rectangle(P(-px/2, py/2, 0), px/self.frame(name).scale, py/self.frame(name).scale, fill=False, ec=INK, lw=3, zorder=5))
                c.label('one module', P(px/2, -py/2, 0), (P(0, 0, 0)[0]+60, 1130))
                c.dim(P(-x, py/2+50, 0), P(x, py/2+50, 0), f'{2*x:.0f} mm', side=-28, extend=(P(-x, y, 0), P(x, y, 0)))
                c.dim(P(px/2+60, -y, 0), P(px/2+60, y, 0), f'{2*y:.0f} mm', side=66, extend=(P(x, -y, 0), P(x, y, 0)))
                c.label(f'port, {2*D["portRadius"]:.0f} mm wide', P(-2*px-x, -3*py+y, 0), (P(-2*px, 0, 0)[0]-60, 1130))
        c.legend(560, 1190, ['G4_Cu', 'CYGNO_gas'])
        return c

    def module(self):
        f, D = self.frame('module'), self.D
        c = Canvas(f.w, f.h)
        c.image(self.draw('module'))
        P = self.at('module', 0, 0)
        x, y, h = D['cameraX'], D['cameraY'], D['cathodeY']/2
        c.label('Cathode', P(-250, h-60, 0), (960, 60))
        c.label('Field-cage strips\n(support sheet removed on this side)', P(-250, h-40, 330), (1330, 100))
        c.label('Field cage with its\nPMMA support sheet', P(-250, h-80, -300), (560, 90))
        c.label('Resistor chain', P(0, h+.5, -150), (840, 150))
        c.label('Last GEM', P(-180, h-40, D['gemOuterZ']), (1660, 170))
        c.label('PMMA windows', [P(-x-40, y+40, D['lensFrontZ']-5), P(x-40, y+40, D['lensFrontZ']-5)], (1900, 90))
        c.label('Lenses in copper barrels', [P(-x, -y-50, D['lensFrontZ']+200), P(x, -y-50, D['lensFrontZ']+200)], (1690, 1050))
        c.label('Sensor', P(-x, -y, D['sensorCentreZ']+.5), (2060, 960))
        c.legend(60, f.h-50, ['G4_Cu', 'PMMA', 'G4_POLYCARBONATE', 'G4_Si'])
        return c

    def module_exploded(self):
        f, D = self.frame('exploded'), self.D
        c = Canvas(f.w, f.h)
        c.image(self.draw('exploded'))
        P = self.at('exploded', 0, 0)
        z, spans = 0, []
        for name, (a, b), gap in explosion(D):
            z += gap
            spans.append((z, z+b-a))
            z += b-a
        mid = [(a+b)/2 for a, b in spans]
        half = D['cathodeY']/2
        x, y = D['cameraX'], D['cameraY']
        up = lambda i, dz=0: P(-250, half-40, mid[i]+dz)
        down = lambda i, dz=0: P(-250, -half+40, mid[i]+dz)
        X = lambda i: P(-250, 0, mid[i])[0]
        face = lambda i, y=-half+40: P(-150, y, spans[i][1])
        c.label('Cathode', face(0), (X(0)+30, 1130))
        c.label('25 copper strips', up(1), (X(1), 70))
        c.label('PMMA support', down(2), (X(2)-10, 1130))
        c.label('26 resistors', P(0, half+.5, mid[2]), (X(2)+110, 70))
        c.label('Drift gas', down(3), (X(3), 1130))
        c.label('Three GEMs', [P(-235, half-30, spans[i][1]) for i in (4, 5, 6)], (X(5)+30, 90))
        c.label('Copper wall\nwith 4 ports', face(7), (X(7)-20, 1120))
        c.label('4 windows', P(-x, y+50, mid[8]), (X(8)+20, 170))
        c.label('4 lenses in\ncopper barrels', P(-x, -y-52, mid[9]), (X(9)-30, 1120))
        c.label('Lens elements\n(one barrel cut)', P(-x, y+10, mid[9]), (X(9)+20, 100))
        c.label('4 sensors', P(-x, -y, spans[10][0]), (X(10)-40, 1060))
        c.legend(60, f.h-40, ['G4_Cu', 'PMMA', 'CYGNO_gas', 'LensFusedSilica', 'G4_POLYCARBONATE', 'G4_Si'])
        return c

    def field_cage(self):
        a, b, D = self.frame('cage'), self.frame('cage_zoom'), self.D
        c = Canvas(a.w+b.w+20, 1000)
        c.image(self.draw('cage'))
        c.image(self.draw('cage_zoom'), a.w+20)
        P, Q = self.at('cage', 0, 0), self.at('cage_zoom', a.w+20, 0)
        h, first = D['cathodeY']/2, D['firstStripZ']
        c.text(450, 40, 'One drift side, support sheet removed', size=30, weight='bold')
        c.text(a.w+20+620, 40, 'Close-up of the top edge at the cathode', size=30, weight='bold')
        spot = P(0, h, 24)
        c.ax.add_patch(plt.Circle(spot, 26, fill=False, ec='#c00000', lw=3, zorder=6))
        c.label('close-up', spot+[-18, -18], (spot[0]-190, spot[1]-70))
        c.label('25 strips', P(-250, -100, first+240), (170, 930))
        c.label('26 resistors', P(0, h+.5, first+350), (740, 130))
        top = h+.1
        c.label(f'Resistor\n{D["resistorX"]} × {D["resistorY"]} × {D["resistorZ"]} mm', Q(0, h+.6, first+10), (1720, 120))
        c.label(f'PMMA support sheet, {1000*D["support"]:.0f} µm', Q(9, top, first+24), (1960, 330))
        c.label(f'Copper strip, {D["stripLength"]:.0f} mm wide', Q(-10, top, first+20), (1330, 880))
        c.label(f'Gap, {D["stripGap"]:.0f} mm', Q(-11, h, first+11), (1080, 760))
        c.label('Cathode', Q(-11, h-9, 0), (1010, 620))
        c.legend(450, 955, ['G4_Cu', 'PMMA', 'ResistorFusedSilica'])
        return c

    def field_cage_section(self):
        scan, D = self.frame('cage_along'), self.D
        f = Frame('upright', scan.h, scan.w, scan.c, scan.u, scan.r, scan.scale_up, scan.scale)
        c = Canvas(2160, 1330)
        x0, y0 = 80, 130
        c.image(self.draw('cage_along', thicken=0).transpose(1, 0, 2)[::-1, ::-1], x0, y0)
        P = lambda *p: f.project(p) + [x0, y0]
        h, first, pitch = D['cathodeY']/2, D['firstStripZ'], D['stripLength']+D['stripGap']
        c.text(1080, 38, f'Along the drift, through the resistors (vertical scale × {f.scale/f.scale_up:.0f})', size=30, weight='bold')
        strip = lambda i, side: first+i*pitch+side*D['stripLength']/2
        level = P(0, h-.13, 0)[1]
        c.dim((P(0, h, strip(1, -1))[0], level), (P(0, h, strip(1, 1))[0], level), f'strip {D["stripLength"]:.0f} mm', side=30)
        c.dim((P(0, h, strip(1, 1))[0], level), (P(0, h, strip(2, -1))[0], level), f'gap {D["stripGap"]:.0f} mm', side=30)
        r = first+pitch/2+pitch
        a, b = P(0, h+.66, r-D['resistorZ']/2), P(0, h+.66, r+D['resistorZ']/2)
        c.dim((a[0], b[1]-22), (b[0], b[1]-22), f'{D["resistorZ"]} mm', side=-28)
        lo, hi = [s[1:] for s in self.paths['resistor'] if s[0] == 'Resistor'][0]
        c.dim((b[0]+34, P(0, 399+lo, 0)[1]), (b[0]+34, P(0, 399+hi, 0)[1]), f'resistor\n{hi-lo:.2f} mm', side=70)
        c.label('PMMA support 75 µm', P(0, h+.06, strip(0, 1)+5), (P(0, 0, first)[0]+20, 330))
        c.label('cathode', P(0, h-.12, 0)+[2, 0], (P(0, 0, 3)[0]+40, 500))
        c.text(P(0, 0, 52)[0], P(0, h+.5, 0)[1], 'gas', box=False)
        # The four walls, always drawn from the drift gas (left) outwards.
        c.text(1080, 620, 'Across a strip on the four sides of the module (true proportions)', size=30, weight='bold')
        for i, (name, title) in enumerate((('px', 'side +X'), ('mx', 'side −X'), ('py', 'side +Y (resistors)'), ('my', 'side −Y'))):
            x, y = 80+i*515, 745
            fw = self.frame('wall_'+name)
            c.image(self.draw('wall_'+name, thicken=0), x, y)
            c.text(x+fw.w/2, y-40, title)
            half = D['cathodeX' if name[1] == 'x' else 'cathodeY']/2
            pixel = lambda value: x + fw.w/2 + (value-half-.05)/fw.scale
            for n, (volume, a, b) in enumerate(p for p in self.paths['wall_'+name] if p[0] in ('RingStrip', 'RingSupport')):
                level = y+fw.h+34+n*78
                word = 'strip' if volume == 'RingStrip' else 'support'
                c.dim((pixel(a), level), (pixel(b), level), f'{word} {1000*(b-a):.1f} µm', side=34, extend=((pixel(a), y+fw.h), (pixel(b), y+fw.h)))
            c.text(x+48, y+fw.h/2, 'drift\ngas', box=False, size=25)
        c.legend(600, 1290, ['G4_Cu', 'PMMA', 'ResistorFusedSilica', 'CYGNO_gas'])
        return c

    def gem_stack(self):
        a, b, D = self.frame('gem'), self.frame('foil'), self.D
        c = Canvas(2100, 1230)
        c.image(self.draw('gem', thicken=0), 50, 130)
        c.image(self.draw('foil', thicken=0), 50, 700)
        P, Q = self.at('gem', 50, 130), self.at('foil', 50, 700)
        x, y, z0 = D['cameraX'], D['cameraY'], D['gemInnerZ']
        t, gap = D['gemThickness'], D['gemGap']
        c.text(1050, 40, 'The three GEM foils', size=30, weight='bold')
        for i in range(3):
            z = z0+i*(t+gap)
            c.label(f'GEM {i+1}', P(x, y+.45, z+t/2), (P(x, y, z+t/2)[0], 95))
            if i < 2:
                c.dim(P(x, y-.1, z+t), P(x, y-.1, z+t+gap), f'{gap:.0f} mm gas', side=34)
        c.text(P(x, y, z0-.4)[0], P(x, y, 0)[1], 'drift\ngas', box=False)
        c.text(P(x, y, D['gemOuterZ']+.4)[0], P(x, y, 0)[1], 'towards\nthe lens', box=False)
        left, right = Q(x, y, z0-.02), Q(x, y, z0+t+.02)
        for source, corner in ((P(x, y, z0)[0]-3, 50), (P(x, y, z0+t)[0]+3, 2050)):
            c.ax.plot([source, corner], [510, 700], color='#888888', lw=1.2, ls=(0, (6, 4)))
        c.text(1050, 640, 'One foil, enlarged', size=30, weight='bold')
        level = 1080+36
        edges = [z0, z0+D['gemSkin'], z0+t-D['gemSkin'], z0+t]
        px = [Q(x, y, e)[0] for e in edges]
        for p, q, name in zip(px, px[1:], (f'copper {1000*D["gemSkin"]:.0f} µm', f'PMMA {1000*D["gemCore"]:.0f} µm', f'copper {1000*D["gemSkin"]:.0f} µm')):
            c.dim((p, level), (q, level), name, side=34, extend=((p, 1080), (q, 1080)))
        c.legend(750, 1200, ['G4_Cu', 'PMMA', 'CYGNO_gas'])
        return c

    def event_k40(self):
        a, b, D = self.frame('k40_top'), self.frame('k40_zoom'), self.D
        for n, event in enumerate(events(self.work/'k40/log')):
            pass
        assert n == K40_DECAY
        deposit = sum(t['deposit'] for t in event)
        c = Canvas(a.w+b.w+20, 900)
        gamma = max((t for t in event if t['particle'] == 'gamma'), key=lambda t: t['energy'][0])
        for f, x0, title in ((a, 0, 'Seen from above: the gamma crosses the detector'), (b, a.w+20, 'Its Compton electron reaches the drift gas')):
            c.image(self.draw(f.name, thicken=1), x0, 80, fade=.45)
            c.text(x0+f.w/2, 38, title, size=30, weight='bold')
            P = self.at(f.name, x0, 80)
            clip = plt.Rectangle((x0, 80), f.w, f.h, transform=c.ax.transData)
            for track in event:
                if track['particle'] not in ('gamma', 'e-') or track['energy'][0] < 5:
                    continue
                xy = np.array([P(*p) for p in track['points']])
                photon = track['particle'] == 'gamma'
                c.line(xy, '#0a7d32' if photon else '#d00000', 2.2 if photon else 2.8, clip)
            c.ax.add_patch(plt.Rectangle((x0, 80), f.w, f.h, fill=False, ec='#999999', lw=1))
        P = self.at(a.name, 0, 80)
        start = P(*gamma['points'][0])
        c.ax.plot(*start, '*', color='#d00000', ms=24, zorder=7)
        c.label(f'K40 decay in a window\n{gamma["energy"][0]:.0f} keV gamma', start, (start[0]+230, 130))
        electron = max((t for t in event if t['deposit'] or t['parent'] == gamma['id'] and t['particle'] == 'e-'), key=lambda t: t['energy'][0])
        c.text(a.w+20+650, 560, f'{electron["energy"][0]:.0f} keV electron,\n{deposit:.0f} keV left in\nthe drift gas')
        c.scalebar(60, 760, 1000, a.scale, '1 m')
        c.scalebar(a.w+60, 760, 200, b.scale, '200 mm')
        for i, (name, colour) in enumerate((('gamma', '#0a7d32'), ('electron', '#d00000'))):
            c.ax.plot([60+i*210, 110+i*210], [840, 840], color=colour, lw=4)
            c.text(122+i*210, 840, name, ha='left', box=False)
        c.legend(560, 840, ['G4_Cu', 'PMMA', 'CYGNO_gas', 'G4_AIR'])
        return c

    def pair(self, pictures, titles, size):
        """Navigator picture and standard Geant4 viewer picture, side by side."""
        w, h = size
        c = Canvas(2*w+40, h+70)
        for x0, picture, title in zip((0, w+40), pictures, titles):
            c.image(picture, x0, 70)
            c.text(x0+w/2, 34, title, size=30, weight='bold')
            c.ax.add_patch(plt.Rectangle((x0, 70), w, h, fill=False, ec='#999999', lw=1.5))
        return c

    def viewer(self, run, name):
        return plt.imread(self.work/run/f'{name}.png')[..., :3]*255

    def save(self, name):
        Canvas.problems.clear()
        getattr(self, name)().save(IMAGES/(name.replace('_', '-')+'.png'))
        return list(Canvas.problems)

    TITLES = ('Navigator picture', 'Standard Geant4 viewer')

    def geant4_corner(self):
        f = self.frame('corner')
        return self.pair((self.draw('corner'), self.viewer('view', 'corner')), self.TITLES, (f.w, f.h))

    def geant4_lens(self):
        f = self.frame('lens_side')
        return self.pair((self.draw('lens_side'), self.viewer('view', 'lens')), self.TITLES, (f.w, f.h))

    # ------------------------------------------------------------ figures: lens

    def lens_section(self):
        f, D = self.frame('lens'), self.D
        c = Canvas(f.w, 1180)
        y0 = 200
        c.image(self.draw('lens', thicken=0), 0, y0)
        P = self.at('lens', 0, y0)
        x, y, front = D['cameraX'], D['cameraY'], D['lensFrontZ']
        for i, e in enumerate(self.g['lens']):
            z = front+e['z']+e['thickness']/2
            up = 0
            if e['rFront'] < 0 < e['rBack']:  # thin in the middle: write near the rim
                up = .37*e['diameter']
                z += sum(np.sign(r)*(abs(r)-np.sqrt(r*r-min(up, dish)**2)) for r, dish in ((e['rFront'], e['dishFront']), (e['rBack'], e['dishBack'])))/2
            c.text(*P(x, y+up, z), e['id'], size=27, weight='bold', box=False, colour='white')
        c.ax.plot([0, f.w], [P(x, y, 0)[1]]*2, color=INK, lw=.8, ls=(0, (12, 4, 2, 4)), zorder=3)
        z = lambda value: P(x, y, value)[0]
        c.label('Copper wall\n5 mm', P(x, y+63, D['vesselZ']-2.5), (z(1090), 60))
        c.label(f'Window\n{D["windowThickness"]:.0f} mm', P(x, y+50, front-5), (z(1122), 150))
        c.label('Copper barrel (our assumption)', P(x, y+50, front+130), (z(front+130), 130))
        c.label('Sensor', P(x, y+6, D['sensorCentreZ']), (z(D['sensorCentreZ'])+68, 330))
        c.text(z(1081), P(x, y, 0)[1]-60, 'gas', box=False, size=25)
        base = y0+f.h
        c.dim((z(front), base+40), (z(front+D['sensorDistance']), base+40), f'L1 to sensor {D["sensorDistance"]:.2f} mm', side=34,
              extend=(P(x, y, front), P(x, y-9, front+D['sensorDistance'])))
        start, end = self.g['barrel'][0][0], self.g['barrel'][-1][1]
        c.dim((z(front+start), base+124), (z(front+end), base+124), f'barrel {end-start:.0f} mm', side=34,
              extend=(P(x, y-52, front+start), P(x, y-49, front+end)))
        radius = max(s[3] for s in self.g['barrel'])
        level = z(front+75)
        c.dim((level, P(x, y-radius, 0)[1]), (level, P(x, y+radius, 0)[1]), f'barrel\ndiameter\n{2*radius:.0f} mm', at=.35)
        c.legend(120, 1140, ['LensFusedSilica', 'PMMA', 'G4_POLYCARBONATE', 'G4_Cu', 'G4_Si', 'CYGNO_gas', 'G4_AIR'])
        return c

    def lens_cutaway(self):
        f, D = self.frame('lens_open'), self.D
        c = Canvas(f.w, f.h+60)
        c.image(self.draw('lens_open'))
        P = self.at('lens_open', 0, 0)
        x, y, front = D['cameraX'], D['cameraY'], D['lensFrontZ']
        c.label('Copper wall', P(x+30, y+72, front-13), (330, 60))
        c.label('Window', P(x, y+45, front-5), (560, 130))
        c.label('Copper barrel', P(x, y+50, front+140), (1000, 60))
        c.label('Sensor', P(x, y+4, D['sensorCentreZ']-.5), (1790, 180))
        for e in self.g['lens']:
            up = .3*e['diameter'] if e['rFront'] < 0 < e['rBack'] else .2*e['diameter']
            q = P(x, y+up, front+e['z']+e['thickness']/2)
            i = int(e['id'][1:])
            if i < 10:
                c.text(*q, e['id'], box=False, colour='white', weight='bold', size=25)
            else:
                c.label(e['id'], q, ((1690, 410), (1780, 360), (1620, 70))[i-10], weight='bold')
        c.legend(500, f.h+20, ['LensFusedSilica', 'PMMA', 'G4_POLYCARBONATE', 'G4_Cu', 'G4_Si'])
        return c

    def lens_elements(self):
        c = Canvas(2100, 1110)
        grams = materials.element_grams(self.g)
        words = {'LensSilica': 'fused silica', 'LensPMMA': 'PMMA', 'LensPC': 'polycarbonate'}
        for row in (0, 1):
            name = f'elements{row+1}'
            y0 = 20+row*545
            c.image(self.draw(name), 0, y0)
            P = self.at(name, 0, y0)
            for i, e in enumerate(self.g['lens'][6*row:6*row+6]):
                q = P(self.D['cameraX'], self.D['cameraY'], 130*(i-2.5))[0]
                c.text(q, y0+425, e['id'], size=32, weight='bold')
                c.text(q, y0+482, f'{words[e["component"]]}\n{e["diameter"]:g} mm, {grams[e["id"]]:.1f} g', size=27)
        return c

    def lens_contact(self):
        f, D = self.frame('contact'), self.D
        c = Canvas(2100, f.h)
        x0 = 60
        c.image(self.draw('contact', thicken=0), x0, 0)
        P = self.at('contact', x0, 0)
        x, y, front = D['cameraX'], D['cameraY'], D['lensFrontZ']
        X = 1460
        contact = P(x, y, front)
        c.label('The flat window touches the first lens\nonly here, on the axis', contact, (X, 800), ha='left')
        wedge = [p[1:] for p in self.paths['wedge'] if p[0] == 'World'][0]
        w = P(x, y+40, 1000+wedge[1])
        c.dim(P(x, y+40, 1000+wedge[0]), w, '', size=1)
        c.label(f'Air wedge: {wedge[1]-wedge[0]:.1f} mm\nat 40 mm from the axis', w-[8, 0], (X, 330), ha='left')
        c.label('Copper barrel: starts '+f'{self.g["barrel"][0][0]:.1f} mm\nbehind the window', P(x, y+50, front+20), (X, 170), ha='left')
        c.label('Copper wall, 5 mm', P(x, y+58.5, D['vesselZ']-2.5), (X, 60), ha='left')
        c.label(f'Window, {D["windowThickness"]:.0f} mm thick,\n{2*D["windowRadius"]:.0f} mm in diameter', P(x, y+20, front-5), (X, 500), ha='left')
        c.label(f'Port in the wall, {2*D["portRadius"]:.0f} mm in diameter,\nfilled with gas', P(x, y+10, D['vesselZ']-2.5), (X, 650), ha='left')
        c.text(*P(x, y+20, front+18), 'L1', weight='bold', colour='white', box=False, size=34)
        c.text(*P(x, y+33, front+47), 'L2', weight='bold', colour='white', box=False, size=34)
        c.legend(X, 930, ['G4_Cu', 'PMMA', 'LensFusedSilica', 'CYGNO_gas'], vertical=True)
        return c

    RAY_COLOURS = ('#c2410c', '#b45309', '#111827', '#1d4ed8', '#7e22ce')

    def lens_light_path(self):
        f, l, D = self.frame('path'), self.frame('lens'), self.D
        light = LightPath(self.g)
        c = Canvas(2100, 1880)
        c.image(self.draw('path'), 0, 80, fade=.35)
        c.image(self.draw('lens', thicken=0), 0, 1060, fade=.5)
        P, Q = self.at('path', 0, 80), self.at('lens', 0, 1060)
        x, y, front = D['cameraX'], D['cameraY'], D['lensFrontZ']
        c.text(1050, 38, 'From the GEM quadrant to the sensor', size=30, weight='bold')
        c.text(1050, 1010, 'Inside the lens', size=30, weight='bold')
        half = D['gemY']/4
        for height, colour in zip(np.linspace(-half, half, 5), self.RAY_COLOURS):
            rays = light.fan(height, np.linspace(-.93*STOP_RADIUS, .93*STOP_RADIUS, 7))
            for ray in rays:
                if np.isnan(ray).any():
                    continue
                for project in (P, Q):
                    xy = np.array([project(x, y+p[1], front+p[2]) for p in ray])
                    if project is Q:  # start at the left edge of the zoom
                        s = (6-xy[0, 0])/(xy[1, 0]-xy[0, 0])
                        xy[0] += s*(xy[1]-xy[0])
                    c.ax.plot(*xy.T, color=colour, lw=1.6, zorder=5)
        for sign in (1, -1):
            for project in (P, Q):
                a, b = project(x, y+sign*STOP_RADIUS, front+STOP_Z), project(x, y+sign*46, front+STOP_Z)
                c.ax.plot(*np.array([a, b]).T, color=INK, lw=6, zorder=5, solid_capstyle='butt')
        c.label('Aperture stop\n(used for the rays, not in Geant4)', Q(x, y+45, front+STOP_Z), (Q(x, y, front+STOP_Z)[0], 1095))
        z = D['gemOuterZ']
        c.dim(P(x, 0, z)+[26, 0], P(x, 2*half, z)+[26, 0], f'one GEM quadrant\n{2*half:.0f} mm', at=.36, side=16, ha='left')
        c.label('Window', P(x, y+50, front-5), (P(x, 0, front-60)[0], 200))
        c.label('Sensor', P(x, y+9, D['sensorCentreZ']), (2030, 240))
        c.label('Sensor', Q(x, y-9, D['sensorCentreZ']), (2040, 1690))
        c.text(1050, 1835, f'Refractive indices: silica {INDEX["LensSilica"]}, PMMA {INDEX["LensPMMA"]:.3f}, polycarbonate {INDEX["LensPC"]}.   '
               f'Focal length found: {light.focal_length():.1f} mm', size=29)
        return c

    def lens_coverage(self):
        D = self.D
        light = LightPath(self.g)
        sensor, gem = light.seen_heights()
        seen = lambda r: np.interp(r, sensor, gem)
        w, h = D['sensorX']/2, D['sensorY']/2
        t = np.linspace(-1, 1, 60)
        edge = np.concatenate([np.c_[w*t, 0*t+h], np.c_[0*t+w, -h*t], np.c_[-w*t, 0*t-h], np.c_[0*t-w, h*t]])
        r = np.hypot(*edge.T)
        area = edge*(seen(r)/r)[:, None]
        assert r.max() <= sensor.max()
        c = Canvas(1700, 1500)
        s = .72  # mm per pixel
        P = lambda x, y: np.array([690+x/s, 740-y/s])
        X, Y = D['gemX']/2, D['gemY']/2
        c.ax.add_patch(plt.Rectangle(P(-X, Y), 2*X/s, 2*Y/s, facecolor=np.array(MATERIALS['G4_Cu'][1])/255, alpha=.28, ec=INK, lw=2.5))
        c.ax.plot(*np.array([P(0, -Y), P(0, Y)]).T, color=INK, lw=1.5)
        c.ax.plot(*np.array([P(-X, 0), P(X, 0)]).T, color=INK, lw=1.5)
        for i, colour in enumerate(('#1d4ed8', '#c2410c', '#7e22ce', '#0f766e')):
            cx, cy = (1 if i % 2 else -1)*D['cameraX'], (1 if i//2 else -1)*D['cameraY']
            xy = np.array([P(cx+a, cy+b) for a, b in area])
            c.ax.fill(*xy.T, facecolor=colour, alpha=.13)
            c.ax.plot(*np.vstack([xy, xy[:1]]).T, color=colour, lw=3.5)
            c.ax.plot(*P(cx, cy), '+', color=colour, ms=20, mew=3)
            c.text(*(P(cx, cy)+[0, 42]), f'camera {i+1}', size=27, box=False)
        c.dim(P(-X, -Y)+[0, 150], P(X, -Y)+[0, 150], f'GEM {2*X:.0f} mm', extend=(P(-X, -Y), P(X, -Y)))
        c.dim(P(-X, -Y)-[150, 0], P(-X, Y)-[150, 0], f'GEM\n{2*Y:.0f} mm', extend=(P(-X, -Y), P(-X, Y)))
        width, height = 2*seen(w), 2*seen(h)
        cx, cy = D['cameraX'], D['cameraY']
        right = P(cx+width/2, 0)[0]+110
        c.dim((right, P(0, cy-height/2)[1]), (right, P(0, cy+height/2)[1]), f'seen by one\ncamera\n{height:.0f} mm', side=100,
              extend=(P(cx, cy-height/2), P(cx, cy+height/2)))
        top = P(0, cy+height/2)[1]-40
        c.dim((P(cx-width/2, 0)[0], top), (P(cx+width/2, 0)[0], top), f'{width:.0f} mm', side=-30, extend=(P(cx-width/2, cy), P(cx+width/2, cy)))
        c.label('One quadrant\n250 × 400 mm'.replace('250', f'{X:.0f}').replace('400', f'{Y:.0f}'), P(X-20, -Y+30), (1440, 1250))
        self.coverage = width, height
        return c

    # ------------------------------------------------------------ figures: external

    def tank(self):
        f, D = self.frame('tank'), self.D
        c = Canvas(f.w+300, f.h)
        c.image(self.draw('tank'), 150)
        P = self.at('tank', 150, 0)
        R, H = D['tankRadius'], D['tankHalfHeight']
        c.dim(P(R, -H, 0)+[60, 0], P(R, H, 0)+[60, 0], f'{2*H/1000:.1f} m', extend=(P(R, -H, 0), P(R, H, 0)))
        c.label('Water', P(3600, 3600, 0), (1700, 90))
        c.label('Detector, in an air cavity', P(-1500, self.g['vessel_half'][1], 500), (330, 80))
        # Reference bar standing on the tank floor in front of the cut.
        foot, head = P(-3300, -H, 1800), P(-3300, -H+1800, 1800)
        c.ax.plot(*np.array([foot, head]).T, color='#c00000', lw=9, zorder=6, solid_capstyle='butt')
        c.text(foot[0]-20, (foot[1]+head[1])/2, 'bar of 1.8 m,\nfor scale', ha='right')
        c.legend(80, f.h-50, ['G4_WATER', 'G4_Cu', 'PMMA'])
        return c

    def tank_sections(self):
        D = self.D
        R, H, S = D['tankRadius'], D['tankHalfHeight'], D['sourceRadius']
        cx, cy, cz = self.g['cavity_half']
        c = Canvas(2200, 1310)
        for name, x0, title in (('tank_top', 0, 'From above'), ('tank_side', 1120, 'From the side')):
            f = self.frame(name)
            c.image(self.draw(name, thicken=0), x0, 80)
            c.text(x0+540, 40, title, size=30, weight='bold')
            c.ax.add_patch(plt.Circle((x0+540, 620), S/f.scale, fill=False, ec='#c00000', lw=2.5, ls=(0, (7, 5)), zorder=5))
        P, Q = self.at('tank_top', 0, 80), self.at('tank_side', 1120, 80)
        water = lambda path: [b-a for v, a, b in self.paths[path] if v == 'WaterTank'][0]
        corner = np.array([cx, 0, cz])
        far = corner*R/np.hypot(cx, cz)
        c.dim(P(*corner), P(*far), f'thinnest water\n{water("tank_corner")/1000:.2f} m', at=.5, side=78)
        c.dim(P(0, 0, cz), P(0, 0, R), f'{water("tank_z")/1000:.2f} m')
        c.dim(P(-R, 0, 0), P(-cx, 0, 0), f'{water("tank_x")/1000:.2f} m', side=-30)
        level = P(0, 0, -R)[1]-40
        c.dim((P(-R, 0, 0)[0], level), (P(R, 0, 0)[0], level), f'tank diameter {2*R/1000:.1f} m', extend=(P(-R, 0, 0), P(R, 0, 0)))
        c.dim(P(-cx, 0, -cz)-[0, 24], P(cx, 0, -cz)-[0, 24], f'cavity {2*cx/1000:.2f} m', side=-32)
        c.dim(Q(0, cy, 0), Q(0, H, 0), f'{water("tank_up")/1000:.2f} m', at=.5)
        c.dim(Q(0, -H, R)+[36, 0], Q(0, H, R)+[36, 0], f'{2*H/1000:.1f} m', extend=(Q(0, -H, R), Q(0, H, R)))
        c.dim(Q(0, -cy, -cz)-[26, 0], Q(0, cy, -cz)-[26, 0], f'cavity\n{2*cy/1000:.2f} m', side=-70)
        c.dim(Q(0, -cy, -cz)+[0, 26], Q(0, -cy, cz)+[0, 26], f'{2*cz/1000:.2f} m', side=32)
        c.text(1100, 1200, f'Red dashed line: imaginary sphere, radius {S/1000:.2f} m, where every hall gamma starts', size=28)
        c.legend(620, 1270, ['G4_WATER', 'G4_AIR', 'G4_Cu', 'PMMA', 'CYGNO_gas'])
        return c

    def tank_event(self):
        D = self.D
        R, H, S = D['tankRadius'], D['tankHalfHeight'], D['sourceRadius']
        c = Canvas(2200, 1370)
        tracks = [event[0] for event in events(self.work/'gammas/log')]
        assert len(tracks) == GAMMAS
        kinds = {'missed': ('#9ca3af', 'missed the tank'), 'stopped': ('#1d4ed8', 'absorbed in the water'),
                 'out': ('#c2410c', 'left the water again'), 'inside': ('#7e22ce', 'reached the detector cavity')}
        def kind(track):
            if 'WaterTank' not in track['volume']:
                return 'missed'
            cavity = self.g['cavity_half']
            if any(all(abs(p[i]) < cavity[i]-1 for i in range(3)) for p in track['points']):
                return 'inside'
            return 'stopped' if track['volume'][-1] == 'WaterTank' else 'out'
        found = [kind(t) for t in tracks]
        for name, x0, title in (('tank_top', 0, 'From above'), ('tank_side', 1120, 'From the side')):
            f = self.frame(name)
            c.image(self.draw(name, thicken=0), x0, 80, fade=.35)
            c.text(x0+540, 40, title, size=30, weight='bold')
            circle = plt.Circle((x0+540, 620), S/f.scale, fill=False, ec='#c00000', lw=2, ls=(0, (7, 5)), zorder=5)
            c.ax.add_patch(circle)
            P = self.at(name, x0, 80)
            for track, k in zip(tracks, found):
                xy = np.array([P(*p) for p in track['points']])
                c.line(xy, kinds[k][0], 1.2 if k == 'missed' else 1.8, circle, 3 if k == 'missed' else 5)
                if k == 'stopped':
                    c.ax.plot(*xy[-1], 'o', color=kinds[k][0], ms=7, zorder=6)
        for i, (k, (colour, words)) in enumerate(kinds.items()):
            x, y = 200+(i % 2)*1000, 1210+(i//2)*50
            c.ax.plot([x, x+60], [y, y], color=colour, lw=5)
            c.text(x+76, y, f'{found.count(k)} {words}', ha='left', box=False)
        c.text(1100, 1330, f'{GAMMAS} hall gammas simulated; each line is one primary gamma, secondary particles not drawn', size=27)
        self.gamma_counts = {k: found.count(k) for k in kinds}
        return c

    def geant4_tank(self):
        f = self.frame('tank')
        return self.pair((halve(self.draw('tank')), self.viewer('view_external', 'tank')), self.TITLES, (f.w//2, f.h//2))

    def activity(self):
        return materials.chart(self.g)


FIGURES = ['detector_outside', 'detector_open', 'detector_side_section', 'detector_front_section', 'module', 'module_exploded', 'field_cage',
           'field_cage_section', 'gem_stack', 'event_k40', 'geant4_corner', 'geant4_lens', 'lens_section', 'lens_cutaway', 'lens_elements',
           'lens_contact', 'lens_light_path', 'lens_coverage', 'tank', 'tank_sections', 'tank_event', 'geant4_tank', 'activity']


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--only', help='comma-separated picture names; the manifest is then not rewritten')
    parser.add_argument('--work', type=Path, help='keep the intermediate files here; existing Geant4 output is reused with --only')
    args = parser.parse_args()
    started = time.time()
    build = args.build.resolve()
    names = args.only.split(',') if args.only else FIGURES
    temporary = None if args.work else tempfile.TemporaryDirectory(prefix='cygno-visuals-')
    work = args.work.resolve() if args.work else Path(temporary.name)
    IMAGES.mkdir(exist_ok=True)

    render(build, work/'export', 'none', ['export'])
    g = json.loads((work/'export/geometry.json').read_text())
    if g['geometry_hash'] != runtime.geometry_hash():
        raise RuntimeError('This build does not contain the current geometry headers: rebuild first')
    wanted = frames(g)
    pick = {f.name: f for group in wanted.values() for f in group}
    big = pick['tank']
    small_tank = Frame('x', big.w//2, big.h//2, big.c, big.r, big.u, big.scale*2)
    runs = {}
    def start(name, *arguments, **options):
        if not (args.only and (work/name/'log').exists()):
            runs[name] = geant4(build, work/name, *arguments, **options)
    start('k40', k40_macro(), ['--output-mode', 'compact'])
    start('gammas', gamma_macro(), ['--mode', 'external', '--output-mode', 'compact'])
    D = g['dimensions']
    top, last = D['sensorCentreZ']+D['sensorZ']/2, np.array(g['module_centres'][-1])
    # Geant4 defines its zoom relative to the size of what is visible.
    zoom = lambda f, *half: [f'/vis/viewer/zoomTo {float(np.linalg.norm(half)/(f.scale*min(f.w, f.h)/2))!r}']
    start('view', VIEWER + ['/control/execute macros/hide-inside.mac'] + zoom(pick['corner'], *g['vessel_half'][:2], top) + viewpoint(pick['corner'], 'corner')
          + ['/vis/geometry/set/visibility LensBarrel 0 false', '/vis/geometry/set/visibility Vessel 0 false']
          + zoom(pick['lens_side'], last[0]+D['cameraX']+D['windowRadius'], last[1]+D['cameraY']+D['windowRadius'], top) + viewpoint(pick['lens_side'], 'lens'),
          [], viewer=True)
    start('view_external', VIEWER + ['/control/execute macros/hide-inside.mac'] + zoom(small_tank, D['tankRadius'], D['tankHalfHeight'], D['tankRadius'])
          + viewpoint(small_tank, 'tank'), ['--mode', 'external'], viewer=True)

    with ThreadPoolExecutor() as pool:
        list(pool.map(lambda shield: render(build, work/shield, shield, ['export'] + lines(g)[shield], wanted[shield]), wanted))
    paths = read_paths(work/'none') | read_paths(work/'water-tank')
    checks = cross_check(g, paths)
    for name, process in runs.items():
        if process.wait():
            raise RuntimeError(f'Geant4 run {name} failed, see {work/name}/log')
    print(f'Rendered in {time.time()-started:.0f} s')

    pictures = Pictures(work, g, wanted, paths)
    with ProcessPoolExecutor(8) as pool:
        for problems in pool.map(pictures.save, names):
            for problem in problems:
                print('LAYOUT', problem)
    tank = json.loads((work/'water-tank/geometry.json').read_text())
    g['materials'] |= tank['materials']
    g['water_kg'] = next(v['mass_kg'] for v in tank['volumes'] if v['name'] == 'WaterTank')
    materials.chips(IMAGES)
    materials.page(g, HERE/'materials.md')
    readme = HERE/'README.md'
    if readme.exists():
        text = re.sub(r'(Geometry hash \| `)[^`]*', r'\g<1>'+g['geometry_hash'], readme.read_text())
        readme.write_text(re.sub(r'(Detector model \| `)[^`]*', r'\g<1>'+g['model'], text))
    if not args.only:
        manifest = {'model': g['model'], 'layout': g['layout'], 'geometry_hash': g['geometry_hash'],
                    'external_geometry_hash': g['external_geometry_hash'], 'geant4': g['geant4'].strip('$').strip(),
                    'inputs_sha256': {p: runtime.digest(REPO/p) for p in materials.INPUTS},
                    'images': sorted(p.name for p in IMAGES.iterdir()),
                    'navigator_checks_mm': {what: round(measured, 6) for what, measured, _ in checks}}
        (HERE/'manifest.json').write_text(json.dumps(manifest, indent=1)+'\n')
    print(f'{len(names)} pictures in {time.time()-started:.0f} s; {len(checks)} dimensions agree with the headers')


if __name__ == '__main__':
    main()
