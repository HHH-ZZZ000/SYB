import { element, text, dateTime, number } from "../lib/format.js";
import { sourceState } from "../models/sourceState.js";
import { buildContext } from "../models/interactionContext.js";
import { ContextEvidence } from "../components/ContextEvidence.js";
import { devicePicker, pageShell } from "./shared.js";

const names = { imu: "惯性 · 三轴加速度", network: "网络 · 后端接触", gnss: "GNSS · 定位", camera: "摄像头 · 单帧观测" };
const channels = { imu_http: "设备 HTTP 上报", imu_backfill: "设备历史补传", server_http: "服务端观测到请求", serial: "真实设备 · USB 串口",
  image_task: "图像采集任务", task_status: "服务端任务结果", replay: "自编教学回放" };
const results = { success: "成功", no_fix: "本次未获得有效定位", failed: "本次采集失败",
  not_attempted: "尚未记录采集尝试", missing: "无接入证据" };

function valueLabel(source, v) {
  if (!v) return "—";
  if (source === "imu") return ["x","y","z"].map(a => a.toUpperCase() + " " + number(v[a])).join("  /  ") + " g";
  if (source === "gnss") return "纬度 " + v.latitude + "° · 经度 " + v.longitude + "°";
  if (source === "network") return v.path;
  return "图片 #" + v.image_record_id + " · " + v.width + " × " + v.height;
}

function card(source) {
  const root = element('<article class="panel source-card"><h2></h2><p class="subtle provenance"></p><p class="source-message"></p><dl></dl></article>');
  text(root, "h2", names[source]);
  const fields = {};
  for (const [key, label] of Object.entries({ result:"最近尝试", attempted:"尝试时间 / 接收时间", value:"最近有效观测值",
    observed:"原观测时间", received:"该值接收时间", age:"该值年龄", latest:"最近到达的记录", reason:"原因" })) {
    const dt = document.createElement("dt"), dd = document.createElement("dd");
    dt.textContent = label;
    root.querySelector("dl").append(dt, dd);
    fields[key] = dd;
  }
  return { root, update(data, now, origin, disconnected, derived) {
    const {attempt, valid, last_receipt: receipt} = data;
    const state = sourceState(data, now);
    const measured = e => !e ? "—" : e.observed_ms == null
      ? (e.raw_time || "未提供") + "（时间未确认）" : dateTime(e.observed_ms);
    let message;
    if (derived?.status === "conflict") message = "定位报告冲突，当前定位待确认。";
    else if (!data.available) message = "当前设备没有此来源的接入证据。";
    else if (!attempt) message = "等待首次观测。";
    else if (state.outcome === "no_fix") message = "当前定位未知。" + (valid ? "保留最近有效历史位置。" : "");
    else if (state.outcome === "failed") message = "本次尝试失败，当前状态未确认。";
    else if (attempt.observed_ms == null) message = "已收到记录，观测时间无法确认。";
    else if (attempt.channel === "imu_backfill" || valid?.channel === "imu_backfill") message = "已收到历史补传，按原始观测时间查看。";
    else if (state.current) message = source === "network" ? "近期有网络接触，仅反映该链路。" : "已获得有效数据。";
    else message = "数据已陈旧，当前状态未确认。";
    text(root, ".source-message", message);
    const provenance = channels[attempt?.channel] || (data.available ? "未收到记录" : "未接入");
    text(root, ".provenance", origin === "replay" ? "教学回放 · 非实时设备数据" :
      origin === "simulation" ? "模拟设备 · 隔离实例" : provenance);
    const age = state.ageMs == null ? "未知" : Math.floor(state.ageMs/1000) + " 秒" + (state.freshness === "stale" ? " · 陈旧" : "");
    const cells = {result:results[state.outcome], attempted:attempt ? measured(attempt) + " / " + dateTime(attempt.received_ms) : "—",
      value:valueLabel(source, valid?.value), observed:measured(valid), received:dateTime(valid?.received_ms),
      age, latest:receipt ? dateTime(receipt.received_ms) + " · " + results[receipt.result] : "—",
      reason:attempt?.reason || "—"};
    if (derived?.status === "conflict") {
      cells.result = "定位报告冲突";
      cells.reason = "请查看上下文中的原始定位报告。";
      for (const key of ["value", "observed", "received", "age"]) cells[key] = "—";
    }
    for (const [key, val] of Object.entries(cells))
      if (fields[key].textContent !== val) fields[key].textContent = val;
    if (disconnected && state.current) text(root, ".source-message", "刷新失败，上次快照中的数据尚待复核。");
  }};
}

export function mount(container, { store, api }) {
  const root = pageShell("多源状态", "独立观测与数据年龄 · 北京时间"), picker = devicePicker(store);
  root.querySelector(".page-actions").append(picker.root);
  const controls = element('<div class="source-controls"><label>数据来源 <select aria-label="数据来源"><option value="device">设备观测</option><option value="replay">自编教学回放</option><option value="context_replay">第11周上下文回放</option></select></label><label hidden>回放时刻 <select aria-label="回放时刻"></select></label></div>');
  const [mode, step] = controls.querySelectorAll("select");
  const notice = element('<p class="subtle" role="status"></p>'), grid = element('<div class="source-grid"></div>');
  const cards = Object.fromEntries(Object.keys(names).map(key => [key, card(key)]));
  grid.append(...Object.values(cards).map(c => c.root));
  const evidence = ContextEvidence();
  evidence.root.classList.add("panel", "source-card");
  root.append(controls,notice,grid,evidence.root);
  container.replaceChildren(root);
  let device, snapshot, anchor, controller, failed = false, disposed = false;
  function render() {
    grid.hidden = !snapshot;
    evidence.root.hidden = !snapshot?.evidence || failed;
    if (!snapshot) return;
    const demo = snapshot.origin === "replay";
    const now = demo ? snapshot.now_ms : snapshot.now_ms + performance.now() - anchor;
    const report = snapshot.evidence ? buildContext(snapshot, "all", now) : null;
    for (const [key,c] of Object.entries(cards)) c.update(snapshot.sources[key], now, snapshot.origin, failed, report?.states[key]);
    if (!evidence.root.hidden) evidence.update(report);
  }
  async function refresh(reset = false) {
    if (disposed || (controller && !reset)) return;
    if (reset) {
      controller?.abort();
      snapshot = null;
      notice.textContent = "正在读取观测…";
      render();
    }
    const active = controller = new AbortController();
    const query = new URLSearchParams({ device, view:mode.value === "device" ? "device" : "replay", step:step.value || "0" });
    if (mode.value !== "replay") query.set("context", "1");
    try {
      const next = await api.fetchJson("/api/observations?" + query, {signal:active.signal});
      if (active.signal.aborted) return;
      snapshot = next; anchor = performance.now(); failed = false;
      if (next.origin === "replay") {
        if (!step.options.length) next.steps.forEach((title, i) => step.add(new Option(title, String(i))));
        notice.textContent = "教学设备 " + next.device + " · 回放时钟固定在 " + dateTime(next.now_ms);
      } else notice.textContent = next.device + " · 年龄按观测时间更新";
    } catch {
      if (active.signal.aborted) return;
      failed = true;
      notice.textContent = "无法刷新观测。请检查后端连接。";
    } finally {
      if (active === controller) { controller = null; if (!disposed) render(); }
    }
  }
  mode.onchange = () => {
    step.replaceChildren();
    step.parentElement.hidden = mode.value === "device";
    picker.root.hidden = mode.value !== "device";
    refresh(true);
  };
  step.onchange = () => refresh(true);
  const unsub = store.subscribe(s => {
    picker.update(s);
    if (device !== s.device.id) { device = s.device.id; refresh(true); }
  });
  const tick = setInterval(render, 1000);
  const poll = setInterval(() => { if (!document.hidden && (mode.value === "device" || failed)) refresh(); }, 3000);
  return () => { disposed = true; controller?.abort(); unsub(); clearInterval(tick); clearInterval(poll); };
}
