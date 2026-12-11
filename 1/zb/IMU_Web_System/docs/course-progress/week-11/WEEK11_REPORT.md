# SYB-W11 交付报告

2026-12-11 复核。W11 原验收使用当时规则，当前规则为 `w11.2`，补传样本作为历史来源。软件与教学回放已有证据，真实多源联调和个人迁移仍待验。[当前进度](../COURSE_PROGRESS.md)

2026-12-09，北京时间。工程 D:/SYB/1/zb/IMU_Web_System，Git 基线 `main` / `4eec2dd`。

**第 11 周状态为部分完成。** 课程功能通过本地软件、标注回放与浏览器验收。独立个人项目迁移及教师验收待完成，本轮未采集新的真实硬件数据。

| 老师第 11 周要求 | 验收结果 |
|---|---|
| 三层对照、有效时间窗、允许异步采样 | 复用第 10 周源状态与年龄。原始观测、派生状态、交互决策同时可核对。定位与网络在 10 秒联合窗内才可并列解释。 |
| 已知事实、待确认信息、必要追问 | 助手新增只读多源上下文查询，设备未选择先澄清。规则版本、证据通道和时间可展开。 |
| 冲突或缺失输入 | 同时刻冲突、旧坐标、未来时间和缺失时间均有测试。网络接触独立于定位。 |
| 遮挡、陈旧坐标、模型与原始观测 | 浏览器验证教学遮挡未推断危险，历史位置未写成当前位置，原图、模型和人工标注分列。 |
| 带出处的教学回放及迁移 | W11 自编场景与设备视图隔离。个人模块示例已运行，独立项目目标待确定。 |

[教师第 11 周任务卡](https://ai.openkub.com/courses/ai-interaction-ux/#week-11) · [课程 T07](https://ai.openkub.com/courses/ai-interaction-ux/#plan)

### 访问方式

- [多源状态](http://127.0.0.1:5071/#/sources) → 数据来源 → 第11周上下文回放。选择案例，向下查看交互决策、派生状态及原始观测。
- [智能助手](http://127.0.0.1:5071/#/assistant) → 选择 ESP32-S3-EYE → 发送“查看多源上下文”。也可发送“查看定位依据”“查看运动依据”“查看画面依据”。5071 是使用临时 SQLite 的回环验收实例，设备视图标为隔离模拟。
- 重新开启本地隔离服务时，从工程根使用下列 PowerShell 命令。5071 需为空闲端口。

```powershell
$env:PYTHONPATH = 'server'
$env:IMU_DATABASE = Join-Path $env:TEMP ("was-w11-" + [guid]::NewGuid() + ".db")
& ./.venv/Scripts/python.exe -B -c "from app import create_app; create_app({'TEST_RUN_TOKEN':'local-w11'}).run(host='127.0.0.1',port=5071)"
```

### 变更与证据

`server/observations.py` 和 `server/week11_replay.json` 扩展既有只读快照与教学回放，`server/assistant.py` 识别限定查询。前端由 `interactionContext.js`、`ContextEvidence.js` 统一判读及显示，接入 `SourceStatus.js`、`Assistant.js` 与 `assistantSession.js`。未新增数据库迁移。

Python 30/30、Node 82/82，另有回环浏览器记录。未验证真实 GNSS、多源实物联调或真人语音。独立迁移和教师验收列入后续。第 10 周既有待补验继续单列。

[规则](CONTEXT_RULES.md) · [冲突测试](CONFLICT_TESTS.md) · [个人模块迁移](PERSONAL_PROJECT_MIGRATION.md)
