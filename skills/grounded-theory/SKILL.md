---
name: grounded-theory
description: User feedback analysis: organize and make sense of many customer interviews, app reviews, open-ended survey answers, support chats or community posts. Finds the common themes and how often each comes up, using grounded theory (thematic analysis, qualitative coding). Use when the user has several texts from people and says things like "organize these interviews", "summarize the feedback", "what do people have in common", "what do customers complain about", or wants categories, a core category, a comparison of two communities, or a test of an earlier framework on new data. The user does not need to mention grounded theory. Also for Korean requests such as 인터뷰 정리해줘, 인터뷰 여러 건 정리, 공통된 의견 뽑아줘, 리뷰 정리, 설문 주관식 답변 정리, 고객 의견 분석, 커뮤니티 글 분석, 인터뷰 분석, 앱 리뷰 분석, 근거이론, 질적 분석. Not for a short summary of a single interview, meeting notes or an article.
---

# Grounded theory with Claude

This skill runs `scripts/gt.py` (Python standard library only). Every model call is `claude -p` with tools turned off, so it runs on the user's own Claude Code login and costs what their plan costs.

The model does the coding, grouping and categorizing. **The person decides the core category and what the findings mean.** Do not skip the checkpoints below.

## Quick summary or full analysis

If the user asked in everyday words ("organize these interviews", "인터뷰 정리해줘") and did not ask for themes with counts, ask one question before anything else: do they want a quick summary, or themes and how often each comes up across all the texts? Say that the second reads every passage, so it takes longer and uses more of their plan. Use their words, not "grounded theory" or "coding".

- **Quick summary**: write it directly, without this skill's scripts, and stop here.
- **Themes with counts**: continue below.

## Before starting

1. **Data the user may use.** Work only on text the user already has and is allowed to analyse. This skill does not collect data. Do not write or run scrapers for sites whose terms or robots.txt forbid automated access. If the user asks for that, say no and suggest an export, an official API or manual collection.
2. **Personal data.** Mask phone numbers, emails and real names of private people before coding, unless the user has a lawful reason to keep them. Keep study folders out of public repositories; `work/` holds quotes.
3. **Research question.** Ask for one question in plain words. A good one names who, about what, and over what time. Write it into `study.json` with the user.

## Corpus format

`corpus.jsonl`, one document per line:

```json
{"id": "123", "date": "2026-03-08", "author": "nick", "title": "optional", "body": "post text",
 "replies": [{"author": "x", "body": "reply text", "op": false, "depth": 0}]}
```

- `replies` may be empty. `op: true` marks a reply by the original author. `depth: 1` marks a reply to a reply.
- Interview transcripts: one document per interview, the interviewer's questions as `body`, each answer turn as a reply, or one document per question.
- `scripts/convert.py` covers common exports. Run it with `--help` for options.
  - `csv`: one row per document (reviews, survey answers, tickets), or `--thread COL` to make threads with replies
  - `transcript`: `Speaker: text` files, one interview per document
- For anything else, write a short converter. Check a few converted lines with the user.

## Demo

If the user wants to see it work first, run `python3 $G demo <empty folder>`. It runs every step on two made-up marathon forums in about a minute and writes two reports. Show the user both `report.md` files.

## Steps

`G=<this skill folder>/scripts/gt.py`, `S=<study folder>`

1. `python3 $G init $S`, then fill `study.json` with the user:
   - `question`, `context` (what the texts are, dates, slang a reader needs), `language` of the codes
   - `periods`: name, from, to. Cut time where the community's year changes (entry, build-up, the day, after). Documents outside every period are skipped.
   - `keep_distinct`: names of institutions and things that must not be merged even when the act is the same
2. `python3 $G check $S` shows counts, tokens and a rough cost and time. **Tell the user the estimate and get a yes before coding.**
   - Ask whether they use an API key or a subscription.
     - **API key**: the estimate is what they will pay. Offer `--budget USD` on each step.
     - **Subscription**: they are not billed per call, but the run uses their plan's usage limits, shared with their other Claude work, and a big corpus can span several limit windows. Offer `--workers 1` or `2` to go slower, `--wait-on-limit MIN` to pause at a limit and continue by itself, and `--budget` as a rough cap.
   - When a step exits with code 3, it stopped at a limit or budget. Tell the user, and run the same command again when they want to continue.
3. Trial: `python3 $G code $S --limit 3`. Open a few files in `$S/work/coded/` and show the user some codes next to their quotes. Adjust `context` or the question if codes miss the point. Then run `code` without `--limit`.
   - Long runs go in the background. Progress is in `$S/work/run.log`.
   - On a usage limit the script stops. Running the same command again continues.
4. `python3 $G group $S`. Small corpora are grouped in one sequential pass. Large ones build the list on the earliest part, fit the rest to it in parallel, then group what did not fit.
5. `python3 $G merge $S` if there are more groups than `group_target`.
6. `python3 $G categorize $S`.
7. `python3 $G report $S` writes `report.md`: category shares, the top categories per period, which replies follow which posts, posts left without replies, the saturation log, and limits.

### Checkpoint: the person decides

Show the user the category table and the per-period tables. Then:

- Propose two or three **core category** candidates. For each, say what share of units it covers, which periods it appears in, and what it fails to explain. Let the user choose. Do not choose for them.
- Ask whether any categories should be merged, split or renamed. If so, edit `work/categories.json` and rerun `report`.
- If the user wants a process model (stages over time), draft it from the per-period tables. Every number in it must come from `report.md` or `work/stats.json`. Mark interpretation as interpretation.

### Test the framework on new data

When the user has a second corpus (another event, another year, another community):

1. Set up a second study folder and run `check` and `code` on it.
2. `python3 $G apply $S2 --codebook $S` (or `--codebook path/to/codebook.json`). Units are fitted to the earlier groups without changing them. Misfits are placed into the earlier categories or into new ones.
3. `python3 $G report $S2 --compare $S`. The report shows how much fit and puts both studies' category shares side by side.
4. Tell the user how much fit, which stages hold, and which new categories appeared. Treat fit as an upper bound. A fixed list pulls near-misses in.

`python3 $G export $S` writes `codebook.json` with group and category names and definitions only. That file can be shared without sharing quotes.

## What to write in the end

A short findings note in the user's words, with:

- the conclusion first
- what was read (source, dates, counts) and how
- the categories, the stages and the core category the user chose
- quotes copied exactly from the data, only a few
- what was confirmed by the user and what is still open
- the limits from `report.md`, kept as they are

## Limits to keep in view

- Codes, groups and categories come from a model. Unless a person reviews a sample, say so.
- Counting every unit is a departure from classic grounded theory, which samples theoretically. Present this as grounded-theory-style coding at scale.
- Reply patterns are co-occurrence in a document, not verified answers.
- A forum is the people who write there. Lurkers are missing.
