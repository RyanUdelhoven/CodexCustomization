# Model selection for Codex workers

Checked December 4, 2026 against the local Codex model catalog and the desktop delegation tool. The identifiers and strength descriptions below reflect those catalogs. The official guide describes family positioning and effort guidance. Task choices, limitations for delegation, and qualitative resource budgets are routing judgments. No measured latency, per-task credit usage, or within-family cost ranking is implied. [Codex models](https://learn.chatgpt.com/docs/models) · [Native subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents)

| Model and native ID | Catalog strength | Coding assignment | Non-coding assignment | When to reconsider | Relative resource budget (inferred) |
|---|---|---|---|---|---|
| GPT-6.2 Sol `gpt-6.2-sol` | Fast general coding | Implement an API from a contract | Write an acceptance spec | System-wide invariants remain unclear | Moderate |
| GPT-6.2 Astra `gpt-6.2-astra` | Complex coding and professional reasoning | Design a migration or review trust boundaries | Reconcile conflicting constraints | Routine edits offer little return on deeper reasoning | Higher |
| GPT-6.1 Terra `gpt-6.1-terra` | Efficient visual understanding and computer use | Diagnose a layout from screenshots | Draft an illustrated workflow | Visual evidence cannot establish backend correctness | Economical for visual work |
| GPT-6.1 Sol `gpt-6.1-sol` | Previous-generation general coding | Maintain a known integration | Summarize technical decisions | Benchmark unfamiliar workloads against current Sol | Moderate |
| GPT-6 Astra `gpt-6-astra` | Previous-generation complex reasoning | Analyze interacting state machines | Compare architectural tradeoffs | Recheck difficult conclusions against observable evidence | Higher |
| GPT-6 Sol `gpt-6-sol` | Legacy general coding | Adapt established modules | Draft a change summary | Confirm continued availability before assigning | Moderate |
| GPT-6 Luna `gpt-6-luna` | Fast, affordable focused work | Trace callers or implement specified test cases | Extract facts into a table | Ambiguous expected behavior needs clarification | Lower |
| GPT-5.6 Luna `gpt-5.6-luna` | Legacy fast model for simpler tasks | Apply a mechanical fixture change | Classify labeled items | Check availability and validate representative outputs | Lower, relative legacy pricing unverified |

Account access and effort options can change. Check the live delegation surface or Codex catalog before an override. Luna low/medium follows the requested bounded-role preferences. The official guide generally suggests starting Luna at high. Increase effort when evidence shows missed cases. Compare elapsed time, actual usage, and rework on similar tasks before adjusting recurring assignments.
