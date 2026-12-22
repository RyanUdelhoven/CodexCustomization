"""Shared checks for retained evidence and optional research annotations."""
import re

NEGATION = re.compile(
    r"\b(?:not|no|never|none|neither|nor|nothing|nobody|nowhere|without|cannot|hardly|barely)\b|n['’]t\b",
    re.IGNORECASE,
)


def quote_text(source, text):
    if not isinstance(text, str) or not text.strip() or text not in source:
        raise ValueError('Quote must match retained source verbatim')
    # A substring can even start inside a negated word ("unsafe" -> "safe").
    if not re.search((r'(?<!\w)' if text[0].isalnum() else '') + re.escape(text)
                     + (r'(?!\w)' if text[-1].isalnum() else ''), source):
        raise ValueError('Quote cuts through a word. Expand or paraphrase.')
    if len(NEGATION.findall(source)) > len(NEGATION.findall(text)):
        raise ValueError('Quote omits possible negation. Review context and expand or paraphrase.')


def ideas(unit):
    values = unit.get('idea_ids', [])
    if not isinstance(values, list) or any(
            not isinstance(v, str) or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', v)
            for v in values) or len(values) != len(set(values)):
        raise ValueError('Use distinct lowercase hyphenated idea IDs')
    return values


def gaps(record):
    entries = record.get('open_gaps', [])
    if not isinstance(entries, list):
        raise ValueError('Expected a list of open gaps')
    for entry in entries:
        if not isinstance(entry, dict) or entry.get('kind') not in ('source', 'author'):
            raise ValueError('Identify the gap owner as source or author')
        for field in ('question', 'next'):
            if not isinstance(entry.get(field), str) or not entry[field].strip():
                raise ValueError('A gap needs a question and next action')
