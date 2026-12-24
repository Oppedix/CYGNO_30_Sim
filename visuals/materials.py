"""Materials page: composition from the constructed Geant4 materials, activities from the source matrix and scenarios."""
import json
from pathlib import Path

import numpy as np

from drawing import Canvas, INK, MATERIALS, hexcolour, plt
from study.source_matrix import COPPER_ASSUMPTION

REPO = Path(__file__).resolve().parents[1]
MATRIX = 'config/study/cygno-radioassay-v5.json'
SCENARIOS = ('measured', 'optimistic')
INPUTS = ['common/DetectorGeometry.hh', 'common/LensPrescription.hh', 'common/ExternalGeometry.hh', 'src/geometry/DetectorConstruction.cc',
          MATRIX, *(f'config/study/scenarios/{s}.json' for s in SCENARIOS)]
ISOTOPES = ('U238', 'Th232', 'K40')
# Source component: plain name, logical volumes.
COMPONENTS = {
    'Vessel': ('Vessel', ['Vessel']), 'LensBarrel': ('Lens barrels', ['LensBarrel']), 'Cathode': ('Cathodes', ['Cathode']),
    'GEMsCopper': ('GEM copper skins', ['GEMsCopper']), 'GEMsPolyimide': ('GEM cores', ['GEMsPolyimide']),
    'RingStrips': ('Field-cage strips', ['RingStrip']), 'RingSupports': ('Field-cage support', ['RingSupport']),
    'Resistors': ('Resistors', ['Resistor']), 'Windows': ('Windows', ['Window']),
    'LensSilica': ('Lens, silica elements', ['LensL1', 'LensL2', 'LensL8', 'LensL9']),
    'LensPMMA': ('Lens, PMMA elements', ['LensL3', 'LensL5', 'LensL6', 'LensL10', 'LensL12']),
    'LensPC': ('Lens, polycarbonate elements', ['LensL4', 'LensL7', 'LensL11']), 'Sensors': ('Sensors', ['Sensor'])}
FILLINGS = {'GasVolume': 'Drift gas (sensitive)', 'GEMTransferGas': 'Gas between the GEMs', 'VesselGas': 'Gas in the rest of the vessel',
            'Port': 'Gas in the ports'}
SOURCES = {  # full references: docs/STUDY_SOURCES.md
    'EFCu': 'electroformed copper, thesis Table 7.1', 'SNOAcrylic': 'SNO acrylic, arXiv:0709.4524 Table 3; K40 not reported',
    'RadiopurePMMA': 'Reynolds UVT acrylic, NIM A 943 (2019) 162443 Table 1; K40 from thesis Table 7.1',
    'Silicon': 'thesis Table 7.1', 'CompletedMBNLResistor': 'MBNL resistor, arXiv:2601.05985 Table 9'}


def element_grams(g):
    return {v['name'][4:]: 1000*v['mass_kg']/v['pieces'] for v in g['volumes'] if v['name'].startswith('LensL')}


def activities(g):
    """component -> scenario -> isotope -> (value, unit, is limit, total Bq), and the source texts."""
    matrix = json.loads((REPO/MATRIX).read_text())
    scenarios = {s: json.loads((REPO/f'config/study/scenarios/{s}.json').read_text())['activities'] for s in SCENARIOS}
    pieces = {v['name']: v['pieces'] for v in g['volumes']}
    table = {c: {s: {} for s in SCENARIOS} for c in COMPONENTS}
    sources = {}
    for row in matrix['contributions']:
        c, isotope = row['component'], row['chain_start']['name']
        for s in SCENARIOS:
            if 'activity' in row:
                value, unit, limit = row['activity'], row['activity_unit'], row['activity_basis'] == 'upper-limit-used-as-value'
                sources.setdefault(c, {})[s] = SOURCES[row['assay_material']]
            else:
                entry = scenarios[s][row['id']]
                value, unit, limit = entry['activity_Bq_kg'], 'Bq/kg', entry['upper_limit']
                found = sources.setdefault(c, {}).setdefault(s, [])
                assumption = 'assumed equal to PMMA: ' if entry['basis'].startswith('ASSUMPTION') else ''
                if assumption+entry['source'] not in found:
                    found.append(assumption+entry['source'])
            quantity = g['components'][c] if unit == 'Bq/kg' else sum(pieces[v] for v in COMPONENTS[c][1])
            table[c][s][isotope] = value, unit, limit, value*quantity
    return table, sources


def number(value):
    """Three significant digits in plain or scientific notation."""
    if value == 0:
        return '0'
    if .01 <= abs(value) < 1e4:
        digits = max(0, 2-int(np.floor(np.log10(abs(value)))))
        return f'{value:.{digits}f}'
    mantissa, exponent = f'{value:.2e}'.split('e')
    return f'{mantissa}×10<sup>{int(exponent)}</sup>'


def chips(folder):
    for material, (name, _) in MATERIALS.items():
        (folder/f'chip-{material}.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" width="28" height="18"><rect x="1" y="1" '
            f'width="26" height="16" fill="{hexcolour(material)}" stroke="#555"/></svg>\n')


def chip(material):
    return f'<img src="images/chip-{material}.svg" alt="{MATERIALS[material][0]}">'


def composition(material):
    return ', '.join(f'{symbol} {100*fraction:.1f}%' for symbol, fraction in sorted(material['elements'].items(), key=lambda x: -x[1]) if fraction > 5e-4)


def page(g, path):
    volumes = {v['name']: v for v in g['volumes']}
    table, sources = activities(g)
    out = ['# Materials and radioactivity', '', '<!-- Written by visuals/make_visuals.py: do not edit by hand. -->', '',
           f'> **{COPPER_ASSUMPTION}**', '',
           'What each part is made of in Geant4, how much there is of it, and how radioactive it is assumed to be. '
           'The colours are the ones used in all the pictures.', '', '![Total activity per component](images/activity.png)', '',
           'Total activity of each component. Only the windows and the lens elements differ between the two scenarios.', '',
           '## Composition and mass', '', '| | Component | Geant4 material | Composition by mass | Density g/cm³ | Pieces | Total mass kg |', '|---|---|---|---|---:|---:|---:|']
    for c, (name, parts) in COMPONENTS.items():
        m = volumes[parts[0]]['material']
        assert all(volumes[p]['material'] == m for p in parts)
        out.append(f'| {chip(m)} | {name} | `{m}` | {composition(g["materials"][m])} | {g["materials"][m]["density_g_cm3"]:.3g} | '
                   f'{sum(volumes[p]["pieces"] for p in parts):,} | {number(g["components"][c])} |')
    for v, name in FILLINGS.items():
        m = volumes[v]['material']
        out.append(f'| {chip(m)} | {name} | `{m}` | {composition(g["materials"][m])} | {g["materials"][m]["density_g_cm3"]:.3g} | '
                   f'{volumes[v]["pieces"]:,} | {number(volumes[v]["mass_kg"])} |')
    for m, name, mass in (('G4_AIR', 'Air around the vessel and inside the lenses', '-'), ('G4_WATER', 'Water tank (external mode only)', number(g['water_kg']))):
        out.append(f'| {chip(m)} | {name} | `{m}` | {composition(g["materials"][m])} | {g["materials"][m]["density_g_cm3"]:.3g} | 1 | {mass} |')
    out += ['', 'The gas, the air and the water are not radioactive sources in the standard simulation.', '', '## Activity', '',
            'Activity per kg, and the total for the whole detector. `<` is an upper limit used as the value; a dash means that no value is available and none is simulated.', '',
            '| | Component | Scenario | U238 | Th232 | K40 | Unit | Total U238 / Th232 / K40, mBq | Source |', '|---|---|---|---:|---:|---:|---|---|---|']
    for c, (name, parts) in COMPONENTS.items():
        m = volumes[parts[0]]['material']
        fixed = isinstance(sources[c]['measured'], str)
        for s in SCENARIOS[:1] if fixed else SCENARIOS:
            values = table[c][s]
            unit = next(iter(values.values()))[1]
            cells = [('<' if values[i][2] else '')+number(values[i][0]) if i in values else '-' for i in ISOTOPES]
            totals = ' / '.join(number(1000*values[i][3]) if i in values else '-' for i in ISOTOPES)
            text = sources[c][s] if fixed else '; '.join(sources[c][s])
            out.append(f'| {chip(m)} | {name} | {"both (fixed)" if fixed else s} | {" | ".join(cells)} | {unit.replace("reference-", "")} | {totals} | {text} |')
    out += ['', 'Full references and conversions: [radioactive sources](../docs/STUDY_SOURCES.md).', '']
    path.write_text('\n'.join(out))


def chart(g):
    """Total U238 + Th232 + K40 activity per component; a position, not a bar, because the axis is logarithmic."""
    table, sources = activities(g)
    total = {c: {s: 1000*sum(v[3] for v in table[c][s].values()) for s in SCENARIOS} for c in COMPONENTS}
    order = sorted(total, key=lambda c: -total[c]['measured'])
    w, row = 2000, 78
    c = Canvas(w, 190+row*len(order)+110)
    low, high = -4, 5
    X = lambda value: 560+(np.log10(value)-low)/(high-low)*1240
    bottom = 170+row*len(order)
    for e in range(low, high+1):
        c.ax.plot([X(10.**e)]*2, [140, bottom], color='#dddddd', lw=1.2, zorder=1)
        label = f'{10.**e:g}' if -3 <= e <= 3 else f'$10^{{{e}}}$'
        c.text(X(10.**e), bottom+30, label, box=False)
    c.text((X(10.**low)+X(10.**high))/2, bottom+78, 'Total activity in the detector, U238 + Th232 + K40 (mBq)', box=False)
    colours = {'measured': '#eb6834', 'optimistic': '#2a78d6', 'fixed': '#52514e'}
    for i, name in enumerate(order):
        y = 180+row*i
        c.text(530, y, COMPONENTS[name][0], ha='right', box=False)
        fixed = isinstance(sources[name]['measured'], str)
        a, b = total[name]['measured'], total[name]['optimistic']
        if not fixed:
            c.ax.plot([X(b), X(a)], [y, y], color='#b8b6b0', lw=3, zorder=2)
        for key, value in ((('fixed', a),) if fixed else (('measured', a), ('optimistic', b))):
            c.ax.plot(X(value), y, 'D' if fixed else 'o', color=colours[key], ms=13, mec='white', mew=1.5, zorder=4)
            left = key == 'optimistic'
            c.text(X(value)+(-24 if left else 24), y, f'{value:.3g}' if value < 1000 else f'{value:,.0f}', ha='right' if left else 'left', box=False, size=25)
    x = 560
    for key, words, marker in (('measured', 'measured scenario', 'o'), ('optimistic', 'optimistic scenario', 'o'), ('fixed', 'same in both scenarios', 'D')):
        c.ax.plot(x, 70, marker, color=colours[key], ms=14)
        c.text(x+26, 70, words, ha='left', box=False)
        x += 400
    return c
