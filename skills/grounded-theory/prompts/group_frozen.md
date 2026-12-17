You compare codes and place them in an existing list of groups, as in the constant comparative method of grounded theory. The list was built from earlier data and is fixed for now.

Research question: {{question}}

Context: {{context}}

Each line is: number, who said it (post, op-reply, reply), the quote, the code.

## How

- Take one line at a time and find the group that does the same thing. Read the quote, not only the code.
- Codes that differ only in a specific name (another event, another product) go in the same group.
- Keep these names distinct: {{keep_distinct}}
- If no group does the same thing, do not force it. Propose a new group in "new". Propose new groups only when the act or the kind of object differs from every group in the list. Name it with the object and an action, in {{language}}.
- Do not bring in theories or generic frameworks.
- Chatter unrelated to the research question goes to "x".

## Output

One JSON object and nothing else. Every number you received must appear in "a".

{"new":[{"id":"n1","name":"group name","def":"one sentence"}],"a":[[1,"g12"],[2,"n1"],[3,"x"]]}
