"""List YouTube uploads without fetching speech. Freeze numbering and track selected work."""
import argparse
from contextlib import nullcontext
import hashlib
import html
import json
from pathlib import Path
import re
from urllib.parse import quote, unquote, urlsplit
from uuid import uuid4

from intake import atomic_json, file_lock, now
from library import text, validate_root
from research_settings import evidence_root

BASE = 'https://www.youtube.com'
SORTS = ('newest', 'oldest', 'title', 'views', 'duration')
STATES = ('queued', 'working', 'partial', 'blocked', 'complete')


def channel_url(value):
    url = urlsplit(value if '://' in value else 'https://' + value)
    path = unquote(url.path).rstrip('/')
    match = re.fullmatch(
        r'/(@[\w.·-]+|(?:channel|user|c)/[\w.·-]+)(?:/(?:videos|shorts|streams|featured|playlists|about|posts))?', path)
    if (url.scheme not in ('http', 'https') or url.netloc.lower() not in
            ('youtube.com', 'www.youtube.com', 'm.youtube.com') or not match
            or match[1].split('/')[-1] in ('.', '..')):
        raise ValueError('Expected a YouTube channel URL')
    return BASE + '/' + quote(match[1], safe='/@')


def leaves(info, gaps):
    if not info:
        gaps.add('Missing entry or page')
    elif 'entries' in info:
        entries = list(info['entries'] or [])
        if (info.get('playlist_count') or 0) > len(entries):
            gaps.add('Fewer entries than reported')
        for entry in entries:
            yield from leaves(entry, gaps)
    else:
        yield info


def inventory(url, extract, gaps):
    info = extract(url)
    if not info or 'entries' not in info:
        raise ValueError('Channel listing unavailable')
    channel = info.get('channel_id') or info.get('id')
    rows, pending = {}, set()

    def include(entry):
        key = entry.get('id') or ''
        if not re.fullmatch(r'[\w-]{11}', key, re.ASCII):
            gaps.add('Missing video ID')
            return
        if entry.get('live_status') in ('is_live', 'is_upcoming'):
            pending.add(key)
            return
        title = ' '.join((entry.get('title') or '').split())
        if not title or title in ('[Private video]', '[Deleted video]'):
            gaps.add('Missing or unavailable titles')
            return
        row = rows.setdefault(key, dict(id=key, title=title, url=f'{BASE}/watch?v={key}'))
        for field, source in [('views', 'view_count'), ('duration', 'duration')]:
            if row.get(field) is None:
                row[field] = entry.get(source)

    for entry in leaves(info, gaps):
        include(entry)
    if not rows:
        raise ValueError('No published titles returned. Check channel access and coverage.')
    ranked = True
    # A flat channel can be several separately ordered tabs. Interleave by uploads rank.
    if any(e and 'entries' in e for e in info['entries']):
        if re.fullmatch(r'UC[\w-]{22}', channel or '', re.ASCII):
            uploads = extract(f'{BASE}/playlist?list=UU{channel[2:]}')
            ranks = {}
            for item in leaves(uploads, gaps):
                key = item.get('id')
                if key not in pending:
                    include(item)
                    ranks.setdefault(key, len(ranks))
            if rows.keys() - ranks.keys():
                ranked = False
                gaps.add('Missing upload ranks. Unranked titles follow in tab order.')
            rows = dict(sorted(rows.items(), key=lambda pair: ranks.get(pair[0], len(ranks))))
        else:
            ranked = False
            gaps.add('No channel ID for cross-tab order. Only tab order available.')
    for rank, item in enumerate(rows.values(), start=1):
        item['rank'] = rank
    return dict(channel=url, channel_id=channel, captured=now(), gaps=sorted(gaps), ranked=ranked,
                live_or_upcoming=len(pending), videos=list(rows.values()))


def fetch(url):
    from yt_dlp import YoutubeDL
    from yt_dlp.utils import DownloadError
    gaps = set()

    class Log:
        def debug(self, message):
            pass

        def warning(self, message):
            gaps.add(message)

        error = warning

    options = dict(extract_flat=True, skip_download=True, cachedir=False, logger=Log(),
                   ignoreerrors=True, quiet=True)
    with YoutubeDL(options) as ydl:
        def extract(target):
            try:
                return ydl.extract_info(target, download=False)
            except DownloadError as error:
                gaps.add(str(error))
                return None
        return inventory(channel_url(url), extract, gaps)


def ordered(data, order, ids=None):
    videos = sorted(data['videos'], key=lambda item: item['rank'])
    if ids is not None:
        index = {item['id']: item for item in videos}
        if len(ids) != len(index) or set(ids) != set(index):
            raise ValueError('Supply every video ID exactly once')
        videos = [index[key] for key in ids]
    elif order == 'oldest':
        videos = videos[::-1]
    elif order == 'title':
        videos = sorted(videos, key=lambda row: row['title'].casefold())
    elif order in ('views', 'duration'):
        videos = sorted(videos, key=lambda row: (row[order] is None, -(row[order] or 0)))
    elif order != 'newest':
        raise ValueError('Custom sort requires ordered IDs')
    missing = sum(row[order] is None for row in videos) if order in ('views', 'duration') else 0
    if order == 'oldest' and not data['ranked']:
        raise ValueError('Resolve missing upload ranks before reversing the list')
    return dict(data, order=order, missing_sort_values=missing, videos=videos)


def save(root, data):
    snapshot = root / uuid4().hex
    snapshot.mkdir(mode=0o700)
    atomic_json(snapshot / 'catalog.json', data)
    lines = [f"# Channel uploads ({data['order']})", '', data['channel'], '',
             f"List `{snapshot.name}` · {len(data['videos'])} videos", '']
    if data['gaps']:
        lines.extend(['Coverage or order needs review. Check the catalog warnings.', ''])
    if data['missing_sort_values']:
        lines.extend([f"{data['missing_sort_values']} missing values appear last.", ''])
    for n, row in enumerate(data['videos'], 1):
        title = re.sub(r'([\\\[\]*_`~])', r'\\\1', html.escape(row['title'], quote=False))
        lines.append(f"**{n}.** [{title}]({row['url']})\n")
    text(snapshot / 'list.md', '\n'.join(lines))
    return dict(snapshot=snapshot.name, listing=str(snapshot / 'list.md'),
                count=len(data['videos']), **{k: v for k, v in data.items() if k != 'videos'})


def numbers(spec, size):
    result, invalid = {}, []
    spec = re.sub(r'(?<=\d)\s*[-–]\s*(?=\d)', '-', spec)
    for token in re.split(r'[,\s]+', spec.strip()):
        match = re.fullmatch(r'(\d+)(?:[-–](\d+))?', token)
        if match:
            start, end = int(match[1]), int(match[2] or match[1])
            if start <= end:
                result.update(dict.fromkeys(range(max(1, start), min(size, end) + 1)))
                if 1 <= start and end <= size:
                    continue
        invalid.append(token)
    return list(result), invalid


def child(root, name):
    if not re.fullmatch('[0-9a-f]{32}', name) or (root / name).is_symlink():
        raise ValueError('Use the original list or batch ID')
    return root / name


def select(folder, spec):
    source = (folder / 'catalog.json').read_bytes()
    videos = json.loads(source)['videos']
    picks, invalid = numbers(spec, len(videos))
    if not picks:
        raise ValueError('No valid numbers in selection')
    batch = child(folder, uuid4().hex)
    batch.mkdir(mode=0o700)
    work = dict(snapshot=folder.name, batch=batch.name, created=now(),
                catalog_sha256=hashlib.sha256(source).hexdigest(), unresolved=invalid,
                items=[dict(videos[n-1], number=n, state='queued', note='') for n in picks])
    atomic_json(batch / 'progress.json', work)
    return work


def progress(folder, batch, number=None, state=None, note=None):
    path = child(folder, batch) / 'progress.json'
    # Atomic replacement lets readers inspect status without writing to the library.
    with file_lock(path.with_suffix('.lock')) if number is not None else nullcontext():
        work = json.loads(path.read_text())
        source = (folder / 'catalog.json').read_bytes()
        digest = hashlib.sha256(source).hexdigest()
        if work['catalog_sha256'] != digest or (work['snapshot'], work['batch']) != (folder.name, batch):
            raise ValueError('List or batch changed. Reconcile original IDs before proceeding.')
        videos = json.loads(source)['videos']
        for item in work['items']:
            n = item['number']
            if not 1 <= n <= len(videos) or any(item[k] != videos[n-1][k] for k in ('id', 'url', 'title')):
                raise ValueError('Selection no longer matches the frozen list')
        if number is not None:
            row = next((item for item in work['items'] if item['number'] == number), None)
            if not row or state not in STATES or not note or not note.strip():
                raise ValueError('Supply a selected number, state and evidence or resume note')
            row.update(state=state, note=note, updated=now())
            atomic_json(path, work)
        return work


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path)
    commands = parser.add_subparsers(dest='action', required=True)
    scan = commands.add_parser('scan')
    scan.add_argument('url')
    scan.add_argument('--order', choices=SORTS, default='newest')
    for name in ('reorder', 'select', 'status', 'mark'):
        cmd = commands.add_parser(name)
        cmd.add_argument('snapshot')
        if name == 'reorder':
            cmd.add_argument('label', choices=('custom', *SORTS))
            cmd.add_argument('--ids', type=Path)
        elif name == 'select':
            cmd.add_argument('numbers')
        else:
            cmd.add_argument('batch')
            if name == 'mark':
                cmd.add_argument('number', type=int)
                cmd.add_argument('state', choices=STATES)
                cmd.add_argument('note')
    args = parser.parse_args()
    try:
        root = validate_root(args.library or evidence_root()) / 'channels'
        if root.is_symlink():
            raise ValueError('Use a real channels directory')
        if args.action == 'scan':
            root.mkdir(mode=0o700, parents=True, exist_ok=True)
            result = save(root, ordered(fetch(args.url), args.order))
        else:
            folder = child(root, args.snapshot)
            if args.action == 'reorder':
                data = json.loads((folder / 'catalog.json').read_text())
                if (args.label == 'custom') != bool(args.ids):
                    raise ValueError('Only custom order takes a required --ids file')
                ids = args.ids.read_text().split() if args.ids else None
                result = save(root, ordered(data, args.label, ids))
            elif args.action == 'select':
                result = select(folder, args.numbers)
            elif args.action == 'mark':
                result = progress(folder, args.batch, args.number, args.state, args.note)
            else:
                result = progress(folder, args.batch)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, OSError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
