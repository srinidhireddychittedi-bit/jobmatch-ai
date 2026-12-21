# Memory similarity: 2026-12-21T06:31:48+00:00

Commit `cd99210-dirty`, model `BAAI/bge-small-en-v1.5`.

| Kind | Cosine | A | B |
|---|---|---|---|
| same | 0.879 | I prefer remote work | I only want remote work |
| same | 0.981 | I'm moving to Lisbon in March | I will move to Lisbon in March |
| same | 0.754 | No fintech companies | I don't want to work in fintech |
| same | 0.948 | I have a EU work visa | I have a work permit for the EU |
| different | 0.842 | I speak French | I speak Spanish |
| different | 0.892 | I have a work visa for Germany | I have a work visa for France |
| different | 0.86 | I'm moving to Lisbon in March | I'm moving to Berlin in March |
| different | 0.89 | I prefer small companies | I prefer large companies |
| different | 0.87 | I want remote work | I don't want remote work |
| different | 0.761 | No fintech companies | No gambling companies |

A threshold separates them: False.

| Question | Needs | Ranked first |
|---|---|---|
| Which jobs could I do in Portugal? | I'm moving to Lisbon in March | I'm moving to Lisbon in March (0.61) |
| Are there jobs where languages help? | I speak French and German | I speak French and German (0.59) |
| Do I need sponsorship for this job? | I have a work visa for the EU | I have a work visa for the EU (0.63) |
| Find python jobs | - | I have a work visa for the EU (0.55) |
