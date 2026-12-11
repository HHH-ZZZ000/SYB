import { element, dateTime, number } from "../lib/format.js";
export function DataTable(label = "采样数据表格", showDelivery = false) {
  const root = element(
    '<div class="history-table-wrap" tabindex="0" role="region"><table><thead><tr><th scope="col">记录编号</th><th scope="col">接收时间 · 北京时间</th><th scope="col">X 轴 / g</th><th scope="col">Y 轴 / g</th><th scope="col">Z 轴 / g</th><th scope="col">合加速度 / g</th></tr></thead><tbody></tbody></table></div>',
  );
  root.setAttribute("aria-label", label);
  if (showDelivery) {
    root.querySelector("thead tr").append(element('<th scope="col">原始观测 · 北京时间</th>'),
      element('<th scope="col">来源</th>'));
  }
  let previous = "";
  return {
    root,
    update(samples, message = "暂无采样记录") {
      const signature = JSON.stringify(samples) + message;
      if (signature === previous) return;
      previous = signature;
      const fragment = document.createDocumentFragment();
      for (const sample of samples) {
        const row = document.createElement("tr");
        [
          String(sample.id).padStart(6, "0"),
          dateTime(sample.received_at_ms),
          number(sample.acc_x),
          number(sample.acc_y),
          number(sample.acc_z),
          number(Math.hypot(sample.acc_x, sample.acc_y, sample.acc_z)),
          ...(showDelivery ? [sample.timestamp || "—", sample.delivery_mode === "backfill"
            ? "设备历史补传" : sample.delivery_mode === "live" ? "设备实时上报" : "历史协议"] : []),
        ].forEach((value, i) => {
          const cell = document.createElement("td");
          cell.textContent = value;
          cell.className = "mono" + (i >= 2 && i <= 4 ? ` cell-${["x", "y", "z"][i - 2]}` : "");
          row.append(cell);
        });
        fragment.append(row);
      }
      if (!samples.length) {
        const row = document.createElement("tr"),
          cell = document.createElement("td");
        cell.colSpan = showDelivery ? 8 : 6;
        cell.className = "table-empty";
        cell.textContent = message;
        row.append(cell);
        fragment.append(row);
      }
      root.querySelector("tbody").replaceChildren(fragment);
    },
  };
}
