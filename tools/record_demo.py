#!/usr/bin/env python3
"""Create a 90-second edited terminal walkthrough from actual command output."""

import argparse
import csv
import io
from pathlib import Path
import subprocess
import tempfile
import textwrap

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]


def command(args, expected=0, cwd=ROOT):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True)
    if result.returncode != expected:
        raise RuntimeError(f"{args} returned {result.returncode}\n{result.stdout}{result.stderr}")
    return result.stdout + result.stderr


def trace(axis, scenario, name, *options):
    args = [str(axis), scenario, "--ticks", "48", *options]
    text = command(args)
    path = ROOT / "build/walkthrough" / name
    path.write_text(text)
    rows = list(csv.DictReader(io.StringIO(text.split("\n", 1)[1])))
    stop = next((row["tick"] for row in rows if row["stopped"] == "1"), "unobserved")
    display = "$ " + " ".join(["./build/axialtrace", *args[1:]]) + f" > build/walkthrough/{name}\n"
    display += f"$ ./build/axialtrace verify build/walkthrough/{name}\n"
    display += command([str(axis), "verify", str(path)])
    return display + f"First recorded stop tick = {stop}\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "docs/walkthrough.mp4")
    parser.add_argument("--font", type=Path)
    args = parser.parse_args()
    axis = ROOT / "build/axialtrace"
    (ROOT / "build/walkthrough").mkdir(parents=True, exist_ok=True)
    font_paths = [args.font, Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"),
                  Path("/System/Library/Fonts/Menlo.ttc")]
    font_path = next((path for path in font_paths if path and path.exists()), None)
    if font_path is None:
        parser.error("supply a monospace TrueType font with --font")
    font = ImageFont.truetype(str(font_path), 20)
    title_font = ImageFont.truetype(str(font_path), 28)

    tests = command(["ctest", "--output-on-failure"], cwd=ROOT / "build")
    intro = "$ ./build/axialtrace --version\n" + command([str(axis), "--version"])
    intro += "\n$ ctest --output-on-failure\n" + "\n".join(tests.splitlines()[-6:])
    scenes = [
        ("Build and verification", "A virtual axis with an independent stop-rule checker.", intro),
        ("Mechanical jam", "Prediction: fault at tick 7, stop at tick 19.",
         trace(axis, "jam", "record-jam.csv", "--fault-tick", "7")),
        ("Change the fault timing", "Prediction: fault at tick 20, stop at tick 32.",
         trace(axis, "frozen", "record-frozen.csv", "--fault-tick", "20")),
        ("Rounded slow motion", "Prediction: last measured movement at tick 5, stop at tick 17.",
         trace(axis, "jam", "record-slow.csv", "--fault-tick", "7", "--speed", "100")),
        ("Catch a delayed controller", "Prediction: expected tick 12, observed tick 13, exit code 1.",
         "$ ./build/axialtrace verify tests/fixtures/delayed_controller.csv\n" +
         command([str(axis), "verify", "tests/fixtures/delayed_controller.csv"], expected=1)),
    ]
    jam = command([str(axis), "jam", "--ticks", "32"])
    frozen = command([str(axis), "frozen", "--ticks", "32"])
    left = list(csv.DictReader(io.StringIO(jam.split("\n", 1)[1])))
    right = list(csv.DictReader(io.StringIO(frozen.split("\n", 1)[1])))
    observed = ("tick", "target", "encoder", "command", "stopped")
    if any(a[key] != b[key] for a, b in zip(left, right) for key in observed):
        raise RuntimeError("paired observations differ")
    comparison = "Paired 32-tick runs: identical controller observations.\n\n"
    comparison += "tick    encoder    jam position    frozen position\n"
    for tick in (7, 8, 18, 19):
        a, b = left[tick], right[tick]
        comparison += f'{tick:4}    {int(a["encoder"]):7}    {int(a["position"])/1000:12g}    {int(b["position"])/1000:15g}\n'
    comparison += "\nPhysical positions are expressed in encoder counts.\n"
    comparison += "Full comparison figure: docs/jam-vs-frozen.png"
    scenes.append(("Explain the ambiguous failure", "The controller cannot identify the physical cause from these readings.", comparison))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="axial-record-") as directory:
        folder = Path(directory)
        listing = []
        for index, (title, subtitle, output) in enumerate(scenes):
            image = Image.new("RGB", (1280, 720), "#13191f")
            draw = ImageDraw.Draw(image)
            draw.text((36, 28), title, font=title_font, fill="#f0f3f6")
            draw.text((36, 78), subtitle, font=font, fill="#9fc6bc")
            lines = [part for line in output.splitlines()
                     for part in (textwrap.wrap(line, width=98, replace_whitespace=False) or [""])]
            if len(lines) > 21:
                raise RuntimeError("scene output exceeds the terminal area")
            draw.multiline_text((36, 142), "\n".join(lines), font=font, fill="#d6e1eb", spacing=7)
            draw.text((36, 675), f"AxialTrace | {index + 1}/6 | Edited capture of actual Linux output",
                      font=font, fill="#8b9aa8")
            image.save(folder / f"scene{index}.png")
            listing += [f"file 'scene{index}.png'", "duration 15"]
        listing.append("file 'scene5.png'")
        (folder / "frames.txt").write_text("\n".join(listing) + "\n")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0",
                        "-i", str(folder / "frames.txt"), "-t", "90", "-vf", "fps=15",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                        str(args.output)], check=True)
    print(args.output)


if __name__ == "__main__":
    main()
