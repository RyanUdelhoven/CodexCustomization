"""Exercise the CLI and its Git plans using isolated homes and real linked worktrees."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from threading import Barrier
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


class ActiveWork(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.home = Path(home.name).resolve()
        self.repo = self.home / "test repo"
        self.env = dict(os.environ, HOME=str(self.home), GIT_CONFIG_NOSYSTEM="1",
                        GIT_CONFIG_GLOBAL=os.devnull, GIT_AUTHOR_NAME="Test",
                        GIT_AUTHOR_EMAIL="test@example.com", GIT_COMMITTER_NAME="Test",
                        GIT_COMMITTER_EMAIL="test@example.com")
        self.repo.mkdir()
        self.run_cmd("git", "init", "-b", "main")
        self.run_cmd("git", "commit", "--allow-empty", "-m", "primary")
        self.base = self.run_cmd("git", "rev-parse", "HEAD")

    def run_cmd(self, *cmd, repo=None, error=None):
        result = subprocess.run(cmd, cwd=repo or self.repo, env=self.env,
                                capture_output=True, text=True)
        if error:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(error, result.stderr)
            return "null"
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def helper(self, *args, chat="one", repo=None, error=None):
        return json.loads(self.run_cmd(sys.executable, "-B", SCRIPTS / "active_work.py",
                                       "--repo", ".", "--chat-id", chat, *args,
                                       repo=repo, error=error))

    def start(self, branch, *extra, available=True, reuse=False, **kwargs):
        options = ["--reuse"] if reuse else ["--base", self.base]
        if available:
            options.append("--available")
        return self.helper("claim", "--primary", "main", "--branch", branch,
                           *options, *extra, **kwargs)

    def apply(self, plan, chat="one", repo=None):
        if plan["command"]:
            self.run_cmd(*plan["command"], repo=repo)
        self.helper("verify", "--id", plan["id"], repo=plan["path"], chat=chat)
        self.assertEqual(self.run_cmd("git", "rev-parse", "HEAD", repo=plan["path"]), plan["tip"])

    def race(self, same=False):
        ready = Barrier(2)

        def reserve(chat):
            ready.wait(timeout=10)
            try:
                return self.start("codex/" + ("same" if same else chat), chat=chat)
            except AssertionError as exc:
                if same and "Branch reserved" in str(exc):
                    return None
                raise

        with ThreadPoolExecutor(2) as pool:
            return dict(zip(("one", "two"), pool.map(reserve, ("one", "two"))))

    def test_simultaneous_clean_before_any_git_change(self):
        plans = self.race()
        self.assertEqual(self.run_cmd("git", "branch", "--show-current"), "main")
        self.assertEqual(len({p["path"] for p in plans.values()}), 2)
        self.assertIn(str(self.repo), [p["path"] for p in plans.values()])
        for chat, plan in plans.items():
            self.apply(plan, chat)
            self.assertEqual(plan["tip"], self.base)
        for plan in plans.values():
            state = self.helper("inspect", repo=plan["path"])
            self.assertEqual(len(state["claims"]), 2)
            self.assertEqual(len(state["worktrees"]), 2)
            self.assertTrue(all(c["verified"] for c in state["claims"]))

    def test_same_branch_one_winner(self):
        self.assertEqual(sum(bool(p) for p in self.race(same=True).values()), 1)

    def test_clean_active_linked_and_related_handoff(self):
        first = self.start("codex/existing", available=False)
        self.apply(first)
        linked = first["path"]
        self.start("codex/existing", chat="two", reuse=True, error="Branch reserved")
        # Starting from idle main must still detect the claim in another checkout.
        second = self.start("codex/new", chat="two")
        self.assertNotEqual(second["path"], str(self.repo))
        self.assertNotEqual(second["path"], linked)
        self.apply(second, "two")
        self.helper("release", "--id", first["id"], repo=linked)
        self.start("codex/existing", reuse=True, error="owning checkout")
        self.start("codex/existing", reuse=True, repo=linked, available=False, error="idle")
        follow = self.start("codex/existing", reuse=True, repo=linked, chat="two")
        self.assertEqual(follow["command"], [])
        self.apply(follow, "two")
        self.helper("release", "--id", first["id"], error="missing or replaced")

    def test_dirty_and_unmerged_feature(self):
        self.run_cmd("git", "switch", "-c", "codex/old")
        self.run_cmd("git", "commit", "--allow-empty", "-m", "feature only")
        note = self.repo / "unfinished"
        note.write_text("preserve")
        plan = self.start("codex/new")
        self.apply(plan)
        self.assertEqual(plan["tip"], self.base)
        self.assertFalse((Path(plan["path"]) / note.name).exists())
        self.assertEqual(self.run_cmd("git", "branch", "--show-current"), "codex/old")
        self.start("codex/old", reuse=True, error="dirty files")
        related = self.start("codex/old", "--related-dirty", reuse=True)
        self.apply(related)
        self.assertEqual(note.read_text(), "preserve")

    def test_stale_record_and_compare_before_retiring(self):
        plan = self.start("codex/first")
        self.apply(plan)
        with sqlite3.connect(next((self.home / ".codex/active-work").glob("*.sqlite3"))) as db:
            db.execute("UPDATE claims SET updated='1'")
        stale = self.helper("inspect")["claims"][0]
        self.assertNotEqual(self.start("codex/other", chat="two")["path"], plan["path"])
        self.helper("release", "--id", plan["id"], chat="two", error="Wrong claim owner")
        self.helper("check", "--id", plan["id"])
        retire = ["retire", "--id", plan["id"], "--confirmed-idle-at"]
        self.helper(*retire, stale["updated"], chat="two", error="Recheck")
        fresh = next(c for c in self.helper("inspect")["claims"] if c["id"] == plan["id"])
        self.helper(*retire, fresh["updated"], chat="two")
        self.helper("check", "--id", plan["id"], error="missing or replaced")
        self.apply(self.start("codex/first", reuse=True))

    def test_inherited_writers_and_collision(self):
        parent = self.start("codex/parent")
        self.apply(parent)
        token = parent["id"]
        self.helper("assign", "--id", token, "--worker", "A", "--files", "src/a", "test/a")
        self.helper("assign", "--id", token, "--worker", "B", "--files", "src/b")
        child = self.helper("check", "--id", token, "--worker", "A")
        self.assertEqual(child["files"], ["src/a", "test/a"])
        self.assertEqual((child["path"], child["branch"]), (parent["path"], parent["branch"]))
        self.helper("check", "--id", token, "--worker", "C", error="Unknown writer")
        for conflict in ("src", "SRC/A", "src/a/sub"):
            self.helper("assign", "--id", token, "--worker", "C", "--files", conflict,
                        error="Overlapping")
        self.helper("release", "--id", token, error="Finish assigned")
        isolated = self.start("codex/isolated", available=False)
        self.apply(isolated)
        self.assertNotEqual(isolated["path"], parent["path"])
        for writer in ("A", "B"):
            self.helper("done", "--id", token, "--worker", writer)
        self.helper("release", "--id", token)

    def test_unknown_liveness_and_unmounted_followup(self):
        self.run_cmd("git", "branch", "codex/paused")
        isolated = self.start("codex/paused", reuse=True, available=False)
        self.assertNotEqual(isolated["path"], str(self.repo))
        self.apply(isolated)
        self.assertEqual(self.run_cmd("git", "branch", "--show-current"), "main")
        self.helper("check", "--id", isolated["id"], error="Checkout or branch changed")
        self.helper("--host-id", "different", "check", "--id", isolated["id"],
                    repo=isolated["path"], error="Wrong claim owner")

    def test_damaged_registry_stops_coordination(self):
        self.helper("inspect")
        database = next((self.home / ".codex/active-work").glob("*.sqlite3"))
        database.write_bytes(b"invalid database")
        self.start("codex/unsafe", error="coordination stopped")
        self.assertEqual(database.read_bytes(), b"invalid database")
        self.assertEqual(self.run_cmd("git", "branch", "--show-current"), "main")

    def test_guardrails_and_history_only(self):
        self.start("main", error="Protected branch")
        self.run_cmd("git", "switch", "-c", "codex/legacy")
        self.run_cmd(sys.executable, SCRIPTS / "branch_chats.py", "register", "--repo", ".",
                     "--branch", "codex/legacy", "--chat-id", "historical", "--created")
        self.assertEqual(self.helper("inspect")["claims"], [])
        plan = self.start("codex/legacy", reuse=True)
        self.helper("check", "--id", plan["id"], error="Verify the starting tip")
        self.run_cmd("git", "commit", "--allow-empty", "-m", "unexpected")
        self.helper("verify", "--id", plan["id"], error="Unexpected starting tip")
        self.run_cmd("git", "switch", "main")
        self.helper("check", "--id", plan["id"], error="Checkout or branch changed")


if __name__ == "__main__":
    unittest.main()
