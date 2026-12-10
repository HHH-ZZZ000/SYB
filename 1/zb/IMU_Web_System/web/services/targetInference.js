const PREFIX = "W13_SIN ";
const MODEL = "course-sin-int8@58a1071c";
const MAX_LINE = 2048;

export function targetReply(line, nonce, degrees) {
  if (!line.startsWith(PREFIX)) return null;
  let result;
  try { result = JSON.parse(line.slice(PREFIX.length)); } catch { return null; }
  if (result?.nonce !== nonce) return null;
  if (result.status === "error") {
    const reasons = { model_load_failed: "模型加载失败", psram_unavailable: "板载 PSRAM 不可用",
      model_tensor_unavailable: "模型张量不可用", output_invalid: "模型输出无效" };
    throw new Error(Object.hasOwn(reasons, result.reason) ? reasons[result.reason] : "板端推理失败");
  }
  if (result.status !== "ok" || result.target !== "esp32s3" || result.model !== MODEL
      || result.degrees !== degrees || !Number.isFinite(result.value)
      || !Number.isSafeInteger(result.elapsed_us) || result.elapsed_us < 0) throw new Error("板端回执不匹配");
  return result;
}

export async function runTargetInference(port, degrees, { signal, timeoutMs = 8000 } = {}) {
  if (!Number.isInteger(degrees) || degrees < 0 || degrees > 360) throw new Error("请输入 0 到 360 之间的整数角度");
  if (signal?.aborted || !port?.readable || !port?.writable) throw new Error("串口未连接");
  const nonce = Array.from(crypto.getRandomValues(new Uint8Array(4)), b => b.toString(16).padStart(2, "0")).join("");
  const reader = port.readable.getReader();
  const decoder = new TextDecoder();
  let fragment = "", error, writer, interrupt;
  const interrupted = new Promise((_, reject) => { interrupt = reject; });
  const stop = reason => {
    error = new Error(reason);
    reader.cancel().catch(() => {});
    if (writer) writer.abort(error).catch(() => {});
    interrupt(error);
  };
  const abort = () => stop("已取消本次等待");
  const timer = setTimeout(() => stop("未收到推理回执。请核对串口及固件是否支持目标端推理"), timeoutMs);
  signal?.addEventListener("abort", abort, { once: true });
  try {
    writer = port.writable.getWriter();
    // Abort writes too, so disconnect and timeout can always release both locks.
    const write = writer.write(new TextEncoder().encode(`sin ${nonce} ${degrees}\n`));
    await Promise.race([write, interrupted]);
    writer.releaseLock();
    writer = null;
    while (!error) {
      const { value, done } = await reader.read();
      if (done || error) break;
      const lines = (fragment + decoder.decode(value, { stream: true })).split("\n");
      fragment = lines.pop();
      if (fragment.length > MAX_LINE) fragment = "×"; // Ignore the rest of an overlong log line.
      for (const line of lines) {
        if (line.length > MAX_LINE) continue;
        const result = targetReply(line.trim(), nonce, degrees);
        if (result) return result;
      }
    }
    throw error || new Error("串口已断开");
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener("abort", abort);
    writer?.releaseLock();
    reader.releaseLock();
  }
}
