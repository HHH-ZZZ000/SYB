# 个人模块迁移示例

迁移目标是给个人设备面板增加定位反馈，将含糊的“网络在线”提示改为带观测时间、最近有效位置和澄清问题的回复。可复用 `buildContext(snapshot, "position")`，输入沿用第 10 周只读接口。以下示例从课程工程根目录执行，个人模块接入后使用自己的设备快照。

```js
import { buildContext } from "./web/models/interactionContext.js";
const response = await fetch("http://127.0.0.1:5071/api/observations?view=replay&context=1&step=0");
if (!response.ok) throw new Error("读取演示快照失败");
const report = buildContext(await response.json(), "position");
if (report.states.gnss.status !== "no_fix" || report.states.gnss.ageMs !== 602000 || !report.question)
  throw new Error("未保留定位上下文");
console.log(report.message);
```

示例输出包含教学网络接触、10:00 的历史位置、当前定位待确认及澄清问题。个人模块只需取 `message` 渲染，用 `raw` 和 `states` 展开依据。切换到真实数据时请求本项目的设备视图，保持同一快照的来源标记。

**迁移状态**。示例已在课程工程运行。独立个人工程目标尚未确认，实际迁移待完成。目标确定后，用 no_fix 和证据冲突两组输入检查是否保留旧观测时间并出现追问。
