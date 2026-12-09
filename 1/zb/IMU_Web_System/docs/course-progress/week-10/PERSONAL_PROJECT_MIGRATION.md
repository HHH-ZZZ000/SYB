# 个人项目迁移记录

2026-12-09（北京时间） · 分支 `main` · 基线 `4eec2dd2914eec923cf61b66959f745bc30b28ce`。

**状态：可复用模块及实际主项目调用已验证，独立个人项目迁移待完成。** 当前工作区未识别出已确认为学生个人项目、且有授权修改的独立目标；旁系微课固件不能直接算作个人迁移成果。

## 可以迁移的内容

[sourceState.js](../../../web/models/sourceState.js) 导出 `freshness(observedMs, nowMs, ttlMs)`。仅依赖 JavaScript 标准库，不依赖 Flask、设备、DOM 或图表库。输入为毫秒，返回 `{ageMs, freshness}`。无时间、未来时间或非法阈值产生 unknown；超过阈值返回 stale；恰好等于阈值仍 fresh。若界面还需显示“缺来源/未尝试/无有效解”，可用同文件的 `sourceState(source, nowMs)`，独立保留最近尝试与最近有效值。

**实际主项目使用**：多源页每秒调用 `sourceState` 重算年龄；USB 真值的时间未知时保留值，不显示为当前新鲜测量。[界面调用](../../../web/pages/SourceStatus.js) · [串口截图](usb-source.jpg)

## 独立页面示例

以下使用固定时钟演示个人面板中的“数据过期”提示，示例不代表已接入另一个工程。

```js
import { freshness } from "./sourceState.js";

const observation = { observedMs: 1000, value: 22.4 };
const state = freshness(observation.observedMs, 11001, 10000);
const message = { fresh: "当前读数", stale: "上次读数已过期", unknown: "观测时间未知" }[state.freshness];
// 此时 message 为“上次读数已过期”，原 value 仍可作为历史值展示。
```

已执行 `node --test tests/test_source_state.mjs tests/test_platform.mjs`。固定时钟验证等于阈值及超过 1 ms 两个边界，亦覆盖缺时、未来、no_fix 和来源缺失。

## 最后一步

由学生指定自己的仓库、页面和真实输入字段。将上述模块接入该页实际渲染路径，保留原观测时间，在“正常→过期→缺时间”三个输入下观察页面；保存目标文件路径、修改记录、测试结果和前后截图。获得独立项目证据后再更新迁移状态。
