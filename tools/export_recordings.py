#!/usr/bin/env python3
"""Bundle C++ recordings for the viewer's recorded-example mode."""

import argparse
import json
from pathlib import Path
import subprocess

from serve import SCENARIOS, export_csv, replay_csv

ROOT = Path(__file__).resolve().parents[1]


def recordings(binary):
    traces = {}
    for scenario in sorted(SCENARIOS):
        trace = json.loads(subprocess.check_output([str(binary), scenario, "--json"], text=True))
        trace["csv"] = export_csv(trace)
        traces[scenario] = trace
    text = (ROOT / "tests/fixtures/delayed_controller.csv").read_text()
    traces["fixture"] = replay_csv(binary, text)
    version = subprocess.check_output([str(binary), "--version"], text=True).strip()
    return "window.AXIALTRACE_RECORDINGS = " + json.dumps(
        {"engine": version, "traces": traces}, indent=2, ensure_ascii=True) + ";\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, default=ROOT / "build/axialtrace")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    output = ROOT / "web/recordings.js"
    content = recordings(args.binary.resolve())
    if args.check:
        if not output.is_file() or output.read_text() != content:
            parser.exit(1, "Recorded examples differ from current C++ output. Regenerate them.\n")
    else:
        output.write_text(content)


if __name__ == "__main__":
    main()
