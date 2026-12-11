import { dateTime, element, text } from "../lib/format.js";
import { deliveryView } from "../models/deliveryState.js";

export function DeliveryPanel(api) {
  const root = element(`<section class="panel delivery-panel" aria-labelledby="delivery-title">
    <h2 id="delivery-title">观测交付状态</h2>
    <dl>
      <dt>实时链路</dt><dd class="delivery-link"></dd>
      <dt>设备队列</dt><dd class="delivery-local"></dd>
      <dt>服务器回执</dt><dd class="delivery-remote"></dd>
      <dt>发送失败</dt><dd class="delivery-failure"></dd>
      <dt>最近补传</dt><dd class="delivery-backfill"></dd>
    </dl>
    <p class="subtle delivery-report"></p><p class="delivery-warning" hidden></p>
  </section>`);
  let device, status, snapshot, anchor, controller, timer, disconnected;

  function render() {
    const now = snapshot ? snapshot.now_ms + (performance.now() - anchor) : null;
    const view = deliveryView(snapshot, status, now);
    text(root, ".delivery-link", view.link);
    text(root, ".delivery-local", view.local);
    text(root, ".delivery-remote", [view.remote, view.receipt && dateTime(view.receipt.received_at_ms)].filter(Boolean).join(" · "));
    text(root, ".delivery-failure", view.failure);
    text(root, ".delivery-backfill", view.backfill
      ? `#${view.backfill.id} · 原始观测 ${view.backfill.timestamp} · 补传接收 ${dateTime(view.backfill.backfilled_at_ms)} · 设备历史补传`
      : "暂无");
    const report = disconnected ? "交付状态刷新失败，保留上次记录。"
      : view.reportTime ? `设备队列报告 ${dateTime(view.reportTime)} · 北京时间。` : "";
    const usb = status === "offline" || !view.reportTime ? "可在 USB 串口运行 queue-status 检查本地缓存。" : "";
    text(root, ".delivery-report", [report, usb].filter(Boolean).join(" "));
    root.querySelector(".delivery-warning").hidden = !view.warnings.length;
    text(root, ".delivery-warning", view.warnings.join(" "));
  }

  async function poll() {
    const request = new AbortController();
    controller = request;
    try {
      const result = await api.deliveryStatus(device, request.signal);
      if (request.signal.aborted) return;
      snapshot = result;
      anchor = performance.now();
      disconnected = false;
    } catch {
      if (request.signal.aborted) return;
      disconnected = true;
    }
    render();
    timer = setTimeout(poll, 2000);
  }

  function stop() {
    controller?.abort();
    clearTimeout(timer);
  }

  function onVisibility() {
    if (document.hidden) stop();
    else if (device) poll();
  }
  document.addEventListener("visibilitychange", onVisibility);

  return {
    root,
    update(current) {
      const changed = status !== current.status;
      status = current.status;
      if (current.id !== device) {
        stop();
        device = current.id;
        snapshot = null;
        disconnected = false;
        if (device && !document.hidden) poll();
        render();
      } else if (changed) render();
    },
    destroy() {
      stop();
      document.removeEventListener("visibilitychange", onVisibility);
    },
  };
}
