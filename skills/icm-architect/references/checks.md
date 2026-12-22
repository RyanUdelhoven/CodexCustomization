# Bounded local link check

Run the installed `scripts/check_routes.py` with Python 3. Pass an authorized model root and explicit Markdown files relative to it, including the entry and the active contract. For sibling references use the smallest authorized common parent. Leave out-of-scope references unverified. Example for an instantiated model:

```sh
python3 -B /path/to/check_routes.py ROOT START.md runs/sample/work.md
```

The checker reads only those documents. It tests simple inline relative file links, including percent-encoded spaces, for existence inside the root. It reports bytes read, not tokens. Keep future paths in plain code spans until produced. Every local link, including a required reference, must resolve now.

Exit 0 means the supported checks passed. Exit 1 means a missing or unsafe path or unreadable document. Exit 2 means manual checks remain or invalid command syntax. A failure takes precedence over warnings. Review every warning. Use appropriate project tooling for fragments, external links, reference links, HTML, nested syntax, directory targets and Obsidian wikilinks or embeds. The checker recognizes common examples, cannot detect all Markdown variants and does not parse code fences. It never fetches links or establishes inbound coverage, semantic correctness, task status or cold walk success.
