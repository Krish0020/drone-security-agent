"""Where the files live. Kept apart so the dashboard never imports the command line."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DATABASE = ROOT / "output" / "index.db"            # your own runs, not in Git
DEMO_DATABASE = ROOT / "results" / "index.db"      # saved results for the deployed app
