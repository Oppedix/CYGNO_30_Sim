"""The committed pictures must belong to the current geometry. Regenerate: python3 visuals/make_visuals.py --build BUILD"""
import json
import re
import unittest
from study import runtime as rt
from study.source_matrix import COPPER_ASSUMPTION

VISUALS = rt.REPO/'visuals'


class VisualsTests(unittest.TestCase):
    def test_pictures_match_the_current_geometry(self):
        manifest = json.loads((VISUALS/'manifest.json').read_text())
        self.assertEqual(manifest['geometry_hash'], rt.geometry_hash(), 'Geometry changed: regenerate visuals/')
        for path, digest in manifest['inputs_sha256'].items():
            self.assertEqual(rt.digest(rt.REPO/path), digest, f'{path} changed: regenerate visuals/')
        readme = (VISUALS/'README.md').read_text()
        for text in (manifest['model'], manifest['geometry_hash'], COPPER_ASSUMPTION):
            self.assertIn(text, readme)

    def test_pages_show_every_picture(self):
        images = json.loads((VISUALS/'manifest.json').read_text())['images']
        self.assertEqual(sorted(p.name for p in (VISUALS/'images').iterdir() if not p.name.startswith('.')), images)
        shown = set(re.findall(r'images/([\w.-]+)', ''.join(p.read_text() for p in VISUALS.glob('*.md'))))
        self.assertEqual(sorted(shown), images)


if __name__ == '__main__':
    unittest.main()
