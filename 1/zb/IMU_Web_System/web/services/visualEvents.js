import { EventHistory } from "./eventDedup.js";

const KEY = "imu-visual-events-v1";
export const DEFAULT_VISUAL_COOLDOWN_MS = 120000;
export const VISUAL_EVENT_PRIORITY = ["device_unavailable", "capture_failed", "image_invalid", "visual_uncertain"];
export const REMINDER_TYPES = VISUAL_EVENT_PRIORITY.slice(1);
export const REMINDER_LABELS = { capture_failed: "拍摄失败", image_invalid: "图片不可用", visual_uncertain: "画质无法判断" };
export const SUPPRESSION_LABELS = { cooldown: "同类提醒处于冷却中", duplicate: "此观测已提醒过",
  disabled: "你已关闭此类提醒", corrected_usable: "已按你的可用纠正关闭该设备的画质提醒",
  snoozed: "同类提醒已延后" };
const HUMAN_LABELS = ["usable", "unusable", "occluded", "unknown"];
const defaults = () => ({ cooldownMs: DEFAULT_VISUAL_COOLDOWN_MS, snoozeMs: 60000, disabled: [], corrections: {} });
const validDuration = ms => Number.isInteger(ms) && ms >= 1000 && ms <= 3600000;
const validDevice = id => typeof id === "string" && /^[A-Za-z0-9_-]{1,64}$/.test(id);
function validConfig(c) {
  return c && validDuration(c.cooldownMs) && validDuration(c.snoozeMs) && Array.isArray(c.disabled)
    && c.disabled.every(type => REMINDER_TYPES.includes(type)) && c.corrections
    && typeof c.corrections === "object" && !Array.isArray(c.corrections)
    && Object.entries(c.corrections).every(([id, label]) => validDevice(id) && HUMAN_LABELS.includes(label));
}
function retain(map, key, value, limit = 100) {
  map.delete(key);
  map.set(key, value);
  if (map.size > limit) map.delete(map.keys().next().value);
}

// Only structured execution evidence is classified; no keyword guesses from answers.
export function visualEventOf(result) {
  if (!["image", "vision"].includes(result?.kind)) return null;
  if (["device_offline", "device_unresponsive"].includes(result.code) ||
      result.imageStatus === "unavailable" || result.deviceError === "camera_unavailable")
    return { event_type: "device_unavailable", category: "device", question: null };
  if (["FAILED", "TIMEOUT"].includes(result.taskStatus))
    return { event_type: "capture_failed", category: "device", question: "本次拍摄失败，是否重新拍摄一张？" };
  if (result.code === "image_invalid" || result.imageStatus === "invalid")
    return { event_type: "image_invalid", category: "device", question: "当前图片不可用，是否重新拍摄一张？" };
  if (result.inference?.status === "unknown")
    return { event_type: "visual_uncertain", category: "model", question: "当前画面无法可靠判断，是否重新拍摄一张？" };
  return null;
}

export class VisualEventLog {
  constructor(storage, { now = () => Date.now(), cooldownMs } = {}) {
    this.storage = storage; this.now = now; this.records = []; this.cooldowns = new Map();
    this.snoozes = new Map(); this.seen = new EventHistory(); this.feedback = [];
    this.versions = [{ version: 1, at: now(), action: "initial", config: defaults() }];
    try {
      const saved = JSON.parse(storage?.getItem(KEY) || "null");
      if (saved) {
        this.records = Array.isArray(saved.events) ? saved.events.filter(e =>
          typeof e.event_id === "string" && VISUAL_EVENT_PRIORITY.includes(e.event_type)).slice(-100) : [];
        this.cooldowns = new Map((Array.isArray(saved.cooldowns) ? saved.cooldowns : []).filter(pair =>
          Array.isArray(pair) && typeof pair[0] === "string" && Number.isFinite(pair[1]) && pair[1] > now()).slice(-100));
        const versions = Array.isArray(saved.versions) ? saved.versions.filter(v =>
          Number.isSafeInteger(v?.version) && v.version > 0 && Number.isFinite(v.at) && validConfig(v.config)).slice(-30) : [];
        if (versions.length) this.versions = versions;
        else if (validDuration(saved.cooldown_ms)) this.config.cooldownMs = saved.cooldown_ms;
        this.feedback = Array.isArray(saved.feedback) ? saved.feedback.slice(-100) : [];
        this.snoozes = new Map((Array.isArray(saved.snoozes) ? saved.snoozes : []).filter(pair =>
          Array.isArray(pair) && typeof pair[0] === "string" && Number.isFinite(pair[1]) && pair[1] > now()).slice(-100));
        this.seen = new EventHistory((Array.isArray(saved.seen) ? saved.seen : []).filter(pair =>
          Array.isArray(pair) && typeof pair[0] === "string" && Number.isFinite(pair[1])).slice(-200));
        if (!Array.isArray(saved.seen)) {
          // Existing Week 9 records already show whether an actual prompt appeared.
          for (const event of this.records) if (event.question && ["awaiting_confirmation", "confirmed", "ignored", "cancelled", "superseded"].includes(event.status))
            this.shown(event);
        }
      }
    } catch { /* Optional tab storage cannot block task processing. */ }
    if (cooldownMs !== undefined) this.setCooldown(cooldownMs);
  }
  get version() { return this.versions.at(-1).version; }
  get config() { return this.versions.at(-1).config; }
  get cooldownMs() { return this.config.cooldownMs; }
  setCooldown(ms) { this.configure({ cooldownMs: ms }); }
  configure(changes) {
    const next = { ...this.config, ...changes };
    if (!validConfig(next)) throw new Error("冷却与稍后时间须为 1–3600 秒，提醒类型须有效。");
    if (JSON.stringify(next) !== JSON.stringify(this.config)) this.revise(next, "settings");
  }
  revise(config, action, from = null) {
    this.versions.push({ version: this.version + 1, at: this.now(), action, from,
      config: { ...config, disabled: [...config.disabled], corrections: { ...config.corrections } } });
    if (this.versions.length > 30) this.versions.shift();
    this.persist();
  }
  restore(action = "reset", version = null) {
    const target = this.versions.find(entry => entry.version === version);
    if (action === "rollback" && !target) throw new Error("该配置版本已不可用。");
    this.cooldowns.clear(); this.snoozes.clear();
    this.revise(target?.config || defaults(), action, target?.version ?? null);
    this.logFeedback(action);
  }
  correct(device, label, inferenceId, feedbackId, event) {
    if (!validDevice(device) || !HUMAN_LABELS.includes(label)) return;
    if (this.config.corrections[device] !== label) {
      this.cooldowns.delete(this.key({ device_id: device, event_type: "visual_uncertain" }));
      this.snoozes.delete(this.key({ device_id: device, event_type: "visual_uncertain" }));
      this.revise({ ...this.config, corrections: { ...this.config.corrections, [device]: label } }, "correction");
    }
    this.logFeedback("correction", { ...event, device_id: device, inference_id: inferenceId }, { label, feedback_id: feedbackId });
  }
  key(event) { return `${event.device_id}|${event.event_type}`; }
  cooldownUntil(event) { return this.cooldowns.get(this.key(event)) || null; }
  identity(event) {
    if (event.identity) return event.identity;
    const record = event.device_evidence_task_id || event.image_task_id || event.image_record_id
      || event.inference_id || event.event_id;
    return `${this.key(event)}|${record}`;
  }
  shown(event) { this.seen.remember(this.identity(event), this.now()); }
  suppression(event, previouslyShown = false) {
    if (this.config.disabled.includes(event.event_type)) return "disabled";
    if (event.event_type === "visual_uncertain" && this.config.corrections[event.device_id] === "usable")
      return "corrected_usable";
    const now = this.now();
    if ((this.snoozes.get(this.key(event)) || 0) > now) return "snoozed";
    if ((this.cooldownUntil(event) || 0) > now) return "cooldown";
    if (!previouslyShown && this.seen.has(this.identity(event))) return "duplicate";
    return null;
  }
  logFeedback(action, event = {}, extra = {}) {
    this.feedback.push({ action, at: this.now(), version: this.version,
      event_id: event.event_id ?? null, request_id: event.request_id ?? null, device_id: event.device_id ?? null,
      event_type: event.event_type ?? null, inference_id: event.inference_id ?? null, ...extra });
    if (this.feedback.length > 100) this.feedback.shift();
    this.persist();
  }
  append(event) {
    this.records.push(event); if (this.records.length > 100) this.records.shift();
    this.persist(); return event;
  }
  decide(event, decision, status = decision) {
    event.decision = decision; event.status = status;
    event.decision_time = this.now(); event.decision_category = "interaction";
    if (status === "ignored") {
      event.cooldown_until = event.decision_time + this.cooldownMs;
      retain(this.cooldowns, this.key(event), event.cooldown_until);
    }
    if (decision === "snoozed") {
      event.snooze_until = event.decision_time + this.config.snoozeMs;
      retain(this.snoozes, this.key(event), event.snooze_until);
    }
    if (["confirmed", "ignored", "snoozed"].includes(decision))
      this.logFeedback(decision, event, { until: event.snooze_until ?? event.cooldown_until ?? null });
    else this.persist();
  }
  persist() {
    try { this.storage?.setItem(KEY, JSON.stringify({ cooldown_ms: this.cooldownMs,
      events: this.records, cooldowns: [...this.cooldowns], snoozes: [...this.snoozes],
      seen: [...this.seen], versions: this.versions, feedback: this.feedback })); } catch { /* Memory log stays available. */ }
  }
}
