import { test } from "node:test";
import assert from "node:assert/strict";
import { createFaultReceiver, EventHistory } from "../web/services/eventDedup.js";

const frame = (seq, state = "open") => ({
  device: "bench01", fault: "uart_timeout", seq, eventId: "event-" + seq, state,
});

test("visual evidence keeps the latest distinct keys in the previous storage format", () => {
  const log = new EventHistory([["a", 1], ["b", 2]], 2);
  log.remember("a", 3);
  log.remember("c", 4);
  assert.deepEqual([...log], [["a", 3], ["c", 4]]);
  assert.throws(() => new EventHistory([], 0), RangeError);
});

test("reference receiver distinguishes retries, ongoing faults, late arrivals and new episodes", () => {
  const receive = createFaultReceiver();
  const results = [frame(1), frame(1), frame(2), frame(4, "resolved"), frame(3), frame(5)].map(receive);
  console.log("Reference events:", results.map(r => r.reason).join(" -> "));
  assert.deepEqual(results.map(r => r.reason), ["new_fault","duplicate","ongoing","resolved","late","new_fault"]);
  assert.deepEqual(results.map(r => r.notify), [true,false,false,false,false,true]);
  assert.equal(receive(frame(3, "resolved")).reason, "late");
  assert.equal(receive(frame(6)).reason, "ongoing");
});

test("invalid or conflicting messages cannot clear active state", () => {
  const receive = createFaultReceiver();
  for (const invalid of [null, {}, frame(0), { ...frame(1), fault:"unknown" }, frame(2, "bad")])
    assert.deepEqual(receive(invalid), { notify:false, reason:"invalid" });
  assert.equal(receive(frame(1)).notify, true);
  for (const conflict of [{ ...frame(2,"resolved"), eventId:"event-1" }, { ...frame(1), eventId:"other" }])
    assert.deepEqual(receive(conflict), { notify:false, reason:"conflict" });
  assert.equal(receive(frame(2)).reason, "ongoing");
});

test("sources are independent and old sequence numbers stay stale after ID eviction", () => {
  const receive = createFaultReceiver();
  receive(frame(1));
  assert.equal(receive({ ...frame(1), device:"bench02" }).notify, true);
  assert.equal(receive({ ...frame(1), fault:"sensor_offline" }).notify, true);
  for (let i=2; i<=205; i++) receive(frame(i,"resolved"));
  assert.deepEqual(receive(frame(1)), { notify:false, reason:"late" });
  assert.equal(receive(frame(206)).notify, true);
});
