---
name: architecture-mapper
description: Create or maintain a durable repository map of module boundaries, entry points, and paths to tests.
---

# Architecture Mapper

Follow existing documentation locations and conventions. Identify what readers need to find, then verify module responsibilities, boundaries, entry points, representative flows, and test locations against manifests, registrations, source, and tests. Distinguish current behavior from proposed architecture; mark uncertain edges and avoid inferring ownership from folder names.

Create a short entry point organized by tasks readers need to perform. Link to scoped detail using stable relative paths and symbols, and explain relevant invariants near the module they affect. Reuse canonical docs and update relevant inbound links. Avoid a file inventory or mandatory reading for every edit. Verify local links and walk representative tasks from the entry point to source and tests. A one-off code trace calls for repository navigation instead.

When maintaining a map also requires checking existing claims against code, docs-sync owns that accuracy check; this skill owns map structure and navigation. Reuse the verified source trace and link checks instead of auditing or rewriting the same content twice.

## Map the consequences of a change

Scale detail to the decision. For a local edit, a sentence beside the route can suffice. For a shared boundary, follow one realistic change from the user's term through its code names (route, symbol, setting or schema) to writes, readers, external consumers and tests. Separate active paths from legacy paths still in use and unwired alternatives. Cite registrations, flags or call sites for each distinction.

Explain direct effects and check likely surprises in both directions. For a plausible non-effect, show what isolates it and under which conditions, such as a separate serializer and its contract test. Missing search hits alone prove nothing. Label unknown clients, dynamic wiring and inaccessible evidence explicitly, with the next check. Skip unrelated subtrees unless an interface, caller or conflicting trace leads there.

Date the map or changed section. Record the inspected revision (including local differences), supporting paths and symbols, and freshness as current for that scope, stale or unverified. Recheck changed edges when their evidence changes. Distinguish test locations from executed results. Run the [cold walk](../handoff-writer/SKILL.md#cold-walk) on a likely edit, including a tempting wrong path. Keep transient task state in the linked work record when one exists.
