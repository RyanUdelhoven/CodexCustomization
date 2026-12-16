#!/usr/bin/env python3
"""Maintain traceable evidence, changing assessments and private reflections for one research topic."""
import argparse
from contextlib import contextmanager
from datetime import date, datetime
import fcntl
import json
import os
from pathlib import Path
import re
import sys

from research_settings import workspace
from intake import atomic_json, topic_id


CONTRIBUTIONS = {"new", "repeated", "new_example", "qualification", "contradiction", "mention_only"}
CURRENCY = {"uncertain", "current", "persisting", "outdated", "superseded", "mixed"}


def segment(value):
    if not isinstance(value, str) or len(value) > 160 or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", value):
        raise ValueError("Use a safe category name or identifier")
    return value


def checked(path):
    if path.resolve() != path:
        raise ValueError("Research records must not be symlinks")
    return path


def read(path):
    return json.loads(checked(path).read_text(encoding="utf-8"))


def write(path, record):
    checked(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not path.exists() or read(path) != record:
        atomic_json(path, record)


@contextmanager
def topic(root, category, create=True):
    root = workspace(root)
    directory = checked(root / "topics" / segment(topic_id(category)))
    if create:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    elif not directory.exists():
        yield directory
        return
    descriptor = os.open(directory, os.O_RDONLY)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX if create else fcntl.LOCK_SH)
        yield directory
    finally:
        os.close(descriptor)


def required(row, *fields):
    if not isinstance(row, dict):
        raise ValueError("Expected a JSON object")
    for field in fields:
        if not isinstance(row.get(field), str) or not row[field].strip():
            raise ValueError(f"Missing text field {field}")


def known(row, fields):
    extra = row.keys() - set(fields)
    if extra:
        raise ValueError(f"Unrecognized fields: {', '.join(sorted(extra))}")


def iso_day(value):
    if not isinstance(value, str):
        raise ValueError("Expected a calendar date in YYYY-MM-DD form")
    return date.fromisoformat(value).isoformat()


def pub_day(value):
    if value is None or value == "" or value == "unknown":
        return None
    # Respect the calendar date in the source's stated offset.
    return datetime.fromisoformat(value.replace("Z", "+00:00")).date().isoformat()


def ids(value):
    if not isinstance(value, list):
        raise ValueError("Expected a list of record identifiers")
    result = [segment(x) for x in value]
    if len(set(result)) != len(result):
        raise ValueError("Duplicate identifier")
    return result


def attached(row, category):
    return any(topic_id(name) == category for name in row["topics"])


def source(path, source_id):
    row = read(path.parents[1] / "sources" / (segment(source_id) + ".json"))
    if row["id"] != source_id or not attached(row, path.name):
        raise ValueError("Register the source for this topic before using it")
    return row


def records(path):
    return [read(p) for p in sorted(checked(path).glob("*.json"))]


def store_once(path, row):
    if path.exists() and read(path) != row:
        raise ValueError(f"Conflicting record ID {row['id']}")
    write(path, row)


def ref(path, kind, identifier):
    return read(path / kind / (segment(identifier) + ".json"))


def evidence(path, payload):
    rows = payload if isinstance(payload, list) else [payload]
    if not rows:
        raise ValueError("Supply at least one evidence record")
    batch = {}
    for row in rows:
        fields = ("id", "concept_id", "source_id", "source_version", "locator", "speaker", "report",
                  "contribution", "elicitation")
        required(row, *fields)
        known(row, (*fields, "context", "limitations", "asked_question", "follow_ups"))
        record = {key: row[key] for key in fields}
        for key in ("context", "limitations"):
            if key in row:
                required(row, key)
                record[key] = row[key]
        segment(record["id"])
        segment(record["concept_id"])
        source(path, record["source_id"])
        if record["contribution"] not in CONTRIBUTIONS:
            raise ValueError("Unknown evidence contribution")
        if row["elicitation"] not in {"asked", "spontaneous", "unanswered", "not_applicable", "unknown"}:
            raise ValueError("Unknown elicitation value")
        if row["elicitation"] in {"asked", "unanswered"}:
            required(row, "asked_question")
            record["asked_question"] = row["asked_question"]
        elif "asked_question" in row or row.get("follow_ups"):
            raise ValueError("Recorded interviewer wording requires asked or unanswered elicitation")
        if row["elicitation"] == "unanswered" and row["contribution"] != "mention_only":
            raise ValueError("An unanswered question is mention_only")
        followups = row.get("follow_ups", [])
        if not isinstance(followups, list):
            raise ValueError("follow_ups must be a list")
        for entry in followups:
            required(entry, "question", "locator")
            known(entry, ("question", "locator", "answer"))
            if "answer" in entry:
                required(entry, "answer")
        record["follow_ups"] = followups
        target = checked(path / "evidence" / (record["id"] + ".json"))
        if (target.exists() and read(target) != record) or (target in batch and batch[target] != record):
            raise ValueError(f"Conflicting evidence ID {record['id']}")
        batch[target] = record
    for target, record in batch.items():
        write(target, record)
    # Derived dates can be rebuilt after any partial write or corrected source metadata.
    refresh(path, {r["concept_id"] for r in batch.values()})
    return {"evidence_ids": [r["id"] for r in batch.values()]}


def concept(path, key):
    target = checked(path / "concepts" / (segment(key) + ".json"))
    return read(target) if target.exists() else {"id": key, "assessments": []}


def derive(path, rows, cached_sources=None):
    cached_sources = cached_sources if cached_sources is not None else {}
    published, families = [], set()
    for source_id in sorted({r["source_id"] for r in rows if r["contribution"] != "mention_only"}):
        if source_id not in cached_sources:
            cached_sources[source_id] = source(path, source_id)
        row = cached_sources[source_id]
        published.append(pub_day(row.get("published_at")))
        families.add(row.get("family") or row.get("family_id") or source_id)
    known = [day for day in published if day]
    first, last = min(known, default=None), max(known, default=None)
    span = (date.fromisoformat(last) - date.fromisoformat(first)).days if first else None
    return {"first_published": first, "last_published": last, "observed_span_days": span,
            "dated_sources": len(known), "undated_sources": len(published) - len(known),
            "distinct_sources": len(published), "distinct_families": len(families)}


def grouped_evidence(path):
    groups = {}
    for row in records(path / "evidence"):
        groups.setdefault(row["concept_id"], []).append(row)
    return groups


def refresh(path, concepts=None):
    groups = grouped_evidence(path)
    selected = sorted(groups if concepts is None else concepts)
    cache = {}
    for key in selected:
        record = concept(path, key)
        record.update(derive(path, groups[key], cache))
        write(path / "concepts" / (key + ".json"), record)
    return {"concept_ids": selected}


def check_evidence_refs(path, row, *, concept_id=None, source_id=None):
    selected = [ref(path, "evidence", key) for key in ids(row.get("evidence_ids", []))]
    for evidence_row in selected:
        if concept_id is not None and evidence_row["concept_id"] != concept_id:
            raise ValueError("Evidence belongs to a different concept")
        if source_id is not None and evidence_row["source_id"] != source_id:
            raise ValueError("Evidence belongs to a different source")
    return selected


def new_substance(selected, history):
    cited = {key for entry in history for key in entry.get("evidence_ids", [])}
    return any(r["id"] not in cited and r["contribution"] not in {"repeated", "mention_only"} for r in selected)


def assessment(path, row):
    required(row, "id", "concept_id", "date", "currency", "assessment", "reason")
    known(row, ("id", "concept_id", "date", "currency", "assessment", "reason", "evidence_ids"))
    record = {key: row[key] for key in ("id", "concept_id", "date", "currency", "assessment", "reason")}
    segment(record["id"])
    record["date"] = iso_day(row["date"])
    if record["currency"] not in CURRENCY:
        raise ValueError("Unknown assessment currency")
    key = segment(record["concept_id"])
    evidence_rows = check_evidence_refs(path, row, concept_id=key)
    record["evidence_ids"] = [r["id"] for r in evidence_rows]
    overview = concept(path, key)
    history = overview["assessments"]
    for entry in history:
        if entry["id"] == record["id"]:
            if entry != record:
                raise ValueError("Conflicting assessment ID")
            return entry
    if not new_substance(evidence_rows, history):
        raise ValueError("A changed assessment needs new substantive evidence")
    if history and record["date"] < history[-1]["date"]:
        raise ValueError("Assessment dates must follow the recorded assessment history")
    history.append(record)
    write(path / "concepts" / (key + ".json"), overview)
    return record


def question(path, row):
    required(row, "id", "date", "text", "reason")
    known(row, ("id", "date", "revision", "text", "scope", "reason", "status", "best_answer", "evidence_ids",
                "open_issues", "reopen_if", "next_question"))
    key = segment(row["id"])
    target = checked(path / "questions" / (key + ".json"))
    doc = read(target) if target.exists() else {"id": key, "revisions": []}
    revision = row.get("revision")
    if type(revision) is not int or revision < 1:
        raise ValueError("Specify a positive question revision")
    record = {"revision": revision, "date": iso_day(row["date"]), "text": row["text"],
              "reason": row["reason"], "status": row.get("status", "active")}
    if record["status"] not in ("active", "retired"):
        raise ValueError("Question status must be active or retired")
    if "best_answer" in row or record["status"] == "retired":
        required(row, "best_answer")
        record["best_answer"] = row["best_answer"]
    record["evidence_ids"] = [r["id"] for r in check_evidence_refs(path, row)]
    for field in ("scope", "open_issues", "reopen_if"):
        if field in row:
            required(row, field)
            record[field] = row[field]
    if "next_question" in row:
        if record["status"] != "retired" or row["next_question"] == key:
            raise ValueError("A retired question may point to a different successor")
        ref(path, "questions", row["next_question"])
        record["next_question"] = row["next_question"]
    history = doc["revisions"]
    if revision <= len(history) and history[revision - 1] == record:
        return record
    if revision != len(history) + 1:
        raise ValueError("Question revision conflicts with history; reload before revising")
    if history and all(history[-1].get(k) == record.get(k) for k in ("text", "scope", "status")):
        raise ValueError("Unchanged question wording, scope and lifecycle; use answer to update research")
    if history and record["date"] < history[-1]["date"]:
        raise ValueError("Question dates must follow recorded history")
    history.append(record)
    write(target, doc)
    return record


def answer(path, row):
    required(row, "id", "question_id", "date", "best_answer", "reason", "limitations")
    known(row, ("id", "question_id", "question_revision", "date", "best_answer", "reason", "limitations", "evidence_ids"))
    key = segment(row["question_id"])
    doc = ref(path, "questions", key)
    revision = explicit_revision(doc, row)
    record = {k: row[k] for k in ("best_answer", "reason", "limitations")}
    record.update(id=segment(row["id"]), date=iso_day(row["date"]), question_id=key, question_revision=revision)
    selected = check_evidence_refs(path, row)
    record["evidence_ids"] = [entry["id"] for entry in selected]
    history = doc.setdefault("answers", [])
    for entry in history:
        if entry["id"] == record["id"]:
            if entry != record:
                raise ValueError("Conflicting answer ID")
            return entry
    if revision != len(doc["revisions"]) or doc["revisions"][-1]["status"] != "active":
        raise ValueError("Record new answers against the active question revision")
    relevant = [entry for entry in history if entry["question_revision"] == revision]
    previous = relevant[-1] if relevant else doc["revisions"][-1]
    if record["date"] < previous["date"]:
        raise ValueError("Answer date precedes the question or its existing answer")
    if not new_substance(selected, relevant + [doc["revisions"][-1]]):
        raise ValueError("A changed answer needs new substantive evidence")
    history.append(record)
    write(path / "questions" / (key + ".json"), doc)
    return record


def reflection(path, row):
    required(row, "id", "date", "statement", "user_reference")
    known(row, ("id", "date", "statement", "user_reference", "user_expressed", "concept_id",
                "question_id", "question_revision", "action", "outcome", "next_test"))
    if row.get("user_expressed") is not True:
        raise ValueError("Reflections require an explicitly expressed user statement")
    key = segment(row["id"])
    record = {"id": key, "date": iso_day(row["date"]), "statement": row["statement"],
              "user_reference": row["user_reference"], "user_expressed": True}
    if not any(row.get(k) for k in ("concept_id", "question_id")):
        raise ValueError("Link a reflection to a concept or question")
    if "concept_id" in row:
        record["concept_id"] = ref(path, "concepts", row["concept_id"])["id"]
    if "question_id" in row:
        item = ref(path, "questions", row["question_id"])
        record["question_id"] = item["id"]
        record["question_revision"] = explicit_revision(item, row)
    elif "question_revision" in row:
        raise ValueError("Question revision requires question_id")
    for field in ("action", "outcome", "next_test"):
        if field in row:
            required(row, field)
            record[field] = row[field]
    store_once(path / "reflections" / (key + ".json"), record)
    return record


def explicit_revision(doc, row):
    rev = row.get("question_revision")
    if type(rev) is not int or not 1 <= rev <= len(doc["revisions"]):
        raise ValueError("Supply the reviewed question_revision")
    return rev


def screen(path, row):
    required(row, "id", "source_id", "question_id", "source_version", "date", "status", "scope")
    known(row, ("id", "source_id", "question_id", "source_version", "date", "status", "scope",
                "question_revision", "evidence_ids", "complete_source", "supersedes"))
    key = segment(row["id"])
    doc = ref(path, "questions", row["question_id"])
    revision = explicit_revision(doc, row)
    source(path, row["source_id"])
    record = {k: row[k] for k in ("id", "source_id", "question_id", "source_version", "status", "scope")}
    record.update(date=iso_day(row["date"]), question_revision=revision)
    selected = check_evidence_refs(path, row, source_id=row["source_id"])
    if any(e.get("source_version") != row["source_version"] for e in selected):
        raise ValueError("Screening evidence belongs to a different source version")
    record["evidence_ids"] = [r["id"] for r in selected]
    if row["status"] not in ("partial", "matched", "no_match"):
        raise ValueError("Use partial, matched or no_match")
    if (row["status"] == "matched" and not selected) or (row["status"] == "no_match" and selected):
        raise ValueError("Matched screens require evidence; no_match requires an empty evidence list")
    if type(row.get("complete_source")) is not bool or row["complete_source"] != (row["status"] != "partial"):
        raise ValueError("Set complete_source=true only for full-source matched or no_match screening")
    record["complete_source"] = row["complete_source"]
    folder = path / "questions" / doc["id"] / "screenings"
    if "supersedes" in row:
        previous = read(folder / (segment(row["supersedes"]) + ".json"))
        if previous["id"] == key or any(previous[k] != record[k] for k in
                                        ("source_id", "question_revision", "source_version")):
            raise ValueError("Screen correction requires another record for the same source, version and question")
        record["supersedes"] = previous["id"]
    target = folder / (key + ".json")
    store_once(target, record)
    return record


def coverage(all_screens, revision, versions):
    groups = {}
    for entry in all_screens:
        key = (entry["source_id"], entry["source_version"])
        if entry["question_revision"] == revision and key in versions:
            groups.setdefault(key, []).append(entry)
    result = []
    for (source_id, version), entries in sorted(groups.items()):
        entries.sort(key=lambda e: (e["date"], e["id"]))
        superseded = {e["supersedes"] for e in entries if "supersedes" in e}
        complete = {e["status"] for e in entries if e["status"] != "partial" and e["id"] not in superseded}
        status = "needs_review" if len(complete) > 1 else next(iter(complete), "partial")
        result.append({"source_id": source_id, "source_version": version, "status": status,
                       "screens": [{"id": e["id"], "scope": e["scope"]} for e in entries]})
    result.extend({"source_id": source_id, "source_version": version, "status": "pending", "screens": []}
                  for source_id, version in sorted(versions - groups.keys(), key=lambda k: (k[0], k[1] or "")))
    return result


def status(path, question_id=None, revision=None, source_id=None, source_version=None):
    groups = grouped_evidence(path)
    cache = {r["id"]: r for r in records(path.parents[1] / "sources") if attached(r, path.name)}
    concepts = []
    for key, rows in sorted(groups.items()):
        latest = concept(path, key)["assessments"]
        concepts.append({"id": key, **derive(path, rows, cache),
                         "last_assessment": latest[-1] if latest else None})
    versions = {(r["source_id"], r["source_version"]) for group in groups.values() for r in group}
    for source_key, row in cache.items():
        for link in row.get("legacy_links", []):
            if isinstance(link, dict) and link.get("kind") == "youtube-run" and link.get("source_version"):
                versions.add((source_key, link["source_version"]))
            elif isinstance(link, dict) and link.get("kind") == "run" and link.get("raw_sha256"):
                versions.add((source_key, "sha256-" + link["raw_sha256"]))
    docs = records(path / "questions")
    screenings = {}
    for doc in docs:
        screenings[doc["id"]] = records(path / "questions" / doc["id"] / "screenings")
        versions.update((r["source_id"], r["source_version"]) for r in screenings[doc["id"]])
    with_version = {key[0] for key in versions}
    versions.update((identifier, None) for identifier in cache.keys() - with_version)
    if source_id is not None:
        if source_id not in cache:
            raise ValueError("Source is not attached to this topic")
        versions = ({(source_id, source_version)} if source_version else
                    {v for v in versions if v[0] == source_id})
    if question_id:
        docs = [ref(path, "questions", question_id)]
    questions = []
    assessment_dates = [c["last_assessment"]["date"] for c in concepts if c["last_assessment"]]
    for doc in docs:
        selected = len(doc["revisions"]) if revision is None else explicit_revision(doc, {"question_revision": revision})
        selected_record = doc["revisions"][selected - 1]
        answers = [entry for entry in doc.get("answers", []) if entry["question_revision"] == selected]
        assessment_dates.extend(entry["date"] for entry in doc.get("answers", []))
        progress = coverage(screenings[doc["id"]], selected, versions)
        if selected_record["status"] == "retired":
            progress = [e for e in progress if e["status"] != "pending"]
        for entry in progress:
            entry["intake_state"] = cache[entry["source_id"]].get("state")
        questions.append({"id": doc["id"], "current": doc["revisions"][-1], "selected_revision": selected,
                          "selected": selected_record, "latest_answer": answers[-1] if answers else None,
                          "coverage": progress})
    return {"category": path.name, "timeline": derive(path, [r for group in groups.values() for r in group], cache),
            "last_assessment_date": max(assessment_dates, default=None), "attached_sources": len(cache),
            "concepts": concepts, "questions": questions, "reflection_count": len(records(path / "reflections"))}


def timeline(path, concept_id=None, question_id=None, personal=False):
    """Arrange published observations and dated interpretations without changing either history."""
    groups = grouped_evidence(path)
    if concept_id:
        if segment(concept_id) not in groups:
            raise ValueError("Unknown concept")
        groups = {concept_id: groups[concept_id]}
    docs = [ref(path, "questions", question_id)] if question_id else records(path / "questions")
    linked = set()
    for doc in docs:
        events = doc["revisions"] + doc.get("answers", []) + records(path / "questions" / doc["id"] / "screenings")
        linked.update(key for entry in events for key in entry.get("evidence_ids", []))
    observations, selected, assessments, cache = [], set(), [], {}
    for key, items in sorted(groups.items()):
        for item in items:
            if question_id and item["id"] not in linked:
                continue
            source_id = item["source_id"]
            if source_id not in cache:
                cache[source_id] = source(path, source_id)
            metadata = cache[source_id]
            observations.append({**item, "published_at": metadata.get("published_at"),
                                 "first_ingested_at": metadata.get("first_ingested_at"),
                                 "family_id": metadata.get("family_id", source_id), "url": metadata.get("url")})
            selected.add(item["id"])
        assessments.extend(entry for entry in concept(path, key)["assessments"]
                           if not question_id or selected.intersection(entry["evidence_ids"]))
    observations.sort(key=lambda r: (pub_day(r["published_at"]) or "9999-12-31", r["source_id"], r["id"]))
    answers = [entry for doc in docs for entry in doc.get("answers", [])
               if not concept_id or selected.intersection(entry["evidence_ids"])]
    def by_date(items):
        return sorted(items, key=lambda r: r["date"])
    result = {"category": path.name, "source_observations": [r for r in observations if pub_day(r["published_at"])],
              "undated_observations": [r for r in observations if not pub_day(r["published_at"])],
              "research_assessments": by_date(assessments), "research_answers": by_date(answers)}
    if question_id:
        result["question_history"] = docs[0]["revisions"]
    if personal:
        result["personal_reflections"] = by_date(entry for entry in records(path / "reflections")
                                                 if (not concept_id or entry.get("concept_id") == concept_id)
                                                 and (not question_id or entry.get("question_id") == question_id))
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", "--root", type=Path)
    parsers = parser.add_subparsers(dest="command", required=True)
    mutate = {"evidence": evidence, "question": question, "answer": answer, "assessment": assessment,
              "reflect": reflection, "screen": screen}
    for command in (*mutate, "status", "timeline", "refresh"):
        sub = parsers.add_parser(command)
        sub.add_argument("category")
        if command in mutate:
            sub.add_argument("--input", required=True, help="JSON file path, or - for standard input")
        if command == "status":
            sub.add_argument("--question")
            sub.add_argument("--revision", type=int)
            sub.add_argument("--source")
            sub.add_argument("--source-version")
        if command == "timeline":
            sub.add_argument("--concept")
            sub.add_argument("--question")
            sub.add_argument("--personal", action="store_true")
    args = parser.parse_args(argv)
    try:
        with topic(args.workspace, args.category, create=args.command not in ("status", "timeline")) as path:
            if args.command in mutate:
                payload = json.load(sys.stdin) if args.input == "-" else json.loads(Path(args.input).read_text())
                result = mutate[args.command](path, payload)
            elif args.command == "status":
                if args.revision is not None and not args.question:
                    raise ValueError("Select --question when giving a revision")
                if args.source_version and not args.source:
                    raise ValueError("Select --source when giving a source version")
                result = status(path, args.question, args.revision, args.source, args.source_version)
            elif args.command == "timeline":
                result = timeline(path, args.concept, args.question, args.personal)
            else:
                result = refresh(path)
        print(json.dumps(result, ensure_ascii=False))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(2, f"{error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
