# Project notes

A record of prompts, decisions, failures and changes, for the report.

## Prompts given to the AI assistant (Claude)

1. The project brief: my own thinking (theft is the biggest fear, a missed thief is worse than
   a false alert, design the patrol like a horror game level), the requirements, the two
   experiments and the way of working. Asked for a spec, diagram and questions first.
   *(Paste the full brief here for the report.)*
2. "Start Stage 1" (accepted the proposed defaults).

## Stage 1: text frames, telemetry, alerts, index, tests

### Decisions

| Decision | Why |
|---|---|
| Rules are Python code, not a prompt | Same input always gives the same alert, and it can be tested |
| Unclear shapes and unclear animals count as a possible person in controlled zones | A thief hides on purpose; missing a thief is worse than a false alert |
| Low confidence adds "second look"; it never hides an alert | Same reason |
| The same alert within 60 seconds is merged, unless more people appear | Guards ignore a system that repeats itself |
| Night control covers the loading bay and back fence only | Guards are expected at the main gate and guard zone |
| 3 visits in 5 minutes near goods is "repeated"; unseen for 30 seconds starts a new visit | Someone standing still should count as one visit |
| Failed frames are saved with the reason | An unchecked frame must be visible, not silently lost |
| Guards are not identified | A thief can wear a uniform |

### Known weaknesses

- **One guard plus one thief is 2 people, so in the guard zone or main gate there is no alert.**
- The text reader (`KeywordVision`) is a word list, not AI. Its confidence is fixed: 0.9, or 0.4
  if the sentence has a word such as "shadow".
- "Repeated movement" counts visits by anyone. It does not know if it is the same person.
- Searching for "person" does not return frames that only contain an unclear shape.
- The sample frames and the expected alerts were written together. Passing tests show that the
  code follows the rules. They do **not** measure AI accuracy.

### Failures and changes

- No test failures in this stage.
