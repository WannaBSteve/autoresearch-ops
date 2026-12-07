"use strict";

let latest = {runs: [], agents: [], resources: [], sources: [], errors: []};
let selectedRun = null;
const labels = {planned: "待运行", running: "运行中", succeeded: "已完成", failed: "失败", cancelled: "已取消", unknown: "未知", active: "活跃", idle: "空闲", blocked: "受阻", done: "完成", stale: "已过期"};
const $ = (id) => document.getElementById(id);

function node(tag, className = "", content = "") {
  const item = document.createElement(tag);
  if (className) item.className = className;
  item.textContent = content == null ? "" : String(content);
  return item;
}

function when(value) {
  if (!value) return "未记录";
  const time = typeof value === "number" ? value * 1000 : Date.parse(value);
  if (!Number.isFinite(time)) return "时间未知";
  const seconds = Math.max(0, Math.round((Date.now() - time) / 1000));
  if (seconds < 60) return `${seconds} 秒前`;
  if (seconds < 3600) return `${Math.floor(seconds / 60)} 分钟前`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)} 小时前`;
  return new Date(time).toLocaleString("zh-CN");
}

function stale(record) {
  const time = Date.parse(record.observed_at || "");
  return Number.isFinite(time) && Date.now() - time > 120000;
}

function displayStatus(record) {
  if (stale(record) && ["running", "active"].includes(record.status)) return "stale";
  return record.status || "unknown";
}

function badge(status) {
  return node("span", `badge ${status}`, labels[status] || status);
}

function inProject(record) {
  const project = $("project-filter").value;
  return !project || record.project === project;
}

function scopedAgents() { return (latest.agents || []).filter(inProject); }

function renderSummary() {
  const runs = (latest.runs || []).filter(inProject);
  const values = [
    ["运行中", runs.filter((r) => displayStatus(r) === "running").length, "running"],
    ["已完成", runs.filter((r) => r.status === "succeeded").length, "succeeded"],
    ["失败", runs.filter((r) => r.status === "failed").length, "failed"],
    ["待运行", runs.filter((r) => r.status === "planned").length, "planned"],
    ["需要决策", scopedAgents().filter((a) => a.decision).length, "decision"],
  ];
  $("summary").replaceChildren(...values.map(([name, count, type]) => {
    const box = node("div", `metric ${type}`);
    box.append(node("strong", "", count), node("span", "", name));
    return box;
  }));
}

function sortedRuns() {
  return [...(latest.runs || [])].filter(inProject).sort((a, b) => Date.parse(b.observed_at || 0) - Date.parse(a.observed_at || 0));
}

function renderMatrix() {
  const runs = sortedRuns();
  const benches = [...new Set(runs.map((r) => r.benchmark || "未分类"))].sort();
  const rows = [...new Set(runs.map((r) => `${r.model || "未记录"}\u0000${r.preset || "默认"}`))].sort();
  const heading = node("tr");
  heading.append(node("th", "", "模型 / 配置"), ...benches.map((bench) => node("th", "", bench)));
  $("matrix-head").replaceChildren(heading);
  if (!rows.length) {
    const cell = node("td", "empty", "暂无运行记录。先用 record-run 写入计划组合，或连接 Nirvana 只读探针。");
    cell.colSpan = 2;
    const line = node("tr"); line.append(cell);
    $("matrix-body").replaceChildren(line);
    return;
  }
  $("matrix-body").replaceChildren(...rows.map((key) => {
    const [model, preset] = key.split("\u0000");
    const line = node("tr");
    const title = node("td", "matrix-label");
    title.append(node("strong", "", model), node("small", "", preset));
    line.append(title);
    for (const bench of benches) {
      const cell = node("td");
      const run = runs.find((item) => (item.model || "未记录") === model && (item.preset || "默认") === preset && (item.benchmark || "未分类") === bench);
      if (run) {
        const status = displayStatus(run);
        const button = node("button", `matrix-cell has-run ${status}`, labels[status] || status);
        button.type = "button";
        button.title = `查看 ${run.id}`;
        button.addEventListener("click", () => openDetail(run.id));
        cell.append(button);
      } else cell.append(node("span", "matrix-cell", "—"));
      line.append(cell);
    }
    return line;
  }));
}

function renderRuns() {
  const query = $("search").value.trim().toLowerCase();
  const filter = $("status-filter").value;
  const runs = sortedRuns().filter((run) => {
    const haystack = [run.id, run.model, run.preset, run.benchmark, run.rq, run.stage].join(" ").toLowerCase();
    return haystack.includes(query) && (!filter || run.status === filter);
  });
  $("run-count").textContent = `${runs.length} 条`;
  if (!runs.length) {
    const row = node("tr"), cell = node("td", "empty", "当前筛选下没有运行记录。");
    cell.colSpan = 4; row.append(cell); $("run-body").replaceChildren(row); return;
  }
  $("run-body").replaceChildren(...runs.map((run) => {
    const row = node("tr");
    const first = node("td");
    const link = node("button", "run-link", run.id);
    link.type = "button";
    link.addEventListener("click", () => openDetail(run.id));
    first.append(link, node("span", "subline", run.stage || run.rq || "—"));
    const combo = node("td", "", run.model || "未记录");
    combo.append(node("span", "subline", `${run.preset || "默认"} · ${run.benchmark || "未分类"}`));
    const state = node("td"); state.append(badge(displayStatus(run)));
    row.append(first, combo, state, node("td", "", when(run.observed_at)));
    return row;
  }));
}

function renderAgents() {
  const agents = scopedAgents();
  if (!agents.length) { $("agent-list").replaceChildren(node("div", "empty", "暂无 Agent 心跳。Agent 可通过 record-agent 写入当前任务和待决策事项。")); return; }
  $("agent-list").replaceChildren(...agents.map((agent) => {
    const card = node("div", "agent-card"), line = node("div", "agent-line");
    line.append(node("span", "agent-name", agent.name || agent.id), badge(displayStatus(agent)));
    card.append(line, node("p", "", agent.task || "未写入当前任务"), node("small", "", `更新：${when(agent.observed_at)}${agent.task_id ? ` · Task ${agent.task_id.slice(0, 8)}` : ""}`));
    if (agent.decision) card.append(node("div", "decision-box", `待你决定：${agent.decision}`));
    return card;
  }));
}

function renderResources() {
  const resources = (latest.resources || []).filter(inProject);
  if (!resources.length) { $("resource-list").replaceChildren(node("div", "empty", "尚无资源采样。连接远端探针后显示设备利用率。")); return; }
  $("resource-list").replaceChildren(...resources.map((resource) => {
    const card = node("div", "resource-card"), line = node("div", "resource-line");
    line.append(node("span", "resource-name", resource.host || resource.id),
                node("span", `badge ${stale(resource) ? "stale" : "active"}`, stale(resource) ? "已过期" : "已采样"));
    card.append(line, node("small", "", `采样：${when(resource.observed_at)}`));
    if (!resource.gpus || !resource.gpus.length) card.append(node("p", "", "设备指标不可用"));
    for (const gpu of resource.gpus || []) {
      const item = node("div", "gpu-row"), info = node("div", "gpu-info");
      const util = gpu.util_percent == null ? "?" : gpu.util_percent;
      const recent = (resource.samples || []).filter((sample) => Date.now() - Date.parse(sample.at) < 600000)
        .flatMap((sample) => sample.gpus || []).filter((sample) => sample.index === gpu.index && sample.util_percent != null);
      const average = recent.length >= 3 ? Math.round(recent.reduce((sum, sample) => sum + sample.util_percent, 0) / recent.length) : null;
      info.append(node("span", "", `PPU ${gpu.index} · 当前 ${util}%${average == null ? "" : ` · 10m均值 ${average}%`}`), node("span", "", `${Math.round(gpu.used_mib / 1024)} / ${Math.round(gpu.total_mib / 1024)} GiB`));
      const bar = node("div", "bar"), fill = node("i");
      fill.style.width = `${Math.min(100, Math.max(0, gpu.util_percent || 0))}%`;
      bar.append(fill); item.append(info, bar); card.append(item);
    }
    return card;
  }));
}

function detailRow(list, name, value, path = false) {
  list.append(node("dt", "", name), node("dd", path ? "path-value" : "", value || "未记录"));
}

function renderDetail() {
  const run = (latest.runs || []).find((item) => item.id === selectedRun);
  if (!run) { closeDetail(); return; }
  const content = $("detail-content");
  const title = node("h2", "", run.id);
  const status = badge(displayStatus(run));
  const basics = node("section", "detail-section"), grid = node("dl", "detail-grid");
  basics.append(node("h3", "", "运行信息"));
  for (const [name, key] of [["项目", "project"], ["研究问题", "rq"], ["模型", "model"], ["配置", "preset"], ["Benchmark", "benchmark"], ["阶段", "stage"], ["主机", "host"]]) detailRow(grid, name, run[key]);
  detailRow(grid, "最后观测", when(run.observed_at));
  if (run.pid) detailRow(grid, "进程 PID", `${run.pid} (${run.pid_alive ? "存活" : "未运行"})`);
  basics.append(grid);
  const paths = node("section", "detail-section"), pathGrid = node("dl", "detail-grid");
  paths.append(node("h3", "", "配置 / 日志 / 结果路径"));
  for (const [name, key] of [["配置", "config_path"], ["日志", "log_path"], ["结果", "result_path"]]) {
    const value = key === "result_path" && run.result_exists === false ? `${run[key] || "未记录"}（尚未生成）` : run[key];
    detailRow(pathGrid, name, value, true);
  }
  paths.append(pathGrid);
  const config = node("section", "detail-section");
  config.append(node("h3", "", "配置快照（上限 8 KiB）"), node("pre", "log-tail", run.config_preview || "暂无配置快照；路径见上方。"));
  const log = node("section", "detail-section"); log.append(node("h3", "", "日志末尾（上限 16 KiB）"), node("pre", "log-tail", run.log_tail || "暂无日志快照。可按上方路径在实验主机查看原文件。"));
  content.replaceChildren(title, status);
  if (run.reason) content.append(node("p", "warning", run.reason));
  if (run.progress && Object.keys(run.progress).length) content.append(node("p", "subline", Object.entries(run.progress).map(([key, value]) => `${key}: ${value}`).join(" · ")));
  content.append(basics, paths, config, log);
}

function openDetail(id) { selectedRun = id; renderDetail(); $("detail").hidden = false; $("detail-backdrop").hidden = false; }
function closeDetail() { selectedRun = null; $("detail").hidden = true; $("detail-backdrop").hidden = true; }

async function refresh() {
  try {
    const response = await fetch("/api/snapshot", {cache: "no-store"});
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    latest = await response.json();
    const previousProject = $("project-filter").value;
    const projects = [...new Set([...(latest.runs || []), ...(latest.agents || [])].map((item) => item.project).filter(Boolean))].sort();
    const allProjects = node("option", "", "全部项目"); allProjects.value = "";
    $("project-filter").replaceChildren(allProjects, ...projects.map((project) => {
      const option = node("option", "", project); option.value = project; return option;
    }));
    $("project-filter").value = projects.includes(previousProject) ? previousProject : "";
    const source = (!$("project-filter").value || $("project-filter").value === "nirvana") ? (latest.sources || []).find((item) => item.id === "nirvana") : null;
    const healthy = !source || (source.status === "connected" && !stale(source));
    $("connection").className = `connection${healthy ? "" : " error"}`;
    $("connection").textContent = source ? (healthy ? "Nirvana 远端已连接" : "Nirvana 数据连接异常 / 过期") : "状态目录已连接";
    $("refreshed").textContent = `页面更新：${new Date().toLocaleTimeString("zh-CN")} · ${(latest.errors || []).length} 个记录错误`;
    renderSummary(); renderMatrix(); renderRuns(); renderAgents(); renderResources();
    if (selectedRun) renderDetail();
  } catch (error) {
    $("connection").className = "connection error";
    $("connection").textContent = `无法读取状态：${error.message}`;
  }
}

$("search").addEventListener("input", renderRuns);
$("status-filter").addEventListener("change", renderRuns);
$("project-filter").addEventListener("change", () => { renderSummary(); renderMatrix(); renderRuns(); renderAgents(); renderResources(); });
$("close-detail").addEventListener("click", closeDetail);
$("detail-backdrop").addEventListener("click", closeDetail);
document.addEventListener("keydown", (event) => { if (event.key === "Escape") closeDetail(); });
refresh();
setInterval(refresh, 10000);
