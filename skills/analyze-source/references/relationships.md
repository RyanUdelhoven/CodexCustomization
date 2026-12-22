# Evidence relationships

## Trace reuse across outputs

Reuse a stable idea ID only for the same meaning. Check the definition and cited passages before merging labels. Preserve disagreement, changed scope and source-family overlap. For example, connect a briefing and a training note through `trial-duration` while retaining each one's claim, date and contrary cases. In lightweight work, link the idea to each deliverable section and back to source version and locator. Never publish private paths or identifiers in a public artifact.

In durable stage 05 or collection stage 07, add optional `"idea_ids":["trial-duration"]` to each relevant knowledge unit. Use distinct lowercase hyphenated slugs shared across purposes. Each unit keeps its own claim IDs, evidence IDs and limitations. Use existing concept or framework IDs when their meaning and exposure permit it. Keep a scoped definition in the analysis. A matching ID indicates a topic, never endorsement. Revise through the owning stage, recheck and export a new revision. Leave historical exports intact.

## Separate missing evidence from choices

Record what remains unresolved and who can resolve it. A source gap limits the claim until the missing evidence arrives. An author decision requires a choice about framing, audience or scope. Split mixed gaps. Never infer a fact from a preference or initiate acquisition merely to make an editorial choice.

For structured tracking, add optional `open_gaps` to private stage 02 reading progress or collection stage 01 inventory. Keep existing coverage and gaps fields. For later discoveries use the current stage's review and limitations, revising upstream records only when they change.

```json
{"open_gaps":[
  {"kind":"source","question":"How long was the trial?","next":"Locate the dated methods appendix."},
  {"kind":"author","question":"Which audience leads?","next":"Choose the opening example from the brief."}
]}
```

## Review every shortened quote

Use only exact contiguous retained text with its own passage or segment ID. Read both omitted ends and surrounding passages, including across caption boundaries. Check speaker, negation, exception, condition, uncertainty and referent. Record the material cuts and fidelity judgment in the owning stage review. If a cut distorts meaning, expand it, cite separate intact passages or paraphrase with attribution. Never splice fragments into a verbatim quote.

The helpers block partial words and likely omitted English negations within the cited row. A separate sentence may cause a false alarm. Use a fuller excerpt or paraphrase. They cannot assess meaning, other languages, neighboring rows or prose outside structured quotes. Review those manually even after a pass. Recheck flagged older work before a new export.

## Generate an export map

Use the isolated interpreter and absolute `scripts/relationships.py` path under analyze-youtube. From authorized indexes select explicit library-relative export directories, one revision per deliverable unless comparing history. For video entries take the parent of the analysis path. For collection entries prepend `collections/NAME/` to the indexed path.

```sh
PYTHON RELATIONSHIPS_SCRIPT --library ROOT VIDEO_REVISION_DIR COLLECTION_REVISION_DIR
PYTHON RELATIONSHIPS_SCRIPT --library ROOT --check VIDEO_REVISION_DIR COLLECTION_REVISION_DIR
```

The first command replaces the generated private `ROOT/relationships.md` for that selection. The second verifies the selected payload hashes and rendered map without writing. Follow an idea or source to the analysis and indicated JSONL line for claims, status, source locators and limits. Older untagged units remain reachable by source. Source grouping uses exact URL strings. Inspect aliases before counting independent support. This is a historical view. Check run or purpose status separately for current work. No raw runs, private topic records or vault files belong in the map. Use [living topics](living-topics.md) for private concept timelines.
