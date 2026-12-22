---
name: skill-deconfliction
description: Check existing skill capabilities before adding new reusable Codex behavior, resolve amendment choices, and deconflict skill creation or updates before finalizing. Also use for requested skill-set audits; review ownership, handoffs, shared dependencies, and guidance already covered by normal model behavior.
---

# Deconflict the skill set

Treat the installed and session-available skills as an interacting system. A creation or update starts the review; it does not define the review boundary. Apply this workflow to instruction, reference, metadata, or invocation-policy changes that can affect skill behavior, including changes to this skill itself.

## Check what the customization adds

For each proposed or reviewed capability, ask what would change on a representative request if the model used its existing tools and instructions alone. Keep user preferences, local constraints, or steps that prevent a concrete failure. Skip additions that ordinary model behavior already covers. During authorized edits, prune redundant wording and references. Remove an entire in-scope skill or capability when nothing useful remains, after checking its callers, triggers, and configuration. For review-only requests, identify the proposed cuts.

Treat when, how often, and how early a skill runs as user-visible behavior. A trigger can be the entire reason to keep a skill. Compare names, discovery descriptions, invocation settings, hooks, and caller instructions before and after pruning. Preserve cues for proactive use even when the procedure is familiar. If equivalent activation is uncertain, keep the existing trigger and prune the body. Ask before intentionally narrowing activation unless the user already requested that change.

## New-capability preflight

When the user requests a new reusable Codex capability, inspect the available
skill names and descriptions, then read plausible existing owners. Include
relevant hook or workflow instructions when the capability spans skills and
configuration. Do this before choosing new skill packaging or implementation.

If a relevant capability exists, name it, describe its current triggers and scope,
and explain what the request would change. Ask whether to amend that existing
capability or keep the proposed capability separate. Bundle related matches into
one question and continue independent inspection while waiting. Do not make the
dependent behavior change until the choice arrives. An explicit request to amend
a named capability, or an amendment choice already given for this task, settles
the choice; do not ask again. If several owners fit, explain their division and
ask about the unresolved scope rather than selecting a duplicate arbitrarily.

If no owner exists and the capability adds distinct behavior, proceed with the authorized addition. An
unavailable library is a disclosed discovery limit, not evidence of no overlap.
This gate concerns reusable agent capabilities, skills, and their workflow/hook
behavior. Ordinary app features do not request skill authoring merely because
they are described as new. Skill-creator owns packaging; this skill owns reuse
and deconfliction; research-backed-skill-builder owns relevant evidence gathering.

## Review creation, updates, and the existing set

1. **Establish the change and inventory.** Identify the user's requirements, defaults, exceptions, and intended triggers. For a new capability, settle the preflight reuse choice above before dependent implementation. Stage new skills outside installed roots; for updates, preserve the current contents and prepare a reviewable diff before finalizing. For tool-managed template packages, review planned instructions and interactions before the owning workflow writes them, then validate the generated package; do not bypass that workflow by copying or hand-authoring its managed files. Inventory names, descriptions, locations, and available invocation policies for the whole session-available set, including custom, system, project, and plugin skills. Inspect discoverable local skills as relevant; distinguish installed but unavailable skills. Record material access gaps.
2. **Map interactions across the set.** Use the inventory to identify shared triggers, terminology, deliverables, dependencies, and workflow chains. Read full instructions and relevant references for plausible overlaps. For a set-wide audit, inspect every custom entrypoint and every overlapping group, even when unrelated to the initiating change. For an individual update, inspect affected neighbors and follow changed handoffs transitively until no material unresolved interaction remains. Use each skill's declared access mechanism; do not load unrelated references merely to complete an inventory.
3. **Compare realistic requests.** Check each skill alone, shared triggers, mixed tasks, explicit overrides, and existing-project exceptions. Check scope, defaults, ownership, handoffs, ordering, report formats, repeated research or verification, and side effects. Distinguish complementary work from contradictory requirements. An overlap is not inherently a defect; avoid adding exclusions that prevent legitimate combined work.
4. **Assign scoped ownership.** Follow higher-priority instructions and explicit user requests. Treat skill defaults as scoped preferences. Identify which skill owns each decision or action and what evidence another skill reuses. Avoid blanket priority among peer skills. Preserve existing-project conventions and user choices where applicable. Deconfliction owns skill interactions; skill-creator owns general packaging guidance and authoring validation; specialized template workflows own their managed packages; research owns evidence gathering when its research triggers apply; specialized workflows own their artifacts or implementation. A context-efficiency audit remains a separate task unless requested.
5. **Align affected writable skills.** Make the smallest coordinated edits needed across the set, including reciprocal handoffs when one-sided wording leaves ambiguity. Preserve unrelated behavior and invocation settings. Treat system and plugin skills as comparison inputs; resolve conflicts through writable custom skills or report constraints that cannot be fixed there. Do not rename, remove, merge, or disable skills merely because triggers overlap. If a material conflict requires an unresolved user preference, finish independent work and ask about that specific choice before finalizing dependent changes.
6. **Validate and finalize once.** Walk representative requests against the final combined wording. Validate frontmatter, references, and invocation settings for every changed skill. Use the skill-creator validator when available and report dependency or execution limits accurately. Review the complete change set, then install or finalize the coordinated updates. Include edits produced by deconfliction in this same cycle; do not recursively start another cycle for each corrective edit. Reopen affected checks only when a later change introduces a new interaction.
7. **Report coverage and outcomes.** Name the inventory scope, skills read in depth, changes made across the set, material conflicts left unresolved, representative walkthrough results, and validation limits. Distinguish metadata inventory, static walkthroughs, and executed behavior tests. Do not claim set-wide deconfliction after reviewing only the initiating skill or checking file structure.

For changed staged workflows or resumable artifacts, use the [context and cold walk checks](references/workflow-checks.md) during step 6. Reuse results from authoring.

For an explicitly requested review without edits, report findings and proposed wording rather than applying changes. Honor an explicitly restricted edit scope while still identifying interactions outside it; report those external issues without changing them.

## Completion report

Use one compact combined report. Link each changed skill and give its purpose, trigger, and reason for change; distinguish requested edits from additional compatibility corrections. State coverage, validation limits, and unresolved interactions. Put long per-skill details in one linked report rather than repeating them in chat. Read [report details](references/completion-report.md) only for a complex change set needing the full template.
