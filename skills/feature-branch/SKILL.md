---
name: feature-branch
description: Detect active chats, reserve or reuse a feature checkout before repository edits, isolate concurrent features, name the originating chat, and record branch participation. Apply to implementation, fixes, refactors, tests, configuration, and repository documentation edits. Read-only investigation needs no branch.
---

# Work on a feature branch

For a requested new Git repository, apply [repository-bootstrap](../repository-bootstrap/SKILL.md) first. It owns the one-time initial commit on the primary branch and optional first GitHub push; subsequent implementation follows this skill.

Before editing repository files, inspect applicable guidance, the current branch, and working-tree state. Never implement changes on `main`, `master`, or the repository's default branch. Read-only investigation may use any branch.

Use one active feature branch per directory and one dedicated worktree per concurrent feature. Before switching, creating or writing, follow [active checkout coordination](references/active-work.md), even on clean trees and follow-ups. A delegated writer inherits the parent's verified assignment under [multi-agent orchestration](../multi-agent-orchestration/SKILL.md) and skips independent branch setup.

Use the user's clean, idle checkout for a single feature. Automatically isolate independent work when another feature is active, edits would move, or activity is uncertain. Routine selection needs no confirmation. Never switch another writer's checkout. Keep the chosen checkout on its task branch, link new worktrees to this chat, and announce the verified branch and path. Run all edits and checks there.

Always create new feature branches from the repository's primary branch (`main`), including work that depends on another feature branch. Refresh the primary branch's remote reference when available and verify the chosen primary-branch tip before creation. Pass that verified base explicitly to branch or worktree creation; never rely on the current HEAD or use another feature branch as the base. If dependencies remain unmerged, keep the new branch based on the primary branch and resolve the dependency separately. If the repository uses a different primary-branch name, verify and use that branch instead. Immediately after creation, verify that the new branch points to the chosen primary-branch tip and has no inherited feature commits before editing. Use `codex/` followed by one to three relevant lowercase, hyphen-separated words, such as `codex/fix-login` or `codex/add-dark-mode`. The namespace does not count toward the three-word limit. Check for collisions; choose another concise relevant name rather than overwriting an existing branch.

Resume related work on its existing branch in its owning checkout, including a linked worktree. Require a safe handoff if occupied. Preserve existing names. Unrelated work and new work from detached HEAD need their own branch from the verified primary tip.

When remote discovery/fetch is blocked, follow [shared GitHub access recovery](../../rules/merge-push.md#github-access-recovery-all-git-actions). Use the protected `remote-tip` for live evidence and `fetch-ref` when objects are needed; use its returned SHA as the verified base because cached origin refs remain unchanged. Do not publish to test access or treat missing live branches as permission to delete anything. If sanctioned access remains unavailable, disclose that base freshness is unverified rather than fabricating it.

Preserve existing changes. Do not reset, discard, automatically stash, or carry unrelated edits into the task's commits. If switching safely requires an unresolved choice about existing work, resolve that choice before editing. Verify the active branch after creation or switching.

When creating a new task branch, apply the [feature branch title convention](../chat-naming/SKILL.md#feature-branches) once. Reusing that branch for a correction does not repeat renaming, remote-base discovery, creation proof, or participation registration already confirmed for this chat and lifecycle. Check current branch and worktree safety before edits; re-register only for a new chat or lifecycle, or recovery from a failed registration.

When creating or managing a branch, follow [chat participation](references/chat-participation.md) to register the current chat before substantive work unless its registration is already confirmed for this lifecycle. Record creation only for a branch actually created in this chat. Reuse the same record across worktrees and register each additional managing chat. Provenance failures alone do not block safely claimed work; report gaps without inventing creation history. Records never authorize publication or archival.

Release the active claim after all writers and checks finish, including on a paused or failed turn when work has stopped. Keep the worktree, changes and branch history intact.

Keep implementation branches local until publication is explicitly requested, unless earlier review, backup, or collaboration needs a remote branch. Authorized `mp` publication covers the project’s frozen local feature-branch list under post-merge-cleanup. Commit pending work in each owning checkout and publish each branch through a separate PR; never carry dirty changes across branches or combine their scope. Other projects remain excluded; restore existing remote-only branches at their exact frozen tips before their per-branch preparation. Ordinary implementation still preserves other branches until explicit publication authorization. Make meaningful commits as work develops; preserve individual commits and accurate authorship. Do not manufacture empty commits, backdate work, or split changes solely to inflate contribution counts. Preserve remote branches until verified integration and authorized cleanup.

This skill owns branch preparation, the branch creation naming trigger, and participation recording, not implementation, verification, publication, merging, or archival. It does not independently authorize commits, pushes, pull requests, or merges. Follow explicit or standing user authorization and repository gates for those actions. For an authorized merge, use post-merge-cleanup; switching to the merge target for integration and cleanup is allowed, but subsequent implementation requires a feature branch again.

Report the branch and absolute checkout path with the task result. Explicit user instructions may override this preference.
