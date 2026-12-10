# 后续 AI 协作交接

**2026-12-10 · SYB-W13。** 现有设备工程新增可选 `IMU_TARGET_INFERENCE`，复用端侧课 ESP-DL 原模型。加入 USB 串口回执与「推理能力」页，Flask 视觉记录含主机位置及耗时。5073 为进程级回环验收实例，5 次真主机 BRISQUE 及浏览器通过；普通和 W13 固件均编译成功。板上仍为旧采集固件，刷写和实体 T09 待验。整周部分完成，停在第 13 周。[交付报告](week-13/WEEK13_REPORT.md)

**2026-12-10 · SYB-W12。** 智能助手新增「提醒与偏好」。前端沿用结构化视觉事件及人工纠正 API，标签页偏好、去重和短期状态由 `VisualEventLog` 保存，`AssistantSession` 处理到期重验证。5072 为标注模拟数据的临时验收实例。Node 87/87，Python 41/42，唯一失败为历史 schema 断言。整周部分完成，独立个人工程接入及现场验收待补，本轮停止于 W12。[交付报告](week-12/WEEK12_REPORT.md)

**2026-12-09 · SYB-W11 交接。** 新入口位于多源状态页和助手“查看多源上下文”。`/api/observations?context=1` 复用 W10 快照，`web/models/interactionContext.js` 以规则 w11.1 输出可追溯回复。5071 回环实例使用临时库，回放明确标注 W11-DEMO。Python 30/30、Node 82/82，并有浏览器证据。整周部分完成，个人工程迁移及教师验收待补，本轮停在 W11。[第 11 周交付](week-11/WEEK11_REPORT.md)

**2026-12-09 夜间接续 · W10 已开发，等待二次验收。** 当前代码 schema 8，正式库本轮保持 v7。新入口 `#/sources`、只读 `/api/observations`、`server/observations.py` 和 `web/models/sourceState.js`。四个来源独立判断；教学 GNSS 不写真实库。硬件证据为 23:17:41.090 收到的 USB 真样本 #1（seq=3546），没有可核验的墙上观测时间。热点直传和独立个人项目迁移仍待验。复验请先读本周文档，以下为此前审计，不能把其中“缺多源页面”当成当前结论。 [本周报告](week-10/WEEK10_REPORT.md) · [测试及局限](week-10/TIME_PROCESSING_TESTS.md)

审计日期：2026-12-09（北京时间）。Git 基线：`main`，`4eec2dd2914eec923cf61b66959f745bc30b28ce`。项目目录 `D:\SYB\1\zb\IMU_Web_System`，Git 根 `D:\SYB`。审计前 `README.md` 已修改，外层 `.workbuddy/` 未跟踪，均属已有内容。接手时先检查是否漂移；从这份交接和相应模块入手。

本项目为《AI交互原型与用户体验设计》持续演进工程，公开 V2.1 课程覆盖 ESP32–VPS–Web、语言/语音、视觉和实体输入、可靠任务、多源状态、端云协同、两轮体验测试与个人迁移。 [课程与任务卡](https://ai.openkub.com/courses/ai-interaction-ux/#weeks)

## 栈、架构与入口

- 板端 ESP32-S3-EYE、ESP-IDF 5.4.4、FreeRTOS/C、QMA6100P、OV2640、MENU/GPIO 灯、Wi-Fi/HTTP。固件应用名 `imu_qma6100p`，入口 [main.c](../../device/main/main.c#L590)。独立 sin_model 微课在同 Git 根的别处，不属于当前设备程序。
- 服务 Python 3.11 / Flask / flask-sock / SQLite v7，入口 [app.py](../../server/app.py#L107)。数据向上经 HTTP 上传，浏览器经 WebSocket 或增量轮询显示。设备通过命令 GET 领取和状态 POST 回执，样本/图像按任务关联。 [数据库](../../server/database.py) · [任务](../../server/tasks.py) · [JPEG](../../server/images.py)
- 前端原生 ES 模块/CSS、ECharts、Hash 路由。助手页面的文字与浏览器 ASR 统一进入 `AssistantSession.send()`，规则解析决定查询或创建同一系统内的设备任务。TTS 只播报已校验回复。 [路由](../../web/router.js) · [助手](../../web/pages/Assistant.js) · [规则](../../server/assistant.py) · [会话](../../web/services/assistantSession.js) · [语音](../../web/services/assistantVoice.js)
- 主机 CPU BRISQUE 画质回归，图像记录、推理、人工纠正、重拍关联、事件确认/忽略及标签页冷却。分数越低画质失真越少，有拒识区间；半遮挡可能被评为低失真。 [视觉](../../server/vision.py) · [模型](../../server/vision_model.py) · [事件](../../web/services/visualEvents.js)

## 如何启动与复测

已有依赖时从工程根运行 `& "./.venv/Scripts/python.exe" server/app.py`，入口 `http://localhost:5000/`，助手 `#/assistant`。默认服务使用正式库并监听局域网，开发操作前明确环境。项目提供 `run.bat`，缺依赖时会尝试安装，因此隔离审计直接用现有 venv。设备配置由 `device/configure.py` 生成私有 `config.local.h`，不得读取或复制其秘密到报告。使用正确的 ESP-IDF 环境，正常构建命令为在 `device` 下运行 `idf.py build`；烧录不在本次审计内。跨电脑语音要受信 HTTPS。本机/LAN 已有历史证据，未找到本项目的 VPS 部署凭证。

回归命令与证据边界见 [验证清单](VERIFICATION_CHECKLIST.md)。本次临时回环 HTTP 12/12，Node 119/119，后端 144/149（5 次断言失败，3 个独立失败用例）；真实 BRISQUE 5 样本复跑，临时副本的固件编译链接成功。正式库只读 quick_check 通过，最后样本 318918，北京时间 2026-11-08 23:00:16。审计时看到 COM3 和 5000 无监听，未复测现场板卡或真人语音。历史实拍、重拍和远程采集看 `server/IMAGES.md`、`server/VISUAL_EVENTS.md`、`server/TASKS.md` 及它们指向的 `.qa` 记录。

## 进度、断点和下一步

开发主线到 W9；W10/12/14/15 已有可复用基础。严格整周统计为 1 已验证（W7）、2 待验证（W2/5）、9 部分完成、5 未完成、1 有缺陷（W15）。连续通过 0 周，因为 W1 缺授权 VPS 实测。单项真实证据包括真 IMU、远程关联采样、按需 JPEG、主机真实视觉与真设备重拍。完整 T01–T12、学校成绩和硬件当前在线均不可由此推定。 [逐周依据](COURSE_PROGRESS.md)

后续先对齐后端迁移与测试隔离语义，修复旧 PENDING 任务恢复后被下发。当前 PENDING 在模拟时钟过一小时仍可下发，SENT/RUNNING 有各自时限，助手取消仅阻止本轮等待、显示和 TTS。历史并发不稳定本次未复现。下一步用临时数据库先固化这些约束，之后再做当前版本设备、VPS、老师授权语言服务和真人音频复验。 [问题证据](PROJECT_AUDIT.md) · [实施顺序](NEXT_STEPS.md)

尚缺或待验的主要交付是教学按键消息和回应/取消、真正运行时 LLM、真人 ASR/TTS 与取消时序、符合教学目标的画面/遮挡基线、首轮同伴原始记录、多源独立状态和证据窗、显式提醒偏好、目标端推理、板端断网补传、完整服务端任务生命周期、第二轮体验测试、个人迁移及现场归档。

## 协作约束

- 本次仅写审计文档。后续未获明确授权时不改业务、测试标准、正式库、VPS、板卡、依赖或 Git 历史。禁止重置、覆盖旧未提交工作。紧贴当周任务，复用当前系统。
- 测试默认临时库、回环端口与夹具，使用真设备要明确设备、环境和动作。任何迁移先备份并在副本核对值、ID、时间。持久数据可能是历史；旧图、旧采样、模拟设备、模型假输出不得冒充本轮真实证据。
- `request_id` 在助手交互和旧任务协议中是不同层的编号。保持任务/设备/结果/时间验真；不能用最近记录替代本次任务。真实停止需区分取消等待、未领任务取消和已执行动作的设备回执。
- 板、主机模型、浏览器语音和远端服务的运行位置逐一写清。密钥、串口原日志或图像未经授权不外传。任务反馈和人工纠正可追溯；同伴测试保留失败、样本量、版本与测试条件。
- 后续只重审改动及其影响路径。先核对 Git 及测试基线，注明实测、静态推断、历史结果与未知；不要把本次或历次某次成功变成所有版本的默认通过。
## WAS-W10-FINAL 收尾记录（2026-12-09）

课程工程 D:/SYB/1/zb/IMU_Web_System，Git 根 D:/SYB，main / 4eec2dd2914eec923cf61b66959f745bc30b28ce。本轮未更改业务代码。5070 回环临时服务展示先前真实串口快照，非当前实时采样；回放 no_fix 和切换隔离已复核。freshness 测试 2/2，迁移示例运行成功。热点直传和独立个人项目迁移列入期末补验，W10 仍部分完成，用户要求收尾后停止。[本周报告](week-10/WEEK10_REPORT.md)
