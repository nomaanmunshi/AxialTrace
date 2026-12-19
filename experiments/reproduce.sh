#!/bin/sh
# Run from the repository root with a configured, built test directory.
set -eu
build=${1:-build}
"$build/fault_matrix" > "$build/measurements.csv"
"$build/period_probe" > "$build/periods.csv"
python3 experiments/mutate.py "$build/axialtrace" > "$build/mutations.csv"
for name in measurements periods mutations; do
    cmp "experiments/$name.csv" "$build/$name.csv"
done
