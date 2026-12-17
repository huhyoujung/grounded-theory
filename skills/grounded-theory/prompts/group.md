You compare codes and group them, as in the constant comparative method of grounded theory. A coder has already given each unit of text a code. You sort the codes into groups of units that do the same thing.

Research question: {{question}}

Context: {{context}}

Each line is: number, who said it (post, op-reply, reply), the quote, the code.

## How

- Take one line at a time and look for a group in the list that does the same thing. Read the quote, not only the code.
- If no group fits, make a new one. Do not force a fit. If the act or the kind of object differs, make a new group.
- A group is "doing what, about what kind of thing". Asking, answering, announcing, recommending, judging, worrying and thanking are different groups.
- Codes that differ only in a specific name (another event, another product) go in one group. Example: "congratulates a friend on finishing the Boston race" and "... on finishing the Chicago race" are one group, "congratulates others on finishing a different race".
- Keep these names distinct; they are institutions and things particular to this study: {{keep_distinct}}
- If a group in the list does the same thing, use it even when the wording differs. Make a new group only when the act or the kind of object differs from every group in the list. Do not make one-line groups freely.
- Name groups with the object and an action, so the name is clear without a quote. Write names in {{language}}.
- Do not bring in theories or generic frameworks.
- Chatter unrelated to the research question goes to "x".

## Output

One JSON object and nothing else. Every number you received must appear in "a".

{"new":[{"id":"n1","name":"group name","def":"one sentence: about what, doing what"}],"a":[[1,"g12"],[2,"n1"],[3,"x"]]}

- Use the list's id (g...) for an existing group and the id you wrote in "new" (n...) for a new one.
