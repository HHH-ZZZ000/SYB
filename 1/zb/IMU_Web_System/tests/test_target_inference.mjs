import { test } from "node:test";
import assert from "node:assert/strict";
import { runTargetInference, targetReply } from "../web/services/targetInference.js";

const encode = (value) => "W13_SIN " + JSON.stringify(value);
const sample = { nonce: "12345678", status: "ok", target: "esp32s3",
  model: "course-sin-int8@58a1071c", degrees: 90, value: .96, elapsed_us: 345 };

test("only a matching ESP32 response can display a fresh result", () => {
  assert.deepEqual(targetReply(encode(sample), sample.nonce, 90), sample);
  assert.equal(targetReply("I (432) IMU: ACC seq=1", sample.nonce, 90), null);
  assert.equal(targetReply(encode(sample), "another-id", 90), null);
  assert.throws(() => targetReply(encode(sample), sample.nonce, 91), /不匹配/);
  assert.throws(() => targetReply(encode({ ...sample, target: "host" }), sample.nonce, 90), /不匹配/);
  assert.throws(() => targetReply(encode({ ...sample, status: "error", reason: "psram_unavailable" }), sample.nonce, 90), /PSRAM/);
});

test("transport reads partial frames, ignores unrelated logs and validates the board response", async () => {
  let input;
  const port = { readable: new ReadableStream({ start(c) { input = c; } }),
    writable: new WritableStream({ write(bytes) {
      const command = new TextDecoder().decode(bytes);
      assert.match(command, /^sin [0-9a-f]{8} 90\n$/);
      const nonce = command.split(" ")[1], reply = encode({ ...sample, nonce });
      input.enqueue(new TextEncoder().encode("noise\n" + encode(sample) + "\n" + reply.slice(0, 30)));
      input.enqueue(new TextEncoder().encode(reply.slice(30) + "\r\n"));
    } }) };
  assert.equal((await runTargetInference(port, 90)).value, .96);
  assert.equal(port.readable.locked, false);
  assert.equal(port.writable.locked, false);
});

test("missing reply times out and releases the serial stream; invalid input sends nothing", async () => {
  const port = { readable: new ReadableStream(), writable: new WritableStream() };
  await assert.rejects(runTargetInference(port, 361), /0 到 360/);
  await assert.rejects(runTargetInference(port, 90, { timeoutMs: 15 }), /未收到推理回执/);
  assert.equal(port.readable.locked, false);
});
