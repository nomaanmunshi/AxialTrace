# AxialTrace v0.1.0

## Scope

A deterministic single-axis simulator with separate controller, actuator and encoder entities, mechanical jam and frozen-sensor injection, integer sub-count motion, CSV export, and independent verification of the declared stop rule.

The release includes seven scenarios, configurable fault timing and speed, paired example traces, a comparison figure, late-stop regression fixtures, and a repeatable terminal walkthrough.

## Validation

Run from a fresh checkout:

```sh
sh demo.sh
sh tools/walkthrough.sh
```

There are 30 GoogleTest cases and two integration checks on macOS and Linux. The fault sweep covers 256 runs. Quantized movement is checked at all 901 integer speeds from 100 to 1,000 in both directions and at ten initial encoder phases.

The November 11 version passed 31 checks on the user's Mac. The release update adds help/version commands and the walkthrough integration check. The updated Mac run is pending until this source is pushed or built locally.

## Walkthrough

Watch `docs/walkthrough.mp4` or read `docs/walkthrough.txt`. The video is a 90-second edited presentation of actual Linux command output, with six 15-second scenes. It has no voice-over. Timing between scenes is edited for readability.

To regenerate it, install Pillow into your Python environment and install FFmpeg. Then run:

```sh
python3 tools/record_demo.py
```

The script uses the existing build, reruns the tests, verifies each scenario and checks the faulty trace's exit code. A monospace font can be selected with `--font PATH`.

## Known limits

The model is kinematic. It omits mass, torque, backlash and communication delay. Arrival uses a rounded encoder. The controller cannot distinguish jam from frozen feedback using the available measurements.

Replay verifies the recorded window and trusts the declared policy. It does not authenticate the trace or establish physical safety.

## Publishing

After applying the source update and running the checks, commit the source and create the release tag:

```sh
git tag -a v0.1.0 -m "AxialTrace v0.1.0"
git push origin main --follow-tags
```

The source archive excludes Git metadata. Tag creation and publication happen in the user's repository.
