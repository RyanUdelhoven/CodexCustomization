---
name: multi-agent-orchestration
description: Coordinate software development when independent workstreams, specialist judgment, or architectural planning make delegation faster or reduce consequential rework. Assign writers within a claimed feature checkout and isolate collisions. Handle trivial and tightly coupled edits directly.
---

Use the matching user-level agent profile. When the dispatch tool lacks named roles, read the matching file in `~/.codex/agents/` and pass its role description, instructions, model, and effort through supported fields. Prefer the lightest reliable assignment.

Keep delegation and final acceptance with the primary agent. Request independent review for consequential changes. Read-only specialists need no writer allocation.

## Writing together

The parent follows [feature-branch](../feature-branch/SKILL.md) once per feature and owns every branch decision, registration and release. Settle interfaces and divide files before dispatch. Default to the parent's verified checkout. Include the parent chat identity, claim ID, absolute directory, branch, writer label and exact owned paths in each assignment. Tell writers to preserve others' edits and report unexpected changes.

Use the [active checkout helper](../feature-branch/references/active-work.md) with the parent identity. Reserve every concurrent writer's repository-relative files or directory subtrees, including the parent's own edits and generated outputs. Use distinct labels and canonical paths without globs or symlink aliases.

```sh
python3 -B ~/.codex/skills/feature-branch/scripts/active_work.py --repo /chosen/path --chat-id PARENT assign --id ID --worker tests --files tests/example.py
python3 -B ~/.codex/skills/feature-branch/scripts/active_work.py --repo /chosen/path --chat-id PARENT check --id ID --worker tests
python3 -B ~/.codex/skills/feature-branch/scripts/active_work.py --repo /chosen/path --chat-id PARENT done --id ID --worker tests
```

The parent assigns before dispatch. Each writer checks its assignment before writing and after interruptions, works only within it and stops on mismatch. Never independently claim, switch, create, detach, stage, commit or release in a shared checkout. Return conflicts or missing assignments to the parent. The parent marks each writer done after it stops and verifies the resulting diff before releasing the claim.

The helper rejects overlapping declared paths. Also consider shared indexes, formatters, migrations and tests with side effects. Serialize dependent edits. When concurrent writes could collide, the parent reserves a separate worktree and distinct branch from verified primary through feature-branch, omitting `--available`. Assign the isolated writer there. Review the result separately and reconcile deliberately within authorized scope. Never move dirty files, assume unmerged dependencies exist, or bypass publication rules.
