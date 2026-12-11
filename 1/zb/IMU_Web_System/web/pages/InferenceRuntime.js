import { element } from "../lib/format.js";
import { classroom } from "../lib/appPath.js";
import { runTargetInference } from "../services/targetInference.js";
import { pageShell } from "./shared.js";

export function mount(container) {
  const root = pageShell("推理能力", "查看运行位置与本地操作");
  const target = element(`<section class="panel source-card">
    <h2>ESP32-S3 · 目标端推理</h2>
    <p>通过 USB 让板端执行课程的 ESP-DL 正弦量化模型。需要已安装支持此命令的固件。</p>
    <form>
      <label>输入角度 <input name="degrees" type="number" min="0" max="360" step="1" value="90" required> °</label>
      <button class="pause-button connect-target" type="button">连接 USB 串口</button>
      <button class="pause-button run-target" type="submit" disabled>运行板端推理</button>
      <button class="pause-button disconnect-target" type="button" disabled>断开串口</button>
    </form>
    <p class="target-state" role="status">尚未连接目标端。</p>
    <p class="target-result mono" hidden></p>
  </section>`);
  const host = element(`<section class="panel source-card">
    <h2>Flask 主机 CPU · 画质推理</h2>
    <p>BRISQUE 使用 Flask 所在主机的模型文件。可用已有图片在本机或局域网运行。</p>
    <a class="action-link" href="#/assistant">在助手中分析已有图片</a>
  </section>`);
  if (classroom) {
    host.querySelector("p").textContent = "教学服务器未启用主机画质推理。本机版可使用已有图片运行 BRISQUE。";
    host.querySelector("a").remove();
  }
  const cloud = element(`<section class="panel source-card">
    <h2>云端 · 联网语言增强</h2>
    <p role="status">不可用。当前项目没有配置联网语言服务。助手的现有文字指令使用本地规则。</p>
  </section>`);
  const cards = element('<div class="source-grid"></div>');
  cards.append(target, host, cloud);
  root.append(cards);
  container.replaceChildren(root);
  const form = target.querySelector("form"), state = target.querySelector(".target-state");
  const result = target.querySelector(".target-result"), connect = target.querySelector(".connect-target");
  const run = target.querySelector(".run-target"), disconnect = target.querySelector(".disconnect-target");
  const serial = navigator.serial;
  let port, operation, connecting = false, disposed = false;
  function controls() {
    connect.disabled = !serial || connecting || !!port;
    run.disabled = !port || !!operation;
    disconnect.disabled = !port || !!operation;
  }
  if (!serial) state.textContent = "当前浏览器无法访问 USB 串口。请在支持 Web Serial 的浏览器中使用本机页面，或使用串口终端。";
  controls();
  async function close() {
    const current = port;
    port = null;
    controls();
    if (current) await current.close();
  }
  connect.onclick = async () => {
    connecting = true;
    controls();
    try {
      const chosen = await serial.requestPort();
      if (disposed) return;
      await chosen.open({ baudRate: 115200 });
      if (disposed) { await chosen.close(); return; }
      port = chosen;
      state.textContent = "串口已打开。运行一次推理可核验板端能力。";
    } catch {
      if (!disposed) state.textContent = "未能打开串口。请检查串口授权，或关闭正在占用它的监视器。";
    } finally { connecting = false; controls(); }
  };
  disconnect.onclick = async () => {
    try { await close(); state.textContent = "串口已断开。"; }
    catch { state.textContent = "串口已不可用。"; }
    result.hidden = true;
  };
  form.onsubmit = async event => {
    event.preventDefault();
    if (!port || operation) return;
    operation = new AbortController();
    controls();
    result.hidden = true;
    state.textContent = "等候板端推理回执…";
    try {
      const reply = await runTargetInference(port, form.elements.degrees.valueAsNumber, { signal: operation.signal });
      if (!disposed) {
        state.textContent = "收到 ESP32-S3 本次推理回执。";
        result.textContent = `${reply.degrees}° → ${reply.value} · ${reply.elapsed_us} µs · ${reply.model}`;
        result.hidden = false;
      }
    } catch (error) {
      if (!disposed) state.textContent = error.message;
      if (port && !port.readable) await close().catch(() => {});
    } finally {
      operation = null; controls();
      if (disposed) await close().catch(() => {});
    }
  };
  return () => {
    disposed = true;
    if (operation) operation.abort();
    else close().catch(() => {});
  };
}
