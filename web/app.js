"use strict";

const $ = (id) => document.getElementById(id);
const names = {
  forward: "Forward movement",
  reversal: "Direction reversal",
  arrival: "Target arrival",
  limits: "Travel limit",
  jam: "Mechanical jam",
  frozen: "Frozen encoder",
  slow: "Rounded slow motion",
};
const descriptions = {
  forward:
    "The axis moves toward its target, reporting its position at each tick.",
  reversal:
    "The target changes at tick 12. Velocity passes through zero before reversing.",
  arrival:
    "The encoder reaches the target and the controller requests zero velocity.",
  limits:
    "The axis starts near the upper travel limit and moves to the hard stop.",
  jam: "The mechanism gets stuck. Its physical position and sensor reading stop changing.",
  frozen: "The sensor holds its last reading while the axis continues moving.",
  slow: "Small physical movements can produce several identical rounded sensor readings.",
};
const state = {
  recorded:
    location.protocol === "file:" ||
    location.hostname.endsWith(".github.io") ||
    new URLSearchParams(location.search).get("mode") === "recorded",
  trace: null,
  index: 0,
  playing: false,
  elapsed: 0,
  lastFrame: 0,
  request: 0,
  name: "",
};
const decimal = new Intl.NumberFormat("en", { maximumFractionDigits: 3 });
const number = (value) => decimal.format(value);
const tickLabel = (value) => (value < 0 ? "—" : String(value));

function error(message) {
  $("error").textContent = message;
  $("error").hidden = !message;
}

function setPlaying(playing) {
  state.playing = playing;
  state.elapsed = 0;
  $("play").textContent = playing ? "Pause" : "Play";
  $("play").setAttribute(
    "aria-label",
    playing ? "Pause recording" : "Play recording",
  );
}

function setIndex(index) {
  if (!state.trace) return;
  state.index = Math.max(0, Math.min(state.trace.samples.length - 1, index));
  $("scrub").value = state.index;
  updateReadouts();
  draw();
}

function updateReadouts() {
  if (!state.trace) return;
  const {
    samples,
    verification: report,
    subcounts_per_count: scale,
    step_us,
  } = state.trace;
  const row = samples[state.index];
  $("actual-value").textContent = number(row.position / scale);
  $("encoder-value").textContent = number(row.encoder);
  $("command-value").textContent = number(row.command / scale);
  $("time-value").textContent = number((row.tick * step_us) / 1000) + " ms";
  $("tick-value").textContent = "tick " + row.tick;
  $("scrub-value").textContent = row.tick + " / " + samples.at(-1).tick;
  $("target-label").textContent = "Target " + row.target + " counts";
  const violation = report.violations.find((issue) => issue.tick === row.tick);
  let motion = row.command === 0 ? "Holding" : "Moving";
  if (violation) motion = "Requirement broken";
  else if (row.stopped) motion = "Fault stop requested";
  $("motion-state").textContent = motion;
  $("axis").setAttribute(
    "aria-label",
    "Tick " +
      row.tick +
      ". Actual position " +
      number(row.position / scale) +
      " counts. Encoder " +
      row.encoder +
      ". " +
      motion +
      ".",
  );
}

function installTrace(trace, name, initialTick = 0) {
  if (
    !Array.isArray(trace.samples) ||
    trace.samples.length === 0 ||
    !trace.verification
  ) {
    throw new Error("The engine returned an incomplete recording.");
  }
  setPlaying(false);
  state.trace = trace;
  state.name = name;
  $("view-name").textContent = name;
  $("source-note").textContent = state.recorded
    ? "Recorded C++ output · default settings"
    : "Evaluated by the C++ verifier";
  $("scrub").max = trace.samples.length - 1;
  const report = trace.verification;
  $("expected-stop").textContent = tickLabel(report.expected_stop);
  $("observed-stop").textContent = tickLabel(report.observed_stop);
  $("verification").classList.toggle("failed", !report.passed);
  $("verdict").textContent = report.passed
    ? "Verification passed"
    : "Violation detected";
  $("verification-title").textContent = report.passed
    ? "An independent second look."
    : "One tick makes a difference.";
  $("verification-note").textContent = report.passed
    ? report.expected_stop < 0
      ? "No stop-rule violation in this recorded window. Later behavior is outside this check."
      : "The recorded stop matches the deadline derived from commands and measurements."
    : report.violations[0].reason +
      ". Select the first violation to inspect the recorded decision.";
  $("verification-note").textContent +=
    " Rule: " + report.quiet_limit + " quiet intervals.";
  const first = report.violations[0];
  $("jump").disabled = !first;
  $("jump").textContent = first ? String(first.tick) : "—";
  $("violation-note").textContent = first
    ? "select to inspect"
    : "none in this window";
  $("engine-state").textContent = state.recorded
    ? "Recorded C++ results"
    : "C++ engine connected";
  setIndex(initialTick);
}

function useRecordedMode() {
  state.recorded = true;
  for (const id of [
    "fault-tick",
    "fault-slider",
    "speed",
    "ticks",
    "csv-file",
  ]) {
    $(id).disabled = true;
  }
  $("run").textContent = "Replay recorded example";
  document.querySelector('label[for="csv-file"]').textContent =
    "CSV import uses the local engine";
  $("source-note").textContent = "Recorded C++ output · default settings";
  $("scenario-note").textContent =
    descriptions[$("scenario").value] +
    " These examples use recorded C++ runs. Start the local viewer to change parameters or import a trace.";
}

function recordedTrace(route, payload) {
  useRecordedMode();
  if (!window.AXIALTRACE_RECORDINGS)
    throw new Error("The recorded-example bundle is missing.");
  if (route === "/api/replay")
    throw new Error("CSV import requires the local C++ engine.");
  const key = route === "/api/fixture" ? "fixture" : payload.scenario;
  const trace = window.AXIALTRACE_RECORDINGS.traces[key];
  if (!trace) throw new Error("This recorded example is unavailable.");
  return trace;
}

async function requestTrace(route, payload, name, initialTick = 0) {
  const token = ++state.request;
  setPlaying(false);
  error("");
  $("run").disabled = true;
  $("fixture").disabled = true;
  $("engine-state").textContent = "C++ engine running";
  try {
    if (state.recorded) {
      installTrace(recordedTrace(route, payload), name, initialTick);
      return;
    }
    const response = await fetch(route, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (token !== state.request) return;
    if (response.status === 404 && window.AXIALTRACE_RECORDINGS) {
      installTrace(recordedTrace(route, payload), name, initialTick);
      return;
    }
    const trace = await response.json();
    if (token !== state.request) return;
    if (!response.ok)
      throw new Error(trace.error || "The run could not be evaluated.");
    installTrace(trace, name, initialTick);
  } catch (failure) {
    if (token !== state.request) return;
    error(failure.message);
    $("engine-state").textContent = "Run unavailable";
  } finally {
    if (token === state.request) {
      $("run").disabled = false;
      $("fixture").disabled = false;
    }
  }
}

function parameters() {
  const ticks = $("ticks").valueAsNumber;
  const scenario = $("scenario").value;
  const fault = ["jam", "frozen"].includes(scenario)
    ? $("fault-tick").valueAsNumber
    : 0;
  const speed = $("speed").valueAsNumber;
  if (!Number.isInteger(ticks) || ticks < 1 || ticks > 2000) {
    throw new Error("Recording length must be between 1 and 2000 ticks.");
  }
  if (!Number.isInteger(fault) || fault < 0 || fault >= ticks) {
    throw new Error("The fault must start inside the recording.");
  }
  if (!Number.isInteger(speed) || speed < 100 || speed > 1000) {
    throw new Error("Speed must be between 100 and 1000 subcounts per tick.");
  }
  return { scenario: $("scenario").value, fault_tick: fault, ticks, speed };
}

$("run").addEventListener("click", () => {
  try {
    const input = parameters();
    requestTrace("/api/simulate", input, names[input.scenario]);
  } catch (failure) {
    error(failure.message);
  }
});
$("scenario").addEventListener("change", () => {
  const scenario = $("scenario").value;
  $("scenario-note").textContent = descriptions[scenario];
  $("speed").value = scenario === "slow" ? 100 : 1000;
  const fault = scenario === "jam" || scenario === "frozen";
  $("fault-tick").disabled = state.recorded || !fault;
  $("fault-slider").disabled = state.recorded || !fault;
  if (state.recorded) useRecordedMode();
});
$("fault-slider").addEventListener("input", () => {
  $("fault-tick").value = $("fault-slider").value;
});
$("fault-tick").addEventListener("input", () => {
  $("fault-slider").value = $("fault-tick").value;
});
$("ticks").addEventListener("input", () => {
  const last = Math.max(0, $("ticks").valueAsNumber - 1);
  $("fault-tick").max = last;
  $("fault-slider").max = last;
});
$("fixture").addEventListener("click", () => {
  requestTrace("/api/fixture", {}, "One-tick-late stop", 12);
});
$("csv-file").addEventListener("change", async (event) => {
  const file = event.target.files[0];
  if (!file) return;
  if (file.size > 2 * 1024 * 1024) {
    error("Choose a CSV trace smaller than 2 MiB.");
    event.target.value = "";
    return;
  }
  try {
    await requestTrace("/api/replay", { csv: await file.text() }, file.name);
  } catch (failure) {
    error("The file could not be read. " + failure.message);
  }
  event.target.value = "";
});
$("play").addEventListener("click", () => {
  if (!state.trace) return;
  if (state.index === state.trace.samples.length - 1) setIndex(0);
  setPlaying(!state.playing);
});
$("reset").addEventListener("click", () => {
  setPlaying(false);
  setIndex(0);
});
$("step").addEventListener("click", () => {
  setPlaying(false);
  setIndex(state.index + 1);
});
$("scrub").addEventListener("input", () => {
  setPlaying(false);
  setIndex(Number($("scrub").value));
});
$("jump").addEventListener("click", () => {
  if (!state.trace?.verification.violations.length) return;
  setPlaying(false);
  setIndex(state.trace.verification.violations[0].tick);
});
$("download").addEventListener("click", () => {
  if (!state.trace) return;
  const url = URL.createObjectURL(
    new Blob([state.trace.csv], { type: "text/csv;charset=utf-8" }),
  );
  const link = document.createElement("a");
  link.href = url;
  link.download =
    "axialtrace-" +
    state.name.toLowerCase().replace(/[^a-z0-9]+/g, "-") +
    ".csv";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

function prepareCanvas(id) {
  const canvas = $(id);
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  if (!width || !height) return null;
  const ratio = window.devicePixelRatio || 1;
  if (
    canvas.width !== Math.round(width * ratio) ||
    canvas.height !== Math.round(height * ratio)
  ) {
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round(height * ratio);
  }
  const context = canvas.getContext("2d");
  context.setTransform(ratio, 0, 0, ratio, 0, 0);
  context.clearRect(0, 0, width, height);
  return { context, width, height };
}

function drawAxis() {
  const surface = prepareCanvas("axis");
  if (!surface || !state.trace) return;
  const { context: ctx, width, height } = surface;
  const row = state.trace.samples[state.index];
  const scale = state.trace.subcounts_per_count;
  const unit = width * 0.0074;
  const project = (x, y, z) => [
    width * 0.09 + x * unit + y * unit * 0.52,
    height * 0.66 - x * unit * 0.16 + y * unit * 0.28 - z * unit * 0.9,
  ];
  function polygon(points, fill, stroke = "#74645130") {
    ctx.beginPath();
    points.forEach((point, index) => {
      if (index === 0) ctx.moveTo(...point);
      else ctx.lineTo(...point);
    });
    ctx.closePath();
    if (fill) {
      ctx.fillStyle = fill;
      ctx.fill();
    }
    if (stroke) {
      ctx.strokeStyle = stroke;
      ctx.lineWidth = 1;
      ctx.stroke();
    }
  }
  function box(x1, x2, y1, y2, z1, z2, top, front, side) {
    const p = project;
    polygon([p(x1, y1, z2), p(x2, y1, z2), p(x2, y2, z2), p(x1, y2, z2)], top);
    polygon(
      [p(x1, y2, z2), p(x2, y2, z2), p(x2, y2, z1), p(x1, y2, z1)],
      front,
    );
    polygon([p(x2, y1, z2), p(x2, y2, z2), p(x2, y2, z1), p(x2, y1, z1)], side);
  }
  // The drawing projects recorded values onto an isometric rail; it does not simulate motion.
  ctx.save();
  ctx.filter = "blur(14px)";
  polygon(
    [
      project(-1, 0, -4),
      project(103, 0, -4),
      project(103, 24, -4),
      project(-1, 24, -4),
    ],
    "#493a2924",
    null,
  );
  ctx.restore();
  box(0, 100, 0, 20, 0, 3, "#ddd4c5", "#a99b87", "#b8a994");
  for (const y of [3, 15]) {
    box(2, 98, y, y + 2.3, 3, 6, "#eeeae0", "#8e8a80", "#aaa79d");
    ctx.beginPath();
    ctx.moveTo(...project(3, y + 0.8, 6));
    ctx.lineTo(...project(97, y + 0.8, 6));
    ctx.strokeStyle = "#fffdfa";
    ctx.stroke();
  }
  box(1, 4, 0, 20, 3, 8, "#6b635b", "#443e39", "#524a43");
  box(96, 99, 0, 20, 3, 8, "#6b635b", "#443e39", "#524a43");
  const position = Math.max(0, Math.min(100, row.position / scale));
  const measured = Math.max(0, Math.min(100, row.encoder));
  const carriage = position;
  box(
    carriage - 5,
    carriage + 5,
    1,
    19,
    6,
    10,
    "#b7a17e",
    "#776344",
    "#97805a",
  );
  box(
    carriage - 3.5,
    carriage + 3.5,
    4,
    16,
    10,
    12,
    "#dcccb0",
    "#ad9673",
    "#c5b18e",
  );
  for (const y of [6, 14]) {
    for (const offset of [-2.2, 2.2]) {
      const point = project(carriage + offset, y, 12.2);
      ctx.beginPath();
      ctx.ellipse(
        point[0],
        point[1],
        Math.max(1.4, unit * 0.35),
        Math.max(0.9, unit * 0.2),
        -0.1,
        0,
        Math.PI * 2,
      );
      ctx.fillStyle = "#71634f";
      ctx.fill();
    }
  }
  // Markers identify the exact recorded position of the carriage and sensor.
  const actualPoint = project(position, 10, 14);
  ctx.beginPath();
  ctx.arc(actualPoint[0], actualPoint[1], 3, 0, Math.PI * 2);
  ctx.fillStyle = "#86663b";
  ctx.fill();
  const measuredPoint = project(measured, 10, 19);
  ctx.beginPath();
  ctx.moveTo(...project(measured, 10, 6));
  ctx.lineTo(measuredPoint[0], measuredPoint[1] - 12);
  ctx.strokeStyle = "#698f9d";
  ctx.setLineDash([3, 3]);
  ctx.stroke();
  ctx.setLineDash([]);
  ctx.beginPath();
  ctx.arc(measuredPoint[0], measuredPoint[1] - 12, 4, 0, Math.PI * 2);
  ctx.fillStyle = "#698f9d";
  ctx.fill();
  const target = project(row.target, 10, 6);
  ctx.beginPath();
  ctx.moveTo(...project(row.target, 1, 7));
  ctx.lineTo(...project(row.target, 19, 7));
  ctx.strokeStyle = "#9e8a6e70";
  ctx.setLineDash([4, 4]);
  ctx.stroke();
  ctx.setLineDash([]);
  ctx.font = "11px system-ui";
  ctx.fillStyle = "#7c6e5d";
  ctx.textAlign = "center";
  ctx.fillText("TARGET", target[0], target[1] - 12);
  ctx.fillText("0", ...project(1, 26, 0));
  ctx.fillText("100 counts", ...project(98, 26, 0));
}

function drawChart() {
  const surface = prepareCanvas("chart");
  if (!surface || !state.trace) return;
  const { context: ctx, width, height } = surface;
  const { samples, subcounts_per_count: scale, verification } = state.trace;
  const left = 35,
    right = width - 12,
    top = 9,
    bottom = height - 26;
  let min = 0,
    max = 2;
  for (const row of samples) {
    min = Math.min(min, row.encoder, row.position / scale);
    max = Math.max(max, row.encoder, row.position / scale);
  }
  const range = max - min;
  max += range * 0.12;
  const x = (tick) =>
    left + (tick / Math.max(1, samples.length - 1)) * (right - left);
  const y = (position) =>
    bottom - ((position - min) / (max - min)) * (bottom - top);
  ctx.font = "10px ui-monospace, monospace";
  ctx.textAlign = "right";
  ctx.fillStyle = "#958a7d";
  for (let i = 0; i <= 3; ++i) {
    const value = min + ((max - min) * i) / 3;
    const yy = y(value);
    ctx.strokeStyle = "#e9e3da";
    ctx.beginPath();
    ctx.moveTo(left, yy);
    ctx.lineTo(right, yy);
    ctx.stroke();
    ctx.fillText(number(Math.round(value * 10) / 10), left - 7, yy + 3);
  }
  ctx.textAlign = "center";
  for (let i = 0; i <= 4; ++i) {
    const tick = Math.round(((samples.length - 1) * i) / 4);
    ctx.fillText(String(tick), x(tick), height - 7);
  }
  const cursorX = x(state.index);
  ctx.fillStyle = "#d7c8ad22";
  ctx.fillRect(left, top, cursorX - left, bottom - top);
  function series(key, divisor, color, steps = false) {
    ctx.beginPath();
    for (let i = 0; i < samples.length; ++i) {
      const row = samples[i];
      if (i === 0) ctx.moveTo(x(row.tick), y(row[key] / divisor));
      else {
        if (steps) ctx.lineTo(x(row.tick), y(samples[i - 1][key] / divisor));
        ctx.lineTo(x(row.tick), y(row[key] / divisor));
      }
    }
    ctx.strokeStyle = color;
    ctx.lineWidth = 1.9;
    ctx.stroke();
  }
  series("position", scale, "#b69a70");
  series("encoder", 1, "#698f9d", true);
  const first = verification.violations[0];
  if (first) {
    ctx.strokeStyle = "#b56a52";
    ctx.setLineDash([3, 3]);
    ctx.beginPath();
    ctx.moveTo(x(first.tick), top);
    ctx.lineTo(x(first.tick), bottom);
    ctx.stroke();
    ctx.setLineDash([]);
  }
  ctx.strokeStyle = "#51423899";
  ctx.beginPath();
  ctx.moveTo(cursorX, top);
  ctx.lineTo(cursorX, bottom);
  ctx.stroke();
  const row = samples[state.index];
  for (const [value, color] of [
    [row.position / scale, "#b69a70"],
    [row.encoder, "#698f9d"],
  ]) {
    ctx.beginPath();
    ctx.arc(cursorX, y(value), 3.3, 0, Math.PI * 2);
    ctx.fillStyle = color;
    ctx.fill();
  }
}

function draw() {
  drawAxis();
  drawChart();
}
new ResizeObserver(draw).observe($("lab"));

function frame(time) {
  const elapsed = Math.min(100, time - (state.lastFrame || time));
  state.lastFrame = time;
  if (state.playing && state.trace) {
    state.elapsed += elapsed;
    const interval = state.trace.step_us / 1000 / Number($("playback").value);
    const steps = Math.floor(state.elapsed / interval);
    if (steps > 0) {
      state.elapsed -= steps * interval;
      setIndex(state.index + steps);
      if (state.index === state.trace.samples.length - 1) setPlaying(false);
    }
  }
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
requestTrace("/api/simulate", parameters(), names.frozen, 19);

// Guided examples use the same trace-loading path as the lab controls.
document.querySelectorAll("[data-demo]").forEach((button) => {
  button.addEventListener("click", async () => {
    const scenario = button.dataset.demo;
    if (scenario === "fixture") {
      await requestTrace("/api/fixture", {}, "One-tick-late stop", 12);
    } else {
      $("scenario").value = scenario;
      $("scenario").dispatchEvent(new Event("change"));
      $("fault-tick").value = 7;
      $("fault-slider").value = 7;
      $("ticks").value = 64;
      await requestTrace("/api/simulate", parameters(), names[scenario], 19);
    }
    $("lab").scrollIntoView({ block: "start" });
    $("play").focus({ preventScroll: true });
  });
});
