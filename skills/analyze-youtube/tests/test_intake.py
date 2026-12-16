import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import intake
import library
import research_settings
import workflow


class IntakeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.root = base / 'research'
        self.root.mkdir()
        (self.root / 'research.json').write_text(json.dumps(research_settings.MARKER))
        self.raw = base / 'evidence'
        self.config = base / 'settings.json'
        self.config.write_text(json.dumps({'library': str(self.raw), 'root': str(self.root)}))
        self.env = patch.dict(os.environ, {'INTERVIEW_RESEARCH_CONFIG': str(self.config),
            'HOME': str(base), 'INTERVIEW_RESEARCH_HOME': '', 'YOUTUBE_RESEARCH_HOME': ''})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.addCleanup(setattr, workflow, 'ROOT', workflow.ROOT)
        self.url = 'https://www.youtube.com/watch?v=example0001'
        self.alias = 'https://youtu.be/example0001?t=10&si=tracking'

    def test_register_aliases_and_state_without_reapplying(self):
        first = intake.register(self.root, self.url, topic='technology', ingested_at='unknown')
        self.assertIsNone(first['first_ingested_at'])
        tagged = intake.register(self.root, self.alias, topic='games', published_at='2020-03-01',
                                 ingested_at='2021-01-01T01:00:00+01:00')
        self.assertEqual(tagged['id'], first['id'])
        self.assertEqual(tagged['first_ingested_at'], '2021-01-01T00:00:00+00:00')
        self.assertEqual(tagged['topics'], ['technology', 'games'])
        self.assertIn('https://youtu.be/example0001', tagged['aliases'])
        self.assertNotIn('tracking', json.dumps(tagged))
        early = intake.register(self.root, self.url, ingested_at='2020-12-11', published_at='2020-03-01')
        self.assertEqual(early['first_ingested_at'], '2020-12-11')
        precision = intake.register(self.root, self.url, published_at='2020-03-01T23:30:00-05:00')
        self.assertEqual(precision['published_at'], '2020-03-01T23:30:00-05:00')
        with self.assertRaisesRegex(ValueError, 'Conflicting'):
            intake.register(self.root, self.url, published_at='2020-03-02')
        link = {'kind': 'youtube-run', 'id': 'run-example'}
        record = intake.update(self.root, first['id'], state='deferred', reason='Review next month',
                               legacy_link=link, family_id='related-example')
        repeat = intake.update(self.root, first['id'], state='acquired', legacy_link=link, advance_only=True)
        self.assertEqual(repeat, record)
        self.assertEqual(record['events'][0]['to'], 'deferred')
        self.assertEqual(record['family_id'], 'related-example')
        record = intake.register(self.root, self.url, recorded_at='2020-02-29', title='Synthetic interview')
        self.assertEqual(record['recorded_at'], '2020-02-29')
        self.assertEqual(intake.topic_id('TTRPGs'), 'ttrpg')
        self.assertEqual(intake.topic_id('Tech'), 'tech')
        self.assertEqual(intake.list_sources(self.root, topic='games', state='deferred'), [record])
        self.assertEqual(intake.list_sources(self.root, state='queued'), [])
        _, disposition = intake.register_result(self.root, self.url)
        self.assertEqual(disposition, 'deferred')

    def test_unknown_historical_ingest_stays_unknown_until_verified(self):
        record = intake.register(self.root, self.url, ingested_at='unknown')
        with patch.object(intake, 'now', return_value='2025-08-01T12:00:00+00:00'):
            duplicate = intake.register(self.root, self.alias, topic='Tech', title='Synthetic replay')
            new = intake.register(self.root, 'https://example.org/new-source')
        self.assertIsNone(record['first_ingested_at'])
        self.assertIsNone(duplicate['first_ingested_at'])
        self.assertEqual(new['first_ingested_at'], '2025-08-01T12:00:00+00:00')
        verified = intake.register(self.root, self.url, ingested_at='2021-05-01')
        self.assertEqual(verified['first_ingested_at'], '2021-05-01')
        earlier = intake.register(self.root, self.url, ingested_at='2020-04-01')
        self.assertEqual(earlier['first_ingested_at'], '2020-04-01')

    def test_metadata_sources_keep_the_first_check_per_fact(self):
        publisher = 'https://example.org/episode?utm_campaign=example'
        first = intake.register(self.root, self.url, published_at='2020-02-01', title='Synthetic',
                                metadata_source=publisher)
        checks = first['metadata_provenance']
        self.assertEqual({check['field'] for check in checks}, {'published_at', 'title'})
        self.assertEqual({check['source_url'] for check in checks}, {'https://example.org/episode'})
        second = intake.register(self.root, self.url, published_at='2020-02-01',
                                 metadata_source='https://example.org/episode')
        self.assertEqual(second['metadata_provenance'], checks)
        with self.assertRaises(ValueError):
            intake.register(self.root, self.url, title='Synthetic', metadata_source=publisher + '&token=test')
        self.assertEqual(intake.list_sources(self.root)[0], second)
        line = json.dumps({'url': self.url, 'recorded_at': '2020-01-31', 'metadata_source': publisher})
        call = subprocess.run([sys.executable, '-B', str(SCRIPTS / 'intake.py'), 'bulk'],
                              input=line, capture_output=True, text=True)
        self.assertEqual(call.returncode, 0, call.stderr)
        self.assertEqual(len(intake.list_sources(self.root)[0]['metadata_provenance']), 3)

    def test_bulk_persists_good_rows_when_another_row_fails(self):
        rows = f'{self.url}\nhttps://example.org/article?token=synthetic-value\n{self.alias}\n'
        call = subprocess.run([sys.executable, '-B', str(SCRIPTS / 'intake.py'), 'bulk', '--topic', 'games'],
                              input=rows, capture_output=True, text=True)
        self.assertEqual(call.returncode, 1)
        self.assertNotIn('synthetic-value', call.stderr)
        self.assertEqual([json.loads(line)['disposition'] for line in call.stdout.splitlines()],
                         ['new', 'duplicate'])
        self.assertEqual(len(list((self.root / 'sources').glob('*.json'))), 1)
        news = intake.register(self.root, 'https://example.org/articles?id=4&utm_medium=synthetic')
        self.assertEqual(news['url'], 'https://example.org/articles?id=4')

    def test_reject_local_secret_paths_and_unsafe_root(self):
        for url in ('https://localhost/a', 'https://127.0.0.1', 'https://u:p@example.org',
                    'file:///tmp/test', 'https://example.org/a?signature=synthetic'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                intake.register(self.root, url)
        with self.assertRaises(ValueError):
            intake.register(self.root.parent, self.url)
        with self.assertRaises(ValueError):
            library.setup(SCRIPTS.parents[2] / 'examples' / 'private-study')

    def test_start_threads_crash_resume_variants_and_refresh(self):
        root = library.setup(self.raw)
        speech = {'video_id': 'example0001', 'source': 'human_captions', 'language': 'en',
                  'segments': [{'text': 'Synthetic', 'start': 0.0, 'duration': 1.0}]}
        with patch.object(workflow, 'retrieve', return_value=speech) as fetch:
            with patch.object(workflow, 'sponsorblock', side_effect=RuntimeError('Simulated interruption')):
                with self.assertRaises(RuntimeError):
                    library.acquire_durable(root, self.url, ['en'], 'small')
            record_path = self.root / 'sources' / 'youtube-example0001.json'
            self.assertEqual(json.loads(record_path.read_text())['state'], 'failed')
            with patch.object(workflow, 'sponsorblock', return_value={'status': 'absent', 'segments': []}):
                with ThreadPoolExecutor(2) as pool:
                    calls = list(pool.map(lambda url: library.acquire_durable(root, url, ['en'], 'small'),
                                          [self.url, self.alias]))
                self.assertEqual(fetch.call_count, 1)
                self.assertEqual(calls[0]['run'], calls[1]['run'])
                self.assertEqual(calls[0]['source_version'], 'sha256-' + library.digest(Path(calls[0]['run']) / 'raw.json'))
                self.assertEqual(sum(call['reused'] for call in calls), 1)
                self.assertEqual(json.loads(record_path.read_text())['state'], 'acquired')
                french = library.acquire_durable(root, self.url, ['fr'], 'small')
                model = library.acquire_durable(root, self.url, ['en'], 'medium')
                new = library.acquire_durable(root, self.url, ['en'], 'small', refresh=True)
                again = library.acquire_durable(root, self.url, ['en'], 'small')
                self.assertEqual(new['run'], again['run'])
                self.assertEqual(len({calls[0]['run'], french['run'], model['run'], new['run']}), 4)
                self.assertEqual(fetch.call_count, 4)

    def test_different_purpose_keeps_checked_brief_and_intermediate_work(self):
        import test_library
        fixture = test_library.LibraryTests('test_resume_export_evidence_and_private_sources')
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        url = 'https://youtu.be/' + workflow.load(fixture.run / 'raw.json')['video_id']
        workflow.save(fixture.run / 'provenance.json', {'source': 'human_captions', 'language': 'en',
                                                       'requested_url': url})
        fixture.complete()
        before = {p.relative_to(fixture.run): library.digest(p) for p in fixture.run.rglob('*')
                  if p.is_file() and p.name != '.lock'}
        existing = (fixture.run / 'brief.md').read_text()
        with patch.object(workflow, 'retrieve', side_effect=AssertionError('Unexpected network call')):
            first = library.acquire_durable(fixture.root, url, ['en'], 'small')
            other = library.acquire_durable(fixture.root, url, ['en'], 'small', brief='Study interviewing style')
            same = library.acquire_durable(fixture.root, url, ['en'], 'small', brief=existing)
        self.assertEqual(first['analysis']['route'], 'inspect_existing_brief')
        self.assertEqual(other['analysis']['route'], 'separate_purpose')
        self.assertEqual(same['analysis']['route'], 'resume_existing_analysis')
        self.assertTrue(all(v == 'pass' for v in library.state(fixture.run).values()))
        self.assertEqual(before, {path: library.digest(fixture.run / path) for path in before})

    def test_verified_export_updates_only_the_matching_catalog(self):
        import test_library
        fixture = test_library.LibraryTests('test_resume_export_evidence_and_private_sources')
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.config.write_text(json.dumps({'library': str(fixture.root), 'root': str(self.root)}))
        fixture.complete()
        revision = Path(library.export(fixture.root, fixture.run)['export']).name
        library.export(fixture.root, fixture.run)
        records = intake.list_sources(self.root, state='analyzed')
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]['legacy_links'], [{'kind': 'video-export', 'id': revision}])
        self.assertIsNone(records[0]['first_ingested_at'])

    def test_legacy_selection_prefers_purpose_and_verified_stages(self):
        import test_library
        fixture = test_library.LibraryTests('test_resume_export_evidence_and_private_sources')
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        identifier = workflow.load(fixture.run / 'raw.json')['video_id']
        url = 'https://youtu.be/' + identifier
        info = {'requested_url': url, 'source': 'human_captions', 'language': 'en'}
        workflow.save(fixture.run / 'provenance.json', info)
        fixture.complete()

        raw_only = fixture.run.parent / ('run-' + '0' * 32)
        raw_only.mkdir()
        workflow.save(raw_only / 'manifest.json', {'owner': workflow.OWNER, 'run': raw_only.name})
        other_purpose = workflow.create()
        new_brief = 'Inspect interviewer follow-ups.'
        for run in (raw_only, other_purpose):
            for name in ('raw.json', 'sponsorblock.json', 'provenance.json'):
                (run / name).write_bytes((fixture.run / name).read_bytes())
        (other_purpose / 'brief.md').write_text(new_brief)
        library.checkpoint(other_purpose, '01-acquisition', 'Reviewed synthetic interview source')
        # Repair an older routing entry that chose the first UUID in the directory.
        import hashlib
        variant = hashlib.sha256(json.dumps([['en'], 'small']).encode()).hexdigest()[:20]
        cache = fixture.root / '.acquisitions'
        cache.mkdir()
        intake.atomic_json(cache / f'{identifier}-{variant}.json', {'run': raw_only.name, 'complete': True})
        with patch.object(workflow, 'retrieve', side_effect=AssertionError('Unexpected network call')):
            fullest = library.acquire_durable(fixture.root, url, ['en'], 'small')
            alternate = library.acquire_durable(fixture.root, url, ['en'], 'small', brief=new_brief)
            default = library.acquire_durable(fixture.root, url, ['en'], 'small')
        self.assertEqual(fullest['run'], str(fixture.run))
        self.assertEqual(alternate['run'], str(other_purpose))
        self.assertEqual(alternate['analysis']['route'], 'resume_existing_analysis')
        self.assertEqual(default['run'], fullest['run'])
        self.assertEqual(library.state(fixture.run)['05-synthesis'], 'pass')

    def test_durable_legacy_and_unconfigured_use(self):
        self.config.write_text('{}')
        root = library.setup(self.raw)
        speech = {'video_id': 'example0001', 'source': 'human_captions', 'language': 'en',
                  'segments': [{'id': 0, 'text': 'Old synthetic', 'start': 0, 'duration': 1}]}
        run = workflow.create()
        workflow.save(run / 'raw.json', speech)
        workflow.save(run / 'sponsorblock.json', {'status': 'absent', 'segments': []})
        workflow.save(run / 'provenance.json', {'requested_url': self.url, 'source': 'human_captions',
                                                'language': 'en', 'retrieved_at': '2020-01-01'})
        before = library.digest(run / 'provenance.json')
        with patch.object(workflow, 'retrieve') as fetch:
            one = library.acquire_durable(root, self.url, ['en'], 'small')
            two = library.acquire_durable(root, self.alias, ['en'], 'small')
            self.assertEqual(one['run'], str(run))
            self.assertEqual(one['run'], two['run'])
            fetch.assert_not_called()
        self.assertEqual(before, library.digest(run / 'provenance.json'))
        self.assertFalse((self.root / 'sources').exists())


if __name__ == '__main__':
    unittest.main()
