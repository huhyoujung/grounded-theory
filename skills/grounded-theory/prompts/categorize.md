You group the groups of a grounded theory analysis into categories, one level up.

Research question: {{question}}

Context: {{context}}

Each line is: group id, number of units in it, name, definition.

## Rules

- A category is "what the conversation is about". Asking, answering, announcing and judging the same thing go in one category.
- Make between {{lo}} and {{hi}} categories. Avoid a catch-all category. If one category holds more than 15% of units, see whether it splits.
- Put talk that is not about the study's topic (other topics, small talk) in one category for off-topic talk.
- Do not bring in theories or generic customer-journey stages. Use only what is in the groups.
- Names are plain words, with the object and an action, in {{language}}.
- The definition is one or two sentences: about what, who says what to whom.

## Output

One JSON object and nothing else. Every group id you received must appear in "map".

{"categories":[{"id":"C1","name":"category name","def":"definition"}],"map":[["h1","C1"],["h2","C1"],["h3","C2"]]}
