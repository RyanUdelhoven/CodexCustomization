import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / 'scripts'))
from check_routes import inspect


class Routes(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / 'model'
        self.root.mkdir()
        self.entry = self.root / 'START.md'

    def check(self, *docs):
        with contextlib.redirect_stdout(io.StringIO()):
            return inspect(self.root, docs or ['START.md'])

    def test_templates_and_missing_reference(self):
        for template, target in [('entry', 'START.md'), ('work', 'runs/example/work.md')]:
            file = self.root / target
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes((SKILL / 'assets' / (template + '.md')).read_bytes())
        for target in ['index.md', 'runs/example/input.md']:
            (self.root / target).touch()
        docs = ('START.md', 'runs/example/work.md')
        self.assertEqual(self.check(*docs), 1)
        (self.root / 'references').mkdir()
        (self.root / 'references/rules.md').touch()
        self.assertEqual(self.check(*docs), 0)  # Future review not yet produced.

    def test_partial_support(self):
        (self.root / 'one two.md').touch()
        self.entry.write_text('[input](one%20two.md)')
        self.assertEqual(self.check(), 0)
        for markup in ('![[Target|alias]]', '[A][ref]', '[A](one%20two.md#part)',
                       '[B](https://example.org)', '[A](a(b).md)', '<a href="a">'):
            self.entry.write_text(markup)
            self.assertEqual(self.check(), 2)
        self.entry.write_text('[[A]] [B](missing.md#here)')
        self.assertEqual(self.check(), 1)

    def test_boundaries(self):
        outside = self.root.parent / 'outside.md'
        outside.touch()
        (self.root / 'redirect.md').symlink_to(outside)
        for target in ('../outside.md', '%2e%2e/outside.md', 'redirect.md'):
            self.entry.write_text('[A](' + target + ')')
            self.assertEqual(self.check(), 1)
        self.assertEqual(self.check('redirect.md'), 1)
        self.assertEqual(self.check('../outside.md'), 1)
