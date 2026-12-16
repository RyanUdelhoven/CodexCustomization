import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import backfill
import intake
import research_settings


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data))


VIDEO = 'EXAMPLE0001'
OTHER = 'EXAMPLE0002'


class BackfillTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        outer = Path(tmp.name)
        self.root = outer / 'private'
        self.library = outer / 'evidence'
        self.summaries = outer / 'summaries'
        write(self.root / 'research.json', research_settings.MARKER)
        self.library.mkdir()
        self.env = mock.patch.dict('os.environ', {'YOUTUBE_RESEARCH_HOME': str(self.library)})
        self.env.start()
        self.addCleanup(self.env.stop)

    def run_record(self, num, video, when=None, failed=False):
        folder = self.library / 'runs' / ('run-' + format(num, '032x'))
        marker = {'owner': backfill.OWNER, 'run': folder.name, 'requested_url': backfill.yt(video)}
        if failed:
            marker['status'] = 'failed'
        else:
            write(folder / 'raw.json', {'video_id': video, 'segments': [{'id': 0, 'text': 'private raw sentence'}]})
        write(folder / 'manifest.json', marker)
        if when:
            write(folder / 'provenance.json', {'requested_url': backfill.yt(video), 'retrieved_at': when})
        return folder

    def export(self, video=VIDEO, collection=False):
        coll = 'sample-collection'
        revision = 'example-revision'
        if collection:
            archive = self.library / 'collections' / coll
            write(archive / 'collection.json', {'id': coll})
            write(archive / '01-inventory/inventory.json', {'sources': [
                {'kind': 'video', 'id': 'src-11', 'url': backfill.yt(video)},
                {'kind': 'document', 'id': 'document-a', 'path': 'documents/a.json'}]})
            folder = archive / 'exports' / 'example-purpose' / revision
            body = {'id': 'ku-trace', 'collection': coll, 'purpose': 'example-purpose',
                    'evidence': [{'id': 'e-45', 'source_url': backfill.yt(video)}]}
            meta = {'collection': coll, 'purpose': 'example-purpose', 'question': 'Exact question?'}
            write(archive / 'index.json', [{'path': 'exports/example-purpose/' + revision}])
        else:
            folder = self.library / 'videos' / video / revision
            body = {'id': 'historic-unit-17', 'video_id': video, 'revision': revision}
            meta = {'video_id': video, 'source_url': backfill.yt(video),
                    'checks': dict.fromkeys(backfill.STAGES, 'pass')}
            write(self.library / 'index.json', [{'knowledge': 'videos/' + video + '/' + revision + '/knowledge.jsonl'}])
        body['text'] = 'private narrative'
        write(folder / 'knowledge.jsonl', json.dumps(body) + '\n')
        write(folder / 'analysis.md', 'private narrative')
        write(folder / 'claims.json', {'claims': [{'id': 'c1'}]} if collection else [{'id': 'c1'}])
        meta.update(revision=revision, hashes={k: backfill.digest(folder / k) for k in backfill.PAYLOADS})
        write(folder / 'metadata.json', meta)
        return folder

    def source(self, video):
        return json.loads((self.root / 'sources' / ('youtube-' + video + '.json')).read_text())

    def test_resumable_history_and_no_payload_copy(self):
        self.run_record(1, VIDEO, '2020-02-04T11:00:00-05:00')
        self.run_record(2, VIDEO, '2021-11-04T11:00:00-05:00')
        self.run_record(3, OTHER, failed=True)
        self.export()
        dry = backfill.backfill(self.root, self.library, self.summaries)
        self.assertEqual({'sources': 2, 'artifacts': 1, 'gaps': 4, 'duplicate_runs': 1, 'verified_report_copies': 0}, dry['counts'])
        self.assertEqual(['research.json'], [p.name for p in self.root.iterdir()])
        intake.register(self.root, backfill.yt(VIDEO), ingested_at='2022-01-01')
        result = backfill.backfill(self.root, self.library, self.summaries, apply=True)
        self.assertEqual(4, result['counts']['gaps'])
        record = self.source(VIDEO)
        self.assertEqual('2020-02-04T16:00:00+00:00', record['first_ingested_at'])
        self.assertEqual('analyzed', record['state'])
        self.assertIsNone(self.source(OTHER)['first_ingested_at'])
        self.assertEqual('failed', self.source(OTHER)['state'])
        self.assertTrue(any('historic-unit-17' in v.get('knowledge_ids', []) for v in record['legacy_links']))
        before = {p: p.read_bytes() for p in self.root.rglob('*.json')}
        backfill.backfill(self.root, self.library, self.summaries, apply=True)
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob('*.json')})
        for data in before.values():
            for private in ('private raw sentence', 'private narrative', str(self.library)):
                self.assertNotIn(private.encode(), data)

    def test_tampered_export_and_stale_run_do_not_mark_analyzed(self):
        run = self.run_record(1, VIDEO)
        write(run / '01-acquisition/check.json', {'hashes': {}})
        write(run / '01-acquisition/check.md', 'pass')
        folder = self.export()
        write(folder / 'analysis.md', 'changed')
        result = backfill.backfill(self.root, self.library, apply=True)
        self.assertEqual('acquired', self.source(VIDEO)['state'])
        self.assertEqual(0, result['counts']['artifacts'])
        issues = [row['issue'] for row in result['gaps']]
        self.assertIn('Hash mismatch for analysis.md', issues)
        self.assertIn('Missing or stale 01-acquisition', issues)
        self.assertIn('Indexed export missing or failed integrity checks', issues)

    def test_exact_match_or_unclassified_snapshots_keep_coverage_unknown(self):
        write(self.root / 'topics/tech/questions/q-human.json', {
            'id': 'q-human', 'revisions': [{'revision': 2, 'text': 'Exact question?'}]})
        self.export(collection=True)
        doc = self.summaries / 'Tech/synthetic.md'
        write(doc, 'private summary text')
        write(doc.with_suffix('.manifest.json'), {
            'status': 'final', 'document_path': str(doc), 'document_sha256': backfill.digest(doc),
            'sources': [{'source_url': backfill.yt(OTHER)}], 'question': 'Similar question?'})
        result = backfill.backfill(self.root, self.library, self.summaries, apply=True)
        first = self.source(VIDEO)
        source = self.source(OTHER)
        self.assertEqual(['tech'], first['topics'])
        self.assertEqual('registered', first['state'])
        self.assertEqual('q-human', first['legacy_links'][-1]['question']['id'])
        self.assertEqual([], source['topics'])
        self.assertIsNone(source['first_ingested_at'])
        self.assertEqual('summary', source['legacy_links'][0]['kind'])
        self.assertEqual([], first['assessments'])
        self.assertIn('Unknown', result['topic_coverage'])
        self.assertNotIn('private summary text', json.dumps(result))
        self.assertFalse(any('private summary text' in p.read_text() for p in self.root.rglob('*.json')))
        self.assertTrue(any('document-a' in item.get('document_ids', []) for item in result['catalog']))

    def test_partial_bad_inputs_and_newer_review_survive(self):
        good = self.run_record(1, VIDEO)
        bad = self.run_record(2, OTHER)
        write(bad / 'raw.json', {'video_id': VIDEO, 'segments': []})
        write(good / 'provenance.json', {'requested_url': backfill.yt(VIDEO), 'published_at': '2024-01-01'})
        src = intake.register(self.root, backfill.yt(VIDEO), published_at='2025-01-01', ingested_at='unknown')
        intake.update(self.root, src['id'], state='deferred', reason='Saved for next month')
        result = backfill.backfill(self.root, self.library, apply=True)
        self.assertEqual('deferred', self.source(VIDEO)['state'])
        self.assertEqual('2025-01-01', self.source(VIDEO)['published_at'])
        issues = [r['issue'] for r in result['gaps']]
        self.assertIn('Missing or conflicting run source identity', issues)
        self.assertIn('Catalog publication date conflicts with legacy evidence', issues)

    def test_topic_map_copy_is_opt_in_verified_and_keeps_edited_copy(self):
        old = self.export()
        second = self.export(OTHER)
        meta = backfill.read(old / 'metadata.json')
        meta['provenance'] = {'title': 'Verified example title', 'published_at': '2022-01-01T23:30:00-06:00'}
        write(old / 'metadata.json', meta)
        mapping = self.root / 'reviewed-map.json'
        write(mapping, {'youtube-' + VIDEO: 'Tech'})
        args = dict(topic_map=mapping, copy_summaries=True)
        plans = backfill.backfill(self.root, self.library, **args)
        self.assertEqual(1, len(plans['verified_report_copies']))
        copy = self.root / plans['verified_report_copies'][0]['path']
        self.assertFalse(copy.exists())
        first = backfill.backfill(self.root, self.library, apply=True, **args)
        src = self.source(VIDEO)
        self.assertEqual('Verified example title', src['title'])
        self.assertEqual('2022-01-01T23:30:00-06:00', src['published_at'])
        self.assertEqual((old / 'analysis.md').read_bytes(), copy.read_bytes())
        self.assertEqual(backfill.digest(copy), first['verified_report_copies'][0]['sha256'])
        original_stat = copy.stat()
        original_registry = {p: p.read_bytes() for p in self.root.rglob('*.json')}
        repeated = backfill.backfill(self.root, self.library, apply=True, **args)
        self.assertEqual(first, repeated)
        self.assertEqual(original_stat.st_ino, copy.stat().st_ino)
        self.assertEqual(original_stat.st_mtime_ns, copy.stat().st_mtime_ns)
        self.assertEqual(original_registry, {p: p.read_bytes() for p in self.root.rglob('*.json')})
        self.assertEqual([], self.source(OTHER)['topics'])
        self.assertTrue((second / 'analysis.md').is_file())
        write(copy, 'edited copy')
        result = backfill.backfill(self.root, self.library, apply=True, **args)
        self.assertEqual('edited copy', copy.read_text())
        self.assertEqual([], result['verified_report_copies'])
        self.assertTrue(any('different bytes' in g['issue'] for g in result['gaps']))

    def test_copy_excludes_local_path_and_requires_reviewed_map(self):
        old = self.export()
        with self.assertRaisesRegex(ValueError, 'reviewed topic map'):
            backfill.backfill(self.root, self.library, apply=True, copy_summaries=True)
        write(old / 'analysis.md', 'Evidence under /Users/example/notes.')
        meta = backfill.read(old / 'metadata.json')
        meta['hashes']['analysis.md'] = backfill.digest(old / 'analysis.md')
        write(old / 'metadata.json', meta)
        mapping = self.root / 'map.json'
        write(mapping, {'youtube-' + VIDEO: 'tech'})
        result = backfill.backfill(self.root, self.library, apply=True, topic_map=mapping, copy_summaries=True)
        self.assertFalse((self.root / 'topics').exists())
        self.assertTrue(any('local filesystem paths' in v['issue'] for v in result['gaps']))
        self.assertEqual(['tech'], self.source(VIDEO)['topics'])

    def test_publisher_verified_catalog_date_resolves_a_legacy_gap(self):
        self.run_record(1, VIDEO, '2020-02-04')
        published = '2019-12-31T23:30:00-08:00'
        url = backfill.yt(VIDEO)
        intake.register(self.root, url, ingested_at='unknown', published_at=published, metadata_source=url)
        preview = backfill.backfill(self.root, self.library)
        self.assertEqual([], preview['gaps'])
        self.assertEqual(published, preview['sources'][0]['published_at'])
        self.assertEqual([{'artifact': VIDEO, 'field': 'published_at', 'catalog_value': published}],
                         preview['missing_legacy_metadata'])
        first = backfill.backfill(self.root, self.library, apply=True)
        before = {p: p.read_bytes() for p in self.root.rglob('*.json')}
        self.assertEqual(first, backfill.backfill(self.root, self.library, apply=True))
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob('*.json')})
        self.assertEqual(url, self.source(VIDEO)['metadata_provenance'][0]['source_url'])

    def test_compatible_date_and_timestamp_merge_for_preview_and_import(self):
        dates = [(VIDEO, '2020-07-14', '2020-07-14T18:00:00-07:00'),
                 (OTHER, '2020-07-14T18:00:00-07:00', '2020-07-14')]
        for num, (vid, existing, legacy) in enumerate(dates):
            run = self.run_record(num, vid)
            write(run / 'provenance.json', {'requested_url': backfill.yt(vid), 'retrieved_at': '2021-01-15',
                                            'published_at': legacy})
            intake.register(self.root, backfill.yt(vid), published_at=existing, ingested_at='unknown')
        dry = backfill.backfill(self.root, self.library)
        self.assertEqual([], dry['gaps'])
        expected = '2020-07-14T18:00:00-07:00'
        self.assertEqual([expected] * 2, [r['published_at'] for r in dry['sources']])
        apply = backfill.backfill(self.root, self.library, apply=True)
        self.assertEqual(dry['sources'], apply['sources'])
        self.assertEqual([expected] * 2, [self.source(v)['published_at'] for v in (VIDEO, OTHER)])
        self.assertEqual(apply, backfill.backfill(self.root, self.library, apply=True))

    def test_failed_binding_without_provenance_and_missing_summary(self):
        run = self.library / 'runs' / ('run-' + 'a' * 32)
        write(run / 'manifest.json', {'owner': backfill.OWNER, 'run': run.name})
        write(self.library / '.acquisitions' / (VIDEO + '-' + 'b' * 20 + '.json'),
              {'run': run.name, 'complete': False, 'state': 'failed', 'last_error': 'ValueError'})
        result = backfill.backfill(self.root, self.library, self.summaries, apply=True)
        self.assertEqual('failed', self.source(VIDEO)['state'])
        self.assertTrue(any(g['issue'] == 'Summary archive unavailable' for g in result['gaps']))


if __name__ == '__main__':
    unittest.main()
