"""Install prepared local dependencies by default; --online explicitly permits downloads."""

import argparse, subprocess, sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument("--online", action="store_true")
p.add_argument("--wheelhouse", default="wheelhouse")
args = p.parse_args()
command = [sys.executable, "-m", "pip", "install"]
if not args.online:
    command += ["--no-index", "--find-links", args.wheelhouse]
subprocess.run(command + ["-r", "backend/requirements.lock"], cwd=root, check=True)
subprocess.run(
    ["npm", "ci", "--prefix", "frontend", "--ignore-scripts"]
    + ([] if args.online else ["--offline"]),
    cwd=root,
    check=True,
)
