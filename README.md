# grounded-theory

**Community insights and user feedback analysis for Claude Code. Turn thousands of posts, comments, reviews or interview answers into a clear picture of what people talk about, and how that changes over time.**

![What runners talk about, two made-up marathons](docs/example.svg)

You have a pile of text: forum threads, app reviews, support chats, interview transcripts. Reading it all is too slow, and keyword counts miss what people are actually doing. This skill reads every post and every reply the way a qualitative researcher would, and hands you a short list of themes with numbers behind them.

Made for UX researchers, product managers and community managers. No coding needed: you talk to Claude, Claude runs the steps.

[한국어](README.ko.md)

## Try it in a minute

After installing (below), ask Claude:

> Run the grounded-theory demo

It codes two small made-up marathon forums, builds categories from the first, tests them on the second, and writes both reports. It takes about a minute and a few cents of usage.

## What you get

A table like this for your own data. These rows are real output from the made-up example:

| what people talk about | share of all talk |
|---|---|
| asking and advising on entry and qualifying time certificate | 18% |
| sharing own training and recovery and encouraging others | 18% |
| asking and telling practical race-day and post-race details | 16% |
| judging training goals, pacing and injury decisions | 13% |
| reacting to others' race results | 11% |

And on top of that:

- **what people talk about at each stage**, for example before the event, on the day, after it
- **which replies follow which posts**, for example what kind of answers a "is my goal realistic?" post gets
- **which posts are left without any reply**, often the gaps nobody fills for users
- **a list of limits**, so nobody mistakes the result for more than it is

## How it works

It follows grounded theory, a research method where you start from the text instead of from a framework you already believe. Here is one real reply from the example, step by step:

| step | example |
|---|---|
| the reply | "Mine took 10 days, just wait" |
| 1. name what is happening (a **code**) | tells that own qualifying time approval took 10 days and advises waiting |
| 2. put similar codes together (a **group**) | telling or advising on entry and qualifying time certificate |
| 3. put related groups together (a **category**) | asking and advising on entry and qualifying time certificate |
| 4. count | 18% of all talk, and 55% of talk in the entry period |

Claude does steps 1 to 4. **You** do the last step: pick the **core category**, the one idea that ties most of it together, and decide what it means. Claude proposes candidates with evidence and asks you.

## Check whether a finding holds elsewhere

Built a picture from one community or event? Point it at new data. The skill places the new text into the categories you already have, without changing them, and shows what does not fit.

In the example (the chart above), 61% of the second marathon's talk fitted the first one's categories. Two new categories appeared: "complaining about organizer policy and communication" and "asking and telling about race cancellation status". That is the kind of difference you want to see.

## Install and start

In your terminal (needs Node.js):

```bash
npx skills add huhyoujung/grounded-theory
```

Or install it as a plugin, inside Claude Code:

```
/plugin marketplace add huhyoujung/grounded-theory
/plugin install grounded-theory@grounded-theory
```

Then just ask, for example:

- "Analyse these forum posts about our product with grounded theory"
- "What do our app reviews complain about, and has it changed since the last release?"
- "Code these interview transcripts and find the main themes"
- "Does the framework from my last study fit this new data?"

Claude will ask for your research question, convert your file, show you a cost estimate, and try a small sample with you before running everything.

Needs Claude Code and Python 3.

### Your data

Claude converts what you have. `convert.py` handles the common cases:

| you have | how it is read |
|---|---|
| app store reviews, survey answers, tickets (CSV) | each row is one document |
| forum or chat export with a thread column (CSV) | each thread is one document: first row is the post, the rest are replies |
| interview transcripts (`Speaker: text` lines) | each interview is one document, each answer is coded |

Anything else, Claude writes a small converter for.

## Cost and time

Before anything runs, `check` shows an estimate for your data: tokens, dollars and hours.

- **Language matters.** Claude reads Korean, Japanese and Chinese at about one token per character, English at about 0.3. The same number of characters costs roughly three times less in English. The estimate counts this.
- **Big runs take hours.** Everything is saved as it goes. Run the same command again and it continues.

### If you pay with an API key

The dollar figures are what you will be billed. Add `--budget 20` to any step to stop once that run has used about $20.

### If you use a subscription (Pro, Max, Team)

You are not billed per call. The same work uses your plan's usage limits instead, and those limits are shared with everything else you do in Claude. A large corpus can use up several limit windows.

- **It stops cleanly at a limit.** Nothing finished is lost. Run the same command after the limit resets.
- **Or let it wait.** `--wait-on-limit 30` pauses for 30 minutes at a limit and continues by itself, for example overnight.
- **Go slower.** `--workers 1` or `2` spreads the work out and leaves room for your other use.
- **Cap it.** `--budget` works here too, counted in API-equivalent dollars, as a rough way to use only part of your limits.
- **Try small first.** `code DIR --limit 3` codes three batches so you can see the quality and the usage before committing.

## Please

- **Use text you are allowed to analyse.** This skill does not collect data. Do not pair it with scrapers for sites that forbid them.
- **Remove personal data first.** The `work/` folder keeps quotes; do not put it in a public repo.
- **Check before you trust.** The codes and categories come from an AI. Read a sample, and say so when you share results.
- **It is grounded theory style, not the full method.** Classic grounded theory samples and does not count. This reads everything and counts.

## Words used here

- **code**: a short name for what one piece of text is doing, like "asks whether sub 3 is realistic"
- **group**: codes that do the same thing
- **category**: groups about the same subject
- **core category**: the one category that explains most of the rest; you choose it

## For those who want the commands

Claude runs these for you. `gt.py` lives in `skills/grounded-theory/scripts/`.

| command | what it does |
|---|---|
| `init DIR`, `check DIR` | set up a study, count the data, estimate cost |
| `code DIR` | open coding with a verbatim quote for every code |
| `group DIR`, `merge DIR` | codes into groups, with a log of how fast new groups stop appearing |
| `categorize DIR` | groups into categories |
| `report DIR` | the tables above, in `report.md` |
| `apply DIR2 --codebook DIR`, `report DIR2 --compare DIR` | fit new data to an earlier study and compare |
| `export DIR` | `codebook.json` with names and definitions only, no quotes, safe to share |
| `demo DIR` | run everything on the two made-up examples |

Input is `corpus.jsonl`, one post per line:

```json
{"id": "123", "date": "2026-03-08", "author": "nick", "title": "optional", "body": "post text",
 "replies": [{"author": "x", "body": "reply text", "op": false, "depth": 0}]}
```

## Disclaimer

This is a personal open-source project, provided as is under the MIT license, without warranty of any kind.

- **You are responsible for your data.** Whether you may collect, store and analyse a text is between you, the site or people it came from, and the law where you are. This project does not collect data and gives no legal advice.
- **You are responsible for your costs.** Estimates are rough. API charges and subscription usage are yours. Check the estimate and use `--budget` and `--limit`.
- **You are responsible for conclusions.** Codes, categories and counts are produced by an AI model and can be wrong. Review them before you make decisions or publish.
- The author is not liable for any charges, data loss, account limits, legal claims or decisions arising from use of this project.
- Not affiliated with or endorsed by Anthropic.

## License

MIT
