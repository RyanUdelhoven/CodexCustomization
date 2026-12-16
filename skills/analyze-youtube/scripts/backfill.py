#!/usr/bin/env python3
"""Inventory retained analysis artifacts without acquiring or copying source material."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

from analyze_youtube import video_id
import intake
from research_settings import workspace
from library import STAGES
from workflow import OWNER


PAYLOADS = {'analysis.md', 'claims.json', 'knowledge.jsonl'}


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def relative(root, path):
    if not path.resolve().is_relative_to(root) or path.is_symlink():
        raise ValueError('Reference points outside its archive or uses a symbolic link')
    return path.relative_to(root).as_posix()


def digest(path):
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(block)
    return result.hexdigest()


def yt(identifier):
    if not isinstance(identifier, str) or not re.fullmatch(r'[A-Za-z0-9_-]{11}', identifier):
        raise ValueError('Invalid YouTube video identifier')
    return 'https://www.youtube.com/watch?v=' + identifier


def checked_hashes(root, folder, hashes, expected, cache=None):
    if not isinstance(hashes, dict) or set(hashes) != expected:
        raise ValueError('Hash manifest does not cover the expected payloads')
    for filename, expected_hash in hashes.items():
        path = folder / filename
        relative(root, path)
        if cache is None:
            actual_hash = digest(path)
        else:
            if path not in cache:
                cache[path] = digest(path)
            actual_hash = cache[path]
        if actual_hash != expected_hash:
            raise ValueError('Hash mismatch for ' + filename)


def json_lines(path):
    with path.open(encoding='utf-8') as stream:
        for line in stream:
            if line.strip():
                yield json.loads(line)


def portable_id(value):
    # Old schemas allow descriptive identifiers. Preserve the original string as metadata.
    if (not isinstance(value, str) or not value.strip() or not value.isprintable()
            or value.startswith(('/', '~/', 'file://')) or re.match(r'^[A-Za-z]:[\\/]', value)):
        raise ValueError('Missing or nonportable artifact ID')
    return value


class Inventory:
    def __init__(self, root, library, summaries):
        self.root = root
        self.library = library
        self.summaries = summaries
        self.sources = {}
        self.catalog = []
        self.gaps = []
        self.bindings = {}
        self.questions = {}

    def gap(self, path, issue):
        entry = {'artifact': str(path), 'issue': str(issue)}
        if entry not in self.gaps:
            self.gaps.append(entry)

    def discover(self, base, pattern, handler):
        for path in sorted(base.glob(pattern)):
            name = path.relative_to(base)
            try:
                relative(base, path)
                handler(path)
            except (ValueError, KeyError, IndexError, AttributeError, TypeError, OSError) as exc:
                # Store portable locators; files remain inside their named archive.
                owner = self.summaries if self.summaries and path.is_relative_to(self.summaries) else self.library
                name = path.relative_to(owner) if path.is_relative_to(owner) else name
                self.gap(name, str(exc) if type(exc) is ValueError
                         else 'Missing, malformed or unreadable ' + type(exc).__name__)

    def load_question(self, path):
        question = read(path)
        category = path.parents[1].name
        for rev in question['revisions']:
            text = rev.get('text')
            if isinstance(text, str) and text.strip():
                self.questions.setdefault(text.strip(), []).append({
                    'category': category, 'id': portable_id(question['id']), 'revision': rev['revision']})

    def tags(self, data):
        result = {}
        category = data.get('category')
        if isinstance(category, str) and category.strip():
            result['category'] = intake.topic_id(category)
        question = data.get('question')
        if isinstance(question, str) and len(self.questions.get(question.strip(), [])) == 1:
            result['question'] = self.questions[question.strip()][0]
        return result

    def add(self, identifier, pointer, *, state='registered', provenance=None, checked_provenance=False):
        yt(identifier)
        row = self.sources.setdefault(identifier, {
            'id': identifier, 'dates': [], 'publication_dates': [], 'titles': set(),
            'links': [], 'topics': set(), 'states': set()})
        row['states'].add(state)
        title = (provenance or {}).get('title')
        if checked_provenance and isinstance(title, str) and title.strip() and title.casefold() != 'unknown':
            row['titles'].add(title.strip())
        if pointer not in row['links']:
            row['links'].append(pointer)
        if pointer.get('question'):
            row['topics'].add(pointer['question']['category'])
        if pointer.get('category'):
            row['topics'].add(pointer['category'])
        for key, destination in [('retrieved_at', 'dates'), ('published_at', 'publication_dates')]:
            try:
                value = intake.iso_date((provenance or {}).get(key), preserve_offset=(key == 'published_at'))
                if value and value not in row[destination]:
                    row[destination].append(value)
            except (ValueError, TypeError):
                self.gap(pointer['path'], 'Unusable ' + key)

    def binding(self, path):
        m = re.fullmatch(r'([A-Za-z0-9_-]{11})-[a-f0-9]{20}\.json', path.name)
        if not m:
            return
        data = read(path)
        run = data['run']
        if not re.fullmatch(r'run-[a-f0-9]{32}', run):
            raise ValueError('Invalid acquisition run name')
        self.bindings[run] = (m[1], data)
        if not (self.library / 'runs' / run / 'manifest.json').is_file():
            self.gap(path.relative_to(self.library), 'Acquisition references a missing run')
            self.add(m[1], {'kind': 'acquisition', 'path': relative(self.library, path), 'id': run})

    def run(self, folder):
        marker = folder / 'manifest.json'
        relative(self.library, marker)
        manifest = read(marker)
        if manifest.get('owner') != OWNER or manifest.get('run') != folder.name:
            raise ValueError('Unrecognized run ownership marker')
        info = folder / 'provenance.json'
        relative(self.library, info)
        provenance = read(info) if info.is_file() else {}
        raw = folder / 'raw.json'
        relative(self.library, raw)
        identifiers = set()
        binding = self.bindings.get(folder.name)
        if binding:
            identifiers.add(binding[0])
        url = provenance.get('requested_url') or manifest.get('requested_url') or manifest.get('url')
        if url:
            identifiers.add(video_id(url))
        has_speech = False
        if raw.is_file():
            source = read(raw)
            identifiers.add(source['video_id'])
            has_speech = isinstance(source.get('segments'), list) and bool(source['segments'])
        if len(identifiers) != 1:
            raise ValueError('Missing or conflicting run source identity')
        identifier = identifiers.pop()
        checked = []
        cache = {}
        expected = set()
        for stage, names in STAGES.items():
            receipt = folder / stage / 'check.json'
            relative(self.library, receipt)
            expected.update(names)
            if not receipt.exists():
                break
            try:
                verdict = folder / stage / 'check.md'
                relative(self.library, verdict)
                if verdict.read_text().splitlines()[:1] != ['pass']:
                    raise ValueError('Stage lacks a pass verdict')
                checked_hashes(self.library, folder, read(receipt)['hashes'], expected, cache)
                checked.append(stage)
            except (KeyError, ValueError, OSError, TypeError):
                self.gap(folder.relative_to(self.library), 'Missing or stale ' + stage)
                break
        state = 'acquired' if has_speech else 'registered'
        if len(checked) == len(STAGES):
            state = 'analyzed'
        elif (binding and (binding[1].get('last_error') or binding[1].get('state') == 'failed')) or manifest.get('status') in ('failed', 'error') or any(
                (folder / name).is_file() for name in ('error.json', 'failure.json', 'failed.json')):
            state = 'failed'
        elif binding and not binding[1].get('complete') and not has_speech:
            self.gap(folder.relative_to(self.library), 'Acquisition unfinished; outcome unknown')
        pointer = {'kind': 'run', 'path': relative(self.library, folder), 'id': folder.name,
                   'stages_verified': checked, 'state': state}
        if raw.is_file():
            pointer['raw_sha256'] = cache.get(raw) or digest(raw)
        if info.is_file():
            pointer['provenance_sha256'] = cache.get(info) or digest(info)
        self.add(identifier, pointer, state=state, provenance=provenance, checked_provenance=bool(checked))

    def export(self, folder, collection=False):
        metadata = folder / 'metadata.json'
        relative(self.library, metadata)
        m = read(metadata)
        checked_hashes(self.library, folder, m['hashes'], PAYLOADS)
        if portable_id(m['revision']) != folder.name:
            raise ValueError('Export revision disagrees with its directory')
        pointer = {'kind': 'collection-export' if collection else 'video-export',
                   'path': relative(self.library, metadata), 'revision': m['revision'],
                   'payload_sha256': m['hashes'], 'metadata_sha256': digest(metadata), **self.tags(m)}
        related = {}
        if collection:
            if m['purpose'] != folder.parent.name or m['collection'] != folder.parents[2].name:
                raise ValueError('Collection or purpose identity disagrees with its directory')
            pointer.update(collection=portable_id(m['collection']), purpose=portable_id(m['purpose']))
        else:
            identifier = m['video_id']
            if video_id(m['source_url']) != identifier or folder.parent.name != identifier:
                raise ValueError('Export source identity disagrees with its directory')
            if m.get('checks') != dict.fromkeys(STAGES, 'pass'):
                raise ValueError('Export lacks the complete set of passing stage checks')
            related[identifier] = []
        claims = read(folder / 'claims.json')
        if collection:
            claims = claims['claims']
        pointer['claim_ids'] = sorted(portable_id(entry['id']) for entry in claims)
        all_ids = set()
        for unit in json_lines(folder / 'knowledge.jsonl'):
            uid = portable_id(unit['id'])
            if uid in all_ids:
                raise ValueError('Duplicate exported knowledge ID')
            all_ids.add(uid)
            if not collection:
                if unit['video_id'] != identifier or unit['revision'] != m['revision']:
                    raise ValueError('Knowledge unit points to a different source revision')
                related[identifier].append(uid)
            else:
                if unit.get('collection') != m['collection'] or unit.get('purpose') != m['purpose']:
                    raise ValueError('Knowledge unit points to a different collection or purpose')
                for evidence in unit['evidence']:
                    try:
                        vid = video_id(evidence.get('source_url') or '')
                    except ValueError:
                        continue  # Documents stay addressable through the catalog; no document content is copied.
                    related.setdefault(vid, set()).add(uid)
        pointer['knowledge_ids'] = sorted(all_ids)
        self.catalog.append(pointer)
        for vid, ids in related.items():
            self.add(vid, {**pointer, 'knowledge_ids': sorted(ids)},
                     state='registered' if collection else 'analyzed',
                     provenance=None if collection else m.get('provenance'), checked_provenance=not collection)

    def validate_index(self, path, collection=False):
        entries = read(path)
        if not isinstance(entries, list):
            raise ValueError('Invalid legacy index')
        checked = {item['path'] for item in self.catalog if item['kind'].endswith('-export')}
        for row in entries:
            target = path.parent / (row['path'] if collection else str(Path(row['knowledge']).parent))
            key = relative(self.library, target / 'metadata.json')
            if key not in checked:
                self.gap(key, 'Indexed export missing or failed integrity checks')

    def collection(self, folder):
        descriptor = folder / 'collection.json'
        relative(self.library, descriptor)
        if read(descriptor)['id'] != folder.name:
            raise ValueError('Collection identity disagrees with its directory')
        inventory = folder / '01-inventory/inventory.json'
        if inventory.is_file():
            pointer = {'kind': 'collection-inventory', 'collection': folder.name,
                       'path': relative(self.library, inventory), 'sha256': digest(inventory)}
            doc_ids = []
            for row in read(inventory)['sources']:
                try:
                    sid = portable_id(row['id'])
                    if row.get('kind') == 'video':
                        self.add(video_id(row['url']), {**pointer, 'source_id': sid})
                    elif row.get('kind') == 'document':
                        doc_ids.append(sid)
                    else:
                        raise ValueError('Unknown collection source kind')
                except (ValueError, KeyError, TypeError):
                    self.gap(pointer['path'], 'Unidentified collection source')
            self.catalog.append({**pointer, 'document_ids': doc_ids})
        else:
            self.gap(folder.relative_to(self.library), 'Missing collection inventory')
        self.discover(folder, 'exports/*/*', lambda revision: self.export(revision, collection=True))
        if (folder / 'index.json').is_file():
            relative(self.library, folder / 'index.json')
            self.validate_index(folder / 'index.json', collection=True)

    def summary(self, manifest):
        m = read(manifest)
        if m.get('status') != 'final':
            raise ValueError('Missing final snapshot status')
        doc = m.get('document')
        name = m.get('document_path') or (doc.get('path') if isinstance(doc, dict) else doc)
        filename = manifest.name.removesuffix('.manifest.json') + '.md'
        if name and Path(name).name != filename:
            raise ValueError('Snapshot document and manifest filenames disagree')
        source = manifest.with_name(filename)
        relative(self.summaries, source)
        expected = (m.get('document_sha256') or m.get('content_sha256') or m.get('sha256')
                    or (doc.get('sha256') if isinstance(doc, dict) else None))
        if not expected or digest(source) != expected:
            raise ValueError('Snapshot document hash missing or mismatched')
        pointer = {'kind': 'summary', 'path': relative(self.summaries, manifest),
                   'document': relative(self.summaries, source), 'document_sha256': expected,
                   'manifest_sha256': digest(manifest), **self.tags(m)}
        self.catalog.append(pointer)
        # Manifest schemas vary. Only declared source links can establish video membership.
        def collect(obj):
            if isinstance(obj, list):
                for v in obj:
                    collect(v)
            elif isinstance(obj, dict):
                for k in ('url', 'source_url', 'source_links', 'video_url', 'video_id'):
                    if k in obj:
                        if k == 'video_id':
                            try:
                                collect(yt(obj[k]))
                            except ValueError:
                                self.gap(pointer['path'], 'Unidentifiable video listed in snapshot')
                        else:
                            collect(obj[k])
            elif isinstance(obj, str):
                try:
                    identifier = video_id(obj)
                except ValueError:
                    return
                self.add(identifier, pointer)
        for key in ('sources', 'source_links', 'included_sources', 'included_chats', 'source_chats'):
            collect(m.get(key))

    def scan(self):
        self.discover(self.root, 'topics/*/questions/*.json', self.load_question)
        self.discover(self.library, '.acquisitions/*.json', self.binding)
        self.discover(self.library, 'runs/run-*', self.run)
        self.discover(self.library, 'videos/*/*', self.export)
        self.discover(self.library, 'index.json', self.validate_index)
        self.discover(self.library, 'collections/*', self.collection)
        if self.summaries:
            if self.summaries.is_dir():
                self.discover(self.summaries, '**/*.manifest.json', self.summary)
            else:
                self.gap('summaries', 'Summary archive unavailable')
        records = []
        missing_legacy = []
        priority = ('analyzed', 'acquired', 'failed', 'registered')
        for k, row in sorted(self.sources.items()):
            catalog_path = self.root / 'sources' / ('youtube-' + k + '.json')
            relative(self.root, catalog_path)
            catalog = read(catalog_path) if catalog_path.is_file() else {}
            if catalog and catalog.get('id') != 'youtube-' + k:
                raise ValueError('Private source identity disagrees with its filename')
            legacy_publication = None
            try:
                for value in sorted(row['publication_dates']):
                    legacy_publication = intake.merge_date('published_at', legacy_publication, value)
            except ValueError:
                self.gap(k, 'Conflicting publication dates in legacy evidence')
                legacy_publication = None
            try:
                published = intake.merge_date('published_at', catalog.get('published_at'), legacy_publication)
            except ValueError:
                self.gap(k, 'Catalog publication date conflicts with legacy evidence')
                published = catalog['published_at']
            ingested = min(filter(None, [*row['dates'], catalog.get('first_ingested_at')]), default=None)
            for field, absent, effective in (('published_at', not row['publication_dates'], published),
                                            ('first_ingested_at', not row['dates'], ingested)):
                if absent:
                    missing_legacy.append({'artifact': k, 'field': field, 'catalog_value': effective})
            if not ingested:
                self.gap(k, 'First ingestion date unknown')
            if not published and not row['publication_dates']:
                self.gap(k, 'Publication date unknown')
            runs = [link for link in row['links'] if link['kind'] == 'run']
            if len(row['titles']) > 1:
                self.gap(k, 'Conflicting retained titles; catalog title left alone')
            title = next(iter(row['titles'])) if len(row['titles']) == 1 else None
            records.append({'id': k, 'title': title, 'first_ingested_at': ingested,
                            'published_at': published,
                            'topics': sorted(row['topics']), 'state': next(s for s in priority if s in row['states']),
                            'legacy_links': row['links'], 'duplicate_runs': max(0, len(runs)-1)})
        return {'sources': records, 'catalog': self.catalog, 'gaps': self.gaps,
                'missing_legacy_metadata': missing_legacy,
                'topic_coverage': 'Unknown until explicit screening',
                'counts': {'sources': len(records), 'artifacts': len(self.catalog), 'gaps': len(self.gaps),
                           'duplicate_runs': sum(r['duplicate_runs'] for r in records)}}


def save_catalog(root, catalog):
    folder = root / 'legacy'
    relative(root, folder)
    folder.mkdir(mode=0o700, exist_ok=True)
    # Each retained artifact is independently addressable. A scan of a smaller archive never removes prior links.
    for item in catalog:
        encoded = (json.dumps(item, sort_keys=True, ensure_ascii=False, indent=2) + '\n').encode()
        target = folder / (hashlib.sha256(encoded).hexdigest() + '.json')
        relative(root, target)
        if target.is_file():
            if read(target) != item:
                raise ValueError('Existing content-addressed legacy pointer failed verification')
            continue
        # Payload hash names allow concurrent retries to converge on the same pointer.
        intake.atomic_json(target, json.loads(encoded))


def reviewed_topic_map(mapping_path):
    if not mapping_path:
        return {}
    values = read(Path(mapping_path))
    if not isinstance(values, dict):
        raise ValueError('Topic map must pair catalog YouTube IDs with reviewed topic slugs')
    mapping = {}
    for source_id, topic in values.items():
        if not re.fullmatch(r'youtube-[A-Za-z0-9_-]{11}', source_id):
            raise ValueError('Topic map contains an invalid catalog source ID')
        clean = intake.topic_id(topic)
        if not clean:
            raise ValueError('Topic map contains an empty topic')
        mapping[source_id.removeprefix('youtube-')] = clean
    return mapping


def copy_report(root, library, source, topic, pointer, apply):
    revision = pointer['revision']
    if not re.fullmatch(r'[a-zA-Z0-9_-]{1,150}', revision):
        raise ValueError('Revision cannot be used in a portable summary filename')
    old = library / Path(pointer['path']).parent / 'analysis.md'
    relative(library, old)
    data = old.read_bytes()
    expected = pointer['payload_sha256']['analysis.md']
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError('Verified report changed since inventory')
    # Preserve original bytes. Reports with private path references need individual review.
    body = data.decode('utf-8')
    if (re.search(r'(?<![a-zA-Z0-9/])(?:file://|~[/\\]|[a-zA-Z]:[\\/]|/(?:Users|home|private|Volumes|tmp|mnt|opt|var|etc|root|srv|media)/)', body)
            or str(library) in body or str(root) in body):
        raise ValueError('Report contains local filesystem paths; retained retrieval pointer only')
    target = root / 'topics' / topic / 'summaries' / ('youtube-' + source + '--' + revision + '.md')
    relative(root, target)
    if any(p.is_symlink() for p in target.parents if p.is_relative_to(root)):
        raise ValueError('Summary target contains a symbolic link')
    if target.exists():
        if digest(target) != expected:
            raise ValueError('Existing summary has different bytes; kept existing file')
    elif apply:
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        temp = None
        try:
            with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as stream:
                temp = Path(stream.name)
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            try:
                os.link(temp, target)
            except FileExistsError:
                if digest(target) != expected:
                    raise ValueError('Concurrent summary has different bytes; kept existing file')
        finally:
            if temp:
                temp.unlink(missing_ok=True)
    return {'kind': 'verified-report-copy', 'source_id': 'youtube-' + source,
            'path': relative(root, target), 'legacy_metadata': pointer['path'],
            'revision': revision, 'sha256': expected, 'category': topic}


def backfill(root, library, summaries=None, apply=False, topic_map=None, copy_summaries=False):
    root = workspace(root)
    library = Path(library).expanduser().resolve()
    summaries = Path(summaries).expanduser().resolve() if summaries else None
    if not library.is_dir():
        raise ValueError('Legacy research library does not exist')
    for local in (library, summaries):
        if local and (root.is_relative_to(local) or local.is_relative_to(root)):
            raise ValueError('Private workspace and legacy archive must be separate directories')
    if copy_summaries and not topic_map:
        raise ValueError('Copying summaries requires an explicitly reviewed topic map')
    mapping = reviewed_topic_map(topic_map)
    result = Inventory(root, library, summaries).scan()
    result['verified_report_copies'] = []
    missing = set(mapping) - {source['id'] for source in result['sources']}
    for unknown in sorted(missing):
        result['gaps'].append({'artifact': unknown, 'issue': 'Mapped source missing from legacy archive'})
    for record in result['sources']:
        topic = mapping.get(record['id'])
        if not topic:
            continue
        record['topics'] = sorted(set(record['topics']) | {topic})
        if copy_summaries:
            exports = [p for p in record['legacy_links'] if p['kind'] == 'video-export']
            if not exports:
                result['gaps'].append({'artifact': record['id'], 'issue': 'No verified report available to copy'})
            for pointer in exports:
                try:
                    copy = copy_report(root, library, record['id'], topic, pointer, apply)
                    result['verified_report_copies'].append(copy)
                    record['legacy_links'].append(copy)
                except (OSError, ValueError) as exc:
                    issue = str(exc) if type(exc) is ValueError else 'Report copy unavailable'
                    result['gaps'].append({'artifact': pointer['path'], 'issue': issue})
    result['counts']['gaps'] = len(result['gaps'])
    result['counts']['verified_report_copies'] = len(result['verified_report_copies'])
    result['mode'] = 'apply' if apply else 'dry-run'
    if apply:
        for record in result['sources']:
            url = yt(record['id'])
            source = intake.register(root, url, ingested_at=record['first_ingested_at'] or 'unknown')
            if record['title'] and not source.get('title'):
                intake.register(root, url, title=record['title'], ingested_at='unknown')
            if record['published_at']:
                try:
                    intake.register(root, url, published_at=record['published_at'], ingested_at='unknown')
                except ValueError as exc:
                    if not str(exc).startswith('Conflicting published_at dates'):
                        raise
                    result['gaps'].append({'artifact': record['id'], 'issue': 'Catalog publication date changed during import'})
            for pointer in record['legacy_links']:
                intake.update(root, source['id'], legacy_link=pointer)
            for topic in record['topics']:
                intake.update(root, source['id'], topic=topic)
            if record['state'] == 'failed':
                intake.update(root, source['id'], state='failed', from_states=('registered',),
                              reason='Legacy failure marker')
            elif record['state'] != 'registered':
                intake.update(root, source['id'], state=record['state'], advance_only=True,
                              reason='Legacy inventory')
        result['counts']['gaps'] = len(result['gaps'])
        ledger = {'kind': 'inventory', 'gaps': result['gaps'], 'counts': result['counts'],
                  'missing_legacy_metadata': result['missing_legacy_metadata'],
                  'topic_coverage': result['topic_coverage']}
        save_catalog(root, result['catalog'] + result['verified_report_copies'] + [ledger])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True, type=Path)
    parser.add_argument('--library', required=True, type=Path)
    parser.add_argument('--summaries', type=Path)
    parser.add_argument('--topic-map', type=Path, help='Private JSON object mapping reviewed catalog YouTube IDs to topics')
    parser.add_argument('--copy-summaries', action='store_true', help='Copy hash-verified analysis.md only for mapped sources')
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    try:
        result = backfill(args.root, args.library, args.summaries, args.apply, args.topic_map, args.copy_summaries)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError) as exc:
        parser.exit(1, str(exc) + '\n')


if __name__ == '__main__':
    main()
