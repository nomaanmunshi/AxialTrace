#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
axis=${AXIALTRACE_BIN:-./build/axialtrace}
mkdir -p build/walkthrough
run() {
    printf '\n$'
    printf ' %s' "$@"
    printf '\n'
    "$@"
}
run "$axis" --version
printf '\nThe default fault starts at tick 7. Predict a stop at tick 19.\n'
"$axis" jam --ticks 32 > build/walkthrough/jam.csv
run "$axis" verify build/walkthrough/jam.csv
run awk -F, '$7 == 1 {print "observed_stop=" $1; exit}' build/walkthrough/jam.csv
printf '\nMove the fault to tick 20. Predict a stop at tick 32.\n'
"$axis" frozen --fault-tick 20 --ticks 48 > build/walkthrough/frozen20.csv
run "$axis" verify build/walkthrough/frozen20.csv
run awk -F, '$7 == 1 {print "observed_stop=" $1; exit}' build/walkthrough/frozen20.csv
printf '\nAt speed 100 the last encoder change is tick 5. Predict a stop at tick 17.\n'
"$axis" jam --fault-tick 7 --ticks 32 --speed 100 > build/walkthrough/slow.csv
run "$axis" verify build/walkthrough/slow.csv
run awk -F, '$7 == 1 {print "observed_stop=" $1; exit}' build/walkthrough/slow.csv
printf '\nThe saved delayed controller should fail at tick 12, with its stop observed at 13.\n'
if run "$axis" verify tests/fixtures/delayed_controller.csv; then
    echo "Unexpected success for the delayed controller" >&2
    exit 1
else
    status=$?
    if [ "$status" -ne 1 ]; then exit "$status"; fi
fi
printf '\nWalkthrough passed. Inspect CSV stop rows with:\n'
printf '  awk -F, '\''$7 == 1 {print; exit}'\'' build/walkthrough/jam.csv\n'
