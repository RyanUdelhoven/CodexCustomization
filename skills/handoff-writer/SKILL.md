---
name: handoff-writer
description: 'Write a resumable handoff for unfinished or recently completed work when transferring it to another person or session.'
---

# Handoff Writer

Use the requested destination or an existing handoff convention; otherwise return a copyable handoff in chat. Check relevant working-tree state and verification evidence when available. Record the objective, acceptance criteria, key constraints and decisions, current branch or workspace if relevant, completed work with pointers, remaining work, and the first concrete next action. Separate completed, unverified, and blocked work; include the command or evidence needed to resume. Omit raw transcripts, credentials, and obsolete attempts unless they explain a live constraint. Writing the handoff does not send it, create a chat, or transfer ownership.

For a branch handoff, include the originating chat identity, participation record location, and any tracking gaps from feature-branch's [participation protocol](../feature-branch/references/chat-participation.md). Tell the receiving chat to register itself before managing the branch. Preserve earlier participants; a handoff never resets provenance or authorizes publication or archival. Chat archival requires a separate explicit user request.

## Cold walk

Separate required working inputs (including versions) from reusable rules and references. Point past obsolete attempts, unrelated runs and optional detail. Expand only for missing evidence, changed dependencies or an unresolved decision.

Test the route without chat history. Give a reader just the task and entry artifact. Within that entry and at most two additional artifact reads, identify where work belongs, its current state and where to continue. Count files even when opened together. Then follow the named routes to locate inputs, checks actually passed and their evidence, unfinished or blocked work, and the next safe action with prerequisites. For a static map, identify what still needs verification before the example change. Mark absent results as unknown or inapplicable with a reason. The orientation limit never truncates required execution or evidence reads.

Record the route and any wrong turns. Repair ambiguous pointers and repeat the failed path. File existence, link checks and valid receipts are mechanical evidence. A behavioral pass requires a reader to recover the answers from the artifacts. Label a self-walk or simulated review separately from an independent trial.
