"""Experiment B: does context memory change which alerts the agent raises?

Each scenario is run twice through the same pipeline:

  no memory  - every frame judged on its own. The agent cannot know anyone was
               here before, so loitering and repeated movement can never fire.
  memory     - the agent reads the index first, the way it normally runs.

**The vision step is the same in both runs** (the keyword matcher, which is
deterministic and free). That is on purpose: this experiment measures the effect
of memory on the alerts, not how accurate the model is. Changing two things at
once would tell us nothing about either.

Ground truth lives in scenarios_b.json. Each scenario says, in words, whether an
intruder is present and which frames a supervisor would want to be told about.

python -m experiments.experiment_b
"""
import json
from datetime import datetime

from drone_agent.config import ZONE_BOXES
from drone_agent.index import Index
from drone_agent.models import Telemetry, TextFrame
from drone_agent.pipeline import process
from drone_agent.vision import KeywordVision

from .patrol_sim import HERE

MODES = {"no memory": False, "memory": True}


def zone_centre(zone: str) -> tuple[float, float]:
    x1, y1, x2, y2 = ZONE_BOXES[zone]
    return (x1 + x2) / 2, (y1 + y2) / 2


def build(scenario: dict) -> tuple[list[TextFrame], list[Telemetry]]:
    frames, telemetry = [], []
    for f in scenario["frames"]:
        moment = datetime.fromisoformat(f["time"])
        x, y = zone_centre(f["zone"])
        frames.append(TextFrame(frame_id=f["frame_id"], time=moment, text=f["text"]))
        telemetry.append(Telemetry(time=moment, zone=f["zone"], x=x, y=y,
                                   altitude=15, battery=90))
    return frames, telemetry


def alerted_frames(index: Index) -> set[int]:
    """Frame numbers covered by any alert. Alerts merge, so an alert spans a range."""
    covered = set()
    for a in index.alerts():
        covered |= set(range(a["first_frame"], a["last_frame"] + 1))
    return covered


def score(scenario: dict, remember: bool) -> dict:
    frames, telemetry = build(scenario)
    index = Index(":memory:")
    process(frames, telemetry, KeywordVision(), index, remember=remember)
    raised = alerted_frames(index)
    rules = sorted({a["rule"] for a in index.alerts()})
    index.close()

    expected = set(scenario["expect_alert"])
    everything = {f.frame_id for f in frames}
    return {
        "correct": len(expected & raised),
        "missed": len(expected - raised),
        "false": len(raised - expected),
        "quiet_and_right": len((everything - expected) - raised),
        "rules": rules,
    }


def main() -> None:
    scenarios = json.loads((HERE / "scenarios_b.json").read_text(encoding="utf-8"))
    results, totals = {}, {m: {"correct": 0, "missed": 0, "false": 0} for m in MODES}

    for scenario in scenarios:
        results[scenario["name"]] = {}
        for mode, remember in MODES.items():
            counts = score(scenario, remember)
            results[scenario["name"]][mode] = counts
            for key in totals[mode]:
                totals[mode][key] += counts[key]

    print(f"{'scenario':<32}{'no memory':>26}{'memory':>26}")
    print(f"{'':<32}{'correct missed false':>26}{'correct missed false':>26}")
    for name, modes in results.items():
        line = f"{name:<32}"
        for mode in MODES:
            c = modes[mode]
            line += f"{c['correct']:>10}{c['missed']:>7}{c['false']:>9}"
        print(line)
    line = f"{'TOTAL':<32}"
    for mode in MODES:
        t = totals[mode]
        line += f"{t['correct']:>10}{t['missed']:>7}{t['false']:>9}"
    print(line)

    print("\nRules that fired:")
    for name, modes in results.items():
        for mode in MODES:
            fired = ", ".join(modes[mode]["rules"]) or "none"
            print(f"  {name:<32} {mode:<10} {fired}")

    path = HERE / "results" / "experiment_b.json"
    path.write_text(json.dumps({"per_scenario": results, "totals": totals}, indent=2) + "\n",
                    encoding="utf-8")
    print(f"\nSaved {path.name}")


if __name__ == "__main__":
    main()
