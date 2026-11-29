import importlib.util
import http.client
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
BINARY = Path(sys.argv.pop(1)).resolve()
spec = importlib.util.spec_from_file_location("serve", ROOT / "tools/serve.py")
serve = importlib.util.module_from_spec(spec)
spec.loader.exec_module(serve)


class ViewerIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = serve.ThreadingHTTPServer(("127.0.0.1", 0), serve.handler(BINARY))
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def post(self, route, body):
        request = Request(self.url + route, data=json.dumps(body).encode(),
                          headers={"Content-Type": "application/json"})
        with urlopen(request) as response:
            return json.load(response)

    def test_every_scenario_round_trips_cpp_csv_and_report(self):
        for scenario in sorted(serve.SCENARIOS):
            with self.subTest(scenario=scenario):
                trace = self.post("/api/simulate", {"scenario": scenario})
                command = [str(BINARY), scenario]
                raw = subprocess.check_output(command, text=True)
                self.assertEqual(trace["csv"], raw)
                replay = self.post("/api/replay", {"csv": raw})
                self.assertEqual(replay["verification"], trace["verification"])
                self.assertEqual(replay["samples"], trace["samples"])

    def test_fault_timing_and_speed_are_evaluated_by_cpp(self):
        trace = self.post("/api/simulate", {"scenario": "frozen", "fault_tick": 20})
        self.assertEqual(trace["verification"]["expected_stop"], 32)
        self.assertEqual(trace["verification"]["observed_stop"], 32)
        slow = self.post("/api/simulate", {"scenario": "jam", "speed": 100})
        self.assertEqual(slow["verification"]["observed_stop"], 17)

    def test_failing_fixture_retains_exact_tick(self):
        trace = self.post("/api/fixture", {})
        self.assertFalse(trace["verification"]["passed"])
        self.assertEqual(trace["verification"]["expected_stop"], 12)
        self.assertEqual(trace["verification"]["observed_stop"], 13)
        self.assertEqual(trace["verification"]["violations"][0]["tick"], 12)

    def test_legacy_units_and_invalid_upload(self):
        text = (ROOT / "tests/fixtures/late_stop.csv").read_text()
        trace = self.post("/api/replay", {"csv": text})
        self.assertEqual(trace["subcounts_per_count"], 1)
        self.assertFalse(trace["verification"]["passed"])
        with self.assertRaises(HTTPError) as response:
            self.post("/api/replay", {"csv": "invalid"})
        self.assertEqual(response.exception.code, 422)

    def test_invalid_parameters_do_not_reach_shell(self):
        for body in [{"scenario": "jam; echo hi"}, {"ticks": 2001}, {"speed": 99},
                     {"fault_tick": True}, {"speed": "1000"}, {"ticks": 0}]:
            with self.subTest(body=body), self.assertRaises(HTTPError) as response:
                self.post("/api/simulate", body)
            self.assertEqual(response.exception.code, 422)

    def test_unknown_endpoint_and_invalid_request_shape(self):
        with self.assertRaises(HTTPError) as response:
            self.post("/api/unknown", {})
        self.assertEqual(response.exception.code, 404)
        with self.assertRaises(HTTPError) as response:
            self.post("/api/simulate", [])
        self.assertEqual(response.exception.code, 422)

    def test_oversized_body_is_rejected_before_reading(self):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port)
        connection.putrequest("POST", "/api/replay")
        connection.putheader("Content-Length", str(serve.MAX_UPLOAD + 1))
        connection.endheaders()
        self.assertEqual(connection.getresponse().status, 413)
        connection.close()

    def test_concurrent_runs_keep_their_own_fault_timing(self):
        faults = [0, 7, 20, 31]
        def run(fault):
            return self.post("/api/simulate", {"scenario": "jam", "fault_tick": fault})
        with ThreadPoolExecutor(max_workers=4) as pool:
            traces = list(pool.map(run, faults))
        for fault, trace in zip(faults, traces):
            self.assertEqual(trace["verification"]["expected_stop"], fault + 12)
            self.assertEqual(trace["verification"]["observed_stop"], fault + 12)

    def test_json_export_repeats_between_processes(self):
        command = [str(BINARY), "frozen", "--json"]
        self.assertEqual(subprocess.check_output(command), subprocess.check_output(command))

    def test_page_is_served_and_source_files_are_not_exposed(self):
        with urlopen(self.url) as response:
            self.assertIn(b"AxialTrace", response.read())
        with self.assertRaises(HTTPError):
            urlopen(self.url + "/src/axis.cpp")


if __name__ == "__main__":
    unittest.main()
