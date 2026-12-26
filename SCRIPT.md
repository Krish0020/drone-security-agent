# Video walkthrough script

Target: 6 to 7 minutes. Roughly 80% demo, 20% process.

**How to read this**
- Plain text = say it out loud.
- `[SCREEN]` = what to show while you say it. Don't read these.
- `(pause)` = stop for one second. Pauses are what make it sound real.
- Don't memorise it. Read it two or three times, then say it in your own words.
  A small stumble sounds human. A perfect read sounds like a robot.

---

## 1. Opening — 0:00 to 0:40

`[SCREEN] Your dashboard, already open.`

Hi, I'm Krish. This is my Drone Security Analyst Agent.

Let me start with the problem, because it shaped everything I built.

If you own a warehouse, the thing that actually costs you money is theft. And a
thief is not a random person walking around. A thief is someone who is trying
not to be seen. He waits for the dark. He stays behind the containers. He
walks in when the guard is on the other side of the yard.

(pause)

So I didn't build a system that just labels objects in a video. I built one
that answers a harder question: *did something happen here that a human needs
to look at right now?*

---

## 2. Before I wrote any code — 0:40 to 1:30

`[SCREEN] Your project brief, or your notes. Scroll slowly.`

Before I opened the editor, I wrote this.

`[SCREEN] Point at the brief with your cursor.`

I wrote down who this is for, what scares them most, and what an alert should
actually mean. I decided three things up front.

One. Missing a thief is worse than a false alarm. But too many false alarms
and the guard stops reading them. So every alert has to be worth reading.

Two. The system never calls anyone by itself. A human confirms first.

Three. I design the patrol like a level in a game, and then I attack it like
the intruder. I make horror games, so this is how I already think.

(pause)

That last one turned into the most interesting part of this project, and I'll
show it at the end.

---

## 3. The dashboard — 1:30 to 2:30

`[SCREEN] Top of the dashboard.`

Okay, here it is.

`[SCREEN] Point at the metrics row.`

At the top: how many frames the agent has looked at, how many alerts are still
open, how many need a second look, and how many frames failed.

That last number matters. If the vision step fails on a frame, I don't drop it
quietly. I store it with the reason. A security system that silently skips
frames is worse than one that says "I couldn't see this one".

`[SCREEN] Press play on the replay. Let it run a few frames.`

This is the patrol replaying. On the left, the frame the drone is looking at.
On the right, the agent's own words about it.

`[SCREEN] Stop on a frame where a vehicle repeats.`

Read this line. It doesn't just say "truck". It says a blue truck was also
seen earlier, visit two today, same colour and type — and then it says *not
confirmed as the same vehicle*.

(pause)

That honesty is deliberate. The agent does not have number plates. It can see
that two sightings look alike. It cannot prove they're the same truck. So it
tells the guard exactly that, instead of pretending.

---

## 4. Alerts and the human in the loop — 2:30 to 3:20

`[SCREEN] Alerts tab.`

Here are the alerts.

Each one has a level. High is someone in the restricted yard, anyone on site
during restricted hours, or fire. Medium is the softer signals — loitering,
crouching or climbing, more people than expected, or the same person coming
back again and again near the goods.

`[SCREEN] Point at a recommendation line.`

And every alert carries a recommendation. Not just "person detected" —
what the guard should actually do about it.

`[SCREEN] Hover over Confirm and Dismiss, but think before clicking.`

Then this. Confirm, or dismiss. Nothing happens automatically. No siren, no
phone call, no police. A human decides.

`[SCREEN] Click Confirm on one alert.`

I made that choice early and I'd defend it. An automated system that calls the
police on a cat at two in the morning gets switched off by the end of the week.

---

## 5. The index and search — 3:20 to 3:55

`[SCREEN] Search tab.`

Every frame goes into a SQLite index — the frame, the objects in it, the zone,
the time, and any alert.

`[SCREEN] Search for "truck". Then add a zone filter. Then a time range.`

So I can ask it things afterwards. Show me every truck. Narrow it to the
loading bay. Narrow it to this time window.

`[SCREEN] Point at the frame numbers in the results.`

And each answer comes back with frame numbers. If the agent tells me
something, I can go and look at the exact frame it got that from. If it
doesn't know, it says it doesn't know — it doesn't guess.

---

## 6. The experiment — 3:55 to 5:25

**This is the most important part of the video. Slow down here.**

`[SCREEN] The fixed route map.`

Now the part I'm most proud of, and it's also where I proved myself wrong.

I asked a simple question. Does the *patrol route* change how often a thief
gets seen? So I built a small 2D simulation of the site. Walls, containers,
dark corners, a camera that sees less in the dark.

`[SCREEN] Point at the striped areas.`

This is the standard route. These striped areas are the places it never sees.

(pause)

Then I froze six thief paths in Git — *before* I designed my own route — so I
couldn't cheat by tuning to the answers.

`[SCREEN] Your route v2 map.`

This is my route. I stopped trying to cover the whole site and put the drone
on the corridors leading to the goods.

`[SCREEN] The results chart.`

And it scored ninety-six percent, against sixty-four for the standard route.

(pause)

But I didn't trust that number. Two things were wrong with my own test.

One, I had designed the route after seeing which paths it was missing. So of
course it did well on those paths.

Two, my scoring rule counted a sighting even in the last second, when the
thief is already at the goods. My route sat right on top of the goods, so it
was gaming my own metric.

`[SCREEN] Point at the right half of the chart.`

So I fixed both. I generated twelve brand new thief paths from the map alone —
code wrote them, not me, so they can't favour any route. And I made a sighting
only count if it happens fifteen seconds before the thief reaches the goods,
so a guard actually has time to react.

My ninety-six percent fell to twenty-two.

(pause)

And the standard route beat it, at twenty-seven.

`[SCREEN] Stay on the chart.`

Here's what that actually means, and I think it's the real result.

My route *detects* more intruders — seventy percent against fifty-three on the
new paths. But it catches them late, right at the goods. The standard route
wanders wider, so the thief it does catch, it catches early — far from the
goods, while there's still time to send someone.

So they're not better and worse. They're doing two different jobs. Detection,
and reaction time. A real site probably needs both: a tight loop over the
goods, plus a wide sweep of the fence.

---

## 7. Honest limits and what's next — 5:25 to 6:05

`[SCREEN] Your notes file, or the dashboard again.`

A few things I want to be straight about.

All three routes do badly once I measure them honestly — between nineteen and
twenty-seven percent. One drone cannot cover a hundred by eighty metre site.
That's a finding, not a failure, and it's an argument for more drones or fixed
cameras on the fence.

The simulation is 2D. It tells me whether the camera *could* see the thief,
not whether the model would recognise him.

And the night-time guard counts are my assumption, not the site's real policy.

`[SCREEN] Scroll your test output, or the test file.`

For scale, the design is built around that. Every frame is a row, not a
conversation. The rules are plain Python, so they run in milliseconds and
anyone can read them. Only the vision step is the expensive part, and it's one
swappable component. The rest doesn't care whether there's one drone or fifty.

I have sixty-four tests covering the rules, the index and the dashboard.

---

## 8. Closing — 6:05 to 6:40

`[SCREEN] Dashboard, or your face if you're on camera.`

Last thing, on how I worked.

I used AI heavily to write this code. I'm not going to pretend otherwise. But
the decisions are mine — which alerts matter, why a human has to confirm, how
the patrol route should look, and, most of all, catching that my own ninety-six
percent was a lie and building the harder test that broke it.

(pause)

That was the thing I learned here. Getting a good number is easy. Figuring out
why you shouldn't believe your own good number is the actual work.

Thanks for watching.

---

## Before you hit record

- Close WhatsApp, email, and anything with notifications.
- Run the app once first so it's warm. A loading spinner on camera looks bad.
- Do one full practice run without recording. It'll be rough. That's normal.
- If you stumble, don't restart the whole video. Pause, breathe, say the line
  again. You can cut it later, or just leave it — it sounds human.
- Speak slower than feels natural. Everyone rushes on camera.
- Check your audio on the first thirty seconds before recording the whole thing.
  A video with no voice is an automatic reject.

## Things you must change if the facts change

- If you add the Gemini vision step before recording, add this after section 3:
  *"The detection step runs each frame through a vision model, and I validate
  what comes back against a strict schema. If the model returns something that
  doesn't fit, that frame is marked failed rather than trusted."*
- If you don't add it, say this instead, and say it plainly:
  *"Right now the detection step is a keyword matcher, not a vision model. I
  built it as one swappable component so the model drops into the same place."*
- Don't claim anything in this script that isn't true on the day you record.
