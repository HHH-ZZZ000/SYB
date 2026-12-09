# 冲突、缺失及时间处理验收记录

2026-12-09，北京时间。测试使用临时数据库、固定回放时间或隔离前端传输。教学坐标、画质分数和遮挡标注来自仓库自编样例。

| 输入 | 实际结果 | 证据 |
|---|---|---|
| 网络接触 2 秒，定位历史 602 秒，最近 no_fix | 服务端接触单独陈述，旧位置附原时刻，当前定位待确认 | Node 用例，浏览器回放 |
| 同时刻有 30° 与 32° 两条定位 | 显示冲突与澄清，保留原记录，无当前坐标结论。另测有更早位置时仅作为历史引用 | Node 用例，[浏览器截图](browser-conflict.jpg) |
| 两来源各自有效，时间差 28 秒 | 超过 10 秒联合窗口，独立解释；另测 10 秒边界可并列解释 | Node 用例 |
| 缺来源、无观测时间或未来时间 | 说明待确认，无虚构年龄或运动结论 | Node 用例，隔离助手页面 |
| 人工标注遮挡，模型画质分段与其并存 | 原始图像、模型结果和人工标注分列；画面及现场情况待确认。不同图像编号的模型被排除 | Node 用例，[浏览器截图](browser-occlusion.jpg) |
| 从 W11 回放切回设备，再从助手查询 | 无教学坐标残留。助手输出独立设备快照和规则版本，服务端仍无采集任务 | Flask、Node 和浏览器，[助手截图](browser-assistant.jpg) |

运行记录（工程根 PowerShell）：

```powershell
$env:PYTHONPATH = 'server'
& ./.venv/Scripts/python.exe -B -m unittest test_interaction_context test_observations test_assistant
$env:PYTHON = (Resolve-Path './.venv/Scripts/python.exe').Path
node --test tests/test_interaction_context.mjs tests/test_source_state.mjs tests/test_platform.mjs tests/test_assistant.mjs tests/test_assistant_requests.mjs tests/test_visual_events.mjs
```

Python 30/30，包含 W11 新增 2 项。Node 82/82，包含 W11 新增 6 项。冲突原始证据去重及年龄展示调整后，Python 30/30 和 W11 Node 6/6 再次通过。浏览器直接使用回环 Flask，覆盖已知事实、待确认信息、澄清、三层依据和两种数据视图切换。
