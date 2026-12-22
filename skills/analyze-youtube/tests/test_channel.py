import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts'))
import channel as c


def video(n, title='A', **values):
    return dict(id=f'{n:011}', title=title, **values)


class ChannelTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.url = 'https://www.youtube.com/@example'
        self.rows = [video(1, 'Z [link](other) <i>', view_count=0, duration=3),
                     video(2, 'A', duration=10), video(3, 'A', view_count=20)]
        self.info = dict(channel_id='UC' + 'a'*22, entries=self.rows)

    def save(self):
        data = c.inventory(self.url, lambda url: self.info, set())
        return self.root / c.save(self.root, c.ordered(data, 'newest'))['snapshot']

    def test_only_channel_urls(self):
        self.assertEqual(c.channel_url('m.youtube.com/@example/shorts?si=xxx'), self.url)
        self.assertEqual(c.channel_url('youtube.com/c/test/streams'), c.BASE + '/c/test')
        for value in ['youtu.be/123', 'youtube.com/watch?v=x', 'youtube.com/playlist?list=y',
                      'youtube.com.evil/@a', 'youtube.com/c/..', 'youtube.com/@a%2Fwatch']:
            with self.assertRaises(ValueError):
                c.channel_url(value)

    def test_interleave_tabs_and_preserve_uploads_only_videos(self):
        self.info['entries'] = [dict(entries=[self.rows[0], self.rows[2]]),
                                dict(entries=[self.rows[1], self.rows[0], video(4, live_status='is_live')])]
        extract = Mock(side_effect=[self.info, dict(entries=[*self.rows, video(4), video(5)])])
        data = c.inventory(self.url, extract, set())
        self.assertEqual(extract.call_args.args[0], c.BASE + '/playlist?list=UU' + 'a'*22)
        self.assertEqual([int(v['id']) for v in data['videos']], [1, 2, 3, 5])
        self.assertEqual(data['live_or_upcoming'], 1)
        self.assertEqual(data['gaps'], [])

    def test_partial_results_disclose_missing_pages_titles_and_order(self):
        self.info['entries'] = [dict(entries=[None, video(3), video(2, ''), video(1)], playlist_count=6)]
        data = c.inventory(self.url, Mock(side_effect=[self.info, None]), set())
        self.assertEqual(len(data['videos']), 2)
        self.assertEqual(len(data['gaps']), 4)
        with self.assertRaises(ValueError):
            c.ordered(data, 'oldest')
        with self.assertRaises(ValueError):
            c.inventory(self.url, lambda url: None, set())

    def test_sorts_and_custom_permutation(self):
        data = c.inventory(self.url, lambda url: self.info, set())
        for order, expected in [('newest', [1, 2, 3]), ('oldest', [3, 2, 1]),
                                ('title', [2, 3, 1]), ('views', [3, 1, 2]), ('duration', [2, 1, 3])]:
            self.assertEqual([int(v['id']) for v in c.ordered(data, order)['videos']], expected)
        ids = [video(i)['id'] for i in (2, 1, 3)]
        self.assertEqual(c.ordered(data, 'custom', ids)['videos'][0]['id'], ids[0])
        with self.assertRaises(ValueError):
            c.ordered(data, 'custom', ids[:-1] + ids[:1])

    def test_frozen_selection_and_safe_links(self):
        first = self.save()
        self.rows.insert(0, video(4))
        second = self.save()
        self.assertNotEqual(first, second)
        listing = (first / 'list.md').read_text()
        self.assertIn(r'**1.** [Z \[link\](other) &lt;i&gt;](https://www.youtube.com/watch?v=00000000001)', listing)
        work = c.select(first, '3, 1-2, 2, 99')
        self.assertEqual([int(row['id']) for row in work['items']], [3, 1, 2])
        self.assertEqual(work['unresolved'], ['99'])
        self.assertEqual(c.select(second, '1')['items'][0]['id'], video(4)['id'])
        with self.assertRaises(ValueError):
            c.select(first, '0, 3-2, ???')

    def test_partial_range_and_reorder_without_rescan(self):
        self.assertEqual(c.numbers('2 – 6, 1', 3), ([2, 3, 1], ['2-6']))
        data = c.inventory(self.url, lambda url: self.info, set())
        restored = c.ordered(c.ordered(data, 'title'), 'newest')
        self.assertEqual(restored['videos'], data['videos'])

    def test_status_is_read_only_and_checks_selected_identity(self):
        folder = self.save()
        work = c.select(folder, '1, 2')
        batch = work['batch']
        self.assertEqual(c.progress(folder, batch), work)
        self.assertEqual([p.name for p in (folder / batch).iterdir()], ['progress.json'])
        work['items'][0]['url'] = work['items'][1]['url']
        (folder / batch / 'progress.json').write_text(json.dumps(work))
        with self.assertRaises(ValueError):
            c.progress(folder, batch)

    def test_resume_and_reject_drift(self):
        folder = self.save()
        batch = c.select(folder, '2, 3')['batch']
        c.progress(folder, batch, 2, 'blocked', 'No access')
        c.progress(folder, batch, 3, 'complete', 'Character creation report #3')
        self.assertEqual([r['state'] for r in c.progress(folder, batch)['items']], ['blocked', 'complete'])
        with self.assertRaises(ValueError):
            c.progress(folder, batch, 1, 'working', 'Not selected')
        (folder / 'catalog.json').write_text(json.dumps({}))
        with self.assertRaises(ValueError):
            c.progress(folder, batch)
        with self.assertRaises(ValueError):
            c.child(folder, '../other')


if __name__ == '__main__':
    unittest.main()
