#!/usr/bin/env python3
"""Check simple inline links in explicitly named Markdown routes. Never follow URLs."""
import argparse
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

INLINE = re.compile(r'\]\(([^()]*)\)')
OTHER = re.compile(r'\[\[|\]\s*\[|^\s*\[[^]]+\]:|<(?:a\b|img\b|https?://)', re.I)


def local(root, base, name):
    target = (base / name).resolve()
    if root != target and root not in target.parents:
        raise ValueError('outside root')
    return target


def inspect(root, documents):
    errors = warnings = links = size = 0
    for name in documents:
        try:
            if Path(name).is_absolute() or Path(name).suffix.lower() not in ('.md', '.markdown'):
                raise ValueError('expected a relative Markdown path')
            path = local(root, root, name)
            if not path.is_file() or path != (root / name).absolute():
                raise ValueError('missing or indirect document')
            content = path.read_bytes()
            size += len(content)
            lines = content.decode('utf-8').splitlines()
        except (OSError, ValueError, RuntimeError) as exc:
            errors += 1
            print(f'ERROR {name}: {exc}')
            continue

        for number, line in enumerate(lines, 1):
            where = f'{name}:{number}'
            if OTHER.search(line) or '](' in INLINE.sub('', line):
                warnings += 1
                print(f'REVIEW {where}: unsupported markup or wikilink')
            for raw in INLINE.findall(line):
                try:
                    url = urlsplit(raw)
                    if (url.scheme or url.netloc or not url.path or url.path.startswith('/')
                            or re.search(r'[\s<>\\]', raw)):
                        warnings += 1
                        print(f'REVIEW {where}: unsupported destination')
                        continue
                    if url.fragment or url.query:
                        warnings += 1
                        print(f'REVIEW {where}: fragment or query')
                    target = local(root, path.parent, unquote(url.path, errors='strict'))
                    if target.is_dir():
                        warnings += 1
                        print(f'REVIEW {where}: directory target')
                    elif not target.is_file():
                        raise ValueError('missing linked file')
                    else:
                        links += 1
                except (OSError, ValueError, RuntimeError) as exc:
                    errors += 1
                    print(f'ERROR {where}: {exc}')
    print(f'{size} bytes read, {links} local files linked, {errors} errors, {warnings} to review')
    return 1 if errors else 2 if warnings else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('documents', nargs='+')
    args = parser.parse_args()
    return inspect(args.root.resolve(), args.documents)


if __name__ == '__main__':
    raise SystemExit(main())
