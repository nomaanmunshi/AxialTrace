# AxialTrace

A C++17 simulation of a single robotic axis. Inject a mechanical jam or freeze the encoder, record what the controller saw, then check whether it issued a stop at the required tick.

[Recorded browser demo](https://nomaanmunshi.github.io/AxialTrace/) · [Fault measurements](docs/verification.md) · [Walkthrough video](docs/walkthrough.mp4)

In the paired examples, the encoder reports position 7 after both faults. The jammed axis stays at 7 while the axis with a frozen sensor reaches 19. The controller orders both to stop at tick 19. **Position feedback alone cannot identify the cause.**

![Paired jam and frozen sensor traces](docs/jam-vs-frozen.png)

## Build and run

Use a C++17 compiler, CMake 3.20 or newer, Python 3 and a POSIX shell. CMake downloads GoogleTest v1.15.2 and checks its SHA-256 digest on the first testing build. For an offline build, point `FETCHCONTENT_SOURCE_DIR_GOOGLETEST` at a local copy during configuration.

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build build --parallel 2
ctest --test-dir build --output-on-failure
build/axialtrace jam --fault-tick 7 --ticks 32 > build/jam.csv
build/axialtrace verify build/jam.csv --simulation-ticks 32 --json
```

The example should report expected and observed stops at tick 19. Try `sh demo.sh` for the Debug build, test suite and seven generated traces. It ends with an intentional rejection of a late-stop fixture. Run `sh tools/walkthrough.sh` after building for a guided timing exercise.

| CLI argument | Meaning |
|---|---|
| Scenario | `forward`, `reversal`, `arrival`, `limits`, `jam`, `frozen` or `slow` |
| `--ticks` | 1–100,000 samples, default 64 |
| `--fault-tick` | First affected interval, default 7. Must be inside the recording even for healthy scenarios. |
| `--speed` | 100–1,000 subcounts per tick. The default is 1,000 except for `slow`, which uses 100. |
| `--json` | JSON output for simulation or verification. Simulation defaults to CSV. |

## Why there are two replay contracts

`verify TRACE.csv` checks the stop flag and zero command against the recorded feedback and earlier commands. It allows commanded pauses and checks only the available window. A pause can hide an impending deadline. A legacy CSV without the v2 metadata line uses a four-interval rule.

`verify TRACE.csv --simulation-ticks N` additionally requires the caller's expected length and the simulator's 12-interval policy. It checks direction, zero at target and a constant speed magnitude before the deadline. It infers that magnitude from the first valid move. It cannot certify absolute speed or detect a consistently altered trajectory. The exit code is 0 for a pass, 1 for a behavioral violation and 2 for invalid input or a recording that fails the format, policy or length contract.

## Experiment results

- The simulation contract rejected **12 of 12** seeded trace defects. Generic replay rejected 8. Both accepted the unmodified recording. [Mutation ledger](experiments/mutations.csv)
- The controller flagged all 64 clean persistent jams and freezes in 40–120 ms of simulated time. It missed **all 32** jams masked by alternating one-count noise. [232 trials](experiments/measurements.csv)
- A separate 18,020-case healthy-motion sweep observed no latched fault. The 256 fault recordings include short windows that end before a stop is due. [Method, timings and limitations](docs/verification.md)

```sh
sh experiments/reproduce.sh build
python3 experiments/summarize.py build/measurements.csv
```

The script generates three CSVs in the build directory and byte-compares them with the committed observations. Review changes in the model before replacing the reference files. GitHub Actions configures Linux Release, macOS Debug and Linux ASan/UBSan builds and saves JUnit and experiment artifacts.

## Architecture

```mermaid
flowchart TD
    A["Actuator position"] --> B["Encoder"]
    B --> C["Controller"]
    D["Scenario target"] --> C
    C --> E["Record sample"]
    E --> F["Apply command or jam"]
    F --> A
    E --> G["CSV"]
    G --> H["Independent replay"]
```

The controller has no access to the jam flag or physical position. The replay library links independently of the motion model. It derives deadlines from the last interval that broke the quiet sequence. The controller instead increments a counter. Both implement the same written timing requirement. Neither infers a cause.

| Path | Responsibility |
|---|---|
| `src/axis.cpp` | Encoder rounding, acceleration limits, feedback rule and deterministic scenarios |
| `src/replay.cpp` | CSV parsing, timing analysis, simulation contract and verdicts |
| `src/main.cpp`, `src/export.cpp` | CLI and JSON export |
| `tests/` | GoogleTest, CLI, recording consistency, HTTP adapter and saved fixtures |
| `experiments/` | Perturbations, clock probe, trace mutations, measured results |
| `web/`, `tools/` | Viewer, Python HTTP bridge, recording generation and optional Matplotlib plot |
| `docs/` | Measured timing, historical [release notes](docs/release-v1.0.0.md) and [walkthrough](docs/walkthrough.txt) |

## Viewer and limits

Open `web/index.html` for recorded examples or `sh launch.sh` for the local live viewer at http://127.0.0.1:8765. The live version invokes the C++ CLI for simulations and generic CSV verification. Use the CLI for the stricter length-aware check. After a deliberate simulator change, regenerate the examples with `python3 tools/export_recordings.py` using the rebuilt executable and review the diff.

Each tick represents 10 ms. Travel is bounded to 100 counts, with 1,000 subcounts per count. The actuator limits velocity changes but omits torque, backlash and motor dynamics. The fixed simulation clock gives no wall-clock latency guarantee. These experiments have no hardware or safety certification.

AI assistance was used for implementation, tests, documentation and interface design.
