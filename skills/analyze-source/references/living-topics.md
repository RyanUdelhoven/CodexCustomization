# Follow interview questions and ideas over time

Use the private research checkout for dated findings, priority questions, and user reflections. Resolve its marked root through `research_settings.py root`. Keep full transcripts, intermediate analysis, and raw model output in the evidence library. The tracked skill supplies the method. Examples below use invented material.

## Look up coverage first

Run `topics.py --root ROOT status CATEGORY` using the installed script in `skills/analyze-youtube/scripts`. The configured root also works without `--root`. Category aliases resolve through the intake catalog. For example, “Tech” maps to `tech` and “TTRPGs” maps to `ttrpg`. Attach an existing source to a second category with `intake.py update SOURCE_ID --topic CATEGORY` when relevant.

For one priority question, add `--question QUESTION_ID`. Select an earlier version with `--revision N`. To see the work remaining for one acquired document or transcript, add `--source SOURCE_ID --source-version VERSION`. Use the exact version returned by acquisition or the hash of the retained document. Check the partial scopes before reading. A source can have several language, transcription, or content versions.

Read the historical receipts for a completed source, revision, and question. Reuse its evidence and read any newly relevant passages when a question changes. Report which gaps remain. An input checked against one question can still contain material for other questions. A source attached to a topic first appears as pending. Intake holds, exclusions, and failures remain visible through `intake_state`.

## Record what the interview adds

One evidence record captures one source observation about a concept. Keep substantive exchanges even when they contribute to an emerging concept outside today's priority questions. Give the observation a stable ID; reuse it on a retry. Preserve the actual interviewer wording, speaker, answer or account, follow-ups, and precise timestamps or passage IDs. Record material qualifications and transcription uncertainty in `context` or `limitations`. A private research question may use different wording from the interviewer's question.

Pass a private JSON file or standard input to `topics.py evidence CATEGORY --input FILE`. One file may contain a record or a list. Use a consistent existing concept identifier when meaning persists. Create a new identifier when the distinction warrants it. Changed wording under an existing evidence ID raises a conflict. Inspect its source before documenting a separate observation.

```json
{
  "id": "example-review-0210",
  "concept_id": "review-practice",
  "source_id": "youtube-ABCDEFGHIJK",
  "source_version": "sha256-example",
  "locator": "02:10–02:45",
  "speaker": "Guest",
  "elicitation": "asked",
  "asked_question": "How did you catch the error?",
  "report": "The guest describes a colleague checking a sample.",
  "follow_ups": [{"question": "Who picked the sample?", "locator": "02:35", "answer": "The reviewer did."}],
  "contribution": "new_example"
}
```

Use `elicitation` values `asked`, `spontaneous`, `unanswered`, `not_applicable` (e.g. a document), or `unknown`. For `asked` and `unanswered`, supply the actual question. Mark transcript gaps explicitly. Classify the contribution as `new`, `repeated`, `new_example`, `qualification`, `contradiction`, or `mention_only`. An unanswered question takes `mention_only`. A substantive repetition can extend the observed publication span. A passing mention or unanswered prompt contributes no substantive date.

## Screen each relevant priority question

Pass a separate receipt to `topics.py screen CATEGORY --input FILE`. Supply `id`, `question_id`, `question_revision`, `source_id`, `source_version`, `date`, `scope`, `status`, `complete_source`, and applicable `evidence_ids`. The date is the day of review. Specify the exact passages or time range reviewed. An excerpt or missing portion takes `status: partial` and `complete_source: false`, even when it yields a match. For a complete source use `matched` with evidence or `no_match` with an empty list, and set `complete_source: true`. A relevant passage may arise spontaneously. A coverage receipt can link that passage without claiming the host asked the priority question.

A corrected receipt can use `supersedes` to identify an earlier receipt for the same source, version, and question revision. Keep both records. Conflicting full-source receipts without a correction appear as `needs_review`.

## Distinguish the observation window from the assessment date

`status` shows the earliest and latest known substantive publication dates for each concept, their span in days, and distinct source and source-family counts. Older publications ingested later extend the earlier boundary. The first ingestion date belongs to the source catalog. Undated sources count separately. Use observed gaps, source selection, and family relationships to qualify any inference about persistence or decline. Three clips from one conversation may represent one source family. An empty period may reflect a coverage gap.

For the actual sequence, run `topics.py timeline CATEGORY --concept CONCEPT_ID`. Each dated occurrence includes its source URL, publication and ingestion dates, evidence ID, locator, original question, and contribution. The chronological list includes explicitly labeled passing mentions. Undated evidence appears separately. The same view includes dated research assessments and answers. Select `--question QUESTION_ID` for evidence linked to that question and its wording history. Add `--personal` when the user wants their own reflections alongside the research.

Use `topics.py assessment CATEGORY --input FILE` only when the research interpretation changes. Supply `id`, `date`, `concept_id`, `assessment`, `reason`, `evidence_ids`, and `currency` (`uncertain`, `current`, `persisting`, `outdated`, `superseded`, or `mixed`). Give a specific reason, such as a dated counterexample or a changed technical premise. Verify external facts when making a present-day judgment. An assessment may cite contrasting evidence from several sources. It requires a newly cited substantive contribution. A repeat-only batch leaves the prior assessment date intact. The concept file retains every dated assessment.

## Revise, retire, and reopen a question

When evidence improves the answer to the same question, use `topics.py answer CATEGORY --input FILE`. Supply `id`, `question_id`, `question_revision`, `date`, `best_answer`, `evidence_ids`, `reason`, and `limitations`. This appends a dated, attributable research answer without invalidating existing screening. Examine the question file for its answer history; `status` displays the latest answer for the selected revision. A repetition alone leaves the answer unchanged.

Use `topics.py question CATEGORY --input FILE`. Supply `id`, `revision` starting at 1, `date`, `text`, and `reason`. Each revision preserves the earlier wording, date and coverage. Where appropriate, supply `best_answer`, supporting `evidence_ids`, `open_issues`, and `reopen_if`. To retire a question, set `status` to `retired` and give the best available answer, including an explicit inconclusive answer when warranted. Create any successor question first, then set `next_question` to its ID in the retirement revision. Retirement can stand alone. To reopen, append an `active` revision explaining the new evidence or changed purpose.

## Preserve an expressed personal view

Use `topics.py reflect CATEGORY --input FILE` for an opinion or self-assessment the user explicitly expressed. Record `id`, `date`, `statement`, `user_expressed: true`, and a `user_reference` identifying the specific message or note. Link a `concept_id`, or a `question_id` with its `question_revision`, or both. If the user supplied an action, observed outcome, or next test, include `action`, `outcome`, or `next_test`. Leave absent personal views unfilled. Append later views with new IDs. Topic assessments, exemplars and recommendations alone are insufficient grounds to infer an opinion or proficiency.

## Storage and recovery

Under `topics/CATEGORY/`, `evidence/` stores source observations. `questions/` holds revision histories and `questions/QUESTION_ID/screenings/` holds individual coverage receipts. `concepts/` retains dated interpretations and derived publication bounds. `reflections/` contains personal records. The [rolling summary protocol](category-summaries.md) owns `summaries/` and its finalization rules.

Writers lock the category and replace each JSON record atomically. A repeated request with the same immutable ID and content leaves the file untouched. A bulk evidence retry can finish an interrupted write. After correcting catalog dates or source-family assignments, `status` reads the current metadata; `topics.py refresh CATEGORY` also rewrites the saved concept projections. No transcript acquisition is involved.
