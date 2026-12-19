"""Build a clean Lambda input with only the feed's Python dependencies."""
from pathlib import Path
from shutil import copyfile, rmtree


def package():
    dest = Path(".feed-input")
    if dest.exists():
        rmtree(dest)
    for source in ("scripts/openaq.py", "scripts/live.py", "scripts/ingest.py",
                   "scripts/cases.py", "scripts/companions.py", "blindspot/incidents.py", "blindspot/replay.py"):
        target = dest / source
        target.parent.mkdir(parents=True, exist_ok=True)
        copyfile(source, target)


if __name__ == "__main__":
    package()
