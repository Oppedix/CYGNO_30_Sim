"""The guides must fit the code: links, paths, options, variables and quoted numbers. Standard library only."""
from pathlib import Path
import re
import shlex
import subprocess
import unittest
from study import runtime as rt
from study.source_matrix import read_matrix

REPO = rt.REPO
TRACKED = subprocess.run(['git', 'ls-files', '--cached', '--others', '--exclude-standard'],
                         cwd=REPO, capture_output=True, text=True).stdout.split('\n')
PAGES = [REPO/n for n in TRACKED if n.endswith('.md') and (REPO/n).is_file()
         and not n.startswith(('legacy/', 'data/', 'docs/history/', 'validation/references/'))]
TOP = {n.split('/')[0] for n in TRACKED if '/' in n}
FENCE = re.compile(r'^ *```(\w*)\n(.*?)^ *```', re.M | re.S)


def anchors(page):
    """The anchors GitHub gives to the headings of a page."""
    found = set()
    for heading in re.findall(r'^#+ (.+)$', FENCE.sub('', page.read_text()), re.M):
        slug = re.sub(r'[^\w\- ]', '', re.sub(r'\[([^]]*)\]\([^)]*\)', r'\1', heading).lower()).replace(' ', '-')
        while slug in found: slug += '-1'
        found.add(slug)
    return found


def commands(page):
    """Shell commands of a page as word lists, with continued lines joined."""
    for language, block in FENCE.findall(page.read_text()):
        if language in ('bash', 'sh'):
            for line in block.replace('\\\n', ' ').split('\n'):
                yield shlex.split(line.replace('(', ' ').replace(')', ' '), comments=True)


@unittest.skipUnless(PAGES, 'Needs a Git checkout')
class DocumentationTests(unittest.TestCase):
    def test_links(self):
        for page in PAGES+[REPO/'docs/history/README.md', REPO/'legacy/README.md', REPO/'data/README.md']:
            text = FENCE.sub('', page.read_text())
            for target in re.findall(r'\]\(([^)\s]+)\)', text)+re.findall(r'^\[[^]]+\]: (\S+)', text, re.M):
                if target.startswith('http'): continue
                with self.subTest(page=str(page.relative_to(REPO)), target=target):
                    path, _, anchor = target.partition('#')
                    linked = (page.parent/path).resolve() if path else page
                    self.assertTrue(linked.exists(), 'missing file')
                    if anchor: self.assertIn(anchor, anchors(linked))

    def test_repository_paths(self):
        for page in PAGES:
            text = page.read_text()
            words = [w for c in commands(page) for w in c]
            words += re.findall(r'`([^`\s]+)`', FENCE.sub('', text))
            for word in words:
                name = word.replace('$CYGNO_SRC/', '')
                if name.split('/')[0] not in TOP or '/' not in name or re.search(r'[*<$]', name): continue
                with self.subTest(page=str(page.relative_to(REPO)), path=word):
                    self.assertTrue((REPO/name).exists() or (page.parent/name).exists())

    def test_options_exist(self):
        checked = 0
        for page in PAGES:
            for command in commands(page):
                scripts = [w for w in (w.replace('$CYGNO_SRC/', '') for w in command)
                           if w.endswith(('.py', '.sh')) and (REPO/w).is_file()]
                if not scripts: continue
                source = (REPO/scripts[0]).read_text()
                for runner in re.findall(r'(?:internal|external)/study/simulate\.py', source):
                    source += (REPO/runner).read_text()  # cluster/run.sh passes its arguments on.
                for option in (w for w in command if w.startswith('--')):
                    with self.subTest(page=str(page.relative_to(REPO)), script=scripts[0], option=option):
                        self.assertRegex(source, re.escape(option)+r'(?![\w-])')
                        checked += 1
        self.assertGreater(checked, 50)

    def test_variables_are_defined(self):
        setup = (REPO/'docs/SETUP.md').read_text()
        for page in PAGES:
            text = page.read_text()
            for _, block in FENCE.findall(text):
                for name in set(re.findall(r'\$\{?([A-Z][A-Z0-9_]+)', block)):
                    with self.subTest(page=str(page.relative_to(REPO)), variable=name):
                        self.assertTrue(any(name+'=' in t for t in (setup, text)), 'not in SETUP.md or this page')

    def test_quoted_defaults(self):
        header = (REPO/'common/SimulationMode.hh').read_text()
        model = re.search(r'defaultDetectorModel\[?\]?\s*=\s*"([^"]+)"', header).group(1)
        config = rt.read(REPO/'config/study/cygno-11x7-v5.json')
        self.assertEqual((config['model'], config['layout']), (model, 'cygno-11x7-v1'))
        external = rt.read(REPO/'external/config/hall-c-gamma-2026-proxy.json')
        self.assertEqual((external['model'], external['layout'], external['shield']),
                         (model, config['layout'], 'water-tank'))
        count = {v: len(read_matrix(REPO/f'config/study/cygno-radioassay-{v}.json')['contributions']) for v in ('v4', 'v5')}
        for name in ('internal/README.md', 'docs/GEOMETRY.md'):
            self.assertIn(model, (REPO/name).read_text())
            self.assertIn(config['layout'], (REPO/name).read_text())
        for name in ('README.md', 'internal/README.md', 'docs/SOURCES.md', 'docs/GAS_BACKGROUNDS.md'):
            text = (REPO/name).read_text()
            for number in (count['v5'], count['v5']+2): self.assertRegex(text, rf'\b{number}\b')
        for page in PAGES:  # Only V4.md quotes the v4 numbers as a total.
            allowed = {str(count['v5']), str(count['v5']+2)}
            if page.name == 'V4.md': allowed |= {str(count['v4']), str(count['v4']+2)}
            for number in re.findall(r'\b(\d\d) (?:material )?contributions', page.read_text()):
                self.assertIn(number, allowed, page)


if __name__ == '__main__':
    unittest.main()
