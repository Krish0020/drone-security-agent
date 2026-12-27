"""Command line.

python -m drone_agent run
python -m drone_agent save-demo
python -m drone_agent search --object truck --zone loading_bay --from 10:00 --to 12:00
"""
import argparse
import shutil

from dotenv import load_dotenv

from .paths import ROOT as _ROOT

load_dotenv(_ROOT / ".env")   # reads GEMINI_API_KEY; the file is never committed

from .config import ZONES
from .index import Index
from .inputs import load_telemetry, load_text_frames
from .paths import DATA, DATABASE, DEMO_DATABASE, ROOT
from .pipeline import process
from .rules import recommend
from .vision import KeywordVision


def build_vision(name: str):
    """keyword: the word list, no API key. gemini: the real model."""
    if name == "keyword":
        return KeywordVision()
    from .gemini_vision import GeminiVision      # only needs the SDK when asked for
    vision = GeminiVision()
    print(f"Using Gemini, model {vision.model}")
    return vision


def list_models() -> None:
    """Print the models this key may use, so nobody has to guess a name."""
    from .gemini_vision import build_client
    client = build_client()  # kept alive: list() is lazy, and an unreferenced
    for model in client.models.list():  # client gets garbage-collected and closed mid-loop
        print(getattr(model, "name", model))


def open_index() -> Index:
    if not DATABASE.exists():
        raise SystemExit("No index yet. Run first: python -m drone_agent run")
    return Index(DATABASE)


def ask_question(question: str) -> None:
    from .answers import answer
    index = open_index()
    text, frames = answer(question, index)
    print(f"\n{text}")
    if frames:
        print(f"\nFrom frame{'s' if len(frames) > 1 else ''}: "
              + ", ".join(str(f) for f in frames))
    index.close()


def make_summary() -> None:
    from .answers import summarise
    index = open_index()
    sentence = summarise(index)
    index.set_note("summary", sentence)
    print(sentence)
    index.close()


def run(vision_name: str = "keyword") -> None:
    telemetry = load_telemetry(DATA / "telemetry.csv")
    frames = load_text_frames(DATA / "frames.jsonl")
    DATABASE.parent.mkdir(exist_ok=True)
    index = Index(DATABASE)
    index.clear()  # each run starts fresh
    process(frames, telemetry, build_vision(vision_name), index)
    if vision_name == "gemini":
        from .answers import summarise
        index.set_note("summary", summarise(index))   # saved, so the app needs no key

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
    start = commands.add_parser("run", help="analyse the sample patrol")
    start.add_argument("--vision", choices=["keyword", "gemini"], default="keyword",
                       help="keyword needs no API key; gemini reads GEMINI_API_KEY from .env")
    commands.add_parser("models", help="list the Gemini models your key can use")
    question = commands.add_parser("ask", help="ask a question about the patrol")
    question.add_argument("question", help='for example "what objects were in the video?"')
    commands.add_parser("summary", help="one sentence about the whole patrol")
    commands.add_parser("save-demo", help="save the latest results for the deployed app")
    find = commands.add_parser("search", help="search the index")
    find.add_argument("--object", help="for example person, truck or dog")
    find.add_argument("--zone", choices=ZONES)
    find.add_argument("--from", dest="start", help="clock time, HH:MM")
    find.add_argument("--to", dest="end", help="clock time, HH:MM")
    args = parser.parse_args()
    if args.command == "run":
        run(args.vision)
    elif args.command == "models":
        list_models()
    elif args.command == "ask":
        ask_question(args.question)
    elif args.command == "summary":
        make_summary()
    elif args.command == "save-demo":
        save_demo()
    else:
        search(args)


if __name__ == "__main__":
    main()
