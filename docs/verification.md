# Timing and verification evidence

## Timing contract

One v2 tick represents 10 simulated milliseconds. At tick k, sample the encoder, evaluate the target, save the state and command, then apply that command over the next interval. A jam at k blocks that interval. A freeze at k preserves the reading at k on subsequent samples. Velocity stored in row k belongs to the preceding interval.

```mermaid
stateDiagram-v2
    [*] --> Tracking
    Tracking --> Quiet: Previous move and unchanged feedback
    Quiet --> Tracking: Feedback changes or previous command zero
    Quiet --> Quiet: Fewer than 12 quiet intervals
    Quiet --> Latched: Twelfth quiet interval
    Latched --> Latched: Zero command even if feedback resumes
```

These are conceptual states of the controller's counter and latch. A zero command at arrival is a hold, not a latched fault. Reset requires constructing a fresh controller. Speed is bounded to 100–1,000 subcounts per tick. The quantized encoder can repeat while the actuator moves. Quiet intervals accrued before injection still count, so detection may take fewer than 12 further ticks.

The simulator updates in constant time per tick. Recording N samples uses O(N) space and time. CSV parsing costs O(input bytes). The replay keeps O(N) observations and up to O(N) issues. Its independent scan tracks the last break in the quiet interval sequence and compares tick differences to the deadline. It does not instantiate the controller, call the actuator or use the position or velocity values to infer a deadline. An independent algorithm still shares the written contract and can miss the same specification error.

## Baseline and comparison

The original revision `313b0d8` passed 35/35 CTest entries on Linux. [Control tests](../tests/axis_test.cpp) exercise 901 integer speeds, ten starting phases and two directions for 120 updates each. No false fault stops occurred in those 18,020 configurations. The [replay tests](../tests/replay_test.cpp) cover 2 persistent faults × 2 speeds × 64 onset ticks in a 64-row window. All 256 recordings obeyed the timing rule. Some end before a stop is due. A deliberately delayed output had a deadline of 12 and first flag of 13 in the [saved fixture](../tests/fixtures/delayed_controller.csv).

The original check could accept a silent command cut before the deadline. The new simulation contract adds separate bounds and consistency checks. [Seeded changes](../experiments/mutate.py) start from a 16-tick jam at tick zero. Both policies accept the unmodified control. Generic replay rejects eight changes. Strict replay adds four rejections for a reversed command, a speed change, an early silent pause and a truncated tail. It catches all twelve, including eight behavioral violations and four input errors. The test checks the exit category and keeps the raw [results](../experiments/mutations.csv). These are synthetic alterations with known ground truth. They do not measure detection of every possible corrupted trace.

## Feedback experiment

[Source](../experiments/fault_matrix.cpp) · [Raw observations](../experiments/measurements.csv)

Each trial lasts 80 samples, with speeds 100, 250, 500 or 1,000 subcounts per tick. Forward runs start at 0 and target 80. Reverse runs start at 100 and target 20. Perturbations start at tick 0, 7, 23 or 39. The normal control has no onset to vary, giving 8 controls and 7 × 32 perturbed cases. All 232 simulations produced byte-identical CSVs on a second execution and passed strict replay. The trials directly exercise the same controller and actuator classes as the CLI. The laboratory harness alters measurements after sampling and can hold a reading instead of invoking the CLI freeze switch.

Triples below are minimum / median / maximum across observed values. All timings are relative to onset. A dash or raw -1 means no event in the recording. Stationary time is the first post-injection sample with zero velocity through the end. Alarm + rest is the first stationary sample at or after the alarm. Travel sums absolute position changes from onset to that joint event. One count equals 1,000 subcounts.

| Mode | Alerts / runs | Alarm ticks | Alarm ms | Stationary ticks | Alarm + rest ticks | Travel subcounts |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| normal | 0/8 | — | — | — | — | — |
| jam | 32/32 | 4 / 12 / 12 | 40 / 120 / 120 | 1 / 1 / 1 | 4 / 12 / 12 | 0 / 0 / 0 |
| frozen | 32/32 | 4 / 12 / 12 | 40 / 120 / 120 | 5 / 13 / 13 | 5 / 13 / 13 | 400 / 4250 / 12000 |
| delay3 | 6/32 | 4 / 8.5 / 11 | 40 / 85 / 110 | 5 / 9.5 / 12 | 5 / 9.5 / 12 | 400 / 850 / 1100 |
| delay12 | 32/32 | 4 / 12 / 12 | 40 / 120 / 120 | 5 / 13 / 13 | 5 / 13 / 13 | 400 / 4250 / 12000 |
| intermittent | 8/32 | 4 / 25.5 / 57 | 40 / 255 / 570 | 5 / 26.5 / 58 | 5 / 26.5 / 58 | 400 / 2550 / 5700 |
| noise | 0/32 | — | — | — | — | — |
| jam_noise | 0/32 | — | — | 1 / 1 / 1 | — | — |

**Clean observations.** The controller flagged 64/64 persistent clean faults, with zero misses in the sampled window. Frozen feedback allowed up to 12 counts of travel. A jam stopped motion immediately, observable on the next sample. The zero command and fault flag were issued in the same tick. The one-tick difference for the frozen case comes from recording the previous interval's velocity.

**Noise.** The alternating sequence adds +1 then −1 count after onset, clipped to the rail. No healthy noisy run or normal control raised a false alarm. In contrast, 32/32 noisy jams went undetected. The stationary carriage still generated changing observations, so the exact-equality timer never expired. Combining clean and noisy jams gives 32/64 detections for this deliberately balanced jam sample. There is no field incidence weighting. Widening the equality threshold by one count without changing the observation interval would also classify slow legitimate motion as quiet. Test a direction-aware progress criterion against the full healthy sweep before changing the control policy.

**Delay and intermittent feedback.** The delay probe holds the onset reading until a three- or twelve-tick lag is established, then replays older samples. The intermittent probe refreshes every ninth tick. Short holds can combine with quantization to satisfy the timer. These are alert counts, with no assigned safety requirement for delayed measurements. A replay pass in a missed jam means the controller followed its rule. It says nothing about whether that rule was sufficient.

## Sensitivity to period

[Harness](../experiments/period_probe.cpp) · [Six measurements](../experiments/periods.csv)

Jam onset is 200 simulated ms. The command per tick is adjusted for fixed nominal rates of 20 and 40 counts/s. The quiet limit stays at 12 intervals. Latency for those two rates was 35 and 50 ms at 5 ms, 100 and 110 ms at 10 ms, and 220 and 240 ms at 20 ms. The initial encoder phase and earlier quiet history change the time to the next deadline. This probe changes the interpretation of a tick in the harness only. It does not reparameterize the acceleration law or serialize alternate-period v2 records. Do not treat it as a physical model comparison.

## Reproduction and checks

Run the [README build](../README.md) and then `sh experiments/reproduce.sh build`. Use `python3 experiments/summarize.py build/measurements.csv` for the table. The comparison uses deterministic outputs, not machine execution time. The machine was Linux x86-64, GCC 14.2, CMake 4.5.1, GoogleTest 1.15.2 and Python 3.12.16. GoogleTest was supplied locally using the same digest-pinned source as CMake. Debug, Release and Debug with AddressSanitizer and UndefinedBehaviorSanitizer passed 42/42 CTest entries each, including 35 GoogleTest cases, four existing integration checks and three experiments. Fresh CSVs matched in all three configurations. The Linux runner prevented LeakSanitizer discovery, so the local ASan/UBSan run used `ASAN_OPTIONS=detect_leaks=0` and non-PIE binaries. No leak result is claimed. Warning checks used `-Wall -Wextra -Wpedantic -Werror`. The shipped workflow keeps default leak behavior. Hosted runner results require a push or pull request.

[Earlier observations](validation.md) and [1.0 release notes](release-v1.0.0.md) refer to previous builds.
