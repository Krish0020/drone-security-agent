"""Command line.

python -m drone_agent run
python -m drone_agent save-demo
python -m drone_agent search --object truck --zone loading_bay --from 10:00 --to 12:00
"""
import argparse
import shutil
from pathlib import Path

from .config import ZONES
from .index import Index
from .inputs import load_telemetry, load_text_frames
from .pipeline import process
from .rules import recommend
from .vision import KeywordVision

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DATABASE = ROOT / "output" / "index.db"            # your own runs, not in Git
DEMO_DATABASE = ROOT / "results" / "index.db"      # saved results for the deployed app


def run() -> None:
    telemetry = load_telemetry(DATA / "telemetry.csv")
    frames = load_text_frames(DATA / "frames.jsonl")
    DATABASE.parent.mkdir(exist_ok=True)
    index = Index(DATABASE)
    index.clear()  # each run starts fresh
    process(frames, telemetry, KeywordVision(), index)

    alerts = index.alerts()
    print(f"{len(frames)} frames indexed, {len(alerts)} alerts\n")
    for a in alerts:
        frame_range = str(a["first_frame"])
        if a["last_frame"] != a["first_frame"]:
            frame_range += f"-{a['last_frame']}"
        note = "  [TAKE A SECOND LOOK]" if a["second_look"] else ""
        print(f"{a['level']:<6} {a['first_time'][11:]}  {a['zone']:<15} "
              f"frame {frame_range:<6} {a['reason']}{note}")
        print(f"       -> {recommend(a['rule'], a['second_look'])}")
    for f in index.failed_frames():
        print(f"NOT CHECKED  frame {f['frame_id']}: {f['error']}")
    index.close()


def save_demo() -> None:
    """Copy the latest results to the file that the deployed app shows."""
    if not DATABASE.exists():
        raise SystemExit("No index yet. Run first: python -m drone_agent run")
    DEMO_DATABASE.parent.mkdir(exist_ok=True)
    shutil.copyfile(DATABASE, DEMO_DATABASE)
    print(f"Saved {DEMO_DATABASE.relative_to(ROOT)}. Commit it to update the deployed app.")


def search(args: argparse.Namespace) -> None:
    if not DATABASE.exists():
        raise SystemExit("No index yet. Run first: python -m drone_agent run")
    index = Index(DATABASE)
    rows = index.search(args.object, args.zone, args.start, args.end)
    print(f"{len(rows)} frames found")
    for f in rows:
        print(f"frame {f['frame_id']:<3} {f['time'][11:]}  {f['log'] or 'NOT CHECKED: ' + f['error']}")
    index.close()


def main() -> None:
    parser = argparse.ArgumentParser(prog="drone_agent")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("run", help="analyse the sample patrol")
    commands.add_parser("save-demo", help="save the latest results for the deployed app")
    find = commands.add_parser("search", help="search the index")
    find.add_argument("--object", help="for example person, truck or dog")
    find.add_argument("--zone", choices=ZONES)
    find.add_argument("--from", dest="start", help="clock time, HH:MM")
    find.add_argument("--to", dest="end", help="clock time, HH:MM")
    args = parser.parse_args()
    if args.command == "run":
        run()
    elif args.command == "save-demo":
        save_demo()
    else:
        search(args)


if __name__ == "__main__":
    main()
