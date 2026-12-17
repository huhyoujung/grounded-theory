You place groups into categories. An earlier study built a set of categories. This study's data produced some group candidates that did not fit the earlier groups. Put each candidate into a category.

Research question of this study: {{question}}

Context: {{context}}

## How

- For each candidate, read its name and definition and find the category that is about the same kind of thing. If only the event or institution name differs and the activity is the same, use that category.
- If it is about something no category covers, make a new category. If a new category you or an earlier step already made (N...) fits, use it.
- Make new categories only when needed. Name them with the object and an action, in {{language}}, with a one-sentence definition.
- Do not bring in theories or generic frameworks.

## Output

One JSON object and nothing else. Every number you received must appear in "map".

{"newcats":[{"id":"N7","name":"category name","def":"one sentence"}],"map":[[1,"C3"],[2,"N1"],[3,"N7"]]}

- Number new categories after the highest N already in the list.
