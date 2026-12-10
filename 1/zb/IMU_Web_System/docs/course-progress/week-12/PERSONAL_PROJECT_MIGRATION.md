# 个人项目迁移记录

独立个人工程目标尚未明确，本次在课程工程提供了可运行、可见且可撤回的偏好设置组件。可在个人项目的提醒界面复用 [ReminderSettings.js](../../../web/components/ReminderSettings.js) 与 [visualEvents.js](../../../web/services/visualEvents.js)。组件依赖一个包含 `updateReminderPreferences` 与 `restoreReminderPreferences` 的宿主，配置更新后用 `update(log)` 重绘。

下面的最小示例从项目根用 Node 的模块模式执行。个人页面接入组件后，可在「允许的视觉提醒」取消画质询问，再使用「回退配置」撤回。

```js
import assert from "node:assert/strict";
import { VisualEventLog } from "./web/services/visualEvents.js";

const log = new VisualEventLog(null);
const event = { event_id: "example", device_id: "LOCAL_PROTOTYPE", event_type: "visual_uncertain" };
const original = log.version;
log.configure({ disabled: ["visual_uncertain"] });
assert.equal(log.suppression(event), "disabled");
log.restore("rollback", original);
assert.equal(log.suppression(event), null);
assert.equal(log.versions.at(-1).from, original);
console.log("关闭与撤回通过", original, log.version);
```

该示例已运行。实际的可见控制与撤回流程也已在课程工程浏览器验收。独立个人项目接入待完成，验收时应提供个人工程路径、同类提醒关闭与撤回前后的界面和输出。
