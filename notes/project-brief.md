# My brief, before any code

Written before I opened the editor. This is what I gave the AI assistant to start
from, and what every later decision in this project traces back to.

## Who this is for, and what actually scares him

A property owner with guards on site. He does not lose sleep over whether a
camera can label a truck correctly. He loses sleep over **theft** — and a real
thief is not a random person who wanders into frame. A thief is someone
**actively trying not to be seen**: he hides on purpose, picks his moment, and
tries to fool whatever is watching.

So the system has to assume the other side is thinking.

## What should raise an alert

- Anyone in the **restricted zone**, at any hour.
- Anyone in a controlled zone **during restricted hours**.
- **More people than the expected guard count** (1-2 guards normally).
- **Repeated or suspicious movement near valuable goods** — someone circling
  back to the same spot again and again.
- **Fire**, as an extra safety alert, outside the theft logic.

## The rule I keep coming back to

**Missing a real thief is worse than a false alert.** But if the system cries
wolf too often, the guards stop reading it, and then it has failed anyway.
Every alert has to be worth a guard's attention.

## The zones

Main gate, loading bay, guard zone, restricted storage yard, back fence.

## How I decided to test it

I make horror games. The same instinct applies here: **design the patrol
route like a level, then attack it like the intruder would.** Don't just
check that the code runs — sit on the other side of the table and try to
beat it. That became Experiment A: a fixed patrol route against a blind-spot
route I designed myself, scored by how many of my own intruder paths the
drone actually catches.

## The non-negotiable

**A human confirms before anyone is called.** The system never phones anyone
by itself. It raises an alert, with a reason and a recommendation, and a
person decides.

## Stack, and how I planned to work

Python, OpenCV, SQLite, Gemini API, Streamlit, pytest. Build in stages, keep a
working version after each one, commit after each stage, write down prompts
and decisions as I go (that's `NOTES.md`), and report real experiment numbers
— never invent a result to make a chart look better.
