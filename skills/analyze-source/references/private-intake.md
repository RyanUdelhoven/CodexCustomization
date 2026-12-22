# Selected sources in a private research collection

Use this mode when the user submits links for their research collection, including
a list pasted in the ongoing ingestion chat. A request to summarize something
ephemerally or an unrelated link does not select this mode. Limit discovery to
the supplied sources. Register the whole list before spending time on any one
item. Ordinary research never publishes data or archives chats.

## Locate the stores

All command examples use the installed scripts under
`skills/analyze-youtube/scripts/`. Use their absolute paths when working from
another project. The catalog and source library are distinct directories.
`research_settings.py root` resolves the private catalog and
`research_settings.py library` resolves the local evidence. The catalog root
contains `research.json` with `{"kind":"private-interview-research","schema_version":1}`.
The marker identifies the store format. Verify actual GitHub visibility before
transferring research to a new remote.

The machine settings file is `~/.config/interview-research/settings.json`;
`INTERVIEW_RESEARCH_CONFIG` can select another file. Its JSON string fields are
`root`, `library`, `summary_project`, `legacy_summaries`, and `timezone`.
Resolve a user's channel nickname with `research_settings.py channel_aliases`
when needed. It reads the optional `channel_aliases` object.
Keep private settings outside distributed code. A research checkout carries its
own portable data. Point the settings at its new location after a move.

## Register and process

```sh
python3 intake.py register https://example.org/interview --topic tech
python3 intake.py bulk /absolute/private/input.jsonl
python3 intake.py list --topic tech
python3 intake.py update SOURCE_ID --state deferred --reason 'Awaiting source access'
```

Bulk input takes one selected URL per line or JSON objects with a `url` and
optional metadata. Use private input files or stdin. Report each item's disposition;
retry the failed lines. Use the register and its state history to resume earlier
work. Verify title, original publication date and recording date when available.
The ingest date represents when the source entered the collection. Leave unknown
dates empty. Alternate links to the same upload share an ID. For a clip or a
repost, confirm the relationship before linking its source family. A similar
answer from another speaker deserves a separate observation.

For YouTube, use the existing durable acquisition and preparation stages. For
other sources, use an appropriate reader for the selected URL or document.
Retain original material locally. Respect access failures and partial transcripts.
Use stable locators, preserve qualifications, and copy only attributed findings
and the user's expressed reflections into the private topic. Avoid copying
credential-bearing URLs, raw speech or full documents into Git.

Use lowercase topic folders (`tech`, `ttrpg`, or a relevant established category).
An interview can have several topics. Use [living topics](living-topics.md)
to persist the substantive exchanges, coverage, and dated changes for each.
Look for newly raised issues as well as active questions. Verify consequential
changes against the original passage. Finish with what arrived, what resumed,
what changed, and which passages merit attention. For incomplete batches,
include the remaining states. TTRPG reviews and directly approved GM filings
continue to use their own discussion workflow.

## Import a previous library

Run `backfill.py --root PRIVATE --library LOCAL` for a read-only inventory.
Supply `--summaries OLD_SUMMARIES` when an older summary directory was used.
Review the counts, gaps, and topic assignments, then repeat with `--apply`
for an authorized migration. Preserve original artifacts, stable IDs, and
hash receipts. Importing a finished analysis does not establish coverage of
a newly named question. Reuse the checked passages for targeted screening.

When legacy files lack a category, use a private JSON mapping of source IDs to
reviewed topic names and pass `--topic-map FILE`. Add `--copy-summaries` to copy
verified, already-written video reports for those mapped sources into their topic
folders. Review reported gaps for missing source dates, incomplete work, or
conflicting files. Check publisher metadata for missing dates and record verified
values in the register using `register URL --published-at DATE --metadata-source PUBLISHER_URL`.
Leave an unverified historical ingest date unknown.
