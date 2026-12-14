"use strict";
const byId = id => document.getElementById(id);
const gib = bytes => (bytes / 1024 ** 3).toFixed(2);
const number = (value, unit) => Number.isFinite(value) ? value.toFixed(1) + unit : "Unavailable";
let stream, lastSample = 0, ledgerKey, expectedInterval = 1000, benchmarkShown = false;
const history = [];

function gauge(id, label, percent) {
  byId(id).textContent = label;
  const bar = byId(id + "-bar");
  if (Number.isFinite(percent)) bar.value = percent;
  else bar.removeAttribute("value");
}

function showLedger(ledger) {
  const key = JSON.stringify(ledger);
  if (key === ledgerKey) return;
  ledgerKey = key;
  byId("job-status").textContent = ledger.available ?
    (ledger.jobs.length ? "Latest attempts" : "No jobs recorded") : "Ledger unavailable";
  byId("job-rows").replaceChildren(...ledger.jobs.map(job => {
    const row = document.createElement("tr");
    for (const value of [job.id.slice(0, 12), job.recipe, job.backend.toUpperCase(),
      job.state, job.percent === null ? "Unavailable" : job.percent + "%", job.files.join(", ") || "—"]) {
      const cell = row.insertCell();
      cell.textContent = value;
    }
    row.cells[0].title = job.id;
    return row;
  }));
  byId("events").replaceChildren(...ledger.events.map(event => {
    const item = document.createElement("li");
    item.textContent = `${event.utc} UTC · ${event.job_id.slice(0, 12)} · Attempt ${event.attempt} · ${event.event}`;
    return item;
  }));
}

function update(event) {
  const sample = JSON.parse(event.data);
  const gpu = sample.gpu.adapters[0] || {};
  const ram = sample.ram;
  lastSample = Date.parse(sample.sampled_utc);
  expectedInterval = sample.interval_seconds * 1000;
  byId("connection").textContent = "Live";
  gauge("cpu", number(sample.cpu_percent, "%"), sample.cpu_percent);
  gauge("ram", ram ? `${gib(ram.host_used_bytes)} / ${gib(ram.host_total_bytes)} GiB` : "Unavailable",
    ram && 100 * ram.host_used_bytes / ram.host_total_bytes);
  gauge("gpu", number(gpu.gpu_percent, "%"), gpu.gpu_percent);
  const memory = Number.isFinite(gpu.global_used_mib) && gpu.capacity_mib > 0;
  gauge("vram", memory ? `${gpu.global_used_mib} / ${gpu.capacity_mib} MiB` : "Unavailable",
    memory ? 100 * gpu.global_used_mib / gpu.capacity_mib : null);
  byId("temperature").textContent = number(gpu.temperature_c, " °C");
  byId("power").textContent = number(gpu.power_watts, " W");
  byId("adapter").textContent = gpu.name || "";
  byId("sample").textContent = `Sampled ${new Date(lastSample).toLocaleTimeString()} · Windows host counters · ${sample.gpu.source || "GPU source unavailable"}`;
  showLedger(sample.ledger);
  const residency = Object.entries(sample.residency);
  if (residency.length) {
    byId("residency").textContent = "Fixture textures · " + residency.map(([mode, kib]) =>
      mode.replaceAll("_", " ") + " " + (kib === null ? "Unavailable" : number(kib / 1024, " MiB"))).join(" · ");
  }
  showBenchmark(sample.benchmark);
  const canvas = byId("history");
  const chart = canvas.getContext("2d");
  history.push(gpu.gpu_percent);
  if (history.length > 60) history.shift();
  chart.clearRect(0, 0, canvas.width, canvas.height);
  chart.beginPath();
  let drawing = false;
  history.forEach((value, index) => {
    if (!Number.isFinite(value)) { drawing = false; return; }
    const point = [index * (canvas.width - 1) / 59, (1 - value / 100) * (canvas.height - 2)];
    if (drawing) chart.lineTo(...point);
    else chart.moveTo(...point);
    drawing = true;
  });
  chart.strokeStyle = "#67df9e";
  chart.lineWidth = 2;
  chart.stroke();
}

function showBenchmark(trials) {
  if (benchmarkShown || !trials.length) return;
  benchmarkShown = true;
  byId("benchmark-status").textContent = "Historical PerformanceLab receipt";
  byId("benchmark-rows").replaceChildren(...trials.map(trial => {
    const row = document.createElement("tr");
    for (const value of [trial.profile.replaceAll("_", " "), trial.cycle, number(trial.peak_mib, " MiB"),
      number(trial.average_mib, " MiB"), number(trial.final_mib, " MiB"),
      number(trial.final_delta_mib, " MiB"), number(trial.peak_budget_percent, "%"),
      number(trial.slate_tick_hz, " Hz"), number(trial.presented_fps, " FPS")]) {
      row.insertCell().textContent = value;
    }
    return row;
  }));
}

function connect() {
  if (stream) stream.close();
  stream = null;
  if (document.hidden) return;
  stream = new EventSource("/events");
  stream.onmessage = update;
  stream.onerror = () => { byId("connection").textContent = "Disconnected · last sample shown"; };
}

document.addEventListener("visibilitychange", connect);
setInterval(() => {
  if (!document.hidden && lastSample && Date.now() - lastSample > 3 * expectedInterval + 2000)
    byId("connection").textContent = "Stale · last sample shown";
}, 1000);
connect();
