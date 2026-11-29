#!/usr/bin/env python3
"""Serve the trace viewer and run the local C++ engine."""

import argparse
import csv
import io
import json
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
import tempfile
import threading
from urllib.parse import urlsplit
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ["tick", "target", "encoder", "command", "position", "velocity", "stopped"]
SCENARIOS = {"forward", "reversal", "arrival", "limits", "jam", "frozen", "slow"}
MAX_UPLOAD = 2 * 1024 * 1024


def engine(binary, arguments):
    result = subprocess.run([str(binary), *arguments], capture_output=True, text=True, timeout=8)
    if result.returncode not in (0, 1):
        raise ValueError(result.stderr.strip() or "C++ engine rejected this request")
    return json.loads(result.stdout)


def export_csv(trace):
    output = io.StringIO()
    output.write(f'# axialtrace,2,step_us={trace["step_us"]},quiet_limit={trace["quiet_limit"]}\n')
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(FIELDS)
    for sample in trace["samples"]:
        writer.writerow([int(sample[key]) for key in FIELDS])
    return output.getvalue()


def replay_csv(binary, text):
    with tempfile.TemporaryDirectory(prefix="axial-replay-") as directory:
        path = Path(directory) / "trace.csv"
        path.write_text(text, encoding="utf-8")
        report = engine(binary, ["verify", str(path), "--json"])
    lines = text.splitlines()
    version2 = lines[0].startswith("# axialtrace,2,")
    body = "\n".join(lines[1:] if version2 else lines)
    samples = [{key: int(row[key]) for key in FIELDS}
               for row in csv.DictReader(io.StringIO(body))]
    for sample in samples:
        sample["stopped"] = bool(sample["stopped"])
    return {"step_us": 10000, "subcounts_per_count": 1000 if version2 else 1,
            "quiet_limit": report["quiet_limit"], "samples": samples,
            "verification": report, "csv": text}


def simulate(binary, request):
    scenario = request.get("scenario", "frozen")
    if not isinstance(scenario, str) or scenario not in SCENARIOS:
        raise ValueError("Choose a supported scenario")
    values = {"fault_tick": 7, "ticks": 64, "speed": 100 if scenario == "slow" else 1000}
    for key, default in values.items():
        value = request.get(key, default)
        if type(value) is not int:
            raise ValueError(f"{key} must be an integer")
        values[key] = value
    if not 1 <= values["ticks"] <= 2000:
        raise ValueError("Viewer recordings support 1 to 2000 ticks")
    arguments = [scenario, "--fault-tick", str(values["fault_tick"]),
                 "--ticks", str(values["ticks"]), "--speed", str(values["speed"]), "--json"]
    trace = engine(binary, arguments)
    trace["csv"] = export_csv(trace)
    return trace


def handler(binary):
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(ROOT / "web"), **kwargs)

        def end_headers(self):
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            super().end_headers()

        def reply(self, status, data):
            body = json.dumps(data).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= MAX_UPLOAD:
                    self.reply(413, {"error": "Choose a nonempty trace smaller than 2 MiB"})
                    return
                request = json.loads(self.rfile.read(length))
                if not isinstance(request, dict):
                    raise ValueError("Expected a JSON object")
                path = urlsplit(self.path).path
                if path == "/api/simulate":
                    trace = simulate(binary, request)
                elif path == "/api/replay":
                    text = request.get("csv")
                    if not isinstance(text, str) or not text:
                        raise ValueError("Choose a CSV trace")
                    trace = replay_csv(binary, text)
                elif path == "/api/fixture":
                    text = (ROOT / "tests/fixtures/delayed_controller.csv").read_text()
                    trace = replay_csv(binary, text)
                else:
                    self.reply(404, {"error": "Unknown endpoint"})
                    return
                self.reply(200, trace)
            except (ValueError, csv.Error) as error:
                self.reply(422, {"error": str(error)})
            except subprocess.TimeoutExpired:
                self.reply(504, {"error": "C++ engine timed out"})
            except OSError:
                self.reply(503, {"error": "C++ engine unavailable. Run sh demo.sh first."})

        def log_message(self, format, *args):
            if len(args) > 1 and str(args[1]).startswith(("4", "5")):
                super().log_message(format, *args)

    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--host", choices=["127.0.0.1", "localhost"], default="127.0.0.1")
    parser.add_argument("--strictPort", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--binary", type=Path, default=ROOT / "build/axialtrace")
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args()
    if not args.binary.is_file():
        parser.error("build the C++ engine with sh demo.sh first")
    try:
        server = ThreadingHTTPServer((args.host, args.port), handler(args.binary.resolve()))
    except OSError as error:
        parser.exit(1, f"Cannot start viewer: {error}\n")
    url = f"http://127.0.0.1:{server.server_port}"
    print(f"AxialTrace viewer: {url}", flush=True)
    if args.open:
        threading.Timer(0.4, webbrowser.open, args=(url,)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
