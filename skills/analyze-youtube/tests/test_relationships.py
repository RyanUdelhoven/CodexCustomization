import contextlib
import io
from pathlib import Path
import unittest

import test_collection
import test_library
import collection
import evidence_rules
import library
import relationships
import workflow


class RelationshipTests(unittest.TestCase):
    def setUp(self):
        self.fixture = test_library.LibraryTests('test_resume_export_evidence_and_private_sources')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root
        self.run = self.fixture.run

    def collection_fixture(self):
        case = test_collection.CollectionTests('test_source_framework_and_question_invalidation')
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.path = collection.create(self.root, 'cases', 'Cases')
        (case.path / 'documents').mkdir()
        case.doc = case.doc.rename(case.path / 'documents/example.json')
        return case

    def test_review_shortening_in_both_stages(self):
        raw = workflow.load(self.run / 'raw.json')
        raw['segments'][0]['text'] = 'The example is not limited.'
        workflow.save(self.run / 'raw.json', raw)
        self.fixture.prepared()
        library.claims(self.run, [self.fixture.claim()])
        unit = self.fixture.unit()
        unit['quotes'][0]['text'] = 'limited'
        with self.assertRaisesRegex(ValueError, 'negation'):
            library.synthesis(self.run, 'Example', [unit])
        unit['quotes'][0]['text'] = 'not limited'
        library.synthesis(self.run, 'Example', [unit])
        case = self.collection_fixture()
        doc = workflow.load(case.doc)
        doc['passages'][0]['text'] = 'It isn’t a limited example.'
        workflow.save(case.doc, doc)
        with self.assertRaisesRegex(ValueError, 'negation'):
            case.shared()
        for source, cut in [('Not safe', 'safe'), ('unsafe', 'safe'),
                            ('Never safe. Never easy.', 'Never easy.'), ('Safe? No.', 'Safe')]:
            with self.assertRaises(ValueError):
                evidence_rules.quote_text(source, cut)

    def test_gap_scope_and_changes(self):
        self.fixture.prepared()
        progress = {'read_ids': [0, 1], 'open_gaps': [{'kind': 'source', 'question': 'How long?'}]}
        workflow.save(self.run / 'reading-progress.json', progress)
        with self.assertRaises(ValueError):
            library.checkpoint(self.run, '02-preparation', 'Review')
        progress['open_gaps'][0]['next'] = 'Check appendix'
        workflow.save(self.run / 'reading-progress.json', progress)
        library.checkpoint(self.run, '02-preparation', 'Review')
        self.assertEqual(library.state(self.run)['03-extraction'], 'stale')
        case = self.collection_fixture()
        case.inventory['open_gaps'] = [{'kind': 'guess', 'question': 'Where?', 'next': 'Check'}]
        with self.assertRaises(ValueError):
            case.shared()
        case.inventory['open_gaps'][0]['kind'] = 'source'
        case.shared()
        case.inventory['open_gaps'].append({'kind': 'author', 'question': 'Length?', 'next': 'Decide'})
        case.put('01-inventory', case.inventory)
        self.assertEqual(collection.state(case.path)['03-evidence'], 'stale')
        for ids in ('one', ['one', 'one'], ['../outside']):
            with self.assertRaises(ValueError):
                evidence_rules.ideas({'idea_ids': ids})

    def test_selected_revisions_cross_link_and_detect_drift(self):
        self.fixture.complete()
        old = Path(library.export(self.root, self.run)['export'])
        unit = dict(self.fixture.unit(), idea_ids=['scope-limit'])
        library.synthesis(self.run, 'Qualified', [unit])
        library.checkpoint(self.run, '05-synthesis', 'Checked meaning.')
        video = Path(library.export(self.root, self.run)['export'])
        case = self.collection_fixture()
        case.shared()
        case.purpose('history')
        case.synthesis['knowledge'][0].update(idea_ids=['scope-limit'], title='x`\n[click](file:///secret)')
        case.put('07-synthesis', case.synthesis, 'history')
        doc = Path(collection.export(case.path, 'history')['export'])
        routes = [str(p.relative_to(self.root)) for p in (video, doc)]
        args = ['--library', str(self.root), *routes]
        output = self.root / 'relationships.md'
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            relationships.main(args)
            relationships.main(['--check', *args])
            content = output.read_text()
            self.assertEqual(content.count('[scope-limit](#idea-scope-limit)'), 2)
            self.assertEqual(content.count('<a id="idea-scope-limit"></a>'), 1)
            grouped = content.split('## Idea `scope-limit`')[1].split('## Source')[0]
            for route in routes:
                self.assertIn(route + '/analysis.md', grouped)
                self.assertIn(route + '/knowledge.jsonl', grouped)
            for private in ('ACME', 'raw.json', 'documents/example.json', str(self.root), old.name, '\n[click]'):
                self.assertNotIn(private, content)
            self.assertIn('unclassified', relationships.render(self.root, [str(old.relative_to(self.root))]))
            with self.assertRaises(SystemExit):
                relationships.main(['--check', *args[:-1]])
            (doc / 'claims.json').write_text('changed')
            with self.assertRaises(SystemExit):
                relationships.main(args)
            self.assertEqual(output.read_text(), content)

    def test_map_rejects_redirects_and_unowned_targets(self):
        self.fixture.complete()
        video = Path(library.export(self.root, self.run)['export'])
        route = str(video.relative_to(self.root))
        output = self.root / 'relationships.md'
        output.write_text('keep')
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            relationships.main(['--library', str(self.root), route])
        self.assertEqual(output.read_text(), 'keep')
        (video / 'claims.json').rename(video / 'backup')
        (video / 'claims.json').symlink_to(video / 'backup')
        for bad in (route, '../private', 'runs/run-1', str(video)):
            with self.assertRaises(ValueError):
                relationships.render(self.root, [bad])
