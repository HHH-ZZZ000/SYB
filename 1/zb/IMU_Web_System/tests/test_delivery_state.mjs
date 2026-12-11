import test from "node:test";
import assert from "node:assert/strict";
import { deliveryView } from "../web/models/deliveryState.js";
import { buildContext } from "../web/models/interactionContext.js";

test("offline local queue is pending and never presented as a remote receipt", () => {
  const report = { pending: 256, capacity: 256, overflow: 7, clock_skipped: 3, rejected: 2,
    retrying: true, attempt_failures: 5, reported_at_ms: 1000 };
  const state = deliveryView({ report }, "offline", 1000);
  assert.match(state.link, /离线/);
  assert.match(state.local, /本地已保存，远端待确认接收/);
  assert.match(state.remote, /暂无/);
  assert.match(state.failure, /发送失败.*5 次/);
  assert.equal(state.warnings.length, 4);
  assert.match(deliveryView({ report }, "offline", 9001).local, /^上次上报/);
});

test("recovery shows confirmed receipt and preserves evidence of earlier loss", () => {
  const saved = { id: 17, received_at_ms: 1500, backfilled_at_ms: 1500 };
  const report = { pending: 0, capacity: 256, overflow: 7, reported_at_ms: 1600, attempt_failures: 5 };
  const state = deliveryView({ report, last_receipt: saved, last_backfill: saved }, "online", 1600);
  assert.match(state.link, /在线/);
  assert.match(state.local, /^0\/256 条待发送$/);
  assert.equal(state.remote, "已接收 · 记录 #17");
  assert.match(state.warnings[0], /7 条/);
  assert.equal(state.backfill, saved);
  const legacy = deliveryView(null, "online", 1600);
  assert.match(legacy.local, /未收到/);
  assert.match(legacy.remote, /暂无/);
});

test("even a very recent IMU backfill is historical evidence in W11", () => {
  const sample = { result: "success", observed_ms: 1000, received_ms: 1500, value: { x: .1, y: .2, z: .9 },
    channel: "imu_backfill", ref: 17 };
  const context = buildContext({ device: "ESP32", now_ms: 1600, origin: "device", evidence: { origin: "device" },
    sources: { imu: { attempt: sample, valid: sample, ttl_ms: 10000 } } }, "motion");
  assert.equal(context.states.imu.status, "historical");
  assert.match(context.facts[0], /留存的/);
  assert.equal(context.raw[0].channel, "imu_backfill");
});
