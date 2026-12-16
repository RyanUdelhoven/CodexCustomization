#!/usr/bin/env python3
"""Reserve feature checkouts across cooperating chats. Never change Git refs or files."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import time
import unicodedata
import uuid

from branch_chats import git, normalize_local_identity


def require(ok, message):
    if not ok:
        raise ValueError(message)


def key(value):
    # Conservative even on case-sensitive volumes.
    return unicodedata.normalize("NFC", value).casefold()


def inventory(repo):
    trees = []
    for block in git(repo, "worktree", "list", "--porcelain", "-z").strip("\0").split("\0\0"):
        fields = dict(item.partition(" ")[::2] for item in block.split("\0"))
        trees.append({"path": str(Path(fields["worktree"]).resolve()),
                      "branch": fields.get("branch", "")[len("refs/heads/"):],
                      "blocked": any(k in fields for k in ("prunable", "locked", "bare"))})
    return trees


def owner(args):
    require(args.chat_id, "Supply a verified chat identity")
    require(args.source != "chatgpt" or not args.host_id, "ChatGPT has no host")
    return normalize_local_identity(dict(threadId=args.chat_id, source=args.source,
                                         hostId=args.host_id))


def inspect(db, repo):
    claims = []
    for row in db.execute("SELECT id,owner,path,branch,tip,updated,verified FROM claims"):
        claim = dict(row)
        claim["owner"] = json.loads(claim["owner"])
        claim["writers"] = {r["worker"]: json.loads(r["paths"]) for r in
                            db.execute("SELECT * FROM writers WHERE claim=?", (row["id"],))}
        claims.append(claim)
    return {"worktrees": inventory(repo), "claims": claims}


def claim(db, repo, args):
    identity = owner(args)
    branch = args.branch
    git(repo, "check-ref-format", "--branch", branch)
    require(not branch.startswith("-") and not branch.startswith("@{"), "Use a literal branch")
    require(key(branch) not in {key(args.primary), "main", "master"}, "Protected branch")
    state = inspect(db, repo)
    trees, claims = state["worktrees"], state["claims"]
    require(not any(key(c["branch"]) == key(branch) for c in claims),
            "Branch reserved. Coordinate a handoff or choose a distinct feature name")
    holders = [t for t in trees if key(t["branch"]) == key(branch)]
    refs = git(repo, "for-each-ref", "--format=%(refname:strip=2)", "refs/heads").splitlines()
    if args.base is not None:
        require(args.base, "Missing primary commit")
        require(not holders and not any(key(r) == key(branch) for r in refs),
                "Branch exists. Choose another name")
        tip = git(repo, "rev-parse", "--verify", "--end-of-options", args.base + "^{commit}")
        require(tip == args.base, "Pass the full verified primary commit ID")
    else:
        require(branch in refs, "Missing local feature")
        tip = git(repo, "rev-parse", "--verify", "refs/heads/" + branch)
    here = next(t for t in trees if t["path"] == repo)
    busy = {key(c["path"]) for c in claims}
    available = (args.available and not here["blocked"] and key(repo) not in busy and
                 not any(key(c["branch"]) == key(here["branch"]) for c in claims))
    if holders:
        require(holders == [here] and here["branch"] == branch and available,
                "Check liveness and claim only in the idle owning checkout")
        require(args.related_dirty or not git(repo, "status", "--porcelain", "-uall"),
                "Review dirty files before confirming related work")
        path, command = repo, []
    else:
        require(not args.related_dirty, "Dirty consent only applies to the checked-out feature")
        if available and not claims and not git(repo, "status", "--porcelain", "-uall"):
            path = repo
            command = ["git", "switch", "--no-overwrite-ignore"]
            command += ["-c", branch, tip] if args.base else [branch]
        else:
            folder = branch.split("/")[-1] + "-" + uuid.uuid4().hex[:12]
            path = str((Path.home() / ".codex" / "worktrees" / folder /
                        Path(trees[0]["path"]).name).resolve())
            require(not os.path.lexists(path) and key(path) not in busy and
                    all(key(t["path"]) != key(path) for t in trees), "Worktree path collision")
            command = ["git", "worktree", "add"]
            command += ["-b", branch, path, tip] if args.base else [path, branch]
    token = uuid.uuid4().hex
    db.execute("INSERT INTO claims VALUES(?,?,?,?,?,?,0)",
               (token, json.dumps(identity), path, branch, tip, str(time.time_ns())))
    return dict(id=token, path=path, branch=branch, tip=tip, command=command)


def file_keys(paths):
    for path in paths:
        parts = path.split("/")
        require(all(p not in ("", ".", "..") for p in parts), "Use repository-relative paths")
        yield key(path)


def update(db, repo, args):
    row = db.execute("SELECT * FROM claims WHERE id=?", (args.id,)).fetchone()
    require(row is not None, "Claim missing or replaced")
    if args.action == "retire":
        require(args.confirmed_idle_at == row["updated"], "Recheck owner and claim activity")
    else:
        require(owner(args) == json.loads(row["owner"]), "Wrong claim owner")
    if args.action in ("release", "retire"):
        if args.action == "release":
            require(not db.execute("SELECT 1 FROM writers WHERE claim=?", (args.id,)).fetchone(),
                    "Finish assigned writers first")
        db.execute("DELETE FROM writers WHERE claim=?", (args.id,))
        db.execute("DELETE FROM claims WHERE id=?", (args.id,))
        return {"released": args.id}

    require(repo == row["path"] and git(repo, "symbolic-ref", "HEAD") ==
            "refs/heads/" + row["branch"], "Checkout or branch changed")
    if args.action == "verify":
        require(git(repo, "rev-parse", "HEAD") == row["tip"], "Unexpected starting tip")
        db.execute("UPDATE claims SET verified=1 WHERE id=?", (args.id,))
    else:
        require(row["verified"], "Verify the starting tip first")
    if args.action in ("assign", "done"):
        require(args.worker, "Supply a writer name")
    if args.action == "assign":
        requested = set(file_keys(args.files))
        for other in db.execute("SELECT paths FROM writers WHERE claim=?", (args.id,)):
            for existing in file_keys(json.loads(other[0])):
                require(not any(p == existing or p.startswith(existing + "/") or
                                existing.startswith(p + "/") for p in requested),
                        "Overlapping assignments. Serialize or isolate")
        db.execute("INSERT INTO writers VALUES(?,?,?)",
                   (args.id, args.worker, json.dumps(args.files)))
    result = dict(id=args.id, path=repo, branch=row["branch"])
    if getattr(args, "worker", None):
        writer = db.execute("SELECT paths FROM writers WHERE claim=? AND worker=?",
                            (args.id, args.worker)).fetchone()
        require(writer, "Unknown writer")
        result["files"] = json.loads(writer[0])
        if args.action == "done":
            db.execute("DELETE FROM writers WHERE claim=? AND worker=?", (args.id, args.worker))
    db.execute("UPDATE claims SET updated=? WHERE id=?", (str(time.time_ns()), args.id))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--chat-id")
    parser.add_argument("--source", choices=["codex", "chatgpt"], default="codex")
    parser.add_argument("--host-id", default="")
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("inspect")
    start = commands.add_parser("claim")
    start.add_argument("--branch", required=True)
    start.add_argument("--primary", required=True)
    mode = start.add_mutually_exclusive_group(required=True)
    mode.add_argument("--base")
    mode.add_argument("--reuse", action="store_true")
    start.add_argument("--available", action="store_true")
    start.add_argument("--related-dirty", action="store_true")
    for name in ("verify", "check", "assign", "done", "release", "retire"):
        command = commands.add_parser(name)
        command.add_argument("--id", required=True)
        if name in ("assign", "done", "check"):
            command.add_argument("--worker", required=name != "check")
        if name == "assign":
            command.add_argument("--files", nargs="+", required=True)
        if name == "retire":
            command.add_argument("--confirmed-idle-at", required=True)
    args = parser.parse_args()
    repo = str(Path(git(args.repo, "rev-parse", "--show-toplevel")).resolve())
    common = Path(git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    # The sandbox protects .git. Keep coordination in user-local runtime state.
    directory = Path.home() / ".codex" / "active-work"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    name = "v1-" + hashlib.sha256(os.fsencode(common.resolve())).hexdigest() + ".sqlite3"
    with sqlite3.connect(directory / name, timeout=15) as db:
        db.row_factory = sqlite3.Row
        # Serialize inventory, reservation and worker allocation, even before Git changes.
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS claims(
            id TEXT PRIMARY KEY, owner TEXT, path TEXT UNIQUE, branch TEXT UNIQUE,
            tip TEXT, updated TEXT, verified INTEGER)""")
        db.execute("""CREATE TABLE IF NOT EXISTS writers(
            claim TEXT, worker TEXT, paths TEXT, PRIMARY KEY(claim,worker))""")
        if args.action == "inspect":
            result = inspect(db, repo)
        elif args.action == "claim":
            result = claim(db, repo, args)
        else:
            result = update(db, repo, args)
    print(json.dumps(result))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, StopIteration, OSError, sqlite3.Error,
            subprocess.CalledProcessError) as error:
        raise SystemExit(f"Checkout coordination stopped: {error}")
