---
name: chat-naming
description: Name each new chat at the end of its first assistant turn, then rename on request or proactively when a clear change of purpose makes its title stale. Supply title formats for completed analyses and newly created feature branches.
---

# Name a chat for its current purpose

At the close of the first assistant turn, once the answer is formed, derive the initial title from what that response actually addresses in the context of the request. This includes a first response that asks for clarification. Apply it before yielding the response, without waiting for another message or a topic shift. Progress messages and tool calls are part of that same turn. Skip a redundant write when the title already matches. Defer any first-turn workflow naming to this point and make one title decision.

On subsequent turns, use the subject the user would return to this chat to work on. An explicit pivot can establish that immediately. For gradual changes, look for a sustained new focus. A side question, implementation detail, or routine correction usually leaves the title accurate. Use the existing conversation context and check the current title before an automatic change. Skip the rename if the title still fits or you cannot establish that it is stale.

Honor an explicit title exactly. Preserve a title the user chose until they ask to update it. For general chats, choose up to four words using the user's terminology and a distinguishing subject. Apply the following conventions when relevant.

## Analysis

Use `Category—Specifics` with an unspaced em dash, a one-word category and one to four additional words. Reuse stable categories such as TTRPGs, Tech, Cooking and Fitness. Choose by the user's analytical purpose and introduce a category only when needed. Name the topic or shared subject of a collection. Include a person’s name when it distinguishes the discussion. For example, as an analysis of travel rules narrows, update `TTRPGs—Travel Rules` to `TTRPGs—Winter Travel`. Preserve this format on later updates. Use this format for a recognizable analysis chat even on its first turn. Base provisional specifics on the known subject. Reassess after the analysis is complete.

## Feature branches

When naming for branch creation, use the branch name with the leading `codex/` removed, preserving hyphens. Shorten to four words if needed. For example, `codex/fix-login` gives `fix-login`. An established analysis title retains its format. Branch reuse and merge cleanup do not trigger renaming. A later clear change of chat purpose can update the title independently of the Git branch.

## Apply the title

Use `set_thread_title` with its current-chat default. Other chats require explicit scope and verified identities and sources. If the user requests suggestions, return them for review. If a rename fails or the tool is unavailable, report the limitation and continue the underlying task.
