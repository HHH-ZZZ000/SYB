import { dateTime, element, text } from "../lib/format.js";
import { SOURCE_NAMES, STATE_LABELS } from "../models/interactionContext.js";

function lines(items) {
  return items.map(value => {
    const line = document.createElement("p");
    line.textContent = value;
    return line;
  });
}

export function ContextEvidence() {
  const root = element(`<section class="context-evidence">
    <h2>多源交互上下文</h2><p class="context-version subtle"></p>
    <h3>交互决策</h3><div class="context-decision"></div>
    <h3>派生状态与规则依据</h3><div class="context-states"></div>
    <details><summary>原始观测与记录编号</summary><div class="context-raw"></div></details>
  </section>`);
  return { root, update(report) {
    text(root, ".context-version", `规则 ${report.ruleVersion} · 判读时间 ${dateTime(report.asOf)}（北京时间）`);
    root.querySelector(".context-decision").replaceChildren(...lines(report.message.split("\n")));
    const states = Object.entries(report.states).map(([source, state]) => {
      const age = state.ageMs == null ? "未知" : Math.floor(state.ageMs / 1000) + " 秒";
      const ids = state.evidence.length ? state.evidence.map(id => "#" + id).join("、") : "暂无记录";
      return `${SOURCE_NAMES[source]} · ${STATE_LABELS[state.status]} · 最近有效值年龄 ${age} · 证据 ${ids}`;
    });
    const model = report.states.camera?.model;
    if (model) states.push(`模型推断 · ${model.model_name} ${model.model_version} · ${model.label ?? model.status} · ${model.score ?? "—"} · ${dateTime(model.inference_time * 1000)} · ${model.current ? "关联近期图像" : "历史或时间待确认"} · 图像 #${model.image_record_id} · 推理 ${model.inference_id}`);
    const human = report.states.camera?.correction;
    if (human) states.push(`人工标注 · ${human.corrected_label} · ${dateTime(human.feedback_time * 1000)} · ${human.feedback_id}`);
    root.querySelector(".context-states").replaceChildren(...lines([...states, ...report.reasons]));
    root.querySelector(".context-raw").replaceChildren(...lines(report.raw.length ? report.raw.map((item, i) =>
      `#${i + 1} · ${SOURCE_NAMES[item.source]} · ${item.role} · ${item.channel} · 记录 ${item.ref ?? "—"} · ${item.result} · 观测 ${dateTime(item.observed_ms)} · 接收 ${dateTime(item.received_ms)} · ${JSON.stringify(item.value)}`
    ) : ["当前查询范围无原始观测记录。"]));
  } };
}
