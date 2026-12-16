#!/usr/bin/env python3
"""Register research source links without fetching their contents."""
import argparse
from contextlib import contextmanager
from datetime import date, datetime, timezone
import fcntl
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from analyze_youtube import video_id
import research_settings


STATES = ('registered', 'queued', 'acquiring', 'acquired', 'screened', 'deferred',
          'excluded', 'failed', 'analyzed')
PROGRESS = {'registered': 0, 'queued': 1, 'acquiring': 2, 'acquired': 3,
            'screened': 4, 'analyzed': 5}
TRACKING = {'fbclid', 'gclid', 'mc_cid', 'mc_eid', 'si', 'utm'}
SECRET = re.compile(r'token|auth|secret|password|credential|signature|session|^sig$|api.?key|^key$|x-amz-|x-goog-', re.I)


def now():
    return datetime.now(timezone.utc).isoformat()


def iso_date(value, *, preserve_offset=False):
    if value is None or value == 'unknown':
        return None
    if not isinstance(value, str):
        raise ValueError('Dates must be ISO dates or timestamps with a UTC offset')
    if re.fullmatch(r'\d{4}-\d\d-\d\d', value):
        return date.fromisoformat(value).isoformat()
    moment = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if moment.utcoffset() is None:
        raise ValueError('Timestamps require a UTC offset')
    return moment.isoformat() if preserve_offset else moment.astimezone(timezone.utc).isoformat()


def source_url(value):
    """Return canonical identity, URL and a sanitized observed alias."""
    if not isinstance(value, str) or not value.strip() or any(c.isspace() for c in value.strip()):
        raise ValueError('Expected a single public source URL')
    value = value.strip()
    if '://' not in value:
        if not re.match(r'^(?:www\.|m\.|music\.)?(?:youtube\.com|youtu\.be)/', value, re.I):
            raise ValueError('Use an absolute HTTP(S) source URL')
        value = 'https://' + value
    u = urlsplit(value)
    host = (u.hostname or '').lower().rstrip('.')
    if (u.scheme not in {'http', 'https'} or not host or u.username is not None
            or u.password is not None or '\\' in value or '%' in host):
        raise ValueError('Expected an HTTP(S) URL without embedded credentials')
    if '.' not in host or host.endswith(('.local', '.localhost')):
        raise ValueError('Expected a public source hostname')
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address and not address.is_global:
        raise ValueError('Expected a public source hostname')
    params = parse_qsl(u.query, keep_blank_values=True)
    if any(SECRET.search(key) for key, _ in params):
        raise ValueError('Use a public source URL without access or session parameters')
    if host in {'youtu.be', 'www.youtu.be', 'youtube.com', 'www.youtube.com', 'm.youtube.com', 'music.youtube.com'}:
        identifier = video_id(value)
        canonical = 'https://www.youtube.com/watch?v=' + identifier
        alias = urlunsplit(('https', host, u.path, 'v=' + identifier if u.path == '/watch' else '', ''))
        return 'youtube-' + identifier, canonical, alias
    host = host.encode('idna').decode()
    port = u.port
    if port is not None and (u.scheme, port) not in {('http', 80), ('https', 443)}:
        host = f'{host}:{port}'
    clean = [(key, val) for key, val in params if key.lower() not in TRACKING and not key.lower().startswith('utm_')]
    canonical = urlunsplit((u.scheme, host, u.path or '/', urlencode(clean), ''))
    return 'url-' + hashlib.sha256(canonical.encode()).hexdigest(), canonical, canonical


@contextmanager
def file_lock(path):
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'r+') as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        yield


def atomic_json(path, data):
    fd, name = tempfile.mkstemp(prefix='.writing-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


@contextmanager
def record_file(root, identifier):
    root = research_settings.workspace(root)
    if not re.fullmatch(r'(?:youtube-[A-Za-z0-9_-]{11}|url-[a-f0-9]{64})', identifier):
        raise ValueError('Invalid source ID')
    sources = root / 'sources'
    locks = root / '.locks'
    for folder in (sources, locks):
        if folder.is_symlink():
            raise ValueError('Private record directories must not be symbolic links')
        folder.mkdir(mode=0o700, exist_ok=True)
    with file_lock(locks / ('intake-' + identifier + '.lock')):
        path = sources / (identifier + '.json')
        if path.is_symlink():
            raise ValueError('Private record must not be a symbolic link')
        yield path


def add_unique(items, value):
    if value is not None and value not in items:
        items.append(value)


def label(value):
    if value is not None and (not isinstance(value, str) or not value.strip()):
        raise ValueError('Expected nonempty text')
    return value.strip() if value is not None else None


def topic_id(value):
    value = label(value)
    if value is None:
        return None
    slug = re.sub(r'[\s-]+', '-', value.lower())
    if slug == 'ttrpgs':
        slug = 'ttrpg'
    if len(slug) > 80 or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', slug):
        raise ValueError('Use a topic name made of words, digits, spaces or hyphens')
    return slug


def merge_date(field, previous_value, value):
    """Reconcile verified dates with different precision, preserving source-local calendar days."""
    if not value:
        return previous_value
    if not previous_value or previous_value == value:
        return value
    if len(previous_value) == 10 and value[:10] == previous_value:
        return value
    if len(value) == 10 and previous_value[:10] == value:
        return previous_value
    if iso_date(previous_value) == iso_date(value):
        return previous_value
    raise ValueError('Conflicting ' + field + ' dates; review source provenance')


def register_result(root, url, *, topic=None, published_at=None, ingested_at=None,
                    recorded_at=None, title=None, metadata_source=None):
    """Return record and intake disposition in the same lock transaction."""
    identifier, canonical, alias = source_url(url)
    ingested = iso_date(ingested_at)
    published, recorded = (iso_date(value, preserve_offset=True) for value in (published_at, recorded_at))
    topic, title = topic_id(topic), label(title)
    verified = {key: value for key, value in (('published_at', published), ('recorded_at', recorded),
                                               ('title', title)) if value is not None}
    if metadata_source is not None:
        _, metadata_source, _ = source_url(metadata_source)
        if not verified:
            raise ValueError('A metadata source must verify a publication date, recording date or title')
    with record_file(root, identifier) as path:
        is_new = not path.exists()
        if is_new and ingested_at is None:
            ingested = now()
        if not is_new:
            record = json.loads(path.read_text())
        else:
            record = {'schema_version': 1, 'id': identifier, 'url': canonical, 'aliases': [],
                      'first_ingested_at': None, 'published_at': None, 'recorded_at': None,
                      'title': None, 'topics': [],
                      'family_id': identifier, 'state': 'registered', 'events': [],
                      'legacy_links': [], 'assessments': [], 'metadata_provenance': []}
        previous = json.dumps(record, sort_keys=True)
        for field, value in (('published_at', published), ('recorded_at', recorded)):
            record[field] = merge_date(field, record.get(field), value)
        if title:
            record['title'] = title
        if metadata_source:
            checks = record.setdefault('metadata_provenance', [])
            for field, value in verified.items():
                fact = {'field': field, 'value': value, 'source_url': metadata_source}
                if not any(all(prior.get(key) == val for key, val in fact.items()) for prior in checks):
                    checks.append({**fact, 'first_verified_at': now()})
        if ingested and (not record['first_ingested_at'] or ingested < record['first_ingested_at']):
            record['first_ingested_at'] = ingested
        add_unique(record['aliases'], alias)
        add_unique(record['topics'], topic)
        if is_new or previous != json.dumps(record, sort_keys=True):
            atomic_json(path, record)
        disposition = {'acquiring': 'resume', 'queued': 'resume', 'acquired': 'progress',
                       'screened': 'progress', 'failed': 'failed', 'deferred': 'deferred',
                       'excluded': 'excluded'}.get(record['state'], 'duplicate')
        return record, 'new' if is_new else disposition


def register(root, url, *, topic=None, published_at=None, ingested_at=None, recorded_at=None,
             title=None, metadata_source=None):
    record, _ = register_result(root, url, topic=topic, published_at=published_at,
                                ingested_at=ingested_at, recorded_at=recorded_at, title=title, metadata_source=metadata_source)
    return record


def list_sources(root, *, topic=None, state=None):
    root = research_settings.workspace(root)
    topic = topic_id(topic)
    directory = root / 'sources'
    if directory.is_symlink():
        raise ValueError('Private record directories must not be symbolic links')
    records = []
    for path in sorted(directory.glob('*.json')):
        if path.is_symlink():
            raise ValueError('Private record must not be a symbolic link')
        record = json.loads(path.read_text())
        if (state is None or record['state'] == state) and (topic is None or topic in record['topics']):
            records.append(record)
    return sorted(records, key=lambda record: (record['first_ingested_at'] is None,
                                               record['first_ingested_at'] or '', record['id']))


def update(root, source_id, *, state=None, reason=None, topic=None, family_id=None,
           legacy_link=None, assessment=None, advance_only=False, from_states=None):
    """Update one existing record. advance_only preserves a later state or a deliberate hold."""
    if state is not None and state not in STATES:
        raise ValueError('Unknown source state')
    if family_id is not None and not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,159}', family_id):
        raise ValueError('Invalid source family identifier')
    if assessment is not None and not isinstance(assessment, dict):
        raise ValueError('Assessment must be a JSON object')
    if legacy_link is not None and not isinstance(legacy_link, (dict, str)):
        raise ValueError('Legacy link must be a portable reference')
    reason, topic = label(reason), topic_id(topic)
    with record_file(root, source_id) as path:
        if not path.exists():
            raise ValueError('Register source before updating it')
        record = json.loads(path.read_text())
        previous = json.dumps(record, sort_keys=True)
        current = record['state']
        if from_states is not None and current not in from_states:
            state = None
        if advance_only and (current not in PROGRESS or PROGRESS.get(state, -1) <= PROGRESS[current]):
            state = None
        if state is not None and current != state:
            record['state'] = state
            record['events'].append({'at': now(), 'from': current, 'to': state, 'reason': reason})
        if family_id:
            record['family_id'] = family_id
        add_unique(record['topics'], topic)
        add_unique(record['legacy_links'], legacy_link)
        add_unique(record['assessments'], assessment)
        if previous != json.dumps(record, sort_keys=True):
            atomic_json(path, record)
        return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, help='Marked private research workspace')
    sub = parser.add_subparsers(dest='command', required=True)
    add = sub.add_parser('register')
    add.add_argument('url')
    add.add_argument('--topic')
    add.add_argument('--published-at')
    add.add_argument('--ingested-at')
    add.add_argument('--recorded-at')
    add.add_argument('--title')
    add.add_argument('--metadata-source', help='Publisher URL checked for the supplied title or dates')
    listing = sub.add_parser('list', help='Show pending and completed catalog records')
    listing.add_argument('--topic')
    listing.add_argument('--state', choices=STATES)
    bulk = sub.add_parser('bulk', help='Read one URL or one JSON object per line')
    bulk.add_argument('file', nargs='?', type=Path, help='Default: stdin')
    bulk.add_argument('--topic')
    bulk.add_argument('--metadata-source', help='Default publisher URL for rows containing verified metadata')
    change = sub.add_parser('update')
    change.add_argument('id')
    change.add_argument('--state', choices=STATES)
    change.add_argument('--reason')
    change.add_argument('--family-id')
    change.add_argument('--topic')
    args = parser.parse_args()
    if args.command == 'register':
        record, disposition = register_result(args.root, args.url, topic=args.topic, published_at=args.published_at,
                                              ingested_at=args.ingested_at, recorded_at=args.recorded_at,
                                              title=args.title, metadata_source=args.metadata_source)
        record = {**record, 'disposition': disposition}
    elif args.command == 'list':
        record = list_sources(args.root, topic=args.topic, state=args.state)
    elif args.command == 'update':
        record = update(args.root, args.id, state=args.state, reason=args.reason,
                        family_id=args.family_id, topic=args.topic)
    else:
        failures = 0
        input_file = args.file.open() if args.file else sys.stdin
        try:
            for number, line in enumerate(input_file, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    item = json.loads(line) if line.startswith('{') else {'url': line}
                    record, disposition = register_result(
                        args.root, item['url'], topic=item.get('topic', args.topic),
                        published_at=item.get('published_at'), ingested_at=item.get('ingested_at'),
                        recorded_at=item.get('recorded_at'), title=item.get('title'),
                        metadata_source=item.get('metadata_source', args.metadata_source))
                    print(json.dumps({'line': number, 'id': record['id'], 'state': record['state'],
                                      'disposition': disposition}))
                except (ValueError, KeyError, TypeError) as exc:
                    print(json.dumps({'line': number, 'disposition': 'invalid', 'error': str(exc),
                                      'recovery': 'Correct and resubmit this line; successful lines are retained.'}),
                          file=sys.stderr)
                    failures += 1
        finally:
            if args.file:
                input_file.close()
        return int(bool(failures))
    print(json.dumps(record, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError) as exc:
        print(json.dumps({'error': str(exc)}), file=sys.stderr)
        sys.exit(1)
