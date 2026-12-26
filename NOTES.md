# Project notes

A record of prompts, decisions, failures and changes, for the report.

## Prompts given to the AI assistant (Claude)

1. The project brief: my own thinking (theft is the biggest fear, a missed thief is worse than
   a false alert, design the patrol like a horror game level), the requirements, the two
   experiments and the way of working. Asked for a spec, diagram and questions first.
   *(Paste the full brief here for the report.)*
2. "Start Stage 1" (accepted the proposed defaults).
3. "Start Stage 2".
4. "Start Stage 3".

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

## Stage 2: dashboard

### Decisions

| Decision | Why |
|---|---|
| The dashboard only reads the saved index | It works without an API key, which the deployed app needs |
| HIGH, MEDIUM and "No alert" differ by colour, shape and word | Colour alone fails for colour-blind users |
| The timeline shows frame order, not real time | The sample has long gaps, so real time would squash the night frames together |
| Only the replay part refreshes while playing | The alerts and search stay still while a person uses them |

### Known weaknesses

- The replay shows saved results. The alert text already includes what later frames showed.
- Running the pipeline again clears the confirm and dismiss decisions.
- The map is an example layout, and its marker is the drone, not the person.
- Video (stage 4) and chat (stage 5) are not in the dashboard yet.

### Failures and changes

- **Bug found by a test:** the Confirm button crashed. Streamlit runs each click in a new thread,
  and SQLite does not share a connection between threads. Fix: the click opens its own connection.
- **Found by looking at the page:** the timeline hid two zone names, two map zones touched, and
  HIGH alerts appeared in a yellow box. All three were fixed.

## Stage 3: deployment

### Decisions

| Decision | Why |
|---|---|
| Commit a small results file, `results/index.db` | The server has no API key and cannot run the analysis itself |
| Each demo visitor gets a private copy | One visitor's Dismiss must not hide a thief from the next visitor |
| A test compares the saved demo with a fresh run | It fails if the code changes but `save-demo` is forgotten |

### Known weaknesses

- Decisions made in the deployed demo are lost when the visit ends.
- Streamlit Community Cloud puts an app to sleep after 12 hours without visitors.
  Open it before the evaluator does.
