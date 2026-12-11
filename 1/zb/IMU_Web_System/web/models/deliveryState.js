// Queue evidence is device-reported. Only a committed receipt confirms remote storage.
export function deliveryView(snapshot, deviceStatus, nowMs) {
  const report = snapshot?.report;
  const reportAge = nowMs - report?.reported_at_ms;
  const fresh = reportAge >= 0 && reportAge <= 8000;
  const receipt = snapshot?.last_receipt ?? null;
  const warnings = [];
  if (report && report.pending === report.capacity)
    warnings.push("队列已满，新观测可能丢失。");
  if (report?.overflow) warnings.push(`队列溢出丢失 ${report.overflow} 条。`);
  if (report?.clock_skipped) warnings.push(`设备时钟未同步，跳过 ${report.clock_skipped} 条观测。`);
  if (report?.rejected) warnings.push(`无法发送并丢弃 ${report.rejected} 条观测。`);
  return {
    link: { online: "在线 · 有近期实时采样", offline: "离线 · 暂无近期实时采样" }[deviceStatus] ?? "连接状态未确认",
    local: report ? `${fresh ? "" : "上次上报 · "}${report.pending}/${report.capacity} 条${report.pending ? "本地已保存，远端待确认接收" : "待发送"}`
      : "未收到设备队列报告",
    remote: receipt ? `已接收 · 记录 #${receipt.id}` : "暂无补传协议接收记录",
    failure: report ? `${fresh ? "" : "上次上报 · "}${report.retrying ? "发送失败 · 将重试" : "未报告正在重试"}（本次启动失败 ${report.attempt_failures} 次）`
      : "尚无设备发送报告",
    warnings,
    reportTime: report?.reported_at_ms,
    receipt,
    backfill: snapshot?.last_backfill ?? null,
  };
}
