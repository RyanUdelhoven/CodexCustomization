import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from research_settings import MARKER
import topics


class TopicTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / "research.json").write_text(json.dumps(MARKER))
        (self.root / "sources").mkdir()
        self.source("s1", "2025-04-01", ["tech", "design"])
        self.source("s2", "2023-01-01", ["tech"])
        self.source("s3", None, ["tech"])
        self.source("s4", "2026-01-01", ["tech"])

    def source(self, identifier, published, categories):
        row = {"id": identifier, "url": "https://example.org/" + identifier, "published_at": published,
               "first_ingested_at": "2026-03-01", "topics": categories, "family_id": "example-family"}
        (self.root / "sources" / (identifier + ".json")).write_text(json.dumps(row))

    def cli(self, cmd, payload=None, *extra, category="tech", ok=True):
        args = [sys.executable, "-B", str(SCRIPTS / "topics.py"), "--root", str(self.root), cmd, category, *extra]
        if payload is not None:
            args.extend(["--input", "-"])
        result = subprocess.run(args, input=json.dumps(payload), text=True, capture_output=True)
        if not ok:
            self.assertNotEqual(result.returncode, 0)
            return result.stderr
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def item(self, key, source="s1", **values):
        return {"id": key, "source_id": source, "source_version": "v1", "concept_id": "quality", "speaker": "Guest",
                "elicitation": "asked", "asked_question": "How was the result measured?",
                "follow_ups": [{"question": "Who checked?", "locator": "02:10", "answer": "A reviewer."}],
                "report": "The guest describes a peer review.", "locator": "02:00", "contribution": "new",
                **values}

    def question(self, key="quality", rev=1, **extra):
        return {"id": key, "revision": rev, "text": "What changes?", "date": "2025-04-01",
                "reason": "Learn about changes", **extra}

    def test_backdated_substantive_dates_retries_and_evidence_trail(self):
        self.cli("evidence", self.item("one"))
        output = self.cli("evidence", [self.item("one"), self.item("earlier", "s2", contribution="repeated"),
                                       self.item("unknown", "s3"), self.item("mention", "s4",
                                       elicitation="unanswered", contribution="mention_only", follow_ups=[])])
        self.assertEqual(len(output["evidence_ids"]), 4)
        item = self.root / "topics/tech/evidence/one.json"
        mtime = item.stat().st_mtime_ns
        self.cli("evidence", self.item("one"))
        self.assertEqual(item.stat().st_mtime_ns, mtime)
        self.assertEqual(json.loads(item.read_text())["follow_ups"][0]["locator"], "02:10")
        view = self.cli("status")["timeline"]
        self.assertEqual((view["first_published"], view["last_published"]), ("2023-01-01", "2025-04-01"))
        self.assertEqual((view["distinct_sources"], view["distinct_families"], view["undated_sources"]), (3, 1, 1))
        history = self.cli("timeline", None, "--concept", "quality")
        self.assertEqual([r["id"] for r in history["source_observations"]], ["earlier", "one", "mention"])
        self.assertEqual([r["id"] for r in history["undated_observations"]], ["unknown"])
        self.assertEqual(history["source_observations"][0]["locator"], "02:00")
        self.assertEqual(history["source_observations"][0]["first_ingested_at"], "2026-03-01")
        self.source("s3", "2022-09-01", ["tech"])
        self.assertEqual(self.cli("status")["concepts"][0]["first_published"], "2022-09-01")
        self.cli("refresh")
        saved = json.loads((self.root / "topics/tech/concepts/quality.json").read_text())
        self.assertEqual(saved["first_published"], "2022-09-01")
        self.cli("evidence", [self.item("discard"), self.item("one", report="Conflicting")], ok=False)
        self.assertFalse((item.parent / "discard.json").exists())

    def test_repeat_and_personal_observations_do_not_revise_assessments(self):
        self.cli("evidence", [self.item("e1"), self.item("e2", "s2", contribution="repeated"),
                              self.item("e3", "s3", contribution="contradiction")])
        first = {"id": "initial", "date": "2026-03-01", "concept_id": "quality", "currency": "uncertain",
                 "assessment": "An open possibility.", "reason": "Only one example.", "evidence_ids": ["e1"]}
        self.cli("assessment", first)
        self.cli("assessment", first)
        self.cli("assessment", dict(first, id="no-change", evidence_ids=["e1", "e2"]), ok=False)
        self.cli("assessment", dict(first, id="conflicting", date="2026-03-10", currency="mixed",
                                    reason="Another account contradicts the first.", evidence_ids=["e3"]))
        self.cli("question", self.question())
        ref = {"id": "practice", "question_id": "quality", "question_revision": 1, "date": "2026-04-01",
               "statement": "I tried a different review.", "user_reference": "Explicit note 1",
               "user_expressed": True, "outcome": "One issue surfaced."}
        self.cli("reflect", dict(ref, user_expressed=False), ok=False)
        self.cli("reflect", ref)
        self.cli("reflect", ref)
        view = self.cli("status")
        self.assertEqual(view["reflection_count"], 1)
        self.assertEqual(view["last_assessment_date"], "2026-03-10")
        doc = json.loads((self.root / "topics/tech/concepts/quality.json").read_text())
        self.assertEqual([r["id"] for r in doc["assessments"]], ["initial", "conflicting"])
        history = self.cli("timeline", None, "--concept", "quality")
        self.assertEqual([r["id"] for r in history["research_assessments"]], ["initial", "conflicting"])
        self.assertNotIn("personal_reflections", history)
        history = self.cli("timeline", None, "--question", "quality", "--personal")
        self.assertEqual([r["id"] for r in history["personal_reflections"]], ["practice"])

    def test_partial_no_match_revision_and_retirement_history(self):
        first = self.question()
        self.cli("question", first)
        self.cli("question", first)
        self.cli("evidence", self.item("one", source_version="v1"))
        partial = {"id": "slice", "question_id": first["id"], "question_revision": 1, "source_id": "s1",
                   "source_version": "v1", "date": "2025-04-01", "scope": "Opening five minutes",
                   "status": "partial", "complete_source": False}
        self.cli("screen", partial)
        self.cli("screen", dict(partial, id="overclaim", status="no_match"), ok=False)
        self.cli("screen", dict(partial, id="full", source_id="s2", status="no_match", scope="All segments",
                                complete_source=True))
        self.cli("screen", dict(partial, id="wrong-version", source_version="v2", evidence_ids=["one"]), ok=False)
        previous = self.cli("status")["questions"][0]["coverage"]
        self.assertEqual({x["source_id"]: x["status"] for x in previous},
                         {"s1": "partial", "s2": "no_match", "s3": "pending", "s4": "pending"})
        second = self.question(rev=2, text="What evidence supports change?")
        self.cli("question", second)
        self.assertTrue(all(r["status"] == "pending" for r in self.cli("status")["questions"][0]["coverage"]))
        self.assertEqual(self.cli("status", None, "--question", "quality", "--revision", "1")
                         ["questions"][0]["coverage"], previous)
        self.cli("question", self.question("successor"))
        retire = self.question(rev=3, text=second["text"], status="retired", best_answer="Evidence is incomplete.",
                               next_question="successor", evidence_ids=["one"], reopen_if="New counterexample")
        self.cli("question", retire)
        self.cli("question", dict(retire, next_question="quality"), ok=False)
        revisions = json.loads((self.root / "topics/tech/questions/quality.json").read_text())["revisions"]
        self.assertEqual([r["text"] for r in revisions], [first["text"], second["text"], second["text"]])
        self.assertEqual(revisions[-1]["next_question"], "successor")

    def test_concurrent_writers_category_alias_and_cross_topic_isolation(self):
        self.cli("question", self.question())
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda i: self.cli("evidence", self.item("source-" + str(i)), category="Tech"),
                                    range(8)))
        self.assertEqual(len(results), 8)
        self.assertEqual(len(list((self.root / "topics/tech/evidence").glob("*.json"))), 8)
        self.cli("evidence", self.item("design", source="s2"), category="design", ok=False)
        self.cli("evidence", self.item("design"), category="design")
        view = self.cli("status", category="design")
        self.assertFalse(view["questions"])
        self.assertEqual(view["timeline"]["distinct_sources"], 1)
        self.cli("assessment", {"id": "wrong-topic", "concept_id": "quality", "date": "2026-01-01",
                                "currency": "mixed", "assessment": "Synthetic", "reason": "Synthetic",
                                "evidence_ids": ["source-1"]}, category="design", ok=False)
        self.cli("evidence", self.item("../escape"), ok=False)
        self.cli("evidence", self.item("with_unknown", implausible_facts="discard?"), ok=False)

    def test_alternative_transcript_limits_and_conflicting_screens(self):
        self.cli("question", self.question())
        self.cli("evidence", self.item("one", source_version="v1"))
        screen = {"id": "one-full", "question_id": "quality", "question_revision": 1, "source_id": "s1",
                  "source_version": "v1", "date": "2025-04-01", "scope": "All segments",
                  "status": "no_match", "complete_source": True}
        self.cli("screen", screen)
        self.cli("screen", dict(screen, id="correction", status="matched", evidence_ids=["one"],
                                supersedes="one-full"))
        self.cli("screen", dict(screen, id="other-language", source_version="v2", status="partial",
                                scope="Minutes 0–4", complete_source=False))
        rows = self.cli("status")["questions"][0]["coverage"]
        self.assertEqual({r["source_version"]: r["status"] for r in rows if r["source_id"] == "s1"},
                         {"v1": "matched", "v2": "partial"})
        self.cli("evidence", self.item("later", source_version="v3"))
        source_file = self.root / "sources/s1.json"
        metadata = json.loads(source_file.read_text())
        metadata["legacy_links"] = [{"kind": "youtube-run", "source_version": "sha256-abc"},
                                    {"kind": "run", "raw_sha256": "def"}]
        source_file.write_text(json.dumps(metadata))
        rows = self.cli("status", None, "--source", "s1")["questions"][0]["coverage"]
        self.assertEqual({r["source_version"] for r in rows if r["status"] == "pending"},
                         {"v3", "sha256-abc", "sha256-def"})
        explicit = self.cli("status", None, "--source", "s1", "--source-version", "planned")
        self.assertEqual(explicit["questions"][0]["coverage"][0]["status"], "pending")

    def test_answer_updates_keep_question_coverage_and_show_prior_answers(self):
        self.cli("question", self.question())
        self.cli("evidence", [self.item("one"), self.item("two", "s2", contribution="qualification"),
                              self.item("echo", "s3", contribution="repeated")])
        self.cli("screen", {"id": "full", "question_id": "quality", "question_revision": 1,
                            "source_id": "s1", "source_version": "v1", "date": "2026-01-01",
                            "scope": "All segments", "status": "matched", "complete_source": True,
                            "evidence_ids": ["one"]})
        before = self.cli("status")["questions"][0]["coverage"]
        first = {"id": "initial", "question_id": "quality", "question_revision": 1, "date": "2026-01-02",
                 "best_answer": "Review can catch a defect.", "evidence_ids": ["one"],
                 "reason": "A guest described it.", "limitations": "A single example."}
        self.cli("answer", first)
        self.cli("answer", first)
        self.cli("answer", dict(first, id="repeat", evidence_ids=["one", "echo"]), ok=False)
        self.cli("answer", dict(first, id="updated", date="2026-02-01", best_answer="Sampling influences the outcome.",
                                evidence_ids=["one", "two"]))
        after = self.cli("status")
        self.assertEqual(after["questions"][0]["coverage"], before)
        self.assertEqual(after["questions"][0]["selected_revision"], 1)
        self.assertEqual(after["questions"][0]["latest_answer"]["id"], "updated")
        self.assertEqual(after["last_assessment_date"], "2026-02-01")
        self.assertEqual(len(json.loads((self.root / "topics/tech/questions/quality.json").read_text())["answers"]), 2)
        self.cli("question", self.question(rev=2, best_answer="Unchanged wording."), ok=False)


if __name__ == "__main__":
    unittest.main()
