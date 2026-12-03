# Source-analysis ownership review

Reviewed December 2, 2026. The user settled separate ingestion and analysis and authorized amending analyze-youtube. No additional amendment question was necessary.

## Scope and owners

Reviewed the session catalog of custom, system and plugin skill descriptions. Read skill-creator, skill-deconfliction, feature-branch, analyze-youtube and all its operational reference contracts; inspected task-research and research-backed-skill-builder for research handoffs. Document/PDF extraction, artifact creation, practical research comparisons and repository reviews retain their specialized scopes. This is a targeted interaction review, not a full skill-set audit or a review of unavailable plugin internals.

- analyze-youtube owns acquisition, immutable speech, provenance, retrieval limits and stage 01.
- analyze-source owns the reusable method, source preparation, stages 02–05, evidence verification and collection synthesis.
- analyze-tech-leaders owns the career/technology lens across interview channels and invokes the general method once.

Preparation uses a general-skill reference rather than a third discoverable skill. It remains a distinct raw-to-derivative operation and is conditional on the material. Existing sponsor-removal preferences, timestamp/ID preservation and private exclusion logs remain intact. Existing helper files, imports, dependencies, schemas, run paths, checks and exports are unchanged. Compatibility reference files route old callers and generated run instructions to the maintained contracts. Historical design notes are marked superseded. No saved source data was touched.

## Static behavioral walkthroughs

1. Supplied academic paper, “Assess whether its methods support its conclusions”: analyze-source, no retrieval or career lens. Read the full paper, identify question/study type/method, reread for analytical units, assess each, then one report. Source assertions and independent verification remain distinct.
2. Supplied tech-leader interview, “What should I learn and demonstrate to stay employable?”: analyze-tech-leaders supplies criteria; analyze-source reads twice, maps interviewer questions/follow-ups, evaluates each and reports concrete supported actions with reasons and evidence of value. No assumed profession or per-question discussion pause.
3. At the time of this review, a TTRPG transcript had no established lens, so analyze-source asked the desired purpose. The later [TTRPG skill](../../analyze-ttrpg/SKILL.md) now handles GM-focused reviews.
4. Interview from another channel: identical career-lens applicability. A supplied “Silicone Valley Girl” transcript requires no channel-name gate; URL acquisition verifies source identity.
5. Tech interview, “Evaluate the interviewer’s questioning”: explicit purpose controls; the general method assesses interview technique without injecting career advice.
6. YouTube URL with analysis intent: retrieve only missing speech using analyze-youtube, then separate preparation and analysis under analyze-source. Transcript-only request stops at stage 01. Existing runs resume from their recorded stage without refetching.
7. Existing corpus with a new question: reuse raw/prepared sources and inventory, record the new analytical purpose, update affected evidence and conclusions, and preserve hash invalidation and export checks.

These are static instruction walkthroughs, not executed model analyses. No videos were acquired and no external verification of video claims was requested. The spelling alias supports discovery; it does not claim independent channel verification.

## Validation

All three entrypoints passed skill-creator quick_validate and the reviewed protected validator. UI metadata and 22 maintained relative Markdown links passed inspection. All 26 existing helper tests passed; git diff --check passed. Reviewed the changed retrieval entrypoint, new analysis entrypoints, migrated contracts and repository allowlist. The allowlist now includes both new skill directories. Helper tests validate storage/coverage behavior, not semantic reading or recommendation quality. System Python lacks PyYAML; the existing analyze-youtube isolated interpreter supplies it without a dependency installation.
