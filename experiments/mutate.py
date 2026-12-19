"""Inject output faults into a fresh simulator recording and check CLI verdicts."""
import csv
from pathlib import Path
import subprocess
import sys
import tempfile


def mutate(lines, tick, command, flag):
    values = lines[tick + 2].split(",")
    values[3], values[6] = str(command), str(flag)
    lines[tick + 2] = ",".join(values)


def variants(original):
    yield "control", original, 0
    for name, tick, command, flag in [
        ("early", 11, 0, 1),
        ("late", 12, 1000, 0),
        ("latch_cleared", 14, 0, 0),
        ("drive_after_stop", 15, 1000, 1),
        ("wrong_direction", 2, -1000, 0),
        ("speed_change", 3, 500, 0),
    ]:
        rows = original.copy()
        mutate(rows, tick, command, flag)
        yield name, rows, 1
    for name, start, command in [("missing", 12, 1000), ("silent_pause", 11, 0)]:
        rows = original.copy()
        for tick in range(start, 16):
            mutate(rows, tick, command, 0)
        yield name, rows, 1
    rows = original.copy()
    rows[3], rows[4] = rows[4], rows[3]
    yield "swapped_ticks", rows, 2
    yield "truncated", original[:-1], 2
    yield "corrupt", original[:-1] + [original[-1] + "x"], 2
    yield "policy_changed", [original[0].replace("limit=12", "limit=13")] + original[1:], 2


def main(binary):
    lines = subprocess.check_output(
        [binary, "jam", "--fault-tick", "0", "--ticks", "16"], text=True
    ).splitlines()
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["case", "generic_exit", "simulation_exit", "expected_simulation_exit"])
    errors = 0
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "probe.csv"
        for name, trace, expected in variants(lines):
            path.write_text("\n".join(trace) + "\n", encoding="utf-8")
            cmd = [binary, "verify", str(path)]
            generic = subprocess.run(cmd, capture_output=True)
            strict = subprocess.run(cmd + ["--simulation-ticks", "16"], capture_output=True)
            out.writerow([name, generic.returncode, strict.returncode, expected])
            if strict.returncode != expected or generic.returncode not in (0, 1, 2):
                errors += 1
    return int(errors > 0)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
