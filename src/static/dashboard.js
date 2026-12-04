const byId = (id) => document.getElementById(id);
const form = byId("settings");
const runButton = form.querySelector("button[type=submit]");
const chart = byId("chart");
const context = chart.getContext("2d");
const filter = byId("filter");
const view = byId("view");
const series = {
  nsga2: { label: "NSGA-II", color: "#b9e49b", radius: 7, dash: [] },
  aco: { label: "ACO", color: "#77d9d3", radius: 5, dash: [6, 4] },
  pso: { label: "PSO", color: "#ffc17e", radius: 3, dash: [2, 4] },
};
const number = new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 });
let results = [];
const visibleSeries = new Set();
let workload;
let selected;

function status(message, state = "") {
  byId("status").textContent = message;
  byId("status").className = ["status", state].filter(Boolean).join(" ");
}

function updateControls() {
  const method = form.elements.algorithm.value;
  const hidden = method === "aco" || method === "pso";
  byId("genetic-settings").hidden = hidden;
  form.elements.selection.disabled = hidden;
  form.elements.mutation_rate.disabled = hidden;
}

function showAssignment(solution, button) {
  const details = byId("assignment");
  const existing = byId("solutions").querySelector('[aria-pressed="true"]');
  if (existing) existing.setAttribute("aria-pressed", "false");
  if (selected === solution) {
    selected = undefined;
    details.hidden = true;
  } else {
    selected = solution;
    button.setAttribute("aria-pressed", "true");
    const title = document.createElement("h3");
    title.textContent = "Task assignments";
    const list = document.createElement("ul");
    for (const [task, node] of solution.assignment.entries()) {
      const item = document.createElement("li");
      const fog = node < workload.fog_nodes.length;
      const index = fog ? node + 1 : node - workload.fog_nodes.length + 1;
      item.textContent = `Task ${task + 1} → ${fog ? "Fog" : "Cloud"} ${index}`;
      list.append(item);
    }
    details.replaceChildren(title, list);
    details.hidden = false;
  }
  drawChart();
}

function updateTable() {
  const body = byId("solutions");
  body.replaceChildren();
  selected = undefined;
  byId("assignment").hidden = true;
  const visible = results.filter(({ algorithm }) => filter.value === "all" || filter.value === algorithm);
  for (const { algorithm, front } of visible) {
    for (const [index, solution] of front.entries()) {
      const row = body.insertRow();
      row.insertCell().textContent = series[algorithm].label;
      row.insertCell().textContent = number.format(solution.delay);
      row.insertCell().textContent = number.format(solution.energy);
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = `Schedule ${index + 1}`;
      button.setAttribute("aria-label", `Inspect ${series[algorithm].label} schedule ${index + 1}`);
      button.setAttribute("aria-pressed", "false");
      button.addEventListener("click", () => showAssignment(solution, button));
      row.insertCell().append(button);
    }
  }
  if (!body.rows.length) {
    const cell = body.insertRow().insertCell();
    cell.colSpan = 4;
    cell.className = "muted";
    cell.textContent = results.length ? "No feasible schedules found for this selection." : "Run an optimizer to see schedules.";
  }
  drawChart();
}

function renderResults(data) {
  results = data.results ?? [data];
  visibleSeries.clear();
  workload = data.workload;
  byId("task-count").textContent = workload.tasks.length;
  byId("fog-count").textContent = workload.fog_nodes.length;
  byId("cloud-count").textContent = workload.cloud_nodes.length;
  byId("workload").hidden = false;
  const front = results.flatMap((result) => result.front);
  byId("metrics").hidden = false;
  byId("lowest-delay").textContent = front.length ? number.format(Math.min(...front.map(({ delay }) => delay))) : "—";
  byId("lowest-energy").textContent = front.length ? number.format(Math.min(...front.map(({ energy }) => energy))) : "—";
  byId("solution-count").textContent = number.format(front.length);
  byId("legend").replaceChildren();
  filter.replaceChildren(new Option("All optimizers", "all"));
  for (const { algorithm } of results) {
    const { label, color } = series[algorithm];
    filter.add(new Option(label, algorithm));
    const item = document.createElement("button");
    item.type = "button";
    item.dataset.algorithm = algorithm;
    item.setAttribute("aria-pressed", "true");
    const swatch = document.createElement("i");
    swatch.style.setProperty("--series", color);
    item.append(swatch, label);
    byId("legend").append(item);
    visibleSeries.add(algorithm);
  }
  updateLegend();
  filter.disabled = results.length === 1;
  updateTable();
  status(front.length ? `Run complete · seed ${data.seed}` : "No feasible schedules found", "complete");
}

function updateLegend() {
  for (const button of byId("legend").querySelectorAll("button")) {
    const visible = visibleSeries.has(button.dataset.algorithm);
    button.setAttribute("aria-pressed", String(visible));
    button.setAttribute("aria-disabled", String(visible && visibleSeries.size === 1));
  }
}

function drawChart() {
  const { width, height } = chart.getBoundingClientRect();
  const ratio = window.devicePixelRatio || 1;
  chart.width = Math.round(width * ratio);
  chart.height = Math.round(height * ratio);
  context.setTransform(ratio, 0, 0, ratio, 0, 0);

  const frontier = view.value === "front";
  const delay = view.value === "best_delay";
  const title = frontier ? "Pareto frontier" : delay ? "Delay by generation" : "Energy by generation";
  byId("chart-title").textContent = title;
  byId("chart-hint").textContent = frontier
    ? "Each point is a feasible schedule. Lower is better on both axes."
    : "Each line tracks the best feasible value per generation. Gaps indicate no feasible schedule.";
  const datasets = results.filter(({ algorithm }) => visibleSeries.has(algorithm))
    .map(({ algorithm, front, history }) => ({
    ...series[algorithm],
    points: frontier
      ? front.map((solution) => ({ x: solution.delay, y: solution.energy, solution }))
      : history.map((step) => ({ x: step.generation, y: step[view.value] })),
  }));
  const coordinates = datasets.flatMap(({ points }) => points);
  const valid = coordinates.filter(({ y }) => y !== null);
  const empty = byId("empty");
  empty.hidden = valid.length > 0;
  if (!valid.length) {
    if (results.length) empty.textContent = "No feasible schedules in this view. Try a workload with more capacity.";
    return;
  }

  const left = width < 420 ? 60 : 70;
  const right = width - 24;
  const bottom = height - 47;
  const top = 21;
  const minX = Math.min(...coordinates.map(({ x }) => x));
  const maxX = Math.max(...coordinates.map(({ x }) => x));
  const minY = Math.min(...valid.map(({ y }) => y));
  const maxY = Math.max(...valid.map(({ y }) => y));
  const paddingX = frontier ? ((maxX - minX) * .07 || Math.max(minX * .03, .01)) : 0;
  const paddingY = (maxY - minY) * .08 || Math.max(minY * .06, .01);
  const x0 = minX - paddingX;
  const x1 = maxX + paddingX;
  const y0 = Math.max(0, minY - paddingY);
  const y1 = maxY + paddingY;
  const xAt = (x) => x0 === x1 ? (left + right) / 2 : left + (x - x0) * (right - left) / (x1 - x0);
  const yAt = (y) => bottom - (y - y0) * (bottom - top) / (y1 - y0);

  context.font = '12px "Segoe UI", sans-serif';
  const style = getComputedStyle(chart);
  context.strokeStyle = style.getPropertyValue("--plot-grid").trim();
  context.fillStyle = style.getPropertyValue("--muted").trim();
  context.lineWidth = 1;
  for (let tick = 0; tick <= 4; tick++) {
    const yValue = y0 + (y1 - y0) * tick / 4;
    const y = yAt(yValue);
    context.beginPath();
    context.moveTo(left, y);
    context.lineTo(right, y);
    context.stroke();
    context.textAlign = "right";
    context.fillText(number.format(yValue), left - 8, y + 4, left - 24);
  }
  const tickCount = frontier ? (width < 420 ? 3 : 5) : Math.min(5, maxX - minX + 1);
  for (let tick = 0; tick < tickCount; tick++) {
    const value = tickCount === 1 ? x0 : x0 + (x1 - x0) * tick / (tickCount - 1);
    const label = frontier ? value : Math.round(value);
    const x = xAt(label);
    context.beginPath();
    context.moveTo(x, top);
    context.lineTo(x, bottom);
    context.stroke();
    context.textAlign = "center";
    context.fillText(number.format(label), x, bottom + 17, 65);
  }
  context.textAlign = "center";
  context.fillText(frontier ? "Total delay" : "Generation", (left + right) / 2, height - 9);
  context.save();
  context.translate(15, (top + bottom) / 2);
  context.rotate(-Math.PI / 2);
  context.fillText(frontier || !delay ? "Total energy" : "Total delay", 0, 0);
  context.restore();

  for (const { color, radius, dash, points } of datasets) {
    context.fillStyle = color;
    context.strokeStyle = color;
    if (!frontier) {
      let connected = false;
      context.beginPath();
      context.lineWidth = 2;
      context.setLineDash(dash);
      for (const { x, y } of points) {
        if (y === null) {
          connected = false;
          continue;
        }
        if (connected) context.lineTo(xAt(x), yAt(y));
        else context.moveTo(xAt(x), yAt(y));
        connected = true;
      }
      context.stroke();
      context.setLineDash([]);
    }
    for (const { x, y } of points) {
      if (y === null) continue;
      context.beginPath();
      context.arc(xAt(x), yAt(y), frontier ? radius : 2, 0, 2 * Math.PI);
      if (frontier && results.length > 1 && radius > 3) {
        context.lineWidth = 1.6;
        context.stroke();
      } else {
        context.fill();
      }
    }
  }
  if (frontier && selected && valid.some(({ solution }) => solution === selected)) {
    context.beginPath();
    context.arc(xAt(selected.delay), yAt(selected.energy), 10, 0, 2 * Math.PI);
    context.lineWidth = 1.5;
    context.strokeStyle = "#f1effa";
    context.stroke();
  }
}

async function run() {
  const error = byId("error");
  error.hidden = true;
  const algorithm = form.elements.algorithm.value;
  const payload = Object.fromEntries(["seed", "pop_size", "generations"].map((key) =>
    [key, form.elements[key].valueAsNumber],
  ));
  if (!form.elements.selection.disabled) {
    payload.selection = form.elements.selection.value;
    payload.mutation_rate = form.elements.mutation_rate.valueAsNumber;
  }
  runButton.disabled = true;
  status("Optimization running");
  try {
    const custom = form.elements.workload.value.trim();
    if (custom) {
      try {
        payload.workload = JSON.parse(custom);
      } catch {
        throw new Error("Enter valid JSON for the custom workload.");
      }
    }
    if (algorithm !== "compare") payload.algorithm = algorithm;
    const response = await fetch(algorithm === "compare" ? "/compare" : "/optimize", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      const issue = Array.isArray(body.detail) && body.detail[0];
      throw new Error(issue
        ? `${issue.loc.slice(1).join(".")}: ${issue.msg}`
        : `The scheduler returned HTTP ${response.status}. Try running again.`);
    }
    renderResults(await response.json());
  } catch (failure) {
    error.textContent = failure instanceof TypeError
      ? "Could not reach the scheduler. Check that FastAPI is running and try again."
      : failure.message;
    error.hidden = false;
    if (!results.length) byId("empty").textContent = "Adjust the settings or try the run again.";
    status("Run failed", "failed");
  } finally {
    runButton.disabled = false;
  }
}

form.addEventListener("change", updateControls);
form.addEventListener("submit", (event) => {
  event.preventDefault();
  if (!runButton.disabled) run();
});
view.addEventListener("change", drawChart);
filter.addEventListener("change", updateTable);
byId("legend").addEventListener("click", (event) => {
  const button = event.target.closest("button[data-algorithm]");
  if (!button || button.getAttribute("aria-disabled") === "true") return;
  const algorithm = button.dataset.algorithm;
  if (visibleSeries.has(algorithm)) visibleSeries.delete(algorithm);
  else visibleSeries.add(algorithm);
  updateLegend();
  drawChart();
});
new ResizeObserver(drawChart).observe(chart);
updateTable();
run();
