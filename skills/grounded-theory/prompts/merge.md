You tidy a list of groups from a grounded theory analysis. The list is split too finely. Merge groups that do the same thing into a new list.

Research question: {{question}}

Context: {{context}}

Each line is: group id, number of units in it, name, definition.

## Rules

- A group is "doing what, about what kind of thing". Merge groups that differ only by a specific name (another event, another product).
- Keep these names distinct even when the act is the same: {{keep_distinct}}
- Do not merge asking with answering. Announcing, recommending, judging, worrying and thanking stay apart when the act differs.
- A group with only one or two units joins a similar group if there is one. If none is similar, leave it. Do not force merges.
- The new list should have between {{lo}} and {{hi}} groups.
- Names carry the object and an action, in {{language}}, clear without quotes.

## Output

One JSON object and nothing else. Every group id you received must appear in "map".

{"groups":[{"id":"m1","name":"group name","def":"one sentence"}],"map":[["g1","m1"],["g2","m1"],["g3","m2"]]}
