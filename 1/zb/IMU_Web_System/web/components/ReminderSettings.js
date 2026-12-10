import { dateTime, element } from "../lib/format.js";
import { REMINDER_LABELS, REMINDER_TYPES } from "../services/visualEvents.js";

const ACTIONS = { initial: "初始配置", settings: "修改设置", correction: "人工纠正", clear: "清除本轮偏好",
  reset: "恢复默认", rollback: "版本回退", confirmed: "确认重拍", ignored: "忽略", snoozed: "稍后提醒" };
const CORRECTIONS = { usable: "画面可用，暂停该设备的画质提醒",
  unusable: "画面不可用，按设置评估画质提醒", occluded: "画面遮挡，按设置评估画质提醒",
  unknown: "画面待确认，按设置评估画质提醒" };

export function ReminderSettings(conversation) {
  const root = element(`<details class="assistant-visual-settings">
    <summary>提醒与偏好</summary>
    <form class="reminder-config">
      <fieldset><legend>允许的视觉提醒</legend><div class="reminder-types"></div></fieldset>
      <label>忽略后冷却 <input type="number" name="cooldown" min="1" max="3600" required> 秒</label>
      <label>稍后提醒间隔 <input type="number" name="snooze" min="1" max="3600" required> 秒</label>
      <button type="submit" class="pause-button">保存提醒设置</button>
    </form>
    <p class="reminder-version subtle"></p><ul class="reminder-corrections subtle"></ul>
    <button type="button" class="pause-button reminder-clear">清除本轮偏好</button>
    <button type="button" class="pause-button reminder-reset">恢复默认</button>
    <label>历史配置版本 <select class="reminder-versions"></select></label>
    <button type="button" class="pause-button reminder-rollback">回退配置</button>
    <p class="reminder-notice subtle" role="status"></p>
    <details><summary>最近反馈记录</summary><ul class="reminder-feedback"></ul></details>
  </details>`);
  const form = root.querySelector("form"), versions = root.querySelector(".reminder-versions");
  const notice = root.querySelector(".reminder-notice");
  const inputs = REMINDER_TYPES.map(type => {
    const label = element('<label><input type="checkbox"><span></span></label>');
    const box = label.querySelector("input");
    box.value = type;
    label.querySelector("span").textContent = REMINDER_LABELS[type];
    form.querySelector(".reminder-types").append(label);
    return box;
  });
  function perform(change, success) {
    try { change(); notice.textContent = success; }
    catch (error) { notice.textContent = error.message; }
  }
  form.addEventListener("submit", event => {
    event.preventDefault();
    perform(() => conversation.updateReminderPreferences({
      cooldownMs: Number(form.elements.cooldown.value) * 1000,
      snoozeMs: Number(form.elements.snooze.value) * 1000,
      disabled: inputs.filter(box => !box.checked).map(box => box.value),
    }), "已保存提醒设置。");
  });
  root.querySelector(".reminder-clear").onclick = () =>
    perform(() => conversation.restoreReminderPreferences("clear"), "已清除本轮偏好和暂缓状态。");
  root.querySelector(".reminder-reset").onclick = () =>
    perform(() => conversation.restoreReminderPreferences("reset"), "已恢复默认。");
  const rollback = root.querySelector(".reminder-rollback");
  rollback.onclick = () => perform(() => conversation.restoreReminderPreferences("rollback", Number(versions.value)), "已回退配置。");
  const list = (selector, items) => root.querySelector(selector).replaceChildren(...items.map(value => {
    const li = document.createElement("li"); li.textContent = value; return li;
  }));
  let version, entries;
  return { root, update(log) {
    if (version !== log.version) {
      version = log.version;
      form.elements.cooldown.value = log.config.cooldownMs / 1000;
      form.elements.snooze.value = log.config.snoozeMs / 1000;
      inputs.forEach(box => { box.checked = !log.config.disabled.includes(box.value); });
      root.querySelector(".reminder-version").textContent = `当前配置 v${version} · 保存在此浏览器标签页`;
      versions.replaceChildren(...log.versions.slice(0, -1).reverse().map(v =>
        new Option(`v${v.version} · ${ACTIONS[v.action] || v.action} · ${dateTime(v.at)}${v.from ? ` · 来自 v${v.from}` : ""}`, v.version)));
      rollback.disabled = versions.disabled = !versions.options.length;
      list(".reminder-corrections", Object.entries(log.config.corrections).map(([device, label]) => `${device} · ${CORRECTIONS[label]}`));
    }
    const feedback = log.feedback.slice(-8).reverse();
    const signature = JSON.stringify(feedback);
    if (entries !== signature) {
      entries = signature;
      list(".reminder-feedback", feedback.length ? feedback.map(entry =>
        [dateTime(entry.at), ACTIONS[entry.action], `v${entry.version}`, REMINDER_LABELS[entry.event_type],
          entry.device_id, entry.label && CORRECTIONS[entry.label], entry.until && `至 ${dateTime(entry.until)}`].filter(Boolean).join(" · "))
        : ["暂无反馈"]);
    }
  }};
}
