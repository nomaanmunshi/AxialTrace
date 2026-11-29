# AxialTrace 1.0.0

## Completed scope

- Fixed-step C++17 axis simulation with separate controller, actuator and encoder entities.
- Seven scenarios, configurable fault timing and speed, and deterministic CSV export.
- Independent replay verification with exact expected, observed and violating ticks.
- Rounded slow motion, jam/freeze ambiguity and one-tick-late regression coverage.
- Warm cream, espresso and champagne visual replay with an isometric axis, measurements, plot, stepping and playback.
- Live C++ runs, CSV import/export and a saved failing trace.
- Browser-only recorded examples bundled from C++ output.
- A reproducible terminal walkthrough and an edited 90-second video.

## Five verification passes

| Pass | Check |
| --- | --- |
| Core regression | 31 GoogleTest cases and four integration checks. |
| Undefined behavior | The full suite with UndefinedBehaviorSanitizer and strict compiler warnings. |
| Clean release build | Release configuration from a clean checkout, including a path with spaces. |
| HTTP and data contracts | Ten server tests covering every scenario, CSV and JSON consistency, malformed inputs, payload limits, concurrent runs and source-file boundaries. The recording-bundle check compares current C++ output byte for byte. |
| Browser inspection | Live Chrome checks for fault timing, playback, stepping, invalid inputs and failing traces. A 390-pixel iframe viewport was checked for overflow and verification controls. Recorded mode was checked separately. |

The 35 CTest entries include 31 GoogleTest cases, the server integration suite, the bundled-recording check, the CLI contract and the terminal walkthrough.

## Run

Recorded demonstration:

```text
Open web/index.html in a browser.
```

Local C++ viewer:

```sh
sh launch.sh
```

CLI build and tests:

```sh
sh demo.sh
```

The first build downloads checksum-pinned GoogleTest. Node.js is optional for the preview development command. The normal launcher uses Python's standard library and the C++ build tools.

## Platform verification

This package was checked on Linux and Chrome. The November 11 C++ baseline passed on the user's Mac. The current full release has not been executed on that Mac or on Safari. The existing GitHub Actions matrix runs the checks on macOS and Linux after publication.

The UI was inspected at desktop size and in a 390-pixel browser viewport. This does not establish behavior on every device.

## Interpretation limits

Verification applies to the recorded window and the declared stop policy. Ground truth is available to the observer and excluded from the controller and verifier interfaces. Replay does not authenticate recordings.

The kinematic model omits load torque, mass, backlash and communication delay. Arrival uses a rounded encoder. The observation window must be reviewed if the sampling rate, minimum speed, sensor resolution or acceleration assumptions change.

Recorded-example mode displays precomputed C++ results. Live mode runs the C++ executable. The browser does not implement a second controller or verifier.

## Authorship disclosure

AI assistance was used in implementation, tests and interface design. This is disclosed in the README and in the interface's Development note.

## Publishing

After checking the source update locally, commit it and publish the release tag:

```sh
git tag -a v1.0.0 -m "AxialTrace 1.0.0"
git push origin main --follow-tags
```

The archive preserves the source layout and excludes Git metadata. It does not publish a GitHub release or change repository history automatically.
