# Project notes

A record of prompts, decisions, failures and changes, for the report.

## Prompts given to the AI assistant (Claude)

1. The project brief: my own thinking (theft is the biggest fear, a missed thief is worse than
   a false alert, design the patrol like a horror game level), the requirements, the two
   experiments and the way of working. Asked for a spec, diagram and questions first.
   See `notes/project-brief.md` for the full text.
2. "Start Stage 1" (accepted the proposed defaults).
3. "Start Stage 2".
4. "Start Stage 3".
5. Shared the assignment document and asked what was missing. Approved adding the gaps.
6. "Experiment A".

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

- One guard plus one thief is 2 people, so in the guard zone or main gate there was no alert.
  *(Partly fixed later, see "Assignment gaps".)*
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

## Assignment gaps: loitering, repeat vehicles, recommendations

### Decisions

| Decision | Why |
|---|---|
| Loitering: 60 seconds at the main gate during restricted hours | A short stop at the gate is normal; staying there at midnight is not |
| At night, 1 person is expected at the main gate and 2 in the guard zone | One guard plus one thief at the gate now gives an alert. The numbers are an assumption |
| A crouching, climbing or hiding person alerts even if the count is normal | A thief near a guard can keep the count normal |
| Vehicle visits are matched by colour and type, and the log says "not confirmed" | Two blue trucks can look the same |
| A vehicle returning is written in the log, not raised as an alert | A truck coming back in the daytime is normal work |
| Recommendations are fixed text for each rule | A safety instruction must be predictable, so it is not written by AI |

### Known weaknesses

- **A thief walking normally beside one guard inside the guard zone still gives no alert.**
- A real gate guard standing still for a minute also triggers loitering. The system does not
  trust uniforms, so a human has to check.
- A vehicle without a clear colour is not counted as a repeat visit.

### Failures and changes

- The first version treated "guard" and "guards" as different objects. They are now stored the same way.

## Experiment A: fixed route vs my blind-spot route

**Question:** in how many runs does the camera get a chance to see the thief before he reaches the goods?

### Method

- 2D simulation in Python, not video. It checks distance, darkness and walls. It does not test the AI.
- Same drone speed, height and camera for both routes.
- 6 thief paths, each started at 60 different moments of the patrol: 360 runs per route.
- "Seen" means in view for at least 2 one-second frames before reaching the goods.
- **Fairness:** the map, thief paths and settings were committed before the blind-spot route existed.
  I design my route from the map of the fixed route, without looking at the thief paths.

### Assumptions

- The map, wall heights and dark areas are invented for this warehouse.
- In the dark the camera is useful at half the distance. This number is a guess, not a measurement.
- The thief does not watch the drone or change his path.

### Failures and changes

- A test found a thief path that went through a container. The path was corrected before the freeze.

### Round 1 result (real numbers, not edited)

| Route | Thief seen | One loop |
|---|---|---|
| Fixed | 232 of 360 runs (64%) | 53 s |
| My blind-spot route v1 | 200 of 360 runs (56%) | 75 s |

**My route did worse.** Per scenario:

| Thief path | Fixed | Mine | Change |
|---|---|---|---|
| Along the dark east side | 16 | 36 | **+20** |
| Hiding between containers | 60 | 60 | 0 |
| Past the guard zone | 39 | 36 | -3 |
| Down the west wall | 45 | 36 | -9 |
| Over the back fence | 32 | 20 | -12 |
| From the front, behind the trailer | 40 | 12 | **-28** |

**Why.** I aimed at the blind spots I could see on the map, and the east side improved a lot.
But two things cost more than that gain:

1. **Longer loop.** 75 s against 53 s, so the drone comes back to each spot less often. A thief
   needs about 30 s to cross the site, so a slower loop gives him more room everywhere.
2. **New blind spots.** Covering the east side left the back fence and the main gate uncovered.
   The map of my route shows both as striped.

So coverage and revisit speed pull against each other. Adding a point helps one area and
weakens every other area a little. That trade-off is the real finding of this experiment.

### Fairness problem, found after the route was designed

My point descriptions used the names of two thief paths ("along the dark east side",
"hiding between containers"). Those names were visible in the terminal command that created
`scenarios.json`, so I had partly seen the answers before designing the route. The map alone
does not name the paths.

This matters because a route designed against known paths can score well on those paths and
badly on new ones. The numbers above are still the real output, and the scenarios were frozen
in Git before the route existed, but the round is not a clean blind test.

### Round 2 result

I rebuilt the route from what round 1 taught me: keep the loop short, and sit on the
approaches to the goods instead of trying to cover the whole site.

| Route | Thief seen | One loop | Site never seen |
|---|---|---|---|
| Fixed | 232 of 360 (64%) | 53 s | 46% |
| Mine v1 | 200 of 360 (56%) | 75 s | 50% |
| **Mine v2** | **347 of 360 (96%)** | **48 s** | **63%** |

| Thief path | Fixed | v1 | v2 |
|---|---|---|---|
| Over the back fence into the yard | 32 | 20 | 54 |
| Along the dark east side | 16 | 36 | 60 |
| Down the west wall of the warehouse | 45 | 36 | 60 |
| Past the guard zone | 39 | 36 | 60 |
| From the front, behind the trailer | 40 | 12 | 53 |
| Hiding between containers | 60 | 60 | 60 |

**The main finding.** v2 sees *less* of the site than either other route (63% never seen against
the fixed route's 46%), and still catches far more thieves. Covering ground is the wrong goal.
Every thief has to reach the goods, so the route that watches the goods and the few corridors
leading to them beats the route that spreads itself thin. A shorter loop also means the drone
returns before a thief can cross.

### Two reasons not to trust 96%

1. **The route was tuned on the same six paths it is scored on.** I designed v2 after seeing
   which paths v1 missed, so a high score here is partly expected. The honest test is new paths
   that neither route was built against.
2. **My "seen" rule rewards sitting on the goods.** Every thief path ends at the goods, and a
   sighting counts even in the last second. v2 has points on both goods, so it catches thieves
   as they arrive, which in real life may be too late for a guard to stop the theft. A fairer
   rule would require the sighting to happen some seconds before the thief reaches the goods.

### Round 3: the honest test

I fixed both problems from round 2 and ran everything again.

- **Held-out paths.** `make_holdout.py` builds 12 new thief paths from the site map alone. It
  starts at 12 points spread around the fence and walks the cheapest way to the nearest goods,
  preferring dark ground. It never reads `routes.json`, so no route can be favoured. 720 runs.
- **Reaction time.** A sighting now only counts if it happens at least 15 seconds before the
  thief reaches the goods, so a guard has time to act.

| Route | Loop | Designed paths | Designed, 15 s | Held-out paths | **Held-out, 15 s** |
|---|---|---|---|---|---|
| Fixed | 53 s | 64% | 42% | 53% | **27%** |
| Mine v1 | 75 s | 56% | 46% | 37% | 19% |
| Mine v2 | 48 s | **96%** | 64% | **70%** | 22% |

**What survived.** On new paths, v2 still detects far more than the fixed route (70% against
53%). The blind-spot idea itself was real: watching the corridors into the goods does beat
spreading the patrol over the whole site.

**What did not.** The 96% was inflated. Two thirds of it came from tuning v2 against the same
six paths it was scored on, and from a scoring rule that rewarded hovering over the goods. Under
the honest test v2 drops to 22%, **below the fixed route's 27%**.

**Why v2 loses once reaction time matters.** v2 sits on the goods, so it catches thieves as they
arrive. The fixed route wanders more widely, so the sightings it does get happen earlier, far
from the goods. Those are the ones a guard can still act on.

**Conclusion.** Neither route is simply better; they do different jobs.

| Goal | Better route |
|---|---|
| Know that someone broke in | My v2 (70% against 53% on new paths) |
| Catch them with time to send a guard | The fixed route (27% against 22%) |

A real patrol probably needs both: a tight loop over the goods, plus a wide sweep of the fence,
either alternating or flown by two drones. I ran out of time to test that, and it is the first
thing I would try next.

**All three routes are weak under the honest test** (19-27%). One drone on a 48-second loop
cannot cover a 100 x 80 m site. That is a finding too, and it is an argument for more drones,
fixed cameras on the fence, or both.

## Stage 4: the vision step done by Gemini

`KeywordVision` was never AI. It matched words in a list. `GeminiVision` replaces it
behind the same `analyse()` method, so the pipeline, the rules and the dashboard did
not change at all. That is the point of having kept them apart.

    python -m drone_agent models              # what my key can actually use
    python -m drone_agent run --vision gemini

### Decisions

- **The key lives in `.env` only.** `.env` is in `.gitignore`. Nothing reads a key from
  code, and `api_key()` raises a message telling you what to do when it is missing.
- **Pydantic decides, not the model.** I send a JSON schema with the request, but I still
  validate the answer with `FrameAnalysis.model_validate_json`. A model can return
  well-formed JSON that is still the wrong shape, or plain prose. Both are refused.
- **The schema is written out flat**, not generated from the pydantic model. A generated
  one contains `$ref`, which is not accepted everywhere, and a flat one is readable.
- **Retries only where retrying helps.** 429 and 5xx are retried four times with the wait
  doubling: 2, 4, 8 seconds. A 400 or 404 is raised at once, because asking the same bad
  question again only burns the free quota.
- **One bad frame never stops the patrol.** `process()` already caught errors per frame and
  stored the reason. Gemini failures land there, so the dashboard shows them as
  "frames not checked" rather than silently losing them.
- **`google-genai` was kept out of `requirements.txt` at first**, on the idea that the
  deployed dashboard only reads saved results and never calls Gemini. That stopped being
  true once the Ask tab shipped in Stage 5 (it calls Gemini live, with the visitor's own
  question) -- Streamlit Cloud only installs `requirements.txt`, so the Ask tab failed on
  the live app with `cannot import name 'genai'` until the package moved into the one file
  Streamlit actually reads. Caught by testing the deployed Ask tab after adding the key to
  Streamlit secrets, not by the test suite -- the tests import the package directly, so a
  missing-from-requirements.txt problem is invisible to them.

### Weaknesses

- The model name is a guess until `python -m drone_agent models` confirms it. The docs
  pages I read did not list a stable id I could rely on, so it is a setting, not a constant.
- The frames are still text, not images. Gemini is reading a written description of what
  the drone saw. Sending real frames is the same method with an image part added.
- 14 tests cover this with a fake client, so they cost nothing and need no key. That means
  they prove the plumbing, the validation and the retries, **not** that the model is accurate.
  Measuring accuracy needs a labelled set of frames, which is Experiment B.

## Stage 5: questions and a one-sentence summary

    python -m drone_agent ask "what objects were in the video?"
    python -m drone_agent summary

Plus an **Ask** tab in the dashboard.

### The rule, and how it is enforced

The agent may only use what it read out of SQLite. Two things enforce that, and the
second is the one that matters:

1. The prompt says: answer only from these lines, cite frames, otherwise say you don't know.
2. **After the answer comes back, every frame number in it is checked against the frames
   that were actually sent.** If the model cites a frame it was never shown, the answer is
   thrown away and becomes "I don't know".

A prompt is a request. The check is what makes it true. The test
`test_an_answer_that_cites_a_frame_it_was_never_shown_is_thrown_away` is the one I would
point at in an interview: a confident, fluent, completely invented answer is dropped.

### Other decisions

- **A question with no matching frames never reaches the model.** If nothing in the index
  can answer it, the answer is "I don't know" and no call is made. Deterministic, and free.
- **Retrieval before the call.** If the question names a zone or an object, only those
  frames are sent. With 24 frames this barely matters; it is what keeps the cost flat when
  the patrol is four hours long.
- **The summary is saved into the index**, in a small `notes` table. The deployed app shows
  it without needing a key, which is the same trick as the saved results.
- **The dashboard reads the key from host secrets first, then .env.** With no key the Ask
  tab says so plainly instead of erroring. The deployed demo is honest about what it cannot do.

### Weaknesses

- The grounding check catches invented *frame numbers*. It does not catch a wrong claim
  about a frame that was really sent. That needs a labelled set to measure, which is
  Experiment B.
- "I don't know" is also what you get when retrieval misses. A question worded oddly can
  be refused even though the record does answer it. I prefer that failure to a made-up answer.
- 20 tests cover this with a fake client, so they prove the grounding and the plumbing,
  not the model's judgement.

## Experiment B: does context memory change the alerts?

    python -m experiments.experiment_b

Six scenarios. Each is run twice through the same pipeline: **no memory** (every frame
judged on its own) and **memory** (the agent reads the index first, as it normally runs).

**The vision step is identical in both runs** — the keyword matcher, which is deterministic
and free. That is deliberate. This experiment measures what memory does to the alerts, not
how accurate the model is. Changing two things at once would tell me nothing about either.

Ground truth is in `scenarios_b.json`. Each scenario says in words whether an intruder is
present and which frames a supervisor should be told about, with the reason written down.

### Round 1: memory made no difference at all

| | no memory | memory |
|---|---|---|
| Correct | 5 | 5 |
| Missed | 3 | 3 |
| False alerts | 0 | 0 |

Identical. My first reaction was that memory does nothing. My second was to look at which
rules actually fired, and the answer was only `RESTRICTED_ZONE` and `RESTRICTED_HOURS` —
both pure place-and-time rules that do not need memory at all.

**So the experiment was not testing its own question.** None of my four scenarios made a
person come back, or wait. I had written an experiment that could not have detected the
thing it was built to measure.

### Round 2: two scenarios that actually exercise memory

I added "Someone keeps coming back to the goods" and "Waiting at the gate at night".

| | no memory | memory |
|---|---|---|
| Correct | 5 | **6** |
| Missed | 5 | **4** |
| False alerts | 0 | 0 |

| Scenario | no memory | memory |
|---|---|---|
| Thief in the shadows | 5 correct | 5 correct |
| Thief walking beside a guard | 3 missed | 3 missed |
| Animal at night | quiet | quiet |
| Normal daytime delivery | quiet | quiet |
| Someone keeps coming back to the goods | **missed** | **caught** (REPEATED_MOVEMENT) |
| Waiting at the gate at night | missed | **still missed** |

**What memory buys.** Exactly one thing here, and it is the right thing: a man who visits
the goods three times in four minutes. No single frame of that is suspicious. Only the
pattern is, and without memory the pattern does not exist.

**What memory costs.** Nothing measurable. Zero false alerts either way, including on the
two scenarios written to provoke them — the night-time dog and the repeat delivery truck.
That was the risk I was watching for, and it did not appear.

### The finding I did not expect

The loitering scenario stayed missed **even with memory on**. That is not the scenario
being wrong. It is a real flaw in my code, and I only found it because the experiment
failed in a way I could not explain away.

`seconds_in_view` treats any gap longer than `NEW_VISIT_GAP_SECONDS` (30 s) as the end of
a visit. So if frames arrive more than 30 seconds apart, the clock restarts on every frame
and can never reach the 60 second loitering threshold. I measured where the line is:

| Frames every | Loitering alert |
|---|---|
| 10 s, 20 s, 29 s, 30 s | fires |
| 31 s, 40 s, 50 s | **never fires** |

It is exactly the 30 second visit gap, nothing else.

**Now connect that to Experiment A.** The patrol loops take 48 to 75 seconds. A drone
passing the gate once per loop sees that spot roughly once a minute — which is past the
cliff. **As the code stands, a patrolling drone can never raise a loitering alert.** The
rule only works for a camera that stares at one place.

Two experiments that were about different things turned out to describe the same problem:
a rule tuned for a fixed camera does not survive on a moving one.

I left the bug in and wrote tests that pin the behaviour down
(`test_loitering_can_never_fire_when_frames_are_further_apart_than_the_visit_gap`), rather
than quietly changing a constant the night before submission. The fix is to measure "how
long has this person been here" from first sighting in the window instead of from an
unbroken run of frames, and the right threshold depends on the patrol loop — which is a
design decision, not a one-line change.

### Weaknesses

- **I wrote the scenarios and the labels.** They come from the stories, not from running
  the code, and each label has its reason written down — but it is still my judgement on
  both sides. Real footage labelled by someone else would be worth far more.
- **Six scenarios is a small number.** The counts are raw, not percentages, for that reason.
- **This says nothing about model accuracy**, by design. The vision step was held constant.

