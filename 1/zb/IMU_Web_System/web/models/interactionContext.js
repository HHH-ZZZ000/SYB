import { dateTime, number } from "../lib/format.js";
import { freshness, sourceState } from "./sourceState.js";

export const RULE_VERSION = "w11.2";
const WINDOW_MS = 10000;
export const SOURCE_NAMES = { imu: "惯性", network: "网络接触", gnss: "定位", camera: "摄像头" };
const IN_SCOPE = { all: ["gnss", "network", "imu", "camera"], position: ["gnss", "network"],
  motion: ["imu"], vision: ["camera"] };
const coordinates = value => value && Number.isFinite(value.latitude) && Math.abs(value.latitude) <= 90
  && Number.isFinite(value.longitude) && Math.abs(value.longitude) <= 180;
const position = value => `纬度 ${value.latitude}°、经度 ${value.longitude}°`;
const measuredAt = record => Number.isFinite(record.observed_ms) ? dateTime(record.observed_ms) : "观测时间未知";

function conflictingTimes(reports, ttl, now, latestTime) {
  const samples = new Map();
  const conflicts = new Set();
  for (const row of reports) {
    const age = freshness(row.observed_ms, now, ttl);
    // An unresolved conflict in the latest report also prevents citing either
    // candidate as the last reliable position after the window expires.
    if (age.ageMs == null || (age.freshness !== "fresh" && row.observed_ms !== latestTime)) continue;
    const signature = row.result === "no_fix" ? "no_fix"
      : row.result === "success" && coordinates(row.value) ? position(row.value) : null;
    if (!signature) continue;
    const previous = samples.get(row.observed_ms);
    samples.set(row.observed_ms, signature);
    if (previous != null && previous !== signature) conflicts.add(row.observed_ms);
  }
  return conflicts;
}

export function buildContext(snapshot, topic = "all", now = snapshot.now_ms) {
  const { device, origin, sources, evidence } = snapshot;
  if (!evidence || evidence.origin !== origin) throw new Error("Evidence view mismatch");
  const scope = IN_SCOPE[topic] || IN_SCOPE.all;
  const raw = [], states = {}, facts = [], unknowns = [], reasons = [];
  const add = (source, role, record) => {
    if (!record) return null;
    const channel = record.channel;
    if ((origin === "replay") !== (channel === "replay")) throw new Error("Evidence channel mismatch");
    const existing = raw.findIndex(item => item.source === source && item.channel === channel
      && record.ref != null && item.ref === record.ref
      && item.observed_ms === record.observed_ms && item.received_ms === record.received_ms);
    if (existing !== -1) return existing + 1;
    raw.push({ source, role, ...record });
    return raw.length;
  };
  const questions = {
    gnss: "需要核对最近一次有效位置，还是可以提供当前位置信息？",
    imu: "能否确认设备是否正在移动，或提供一段连续运动观测？",
    camera: "能否人工确认画面内容或镜头状态？",
    network: "能否确认设备当前的网络连接？",
  };
  let question = "";
  const uncertain = (source, message, ask = true) => {
    unknowns.push(message);
    if (!question && ask) question = questions[source];
  };
  for (const source of scope) {
    const entry = sources[source], state = sourceState(entry, now);
    const { attempt, valid } = entry;
    const ids = [add(source, "最近尝试", attempt)];
    if (valid && JSON.stringify(valid) !== JSON.stringify(attempt)) ids.push(add(source, "最近有效值", valid));
    const reports = source === "gnss" ? evidence.positions : [];
    const conflicts = conflictingTimes(reports, entry.ttl_ms, now, valid?.observed_ms);
    const conflict = conflicts.size > 0;
    if (conflict) for (const report of reports) ids.push(add(source, "定位报告", report));
    const status = conflict ? "conflict" : state.outcome !== "success" ? state.outcome
      : !Number.isFinite(attempt.observed_ms) || attempt.observed_ms > now ? "time_unknown"
      : source === "gnss" && !coordinates(valid?.value) ? "invalid"
      : state.current ? "current" : state.freshness === "stale" ? "stale"
      : attempt.channel === "imu_backfill" || valid?.channel === "imu_backfill" ? "historical" : "time_unknown";
    const current = status === "current";
    const historical = conflict ? reports.filter(row => row.result === "success" && coordinates(row.value)
      && Number.isFinite(row.observed_ms) && row.observed_ms < Math.min(...conflicts))
      .sort((a, b) => b.observed_ms - a.observed_ms)[0] : valid;
    const age = conflict ? freshness(historical?.observed_ms, now, entry.ttl_ms) : state;
    states[source] = { status, freshness: age.freshness, ageMs: age.ageMs, ttlMs: entry.ttl_ms,
      evidence: [...new Set(ids.filter(Boolean))] };
    reasons.push(`${SOURCE_NAMES[source]} · ${STATE_LABELS[status]} · 有效期 ${entry.ttl_ms / 1000} 秒`);
    if (attempt?.result === "failed" && attempt.reason) reasons.push(`${SOURCE_NAMES[source]}最近尝试失败 · ${attempt.reason}`);
    if (source === "gnss") {
      if (current && coordinates(valid.value)) facts.push(`近期有效定位报告为${position(valid.value)}，观测于 ${measuredAt(valid)}。`);
      else {
        if (coordinates(historical?.value)) facts.push(`最近可引用的历史位置为${position(historical.value)}，观测于 ${measuredAt(historical)}，仅供历史参考。`);
        uncertain(source, conflict ? "同一观测时刻的定位报告冲突，当前定位待确认。"
          : status === "no_fix" ? "本次 GNSS 未获得有效解，当前定位待确认。"
          : `当前定位待确认。定位来源${STATE_LABELS[status]}。`);
      }
    } else if (source === "network") {
      if (current) facts.push(`服务端在 ${measuredAt(valid)} 观测到设备 HTTP 接触。`);
      else uncertain(source, "近期网络接触待确认。", topic === "all");
    } else if (source === "imu") {
      if (valid && ["x", "y", "z"].every(axis => Number.isFinite(valid.value?.[axis]))) {
        const axes = ["x", "y", "z"].map(axis => `${axis.toUpperCase()} ${number(valid.value[axis])}`).join(" / ");
        facts.push(`${current ? "近期" : "留存的"}三轴读数 ${axes} g，${measuredAt(valid)}。`);
      }
      uncertain(source, "当前是否移动待确认。单帧三轴读数不足以判定运动状态。");
    } else {
      if (valid?.value?.image_record_id != null) facts.push(`保留图像记录 #${valid.value.image_record_id}，${measuredAt(valid)}。`);
      const model = evidence.model;
      const sameImage = model && model.image_record_id === valid?.value?.image_record_id;
      const stamp = sameImage ? model.inference_time * 1000 : null;
      if (sameImage) {
        const cameraAge = freshness(valid.observed_ms, now, entry.ttl_ms);
        const modelCurrent = current && cameraAge.freshness === "fresh"
          && stamp >= valid.observed_ms && freshness(stamp, now, entry.ttl_ms).freshness === "fresh";
        const correction = evidence.correction;
        const human = correction?.inference_id === model.inference_id
          && correction.feedback_time * 1000 >= stamp && correction.feedback_time * 1000 <= now ? correction : null;
        states.camera.model = { ...model, current: modelCurrent };
        states.camera.correction = human;
        if (human?.corrected_label === "occluded")
          facts.push(`人工标注图像 #${model.image_record_id} 有遮挡，标注于 ${dateTime(human.feedback_time * 1000)}。`);
        reasons.push("模型只提供该图像的画质推断。画质或遮挡证据无法判断现场安全。");
      }
      uncertain(source, "当前画面内容及现场情况待确认。");
    }
  }

  if (states.gnss && states.network?.status === "current") {
    const positionTime = sources.gnss.valid?.observed_ms;
    const networkTime = sources.network.valid.observed_ms;
    const aligned = states.gnss.status === "current" && coordinates(sources.gnss.valid?.value)
      && Math.abs(networkTime - positionTime) <= WINDOW_MS;
    reasons.push(aligned ? "定位与网络证据相差不超过 10 秒，可并列解释。两项状态独立。"
      : "网络接触与定位分别取证。定位可用性或两项时间差未满足联合时间窗（10 秒）。");
  }

  const heading = origin === "replay" ? "自编教学回放" : origin === "simulation" ? "隔离模拟" : "设备观测";
  const message = [`${heading} · ${device}`, `已知事实：${facts.join("") || "当前没有可确认的观测事实。"}`,
    `待确认信息：${unknowns.join("") || "当前查询范围内已有可用证据。"}`, question && `澄清问题：${question}`].filter(Boolean).join("\n");
  return { device, origin, asOf: now, ruleVersion: RULE_VERSION, raw, states, facts, unknowns, reasons, question, message };
}

export const STATE_LABELS = { current: "近期有效", historical: "历史补传", stale: "已陈旧", time_unknown: "时间不可信",
  missing: "未接入或无证据", not_attempted: "尚无尝试记录", failed: "采集失败", no_fix: "未获得有效解",
  conflict: "证据冲突", invalid: "的坐标无效" };
