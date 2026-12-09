import assert from "node:assert/strict";
import test from "node:test";
import { buildContext } from "../web/models/interactionContext.js";
import { AssistantSession } from "../web/services/assistantSession.js";

const now = Date.parse("2026-09-01T02:10:02Z");
const event = (result, age, value, ref) => ({ result, value, ref, channel: "replay",
  observed_ms: age === null ? null : now - age, received_ms: now });
const position = (age, latitude = 30) => event("success", age, { latitude, longitude: 110 }, "position");
const source = (attempt = null, valid = attempt, ttl_ms = 10000) => ({ available: !!attempt, attempt, valid, ttl_ms });
function demo({ gnss = source(), imu = source(), camera = source(), positions = [], model = null, correction = null } = {}) {
  return { device: "W11-DEMO", origin: "replay", now_ms: now,
    sources: { gnss, imu, camera, network: source(event("success", 2000, { path: "fixture" }, "poll")) },
    evidence: { origin: "replay", positions, model, correction } };
}

test("no_fix keeps historical observation while network contact remains an independent fact", () => {
  const old = position(602000), noFix = event("no_fix", 1000, null);
  const result = buildContext(demo({ gnss: source(noFix, old, 60000), positions: [old, noFix] }), "position");
  assert.equal(result.states.gnss.ageMs, 602000);
  assert.equal(result.states.gnss.status, "no_fix");
  assert.equal(result.states.network.status, "current");
  assert.match(result.message, /历史参考.*\n待确认信息：本次 GNSS 未获得有效解/);
  assert.doesNotMatch(result.message, /近期有效定位报告|故障/);
});
test("equal-time incompatible reports require clarification; preserve independent older position", () => {
  const a = position(3000), b = position(3000, 32), prior = position(9000, 29);
  const result = buildContext(demo({ gnss: source(b, b, 60000), positions: [a, b, prior] }), "position");
  assert.equal(result.states.gnss.status, "conflict");
  assert.ok(result.question);
  assert.match(result.message, /历史位置为纬度 29/);
  assert.doesNotMatch(result.message, /近期有效定位报告/);
  const stale = buildContext(demo({ gnss: source(b, b, 60000), positions: [a, b, prior] }), "position", now + 60000);
  assert.equal(stale.states.gnss.status, "conflict");
  assert.match(stale.message, /历史位置为纬度 29/);
});
test("network and positioning can be individually fresh outside the joint window", () => {
  const report = position(30000);
  const snapshot = demo({ gnss: source(report, report, 60000), positions: [report] });
  assert.match(buildContext(snapshot, "position").reasons.at(-1), /未满足联合时间窗/);
  const recent = position(12000);
  snapshot.sources.gnss = source(recent, recent, 60000);
  assert.match(buildContext(snapshot, "position").reasons.at(-1), /可并列解释/);
  assert.equal(buildContext(snapshot, "position", now + 60000).states.gnss.status, "stale");
});
test("missing, unknown and future time cannot infer motion or current position", () => {
  const reading = event("success", null, { x: .1, y: 0, z: 1 });
  assert.match(buildContext(demo({ imu: source(reading) }), "motion").message, /当前是否移动待确认/);
  assert.equal(buildContext(demo(), "position").states.gnss.status, "missing");
  const future = position(-1000);
  assert.equal(buildContext(demo({ gnss: source(future) }), "position").states.gnss.status, "time_unknown");
});
test("image record, model output and human occlusion remain separate with no danger judgment", () => {
  const image = event("success", 4000, { image_record_id: 11 }, "photo");
  const model = { image_record_id: 11, inference_id: "model", label: "quality_good", inference_time: (now - 3000) / 1000 };
  const correction = { inference_id: "model", corrected_label: "occluded", feedback_time: (now - 2000) / 1000 };
  const snapshot = demo({ camera: source(image, image, 60000), model, correction });
  const result = buildContext(snapshot, "vision");
  assert.equal(result.states.camera.model.current, true);
  assert.ok(result.raw.every(row => !row.inference_id));
  assert.match(result.message, /人工标注.*遮挡/);
  assert.match(result.message, /现场情况待确认/);
  assert.doesNotMatch(result.message, /有危险|确认安全/);
  snapshot.evidence.model.image_record_id = 12;
  assert.equal(buildContext(snapshot, "vision").states.camera.model, undefined);
});
test("assistant only reads chosen device context and refuses accidental replay", async () => {
  const device = "ESP32_S3_EYE";
  const snapshot = demo();
  const calls = [];
  const api = { async fetchJson(path) {
    calls.push(path);
    if (path === "/api/assistant/interpret") return { status: "ready", intent: "query_context",
      parameters: { device, topic: "position" }, devices: [], context: { device, pending: null } };
    return snapshot;
  }};
  const assistant = new AssistantSession(api, null);
  await assistant.send("查看定位依据", { device });
  assert.equal(assistant.messages.at(-1).status, "error");
  snapshot.device = device;
  snapshot.origin = snapshot.evidence.origin = "device";
  snapshot.sources.network.valid.channel = "server_http";
  await assistant.send("查看定位依据", { device });
  const answer = assistant.messages.at(-1);
  assert.equal(answer.status, "success");
  assert.equal(answer.evidenceContext.ruleVersion, "w11.1");
  assert.match(answer.message, /当前定位待确认/);
  assert.deepEqual(calls, Array(2).fill(["/api/assistant/interpret", "/api/observations?context=1&device=" + device]).flat());
});
