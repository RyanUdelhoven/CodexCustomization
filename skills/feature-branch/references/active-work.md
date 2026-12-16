# Coordinate active checkouts

Use the bundled [active_work.py](../scripts/active_work.py) under normal permissions. Run it from the trusted skill location, with the target checkout passed explicitly. Use the same source, host and verified chat ID as [participation](chat-participation.md). Examples assume local Codex. For other identities, add `--source` and, where applicable, `--host-id` before the action.

## Detect work before selecting a checkout

```sh
python3 -B ~/.codex/skills/feature-branch/scripts/active_work.py --repo /absolute/repo inspect
```

1. Match the canonical Git common directory across the primary and linked worktrees. Inspect current branch, status including untracked files, in-progress Git operations, locks and every reservation. Pending claims count even before a branch or path exists.
2. Also check available live chat metadata for writers predating or bypassing claims. Use Codex `list_threads` including relevant history pages and `read_thread` with `includeTurns: false` for specific owners as needed. Match host and checkout by resolving candidate working directories against the Git inventory, including subdirectories and linked paths. Exclude this exact identity. A chat may operate in a linked tree while its reported directory remains the project root. Treat ambiguous scope conservatively. Use status and active flags, never transcripts, titles, recency or participation alone. A missing recent result cannot prove inactivity.
3. Only mark a checkout available with positive evidence of safe use. If a possible writer, operation, unavailable status or ownership doubt remains, isolate independent work. For a related follow-up, locate the actual branch and wait for verified release or coordinate a handoff. Never create a competing copy of the same feature. A clean tree alone proves nothing.

## Reserve before any Git change

For a new feature use the full verified primary SHA from the [branch workflow](../SKILL.md). For related work use `--reuse` instead of `--base SHA`, from the branch's own checkout if checked out. Explicitly pass the actual primary name. Examples show separate alternatives.

```sh
python3 -B ~/.codex/skills/feature-branch/scripts/active_work.py --repo /absolute/repo --chat-id CHAT claim --primary main --branch codex/example --base SHA --available
python3 -B ~/.codex/skills/feature-branch/scripts/active_work.py --repo /absolute/owner --chat-id CHAT claim --primary main --branch codex/example --reuse --available
```

- Omit `--available` to require isolation, including for unclaimed concurrent activity. Independent starts also isolate automatically when any reservation exists or the starting tree is dirty or locked.
- Only add `--related-dirty` after inspecting and confirming existing edits belong with the requested follow-up. Never carry edits across a switch. Preserve unrelated work and resolve ambiguous ownership before proceeding.
- A branch conflict requires a different name for independent work or a handoff for related work. Never retry with force. If this same task already holds a verified claim, use `check` instead of claiming twice.

Save the returned claim ID. Run `inspect` again, match the exact ID, owner, branch and path, and recheck live activity and source status immediately before executing the returned Git argument array directly from the source checkout. An empty array means stay in place. On drift or failure stop, inspect partial results, and release only your stopped attempt before replanning. Never undo someone else's work. For new worktrees use the returned `~/.codex/worktrees/<name>/<repo>` destination and attach the checkout with `attach_worktree` or the supported worktree attachment fallback. Report the actual path even if linking fails.

Run the following actions with the returned path. Verify before writing and register participation immediately after successful setup, using `--created` only on actual creation. Check again before each write phase, after interruptions and before handing work to another writer. A failed check stops writes. Release only once all writers and commands have stopped, before yielding the turn. Reclaim on the next editing turn.

```sh
python3 -B ~/.codex/skills/feature-branch/scripts/active_work.py --repo /chosen/path --chat-id CHAT verify --id ID
python3 -B ~/.codex/skills/feature-branch/scripts/active_work.py --repo /chosen/path --chat-id CHAT check --id ID
python3 -B ~/.codex/skills/feature-branch/scripts/active_work.py --repo /chosen/path --chat-id CHAT release --id ID
```

For failed setup, release from any surviving checkout of this repository. Release preserves Git state and participation. It never authorizes publication.

## Stale claims and limits

Claims never expire by age. Prefer owner release. For an abandoned claim, inspect its ID and exact `updated` string, independently confirm the owner, delegated writers and background operations have stopped, and recheck Git state. Only then use `retire --id ID --confirmed-idle-at UPDATED` with the same helper and repository. A changed value invalidates the observation. If uncertain, leave it reserved and isolate unrelated work. Never delete or reset the registry.

SQLite serializes inspection and reservation under `~/.codex/active-work/`, keyed by the resolved shared Git directory. The helper checks local branch/path conflicts, starting tip, owner, assignment and subsequent checkout identity. It trusts the agent's primary-tip evidence, liveness assessment and file declarations. It cannot police shell writes, other homes or clones, nonparticipating chats, or manual Git operations. If access fails, request only the needed runtime directory access under normal policy. Restore coordination before reserving or switching a checkout. Report any unresolved blocker. Never substitute a private registry or interpret failure as availability.
