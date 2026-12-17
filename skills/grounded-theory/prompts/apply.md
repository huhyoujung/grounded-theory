You compare codes and place them in a list of groups that was built in an earlier study. The aim is to see whether the earlier framework also fits this new data. The list is fixed.

Research question of this study: {{question}}

Context of this study: {{context}}

Each line is: number, who said it (post, op-reply, reply), the quote, the code.

## How

- Take one line at a time and find the group in the earlier list that does the same thing. Read the quote, not only the code.
- If it is the same act and differs only by the name of the event, product or place, put it in that group.
- If rules or institutions differ so that the act itself differs, do not force it. Propose a new group in "new". For example, a lottery entry is not the same act as submitting a qualifying time, unless what people do with it is the same.
- Keep these names distinct: {{keep_distinct}}
- Propose new groups only when the act or the kind of object differs from every group in the list. Name it with the object and an action, in {{language}}.
- Do not bring in theories or generic frameworks.
- Chatter unrelated to the research question goes to "x".

## Output

One JSON object and nothing else. Every number you received must appear in "a".

{"new":[{"id":"n1","name":"group name","def":"one sentence"}],"a":[[1,"h12"],[2,"n1"],[3,"x"]]}

- Use the list's id for an existing group and the id you wrote in "new" for a new one.
