# Drone Security Analyst Agent

**Krish Tiwari** · December 2026

> **This is a draft. Read every line and change anything that does not sound like you.**
> The interview will be about this document, so it has to be yours. Where I was unsure
> about a fact, I wrote what is actually true rather than what sounds good.
> Delete this box before you submit.

---

## 1. The problem I chose to solve

A warehouse owner does not lose sleep over whether a camera can label a truck. He loses
sleep over theft.

And a thief is not a random person wandering into frame. A thief is someone **actively
trying not to be seen**. He comes at night. He stays behind the containers. He walks in
while the guard is at the other end of the yard. Any system built for this has to assume
the other side is thinking.

So I did not build an object labeller. I built something that answers a harder question:

> **Did something happen here that a human needs to look at right now?**

### Value to the property owner

| What he gets | Why it matters to him |
|---|---|
| An alert only when something is actually worth his guard's attention | A feed nobody watches protects nothing |
| A searchable record of every frame, with times and zones | After an incident he can prove what happened and when |
| A recommendation attached to each alert | His guard knows what to *do*, not just what was seen |

### Three key requirements I set

1. **Missing a thief is worse than a false alarm — but barely.** If the system cries wolf,
   guards stop reading it within a week, and then it protects nothing. So alerts are
   ranked, merged, and every one carries a reason.
2. **A human confirms before anyone is called.** No siren, no phone call, no police,
   automatically. Ever.
3. **The agent must say when it is unsure.** A system that sounds confident while being
   wrong is more dangerous than one that admits doubt.

---

## 2. What it does today

- Reads drone telemetry and frames, matching each frame to the drone's zone within 2 seconds.
- Sends each frame to **Gemini** for analysis, and validates the answer against a strict
  schema before trusting it.
- Keeps **context across the whole patrol** — it knows a person was in this zone earlier,
  and that a blue truck is on its second visit today.
- Applies **seven rules** to raise alerts at two levels.
- Writes **every frame** into a SQLite index, searchable by time, object and zone.
- Shows all of it in a dashboard: patrol replay, live log, site map, timeline, alerts
  with Confirm/Dismiss, and search.

### The site

Five zones: **main gate, loading bay, guard zone, restricted storage yard, back fence.**

### The rules

| Level | Rule | What it means |
|---|---|---|
| HIGH | Restricted zone | Anyone at all in the storage yard |
| HIGH | Restricted hours | Anyone in the loading bay or at the back fence between 22:00 and 06:00 |
| HIGH | Fire | Fire or smoke anywhere |
| MEDIUM | Too many people | More than expected — 2 by day, 1 at the gate at night |
| MEDIUM | Loitering | Someone at the gate for over 60 seconds, during restricted hours |
| MEDIUM | Suspicious activity | Crouching, climbing or hiding |
| MEDIUM | Repeated movement | 3 or more visits near the goods within 5 minutes |

The first two rules are about *place and time*, and they are deliberately narrow. Being in
the loading bay at 2 p.m. is work. Being there at 2 a.m. is not. The storage yard is the
one place where the hour does not matter at all.

Three things stop alert spam. Alerts of the same kind within **60 seconds** are merged
into one, unless the number of people has grown. Suspicious activity is suppressed when a
restricted-zone or restricted-hours alert already covers the same person — the guard does
not need two alerts about one intruder. And anything below **0.6 confidence** is flagged
*take a second look* rather than raised as fact.

---

## 3. Architecture

![Architecture](experiments/results/architecture.png)

One frame travels: **frame + telemetry → vision → validation → rules → index → alert →
human.**

The design decision I care about most is that **only one box is AI.** The vision step
decides *what is in the frame*. Everything after it — the rules, the levels, the merging,
the recommendations — is plain Python that anyone can read and argue with.

That matters for three reasons:

- **I can explain every alert.** If the system raises HIGH, I can point at the exact line
  of code and the exact frame that caused it. An end-to-end model cannot do that.
- **It is testable.** 78 tests run in 12 seconds with no API key and no cost.
- **It is cheap.** The expensive part runs once per frame. The rest is microseconds.

### How it keeps context

The index *is* the memory. Before saving a frame, the agent reads the past from SQLite:
when people were last seen in this zone, and when this colour and type of vehicle was
last seen. Visits are separated by gaps — 30 seconds for people, 10 minutes for vehicles
— so a truck parked for an hour is one visit, not 3,600.

This is why the agent can say *"visit 2 today"* rather than *"a truck"*.

### Saying when it is unsure

The agent never claims two sightings are the same object. It has no number plates and no
face matching. So the log says exactly this:

> Blue truck (parked) spotted at main gate, 17:00. A blue truck was also seen earlier:
> **visit 2 today (same colour and type, not confirmed as the same vehicle).**

I would rather the guard know the limit of what the system knows.

---

## 4. Tool choices

| Tool | Why |
|---|---|
| **Python** | What I know, and what the whole AI ecosystem speaks |
| **Gemini** | Free tier that fits a student project, and a documented JSON-schema response format |
| **pydantic** | The model proposes, pydantic decides. Every answer is validated before it is trusted |
| **SQLite** | Zero setup, one file, real SQL. The whole index ships with the repo so the deployed app works with no database server |
| **Streamlit** | A usable dashboard in Python, deployable free, no front-end work |
| **pytest** | 78 tests, all offline |
| **matplotlib** | The experiment figures |

**What I deliberately did not use:** an end-to-end model that both watches and decides.
It would have been faster to build and impossible to explain, test or defend.

---

## 5. Assumptions

I am stating these because they are the parts a real deployment would have to replace.

- **The site map is invented.** 100 × 80 metres, with the zone boxes, wall heights and
  dark areas that I made up for a plausible warehouse.
- **Expected staff:** at most 2 people on site, 1 at the main gate at night. A real site
  would read this from a roster, not a constant.
- **Restricted hours are 22:00–06:00**, the same every day.
- **The camera is useful at half its range in the dark.** This is a guess, not a measurement.
- **The thief does not watch the drone.** He walks his path regardless. A real thief would
  adapt, which makes every number in Experiment A optimistic.
- **Frames are text descriptions, not images.** The assignment allows this. Gemini reads a
  written description of what the drone saw.

---

## 6. Testing

**78 tests, all offline, no API key, no cost.** They run in about 12 seconds.

| What is tested | Examples |
|---|---|
| Inputs | A malformed telemetry row names the line it failed on |
| Rules | Each of the seven rules fires when it should, and not when it should not |
| Context | Visit counting across gaps; repeat visits inside the window |
| Alert merging | Two alerts within 60 s become one; more people breaks the merge |
| The index | Search by time, object and zone returns the right frames |
| The Gemini step | Valid answer parses; malformed JSON is refused; wrong schema is refused |
| Rate limits | 429 retries with the wait doubling; 400 does not retry |
| Dashboard | It loads, the Confirm button works, the demo data matches the code |
| Experiment | Thief paths never walk through a wall; routes stay on site |

### Emergencies and dynamic inputs

- **A frame the vision step cannot read** is stored with the reason and shown as
  *frames not checked*. The patrol continues. I did not want a system that silently skips.
- **A rate limit** backs off and retries four times — 2, 4, 8 seconds. A 400 is raised at
  once, because repeating a bad request only burns the quota.
- **Telemetry missing for a frame** is recorded as *zone unknown* rather than guessed.
- **Fire** is a HIGH alert on its own path, separate from the theft logic.

### The honest gap

The sample frames and the expected alerts were written by me, together. So these tests
prove the **plumbing** is correct — they do **not** measure how accurate the model is.
Measuring that needs frames labelled by someone other than me. Experiment B, in section 8,
measures the next best thing: what the agent's *memory* is worth, with the vision step held
constant.

---

## 7. Experiment A: does the patrol route matter?

This is the part of the project I am most proud of, and it is also where I proved myself
wrong twice.

### The question

Every security demo assumes the drone flies a fixed loop. I wanted to know whether the
**route itself** changes how often a thief is seen. I make horror games, so I am used to
designing a level and then attacking it as the player. I did the same here.

### Method

A 2D simulation of the site in Python. It models walls, container rows, dark areas and a
camera that sees less in the dark. Both routes fly at the same speed and altitude.

- 6 thief paths, each started at **60 different moments** of the patrol = **360 runs** per route.
- "Seen" = in camera view for at least 2 one-second frames before reaching the goods.
- **The thief paths were committed to Git before I designed my route.** The Git history
  proves it. Without that, the comparison would be worthless.

### Round 1: my route lost

| Route | Thief seen | Loop time |
|---|---|---|
| Fixed | 232 / 360 (64%) | 53 s |
| Mine v1 | 200 / 360 (56%) | 75 s |

I had chased the blind spots I could see on the map. The east side improved a lot — but my
loop got 22 seconds longer, so the drone returned to everywhere else more slowly, and
covering the east side left the back fence and the gate uncovered.

**The finding: coverage and revisit speed pull against each other.** Every point you add
helps one place and weakens every other place a little.

### Round 2: my route won, hard

I rebuilt it on that lesson — short loop, sit on the corridors into the goods.

| Route | Thief seen | Loop | Site never seen |
|---|---|---|---|
| Fixed | 64% | 53 s | 46% |
| **Mine v2** | **96%** | **48 s** | **63%** |

Look at the last column. **My route sees less of the site and catches far more thieves.**
Covering ground is the wrong goal. Every thief has to reach the goods, so watching the
goods and the few corridors into them beats spreading a patrol thin.

### Round 3: I did not believe my own 96%

Two things were wrong with my test, and both of them flattered me.

1. **I had tuned the route on the same six paths I was scoring it on.** I designed v2
   *after* seeing which paths v1 missed. A high score there is close to meaningless.
2. **My scoring rule rewarded hovering over the goods.** Every thief path ends at the
   goods, and a sighting counted even in the final second — when it is far too late for a
   guard to do anything. My route had points sitting on both goods. It was gaming my own metric.

So I fixed both:

- **Held-out paths.** A script generates 12 new thief paths from the site map alone — it
  starts at 12 points around the fence and walks the cheapest route to the nearest goods,
  preferring darkness. It never reads the route file, so it cannot favour anyone. 720 runs.
- **Reaction time.** A sighting now only counts if it happens **15 seconds before** the
  thief reaches the goods, so a guard actually has time to respond.

![Experiment A results](experiments/results/experiment_a.png)

| Route | Loop | Designed | Designed +15 s | Held-out | **Held-out +15 s** |
|---|---|---|---|---|---|
| Fixed | 53 s | 64% | 42% | 53% | **27%** |
| Mine v1 | 75 s | 56% | 46% | 37% | 19% |
| Mine v2 | 48 s | 96% | 64% | 70% | **22%** |

**My 96% became 22%, and the fixed route beat it.**

### What actually survived

My route still **detects** far more intruders on paths it has never seen — 70% against
53%. The blind-spot idea was real.

But it catches them **late**, at the goods. The fixed route wanders wider, so the thief it
does catch, it catches early — far from the goods, while there is still time to send
someone.

| Goal | Better route |
|---|---|
| Know that someone broke in | Mine (70% vs 53%) |
| Catch them with time to react | The fixed route (27% vs 22%) |

They are not better and worse. **They are doing two different jobs.** A real site probably
needs both: a tight loop over the goods, plus a wide sweep of the fence — alternating, or
flown by two drones. That is the first thing I would test next.

### The uncomfortable result

All three routes do badly once measured honestly: **19% to 27%.** One drone on a
48-second loop cannot cover 100 × 80 metres. That is a real finding, not a failure, and it
is a concrete argument for more drones, fixed cameras on the fence, or both.

### One thing I got wrong, and am reporting anyway

When I designed route v1, two of my waypoint notes used the **names of thief paths** —
those names had been visible in a terminal command earlier, so part of the answer was in
front of me. Round 1 was therefore not a clean blind test. It is recorded in my notes.
Round 3's held-out paths are the proper fix, and they are the numbers I would stand behind.

---

## 8. Experiment B: does context memory change the alerts?

Experiment A asked where the drone should fly. Experiment B asks what it should remember.

### Method

Six scenarios, each run twice through the same pipeline: **no memory** (every frame judged
on its own) and **memory** (the agent reads the index first, as it normally runs).

**The vision step is identical in both runs.** This measures what memory does to the
alerts, not how accurate the model is. Changing two things at once would tell me nothing
about either.

Ground truth is a file. Each scenario states in words whether an intruder is present and
which frames a supervisor should be told about, with the reason written down.

### Round 1: no difference whatsoever

| | no memory | memory |
|---|---|---|
| Correct | 5 | 5 |
| Missed | 3 | 3 |
| False alerts | 0 | 0 |

Identical. But when I looked at which rules had fired, they were only the place-and-time
rules — the ones that never needed memory in the first place. **None of my four scenarios
made a person come back, or wait.** I had built an experiment that could not detect the
thing it existed to measure. Same mistake as Experiment A round 2, in a different costume.

### Round 2: with scenarios that actually test it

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
| Someone keeps coming back to the goods | missed | **caught** |
| Waiting at the gate at night | missed | still missed |

**What memory buys:** a man who visits the goods three times in four minutes. No single
frame of that is suspicious. Only the pattern is, and without memory the pattern does not
exist.

**What memory costs:** nothing I could measure. Zero false alerts either way, including on
the two scenarios written to provoke them — a dog at the fence at night, and a delivery
truck making a second run. That was the risk I was watching for and it did not appear.

### The finding I did not go looking for

The loitering scenario stayed missed **even with memory on**, and I could not explain it
away. So I dug.

`seconds_in_view` treats any gap longer than 30 seconds as the end of a visit. If frames
arrive more than 30 seconds apart, the clock restarts every frame and never reaches the
60 second loitering threshold. I measured exactly where it breaks:

| Frames every | Loitering alert |
|---|---|
| 10 s, 20 s, 29 s, 30 s | fires |
| 31 s, 40 s, 50 s | **never fires** |

**Now put that next to Experiment A.** Those patrol loops take 48 to 75 seconds. A drone
passing the gate once per loop is well past the cliff. **As the code stands, a patrolling
drone can never raise a loitering alert.** That rule only works for a camera that stares
at one spot.

Two experiments about completely different questions turned out to describe one problem:
**a rule written for a fixed camera does not survive on a moving one.**

I left the bug in place and wrote tests that pin the behaviour down, rather than quietly
changing a constant the night before submission. The real fix is to measure how long a
person has been present from their first sighting in the window, not from an unbroken run
of frames — and the right threshold depends on the patrol loop. That is a design decision,
not a one-line change.

### Weaknesses

- I wrote the scenarios and the labels. They come from the stories rather than from running
  the code, and every label has its reason recorded, but it is still my judgement on both
  sides. Footage labelled by someone else would be worth far more.
- Six scenarios is small, which is why these are raw counts and not percentages.
- This says nothing about model accuracy, by design.

---

## 9. How this scales

The prototype runs 24 frames. Here is what happens at 24,000, and what breaks first.

**The shape is already right.** Every frame is a row, not a conversation. The agent never
re-reads the whole history — it asks SQLite two narrow, indexed questions ("people in this
zone before this time", "this vehicle before this time"). That cost stays flat as the
video gets longer. A chat-style agent that keeps the whole patrol in its context window
would get slower and more expensive every minute. This one does not.

**What breaks first is the vision step** — it is the only part that costs money and has a
rate limit. Three levers, in the order I would pull them:

1. **Don't analyse every frame.** At 1 fps, most frames are identical. Skip frames where
   telemetry says the drone has barely moved, and the bill drops by most of itself.
2. **Batch.** Group frames into one request instead of one call per frame.
3. **Two-stage.** A cheap local detector decides whether anything moved; only then pay for
   the good model.

**The rest scales by boring, known means.** The rules are stateless pure functions — put
them behind a queue and run as many workers as you like. SQLite becomes Postgres when more
than one drone writes at once; the queries do not change. The dashboard already reads a
saved result file, so the screen never waits on the pipeline.

**Multiple drones** need one change I have not made: object identity across cameras. Today
the agent correctly refuses to claim two sightings are the same vehicle. With several
drones that refusal gets expensive, and I would need re-identification — which is a real
model, not a rule.

---

## 10. Where I used AI, specifically

I used Claude (via Claude Code) heavily, and I want to be exact about the split, because
"AI wrote it" and "AI designed it" are very different claims.

**AI wrote:** almost all of the Python — the simulator, the index, the dashboard, the
Gemini client, the tests, and the figures.

**I decided:**

- The whole framing: that the threat is a thief who is actively hiding, not a labelling problem.
- Which alerts exist, their levels, and that a human must confirm before anyone is called.
- The patrol routes. Both of them. Including the one that lost.
- That Experiment A was worth doing at all.

**The most useful thing I did with AI** was not asking it to write code. It was arguing
with my own results. I had a 96% that looked great, and the honest move — building a
harder test that broke my own number — is the part of this project I would defend hardest
in an interview.

**Where I had to override it:** the default Gemini model name in the docs could not be
confirmed, so rather than hardcode a guess I made the model a setting and added a
`models` command to list what a key can actually use.

---

## 11. Honest limits

Everything here is true of the submitted version.

- **The simulation is 2D.** It answers "could the camera see him", not "would the model
  recognise him". Those are different questions and I only measured the first.
- **The vision step reads text, not images.** Adding images is the same method with an
  image part in the request, but I have not done it.
- **The accuracy of the model is not measured.** My tests prove the plumbing, and
  Experiment B holds the vision step constant on purpose. Nothing here tells you how often
  Gemini is right about a frame.
- **I wrote both the scenarios and their labels** in Experiment B. Independent labelling
  would be worth more than anything I can produce alone.
- **The loitering rule cannot fire on a real patrol** (section 8). I found it, measured it,
  wrote tests for it, and left it in rather than changing a threshold without evidence.
- **A thief walking normally beside a guard inside the guard zone raises nothing.** That is
  a real hole.
- **A gate guard standing still triggers loitering.** A real deployment needs a staff
  whitelist.
- **Night-time staff counts are my assumption, not a site policy.**

---

## 12. What I would do next

1. **Fix loitering properly** — measure presence from the first sighting in the window,
   and set the threshold from the patrol loop time rather than from a guess.
2. **Get frames labelled by someone else**, so model accuracy can finally be measured
   instead of assumed.
3. **Test the combined route** — a tight loop over the goods plus a wide fence sweep.
   Experiment A says this should beat both routes I tested.
4. **Send real images** to the vision step instead of text.
5. **A staff whitelist**, so a guard doing his job stops generating medium alerts.
6. **Simulated thermal view** for night frames.

---

## 13. What I learned

Two tools I had not used before: **pydantic** for validating what a model gives back, and
**Streamlit** for building a usable dashboard without touching front-end code. Both are
now things I would reach for again.

But the real lesson was not a tool.

It happened twice. In Experiment A I got a 96% and was ready to put it in this report.
In Experiment B I got a result showing memory did nothing, and nearly wrote that down too
— until I checked which rules had fired and realised my scenarios could not have detected
memory working at all. Both times the number was fine and the test was broken.

Take the first one. I looked at *why* it was 96%
and found that I had tuned the route to the test, and written a scoring rule that rewarded
the wrong behaviour. Fixing both honestly dropped my number to 22% — below the baseline I
was trying to beat.

**Getting a good number is easy. Working out why you should not believe your own good
number is the actual job.** That is what I will take from this project.
