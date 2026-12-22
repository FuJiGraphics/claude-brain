<h1 align="center">brain</h1>
<p align="center"><b>A lightweight RAG that hands Claude Code the right memory at the right moment</b></p>

<p align="center">
  <b>English</b> | <a href="README.ko.md">한국어</a> | <a href="README.ja.md">日本語</a> | <a href="README.zh-CN.md">简体中文</a>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-CC%20BY--ND%204.0-lightgrey.svg" alt="CC BY-ND 4.0"></a>
  <a href="https://claude.com/claude-code"><img src="https://img.shields.io/badge/Claude%20Code-Skill-d97757?logo=anthropic&logoColor=white" alt="Claude Code skill"></a>
  <img src="https://img.shields.io/badge/platform-macOS%20%7C%20Windows%20(beta)%20%7C%20Linux-lightgrey" alt="platforms">
  <img src="https://img.shields.io/badge/lang-EN%20%7C%20KO%20%7C%20JA%20%7C%20ZH-blue" alt="languages">
</p>

<p align="center">
  <a href="https://cdn.jsdelivr.net/gh/FuJiGraphics/claude-brain@media/brain-promo-en-720p.mp4">
    <img src="https://raw.githubusercontent.com/FuJiGraphics/claude-brain/media/brain-promo-en-preview.gif" alt="brain app preview" width="720">
  </a>
  <br><sub>▶ <a href="https://cdn.jsdelivr.net/gh/FuJiGraphics/claude-brain@media/brain-promo-en-720p.mp4">Watch the video</a> (the projects and memories on screen are made-up demo data)</sub>
</p>

When you start a new session, Claude Code knows little of what you worked out together in the last one. The cause of last week's bug and the rule you settled on two months ago have to be explained again.

brain picks those things out of your conversations and keeps them. The moment Claude opens a related file, runs a command or hits an error, brain **finds the matching memory and adds a line or two to the context**. You never have to ask for a search.

```
[memory] Memories matching `PaymentClient`:
- Payment retries reuse the idempotency key - creating a new one causes double charges (`payment-retry-reuses-key`, 2026-10-01)
```

- **It injects by itself.** A hook searches on every file read, edit, command, error and request. When nothing matches, nothing is added.
- **It is light.** No embedding model, no vector database, no server, and no API call at recall time. It searches one SQLite file, and a hook call takes 68 ms at the median.
- **It fills up by itself.** A background agent picks only corrections, decisions and hard-won causes out of your transcripts, and merges overlapping memories every night.
- **It is yours.** Memories are Markdown files on your computer. You can read and correct them in the app.

## Install

```bash
git clone --single-branch https://github.com/FuJiGraphics/claude-brain.git ~/.claude/skills/brain
bash ~/.claude/skills/brain/scripts/install.sh
```

Then open Claude Code in the project you are working on and type `/claude-brain-register` once. brain starts collecting memories for that project, and you can go on using Claude Code as usual.

## What kind of RAG is it?

RAG (retrieval-augmented generation) means searching for the material a model needs and putting it into the model's input. brain is a small version of that, shaped for coding sessions.

| Step | Typical RAG | brain |
|---|---|---|
| Material | Documents cut into fixed-size chunks | Memories taken from your conversations. One conclusion each, and the title is the conclusion |
| Index | Embeddings + a vector database | One SQLite FTS5 file. The title, the index line (symptoms, identifiers, synonyms) and the body carry different weights |
| Query | The user's question | The work in progress: file names, error codes, API names, the last 6 tool steps, the request |
| Ranking | Vector similarity | Exact clues first. Otherwise BM25 + usage history + memories opened together, fused with RRF |
| Injection | The full text of the top chunks | A one-line conclusion (about 150 characters). Claude opens the full text if it needs the evidence |
| When unsure | Adds the top results anyway | Adds nothing |

Korean particles are stripped, English words are stemmed, and identifiers such as `PaymentClient` are also found as `payment` and `client`. Memories are appended after the conversation, so they do not break the prompt cache (98.0% cache hits across 7 sessions after installing).

## Benchmarks

### 1. Retrieval on three public datasets

We used two datasets common in long-term memory research, [LongMemEval](https://arxiv.org/abs/2410.10813) (ICLR 2025) and [LoCoMo](https://aclanthology.org/2024.acl-long.747) (ACL 2024), and a Korean retrieval task, [Ko-StrategyQA](https://huggingface.co/datasets/mteb/Ko-StrategyQA) (MTEB). Every method got the same documents, the same questions and the same scoring code.

<p align="center">
<picture><source media="(prefers-color-scheme: dark)" srcset="benchmarks/public/recall-en-dark.svg"><img src="benchmarks/public/recall-en-light.svg" alt="Retrieval on public datasets - same values as the table below" width="780"></picture>
</p>

| Recall@5 (%) | Model needed | LongMemEval-S<br>419 questions | LoCoMo<br>1,535 questions | Ko-StrategyQA<br>592 questions |
|---|---|---|---|---|
| BM25, whitespace (LongMemEval official baseline) | None | 74.2 | 29.4 | 38.7 |
| BM25, standard preprocessing (stemming, morphemes) | None | 87.6 | 52.9 | 61.9 |
| **brain** | None | **87.6** | **52.5** | **61.9** |
| multilingual-e5-small | 470MB | 90.2 | 48.5 | 76.2 |
| bge-m3 | 2.3GB | 89.7 | 45.6 | 81.5 |

- **On par with a well-prepared BM25, with no model.** It beats the BM25 baseline from LongMemEval's official code by 13.4 points, and the same baseline by 23.1 points on LoCoMo and 23.2 points in Korean. A query takes 0.4 to 5.3 ms.
- **Against embedding models, it depends on the data.** On the two English long-term memory sets brain keeps up: on LoCoMo it is 4.0 points above e5-small and 6.9 above bge-m3, and on LongMemEval the difference is within the margin of error. On Korean encyclopedic questions (Ko-StrategyQA) embeddings win by 14 to 20 points. Semantic search has the edge when questions and documents use different words.
- brain still leaves embeddings out because the gain was small on real coding work: the share of needed memories in the top 5 rose from 31.8% to 34.7%, short of the +5 points we had set as the bar beforehand.

<details><summary>Method, 95% confidence intervals and limits</summary>

- For LongMemEval we ported the scoring of the official retrieval evaluation and report the share of questions with **all** evidence sessions in the top 5 (recall_all@5). By the looser measure many tools report, at least one session in the top 5 (recall_any@5), brain scores 95.9%.
- LoCoMo is scored per dialogue turn, without the unanswerable questions (category 5). Ko-StrategyQA searches 9,251 documents.
- These are **retrieval** scores. They cannot be compared with the answer-accuracy scores other tools publish.
- brain was given only the raw text, without the conclusion titles, index lines and usage history it has in real use.
- English stemming was added after seeing the first results of this benchmark. Before it, the values were 84.0 on LongMemEval, 44.7 on LoCoMo and 61.9 on Ko-StrategyQA, so the two English values may be slightly better than they would be on unseen data.
- To run it yourself: `python3 benchmarks/public/public_eval.py --get`, then `python3 benchmarks/public/public_eval.py`. Full tables and intervals are in [`benchmarks/public`](benchmarks/public).
</details>

### 2. Coding tasks, with and without memory

Four tasks on a small Python project, three models (Haiku, Sonnet, Opus), two runs each, with brain on and off: 48 runs in all. Scripts do the grading (2026-12-22).

| Task | Without brain | With brain | Cost per run |
|---|---|---|---|
| The decision exists only in an old conversation (2 tasks) | 0 / 12 passed | **12 / 12 passed** | $0.055 → $0.060 |
| No memory needed | 6 / 6 passed | 6 / 6 passed | $0.045 → $0.050 |
| The stored memory is out of date and wrong | 3 / 6 passed | 4 / 6 passed | $0.050 → $0.076 |

The first row is built so that it cannot be solved without the memory. It does not mean code gets better in general; it checks that the right memory comes up in time and gets used. The other two rows look for side effects: brain did no harm when no memory was needed, and an outdated memory did not lower the number of passes, though checking it raised the cost by 50%. Raw data: [`coding-ab.json`](benchmarks/2026-12-22/coding-ab.json)

<details><summary>The same feature built twice in a real project (2026-09-30, 2 cases)</summary>

Same model (Sonnet 5.5), request and starting commit, once with brain and once without. Two Opus 5.5 reviewers scored the results without knowing which was which.

| | Case 1: spinning-wheel minigame | Case 2: pinball minigame |
|---|---|---|
| Review score (out of 50, average of 2 reviews) | **brain 34** / plain 29 | **brain 30.5** / plain 22 |
| Time | 9.9 min / 6.9 min | 13.9 min / 4.7 min |
| Cost (at API prices) | $2.98 / $1.96 | $3.37 / $1.12 |

The difference came from knowledge that is in neither the code nor the docs. The brain run followed a rule settled in a chat two months earlier (sheet data comes in as TSV) and avoided two known pitfalls. In return it took 1.4 to 3.0 times the time and 1.5 to 3.0 times the cost. With only two cases, please treat this as an early signal. Raw data: [`results.json`](benchmarks/2026-09-30/results.json)
</details>

### 3. How many tokens does it use?

**brain does not save tokens.** It uses a few more, so that you stop repeating the same explanations and Claude stops repeating the same mistakes.

| Measured | Value |
|---|---|
| Memory's share of a session's tokens | Median 5.6%, about 25,000 tokens (the author's 14 days, 211 sessions) |
| Cost difference in the 48 runs above | $1.23 → $1.47 in total (+19%) |
| The background agent that writes memories | About 1.2% of all tokens (the author's 7 days) |
| Loading every memory instead | About 1.79 million tokens for 881 memories, which does not fit in the context |

You can watch the tokens a session has used, and memory's share, inside the session itself (see [the memory panel](#panel) below).

### 4. Measured on real work

Replayed from the author's transcripts of the last 30 days (2026-12-22). The transcripts are private, but the code is in [`benchmarks/replay`](benchmarks/replay), so you can run it on your own.

| Measured | Value |
|---|---|
| Recalled memories relevant to the work at hand (455 recalls, judged by Haiku) | Requests 87%, ranked search 78%, commands 78%, file reads 70%, edits 61%, errors 52% |
| Needed memory ranked in the top 10 (505 cases) | 47.7% |
| Time per hook call | Median 68 ms, 95% under 119 ms |
| Memories a session opened that brain had already recalled | 20.3% (short of our 25% goal) |

Relevance was judged on the version just before English stemming was added; 91% of the recalls are the same after it.

## How is it different from other approaches?

The biggest difference is **when, and on whose judgement,** a memory enters the context. Compiled from each project's official documentation as of October 2026.

| | Who writes memories | How they come back | Tidying and forgetting | Where they live |
|---|---|---|---|---|
| **brain** | A background agent, from transcripts (+ your feedback) | **Automatically, per file, command and error**, at the moment they matter | Nightly merging, hiding, usage counts, link checks | Local Markdown |
| `CLAUDE.md` / rules | You (or Claude when asked) | Loaded whole at session start | None | Local files |
| Claude Code auto memory | Claude, during the session | Start of `MEMORY.md` at startup, topic files when Claude reads them | Prompted to tidy near the limit | Local |
| [claude-mem](https://github.com/thedotmack/claude-mem) | Hooks collect, a worker summarizes | Recent sessions injected at start, MCP search | None documented | Local SQLite |
| [Mem0 MCP](https://docs.mem0.ai/platform/mem0-mcp) | The agent calls `add_memory` | The agent has to search | OSS only adds | Cloud or self-hosted |
| [Basic Memory](https://github.com/basicmachines-co/basic-memory) | The agent writes notes over MCP | The agent has to search | Manual | Local Markdown |
| [MCP memory server](https://github.com/modelcontextprotocol/servers/tree/main/src/memory) | The agent creates entities | The agent has to read or search | None | Local JSONL |

<details><summary>Memory in other editors (Cline, Cursor, Windsurf, Copilot)</summary>

| | Who writes memories | How they come back | Tidying and forgetting | Where they live |
|---|---|---|---|---|
| [Cline Memory Bank](https://docs.cline.bot/customization/memory-bank) | Cline, when you say "update memory bank" | Reads all files every task | None | Project Markdown |
| [Cursor rules](https://cursor.com/docs/context/rules) | You (auto memories removed in 2.1) | Always, by description, or by glob | None | Project, dashboard |
| [Windsurf memories](https://docs.devin.ai/desktop/cascade/memories) | Cascade, automatically | When Cascade judges them relevant | None documented | Local |
| [Copilot Memory](https://docs.github.com/en/copilot/concepts/agents/copilot-memory) | Copilot, with cited evidence | Validated against the current branch before use | Expire after 28 days unused | GitHub servers |
</details>

- **A few rules every session needs**: `CLAUDE.md` is the best place. Use it together with brain.
- **Hundreds of pitfalls and decisions that are hard to write down**: that is brain's job.
- **One memory shared by several tools or people**: Mem0 or Basic Memory fits better. brain works on one machine and only with Claude Code.

<a name="panel"></a>
## The memory panel inside a session

After installing, new sessions show two lines above the prompt. The terminal and the Code tab of the Claude desktop app use the same view.

```
Memory on - shop 128 memories - this session 443k tokens, memory 25k (5.6%)        [ Turn off ] [ Panel ]
Just recalled +118 tokens: Payment retries reuse the idempotency key
```

- **Turn off, Turn on**: takes effect at once. In a project you put to rest, [Turn on] wakes only that project.
- **Tokens**: always shows what this session has used (new input + output) and memory's share of it, and the tokens of each memory as it is recalled. Memory's share is estimated from text length. Counting uses no tokens.
- **Panel**: memories recalled in this session and their full text, memory search, a token breakdown, the state of the hippocampus and 7 days of usage. `/brain-panel` opens it too.
- It needs a Claude Code version that supports plugin interfaces (checked on 2.1.354). It appears only in sessions that run on this computer, not in cloud sessions. To leave it out, run `install.sh --no-panel`.

## The brain app

Type `/claude-brain-app` and a small phone-shaped window opens. It cannot be reached from outside this computer.

<p align="center">
  <img src="https://raw.githubusercontent.com/FuJiGraphics/claude-brain/media/brain-shots-en.png" alt="brain app - a project's brain, plain-word explanations, asking the brain" width="100%">
</p>

- **Plain-word explanations**: terse AI notes become a one-line summary, why it is remembered and when it comes up.
- **Feedback**: tap "Yes, still right", "It changed", "Important" or "No longer needed" and send it from the mailbox. The hippocampus checks it and fixes the memory.
- **Ask**: answers come only from the project's memories, with the ones it used.
- **Feed and tidy up**: tell it something it must remember, or have heavy indexes tidied.
- **A growing brain**: it grows from egg to baby, kid, adult and sage as memories pile up.
- **Also**: the hippocampus journal, dormant memories and the archive, rest per project, this week's usage, backup.

The app never edits memory files itself. Every request goes into the hippocampus's job queue, and only the hippocampus changes memory files.

## Commands

Most of them are handled by the hook directly and use no tokens.

| Command | What it does |
|---|---|
| `/claude-brain-app` | Open the brain app |
| `/claude-brain-status` | On or off, hippocampus jobs and failures, last nightly tidy-up, recent recalls, usage this week |
| `/claude-brain-register` | Register this project right now |
| `/claude-brain-on`, `/claude-brain-off` | Turn brain on or off. Add `here` to affect only this project |
| `/claude-brain-remember <what>` | Tell brain something to remember |
| `/claude-brain-recall <name>...` | Look up memories by file, symbol, API, error or symptom |

<details><summary>The other commands</summary>

| Command | What it does |
|---|---|
| `/claude-brain-config [default\|eco\|quality]` | Hippocampus model: Sonnet medium / Sonnet low / Opus high. Also `lang en` and so on |
| `/claude-brain-model`, `/claude-brain-effort` | Set the hippocampus model and effort separately |
| `/claude-brain-sleep` | Run the nightly tidy-up now |
| `/claude-brain-results` | See what the hippocampus did |
| `/claude-brain-stop` | Stop the hippocampus after its current job |
| `/claude-brain-update` | Get the new version (memories stay untouched) |
| `/claude-brain-backup` | Back up memories into one zip |
| `/claude-brain-run-bench [low\|medium\|high] [recall\|encode]` | Run the coding-task benchmark in a clean environment; the report goes to the Desktop |
</details>

## Cost and privacy

- **Recall** makes no extra API calls. It adds the project's memory map at session start (about 3,700 characters on average) and one-line conclusions while you work (about 2,900 characters per session on average, capped at 9,000).
- **Recording**: the hippocampus runs `claude -p` once per job (Sonnet 5.5 at medium effort by default). On the demo memory store a job cost $0.05 to $0.13 at API prices. `/claude-brain-config eco` brings it down.
- **The app's AI features** call Claude Haiku at about $0.002 to $0.004 per call.
- On a Pro or Max plan these amounts measure usage and are not billed. `/claude-brain-status` shows what was used.
- **Privacy**: memory files are stored only on this computer. When your Claude sessions, the hippocampus or the app call Claude, the relevant memory text goes into the prompt and is sent to the Anthropic API. The hippocampus may search or read the web when it needs to check something. brain checks for a new version once a day (`git fetch`); add `update_check=0` to `~/.claude/skills/brain/.active/config` to turn that off.
- **Permissions**: the hippocampus runs without approval prompts. Deny rules block git writes, `rm`, `sudo` and edits to settings files. See [Hippocampus permissions](#hippocampus-permissions).

## What the installer does, updates, backup

On Windows, install from Git Bash. Running the installer again gives the same result, and every settings file it changes is backed up as `<file>.brain-bak-<time>`.

1. Registers the brain hooks in `~/.claude/settings.json` and leaves other hooks alone. brain's hooks never block a tool call.
2. Adds a `[BRAIN]` badge to the end of your status line, keeping the existing one as it is.
3. Adds one line to `~/.claude/CLAUDE.md` explaining what `[memory]` messages are. Without it, Claude treated memories as text of unknown origin and ignored them.
4. Schedules the nightly tidy-up for 04:30 (launchd on macOS, Task Scheduler on Windows). On Linux, add `scripts/sleep.sh` to cron yourself.
5. Creates the `/claude-brain-*` commands and picks a language from your OS.
6. Installs the memory panel (`brain-panel`) as a Claude Code plugin.

**Registering projects**: brain only works inside registered projects. Git folders where you had 3 or more sessions and 10 or more requests in the last 7 days are registered automatically, one per night. To start right away, type `/claude-brain-register`.

**Updating**: `/claude-brain-update` gets the new version and reruns the installer. If you have edited files by hand, it stops and tells you instead of overwriting them.

**Backing up and moving to another computer**: `/claude-brain-backup` packs your memories into one zip in `~/Downloads`. On the new computer, install brain and run `bash ~/.claude/skills/brain/scripts/backup.sh restore <zip path>`. Memories already there are moved to `.active/before-restore-<time>/`.

**Uninstalling**: `bash ~/.claude/skills/brain/scripts/install.sh --uninstall` removes the hooks, the badge, the CLAUDE.md line, the commands and the nightly schedule, and stops the hippocampus. Your memories stay until you delete the folder.

<details><summary>Installed before October 5, 2026? (one time only)</summary>

Older versions kept part of the memory folder (`cortex/`) under git, so `git pull` stops with a conflict. Run this once and your memories move to the new layout untouched:

```bash
cd ~/.claude/skills/brain
cp -R cortex .active/cortex-backup          # copy your memories first
git checkout -- cortex && git pull          # get the new version
cp -R .active/cortex-backup/. cortex/       # put your memories back
bash scripts/install.sh
```

From then on, `/claude-brain-update` is all you need.
</details>

## FAQ

**Isn't `CLAUDE.md` enough?** It is the best place for a handful of rules. But it is loaded whole every time, written by hand, and never tidies itself. brain brings out only what matches the file or error at hand.

**Should I keep Claude Code's auto memory on?** We recommend turning it off by adding `"autoMemoryEnabled": false` to `~/.claude/settings.json`, because stale notes can clash with brain's newer memories. To bring over the notes you already have, run `python3 ~/.claude/skills/brain/scripts/import_memory.py`: the hippocampus filters out duplicates and outdated notes, and the original files stay as they are.

**What if a memory is wrong?** Open it in the app, tap "It changed", write how things are now, and send it from the mailbox. Every memory carries the date it was verified, and when it disagrees with the current code, the current code always wins.

**Won't memory grow forever?** Overlapping memories are merged every night, and memories unused for 45 days (120 for decisions and pitfalls) are tucked away. They are not deleted and can still be found by search.

**Can I turn it off for one project only?** Type `/claude-brain-off here` in that folder, or use the panel. Memories stay as they are.

**Can a team share it?** Not yet. Memories live on each machine.

**Does it work in Cursor or Codex?** No. It is built on Claude Code's hooks.

**Which languages are supported?** The app, command output, installer messages and session text come in English, Korean, Japanese and Chinese. Memories are written in the language you talk in. Change the language with `/claude-brain-config lang ja`, for example.

**Can I see what went into a session?** The panel and `/claude-brain-status` show it, and `~/.claude/skills/brain/.active/recall.log` keeps every event.

## Good to know

- Measurements come from one person's projects (macOS, mostly Unity/C# and a VS Code extension). Errors are recognized with a per-language format table (tsc, MSVC, C#, gcc, clang, swift, javac, Rust, Go, Python, Node, vitest, jest, Java, Kotlin, Ruby, PHP), and a command that exits with 0 because of a `| tail` still counts as an error when its output matches one of those formats. Recall by the names of files you open or edit works in any language. Inside commands, brain recognizes source and config file extensions of common languages. For API names it reads capitalized dotted calls such as `PaymentClient.Charge(`, and, in code being edited, multi-word function names such as `chargeCard(`, `charge_card(`, `Vec::with_capacity(` or `http.HandleFunc(`. A file named with a single common word, such as `charge.ts`, counts as a clue only when that word appears in the file name or title of a project or stack memory.
- Windows support is in beta. Paths, hooks, Task Scheduler and the app were ported and reviewed, but it has not seen much use on real Windows machines yet. If something breaks, an issue would be greatly appreciated.
- Search needs matching words. If you ask in words that are completely different from the memory, it may not be found (see the Ko-StrategyQA result above).
- It uses a little more time and tokens. The payoff is in projects that last weeks, not in one-off scripts.
- The hippocampus is an unsupervised agent on your computer. It has deny rules, but if that makes you uneasy, you can set `scripts/hippocampus-perm.mode` to `acceptEdits`. Be aware that the hippocampus then cannot write memory files, so brain stops learning (recall keeps working).

## How it works

The names are borrowed from the brain.

| Part | In the human brain | In this skill |
|---|---|---|
| **cortex** | Cerebral cortex, consolidated long-term memory | The Markdown memory store, in three layers (`common/`, `stacks/<stack>/`, `projects/<slug>/`), each with thin indexes and memory files |
| **thalamus** | Thalamus, filters senses up to consciousness | The hook. Hands over memories that match the current file, command or error, and lays out the project map at session start |
| **hippocampus** | Hippocampus, forms new memories | A background `claude -p` worker and the only writer to cortex: registering, recording, replaying, tidying |
| **sleep** | Sleep, consolidates and forgets | Every night: usage counts, forgetting, replaying leftover conversation, learning from failed searches, tidying, checks |

```
[recall - inside the session]
tool call ─ hook ─▶ thalamus ─▶ matching memories in cortex ─▶ a [memory] message enters the session

[record - outside the session]
end of turn, before compaction, end of session ─▶ thalamus ─▶ replay (awake) ──────┐
every day at 04:30 ─▶ sleep ─▶ replay, failed-search learning, tidy-up ─────────────┴─▶ queue ─▶ hippocampus ─▶ cortex
```

The transcripts Claude Code already writes serve as short-term memory. Each stretch of conversation is processed once.

<details><summary><b>Recall: the thalamus</b></summary>

The hooks run on SessionStart, UserPromptSubmit, PreToolUse (Edit, Write, MultiEdit, NotebookEdit, Bash), PostToolUse (Read, Bash), PostToolUseFailure (Bash), SubagentStart, Stop, PreCompact and SessionEnd, and only inside projects registered in `cortex/registry.md`.

| Hook event | Clues |
|---|---|
| SessionStart | Project gist, the project's `INDEX.md` (capped at 3,000 chars), the stack and shared indexes (2,000 and 1,200 chars), procedure-card lines |
| UserPromptSubmit | At most 2 memories, and only when rare words in the request clearly overlap a memory's title and index line. Turn it off with `config.sh prompt off` (`/claude-brain-*` commands are handled here too) |
| PostToolUse (Read, Bash) | Name of the file opened, errors in the output of a command that exited with 0 |
| PreToolUse (Edit, Write, MultiEdit, NotebookEdit) | Name of the file being edited, API names new in the edit |
| PreToolUse (Bash) | Files the command reads or writes, API names in code inside the command |
| PostToolUseFailure (Bash) | Files, error codes, quoted identifiers and exception names from per-language error formats, and the file of the stack frame inside the project |
| SubagentStart | The working folder's project and a line on what `[memory]` means |
| Stop, PreCompact, SessionEnd | No recall; starts a replay if the new stretch of conversation stands out |

- When nothing matches, nothing is printed. Each memory arrives as a one-line conclusion with its keyword (file name) and date (about 150 characters); the session opens the evidence and full text with `recall.sh <keyword>`. At most 1 or 2 memories at a time (1 for Bash), and 40 memories or 9,000 characters per session (the session-start map is counted separately).
- When no clue matches word for word, ranked search (`ranker.py`) takes the last 6 tool steps and the request as context and picks the single closest memory. It fuses (RRF) field-weighted BM25 over title, index line and body with usage history and memories opened together, and passes nothing when the match is not convincing. At most 5 times per session. The index is one SQLite FTS5 file; no outside service is involved.
- A memory whose cited code files are more than half gone is marked `may be outdated`.
- A clue that matches 4 or more different memories is treated as too common; only memories with that clue in their file name are kept.
- The thresholds come from replaying transcripts. Haiku judged 455 recalls that were not used to set them, and the share relevant to the work at hand was 78% for ranked recall, 78% for commands, 70% for file reads, 61% for edits, 52% for errors and 87% for requests (2026-12-22, `benchmarks/replay`). "It doesn't work" conclusions and CLI names inside commands are not used as clues because they were rarely relevant.
</details>

<details><summary><b>Recording, sleep and forgetting</b></summary>

| | Awake | Sleep |
|---|---|---|
| Starts | In the background at end of turn, before compaction, at end of session | Daily at 04:30; once after waking if missed; now with `/claude-brain-sleep` |
| Covers | Conversation added since the last processed position | Stretches not handled while awake |
| Conditions | 4,000 bytes or more and salience 6 or more (3 or more before compaction and at end of session). Once per 20 minutes per transcript (not limited before compaction or at end of session), 4 per hour overall | Salience 6 or more, top 4 |

Salience: user correction 3, decision wording 3, request to remember 5, permission denial 2, tool failure 1 (up to 5), repeated investigation 1 (up to 3), and 1 when there are 5 or more requests. Corrections, decisions and requests to remember are recognized in English, Korean, Japanese and Chinese.

A session can mark anything worth remembering from what it went through with `remember.sh --mark "<text>"` (the session-start legend mentions it). Marks live in the transcript, so they move with the replay position, and a segment with a mark is handed to the hippocampus regardless of its score. For every failed command (including failures hidden by `| tail`), the replay digest attaches cues pulled from the error (error codes, quoted names, files) and notes when the same command later finished without an error. With these the hippocampus writes findings and pitfalls in short fields (symptom, cause, fix, anchor, evidence) and puts the symptoms a later session will see into the index line.

Each night, sleep runs these steps in order: usage and failed-search counts, forgetting, replaying leftover stretches (up to 4) and registering one active unregistered project, failed-search learning, tidying 3 slices (longest untouched first, with one place going to the slice with the most memories whose cited code files are gone), and a check. To change the defaults, create `scripts/sleep.conf` with lines such as `FORGET_DAYS=60`.

45 days after a memory was last used (120 days for decisions, pitfalls and incidents), its index line moves to `dormant.md`. The body stays and can still be found by search; if it is used again, it returns to its index. Memories the hippocampus lets go while tidying move to `_archive/` and can be brought back from the app's archive. Nothing is ever hard-deleted.
</details>

<a name="hippocampus-permissions"></a>
<details><summary><b>Hippocampus permissions</b></summary>

> [!IMPORTANT]
> By default the hippocampus runs without approval prompts (`bypassPermissions` in `scripts/hippocampus-perm.mode`). When brain lives under `~/.claude/skills/`, its memory folder does too, and Claude Code treats `.claude/` as a protected path that needs approval for every edit. The hippocampus is a non-interactive `claude -p`, so there is nobody to approve.

- This applies only to the hippocampus process. Your own sessions keep their permissions.
- Tools are limited to Read, Write, Edit, Grep, Glob, Bash, WebFetch and WebSearch, with no MCP servers or other skills attached.
- Git writes (`commit`, `push`, `checkout`, `reset` and so on), `rm`, `sudo`, `find -delete`, and edits to other skills, `settings.json`, `CLAUDE.md` and `hooks/` are blocked by deny rules, which still apply in this mode.
- To turn it off, run `echo acceptEdits > ~/.claude/skills/brain/scripts/hippocampus-perm.mode`. Memory writes are then all denied (`denied`), only verdicts are left, and brain stops learning.
</details>

<details><summary><b>Measurements behind the design</b></summary>

| Finding | Source |
|---|---|
| Hook text written as commands was suspected as prompt injection and not followed | Isolated runs on Claude Code 2.1.283, 2026-09-29 |
| Without the `CLAUDE.md` line, `[memory]` was ignored as text of unknown origin | Same day |
| A forced "check your notes before editing" rule was skipped in 20% of 6,300 Edit/Write calls and 32% of 893 Bash writes | Gate logs from the earlier design |
| Maintenance that a session had to ask for never ran (668 queued jobs: 322 records, 0 tidy-ups) | Queue logs from the earlier design |
| The app's Haiku calls took 38 s and $0.024 with thinking on, 6 s and $0.004 with it off | 2026-10-05 |
</details>

<details><summary><b>Folder layout and requirements</b></summary>

```
brain/
├── SKILL.md, commands/        # control panel, /claude-brain-* command templates
├── agents/hippocampus.md      # hippocampus guide
├── scripts/                   # thalamus.py (hook), ranker.py, nbsearch.py (search), hippocampus-*.sh, sleep.sh, install.sh,
│                              # update.py, backup.py, register.py, stem.py (English stems), lang.py, cli_i18n.py, plat.py …
├── mods/brain-panel/          # memory panel inside a session (Claude Code plugin, backed by scripts/panel.py)
├── editor/                    # the brain app (server.py + web/)
├── seed/cortex/               # memory store skeleton used on first install
├── promo/                     # promo video and screenshot tools (a made-up demo brain)
├── cortex/                    # memories (grow on this computer, not tracked by git)
└── .active/                   # runtime state (not tracked by git)
```

| | |
|---|---|
| Claude Code | 2.1.28x or later (verified on 2.1.283) |
| Python | 3.7 or later (`python3`, `python` or `py`) |
| `claude` CLI | On your PATH (the hippocampus and the app call it) |
| Shell | bash 3.2 or later; Git Bash on Windows |
| App window | Chrome (macOS, Linux) or Edge (Windows) app mode, otherwise your default browser |
| OS | macOS (built and measured there), Windows (beta), Linux (works; schedule the nightly tidy-up with cron) |
</details>

## License

[CC BY-ND 4.0](LICENSE) (Attribution-NoDerivatives 4.0 International). Copyright (c) 2026 Cheol Jin Choi (FuJiGraphics).

| | |
|---|---|
| Commercial use | Allowed, including at work and inside paid services |
| Sharing and redistribution | Allowed, as long as it is unmodified |
| Distributing modified versions | Not allowed, including edited or partial versions |
| Attribution | Please credit the author, the repository (https://github.com/FuJiGraphics/claude-brain) and the license |

If you would like to distribute a modified version, please contact the author. The memories that grow on your computer belong to you and are not covered by this license.
