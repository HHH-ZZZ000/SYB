# 18 周课程进度对照

**2026-12-10 · SYB-DEPLOY-06。** 教学服务器报告应用运行中，COM3 可读真实三轴串口数据。远端认证、入库与网页数据一致性未验，W13、W14 的实物和恢复补验状态不变。[交接](AI_HANDOFF.md)

**2026-12-10 · SYB-W14 为 🟠 部分完成。** 板端断网缓存、补传协议、Web 状态和命令领取期限已实现。定向测试、ESP32-S3 编译及浏览器状态注入通过。真实断网与恢复、容量实测和独立个人项目迁移待验。[第14周报告](week-14/WEEK14_REPORT.md)

**2026-12-10 · SYB-W13 为 🟠 部分完成。** 真主机推理与能力区分已验，可选 ESP32 推理固件已编译。刷写授权、实物推理及 T09 实体反馈待补。[第 13 周报告](week-13/WEEK13_REPORT.md)

**2026-12-10 · SYB-W12 为 🟠 部分完成。** 五类反馈、去重、冷却与版本回退已通过软件及浏览器复核。独立个人项目迁移与现场验收待完成。[第 12 周报告](week-12/WEEK12_REPORT.md)

**2026-12-09 · SYB-W11 当前状态为 🟠 部分完成。** 三层上下文、来源时间窗、可追溯回复、冲突及缺失回放通过本地软件和浏览器验证。独立个人迁移、真实多源联调与教师验收待补。下方原审计表为历史基线。[第 11 周交付报告](week-11/WEEK11_REPORT.md)

**2026-12-09 夜间增补 · W10 仍为 🟠 部分完成。** 开发主线现已进入第 10 周。独立状态页和 W10-T01～T11 软件/回放证据齐全，T12 本次用真 QMA6100P、COM3、隔离 SQLite 及浏览器复验；板端热点 HTTP 直传和独立个人项目迁移仍待验。下表和统计为先前审计快照，周数统计未因局部实测而上调。 [本周逐项验收](week-10/WEEK10_REPORT.md)

审计日期：2026-12-09（北京时间）。审计基线：`main`，`4eec2dd2914eec923cf61b66959f745bc30b28ce`（项目在审计前已有未提交的 README 修改）。本表是技术审计判断，课程成绩及补验由教师认定。

课程依据为公开的 V2.1 修订建议稿（2026-09-07，网页标注课程源提交 `8bbcdbda3633ba4443577836b59e5d444bb03613`）。本次读到了课程描述、标准、授课计划、18 张周卡、T01–T12 和最终取证规则。网页提示完整教案和 HTML/PPTX 课件尚未发布。各周链接进入公开课程原文，表内要求为审计归纳。 [课程描述](https://ai.openkub.com/courses/ai-interaction-ux/#description) · [课程标准](https://ai.openkub.com/courses/ai-interaction-ux/#standard) · [授课计划](https://ai.openkub.com/courses/ai-interaction-ux/#plan)

状态按全周核心要求判定。已验证可引用具体的历史实物记录，同时注明本次未复验。待验证表示功能存在而必要运行证据不足。部分完成表示已有对应实现，但有实质功能或交付缺口。存在故障表示已取得明确的违反本周要求的运行证据。未完成表示项目内未查到对应核心交付，课程外或校内系统中的实际提交情况未知。

| 周次 | 课程任务 | 当前状态 | 已实现内容 | 证据位置 | 缺失内容 | 待验证事项 | 优先级 |
|---|---|---|---|---|---|---|---|
| [1](https://ai.openkub.com/courses/ai-interaction-ux/#week-01) | 真传感源、网络、VPS 入库、Web 展示 | 🟠 部分完成 | QMA6100P 真三轴 g、采样和接收时间、旧值/离线显示、历史查询 | [固件 sensor_task](../../device/main/main.c#L180)、[上传与状态](../../server/app.py#L232)、[历史实机链路](../../README.md#2026-09-16-实机验收结果)、`.qa/phase6-12/real-chain-audit.json` | VPS 部署入口和可复核的上云记录未发现；观测来源、状态、时间质量和单位未完整结构化 | T01a、T06，真实测量→授权 VPS 原始行→浏览器；保留个人改动和运行说明 | P0/P1 |
| [2](https://ai.openkub.com/courses/ai-interaction-ux/#week-02) | Web 触发新采集、追踪回执与终态 | 🟡 已实现待验证 | 新采样任务、设备领取/运行、关联 record、状态页面；历史真板成功，当前软件异常用例通过 | [任务说明与 UUID/记录 1266](../../server/TASKS.md#2026-09-23-实机验收)、[execute_capture](../../device/main/main.c#L414)、[事务与超时](../../server/tasks.py#L116)、[按钮测试](../../tests/test_dashboard.cjs) | 核心功能已具备；需统一版本的状态图与完整实物联调证据 | T01b/c，暂停周期上传但保留命令、改姿态、重复点击及真断电；旧记录不能作本次结果 | P1 |
| [3](https://ai.openkub.com/courses/ai-interaction-ux/#week-03) | 实体按键、教学求助、远端回应/取消 | 🟠 部分完成 | MENU ADC 去抖与 GPIO3 灯反馈；断网可本地反馈，有网触发的是一次 IMU 采集；网页可发现任务 | [handle_press](../../device/main/button_capture.c#L157)、[LED 状态](../../device/main/led_feedback.c#L15)、[任务卡测试](../../tests/test_dashboard.cjs) | 教学求助测试消息、接收者回应/取消及可区分的三方阶段；同伴走查 | 实人按键和观察灯效；断网本地确认但显示未送达；联网由教学查看者明确回应或取消 | P1 |
| [4](https://ai.openkub.com/courses/ai-interaction-ux/#week-04) | 授权运行时模型映射查询/新采集 | 🟠 部分完成 | 中文规则解析、限定设备和参数、澄清、已有查询与真任务工具分开、严格核验采样 | [interpret](../../server/assistant.py#L79)、[受限工具](../../web/services/assistantTools.js)、[HTTP 联调](../../tests/test_assistant.mjs)、`.qa/network-new-task-evidence.json` | 授权运行时语言服务与模型输出结构校验的真实接入；位置信息不足时沿用澄清，不补造定位 | T02/T04，校内授权模型、模型坏 JSON/越界、断网降级与同一板卡新旧记录对照 | P1 |
| [5](https://ai.openkub.com/courses/ai-interaction-ux/#week-05) | 按键说话、共享任务入口、真实语音播报 | 🟡 已实现待验证 | 浏览器麦克风 Web Speech、半双工、文字回退、合成与状态、权限和超时分支 | [语音适配](../../web/services/assistantVoice.js)、[接入记录](../../server/ASSISTANT.md#第五周按键说话与语音播报)、[语音替身](../../tests/test_assistant_voice.mjs) | 真人端到端证据；历史浏览器 ASR 启动超时，TTS 仅有开始/结束事件，缺听感 | T02，在 localhost/受信 HTTPS 实说同一查询与采集任务，确认识别和实际声音；复核无声/拒绝权限/超时 | P1 |
| [6](https://ai.openkub.com/courses/ai-interaction-ux/#week-06) | 澄清、停止、迟到隔离与响应时间 | 🟠 部分完成 | request_id 当前轮归属、短期补参、替换、取消、停止播报、迟到忽略 | [取消与归属](../../web/services/assistantSession.js#L128)、[请求回归](../../tests/test_assistant_requests.mjs)、`.qa/week6-cancel-proof.png` | 真人语音连续交互和正常/异常实测时序表，含输入结束→首次反馈/完成及取消→停止 | T05，真人中途反悔、A/B 乱序、从取消回到可操作；区分交互取消与后台执行 | P1 |
| [7](https://ai.openkub.com/courses/ai-interaction-ux/#week-07) | 按需快照及时间、来源、失败表达 | ✅ 已完成并验证 | 实拍 JPEG、任务/帧时间/记录校验、过期和坏图提示、保留策略；历史真板成功、摄像头禁用、迟到隔离 | [execute_image_capture](../../device/main/main.c#L463)、[图像接口](../../server/images.py#L85)、[实机记录](../../server/IMAGES.md#定向验证记录2026-09-29)、`.qa/week7-real-task.json` | 无已识别的核心功能缺口；真实物理遮挡和当前版本复验待补。迁移回归红项另列为公共基线缺陷 | T03/T06，现固件再走一次单拍、摄像头不可用和旧图拒绝；核对授权及保留窗口 | P1 |
| [8](https://ai.openkub.com/courses/ai-interaction-ux/#week-08) | 真模型、拒识、误判对照、纠正 | 🟠 部分完成 | BRISQUE 实推理，失真分数、模型版本、应用分段、绑定图像、人改及重拍。5 样本本次重跑 | [推理函数](../../server/vision_model.py#L21)、[推理与反馈接口](../../server/vision.py#L88)、[基线限制](../../server/VISION.md)、[样本脚本](../../tests/verify_vision_baseline.py) | 仍缺经验证可处理画面可用性/遮挡的教学基线或明确认可的替代评价；半遮挡反例得到 quality_good，人工遮挡标签不等于检测。场景粗分类是拓展 | T03/T04，用教师基线及真实授权正常/遮挡/未知图做对照并记录误判 | P1 |
| [9](https://ai.openkub.com/courses/ai-interaction-ux/#week-09) | 视觉事件、确认/忽略/冷却、中期测试 | 🟠 部分完成 | 事件优先级、一次确认、会话冷却、旧请求隔离；有真实重拍、新推理和拒绝不重拍记录 | [分类/冷却](../../web/services/visualEvents.js)、[会话协调](../../web/services/assistantSession.js#L238)、[中期历史证据](../../server/VISUAL_EVENTS.md)、`.qa/week9-verification.json` | 同版本语音/视觉/实体联合演示、首轮同伴任务原始记录、个人迁移选题及闭合修复记录 | T08/T12，确认/忽略/过期、模型与采集失败、语音选择，按三类原因记录 | P1 |
| [10](https://ai.openkub.com/courses/ai-interaction-ux/#week-10) | 独立多源观测与当前状态 | 🟠 部分完成 | IMU 采样/接收时间分列、IMU 新鲜度和摄像头模式；已有历史图时间；拒绝假陀螺仪 | [latest_payload](../../server/app.py#L265)、[toDevice](../../web/models/Device.js#L26)、[图像记录](../../server/database.py#L93) | 缺统一多源状态页及各源“未尝试/失败/成功/陈旧”、独立年龄和来源、回放标签与原时保留；没有 GNSS/no_fix 功能 | T06/T07，真 IMU＋已验证第二来源或标注回放，模拟旧位置＋新 no_fix/网络在线 | P2 |
| [11](https://ai.openkub.com/courses/ai-interaction-ux/#week-11) | 从多源证据解释和追问 | 🟠 部分完成 | 三层对照、异步证据窗、规则版本及可追溯回复，T07 软件与回放复核 | [本周报告](week-11/WEEK11_REPORT.md) · [冲突测试](week-11/CONFLICT_TESTS.md) | 独立个人工程迁移 | 教师验收与真实多源联调 | P2 |
| [12](https://ai.openkub.com/courses/ai-interaction-ux/#week-12) | 用户纠错改变提醒、可撤回 | 🟠 部分完成 | 五类反馈、短期暂缓、同观测去重、配置审计和版本回退。纠正前后提示 3→1，均无新任务 | [提醒规则](week-12/REMINDER_RULES.md) · [实际测试](week-12/FEEDBACK_TESTS.md) | 独立个人项目接入 | T08 隔离通过，真实硬件与教师现场待验 | P2 |
| [13](https://ai.openkub.com/courses/ai-interaction-ux/#week-13) | 目标端真实推理和联网服务 | 🟠 部分完成 | ESP-DL 板端接口和 USB 页面已接入，可选固件构建通过；主机断外联真模型和联网能力提示已验 | [运行位置](week-13/RUNTIME_LOCATION_MATRIX.md) · [测试](week-13/OFFLINE_INFERENCE_TESTS.md) | 云语言服务未配置，VPS 缺确认入口 | T09 板端推理和实体反馈在授权刷写后现场验证 | P2 |
| [14](https://ai.openkub.com/courses/ai-interaction-ux/#week-14) | 离线本地确认、恢复补传、队列满 | 🟠 部分完成 | 板端有界 RAM 队列、重试和丢失计数，服务端同 ID 去重、分列时间、实时隔离、领取前命令期限，Web 显示待发和回执 | [本周报告](week-14/WEEK14_REPORT.md) · [定向测试](week-14/OFFLINE_RECOVERY_TESTS.md) | 板端缓存跨断电不保留；独立个人项目实迁待完成 | T10，获授权后实板复核断网、队列满、恢复吞吐及丢失计数。双链路具备后另验真实切换 | P2 |
| [15](https://ai.openkub.com/courses/ai-interaction-ux/#week-15) | 重复、乱序、过期与取消任务 | 🔴 存在故障 | 隔离测试证明终态不可覆写、相同任务关联上传幂等、旧 UI 回复隔离；已有 SENT/RUNNING 超时 | [领取](../../server/tasks.py#L116)、[超时](../../server/tasks.py#L203)、[交互取消](../../web/services/assistantSession.js#L144)、本次一小时模拟时钟实验 | 旧 PENDING 仍被下发；服务端无取消或领取前过期语义；无完整重试/重复命令契约和三课联调 | T05/T09/T10/T11，旧设备回复、取消、过期、并发及服务恢复组合故障 | P0 |
| [16](https://ai.openkub.com/courses/ai-interaction-ux/#week-16) | 两轮可比较任务体验测试 | ❌ 未完成 | 有自动化工程回归、历史耗时和交互截图，可当准备材料 | [验证索引](VERIFICATION_CHECKLIST.md)、`.qa/` | 未发现两个可比较轮次的匿名参与者原始记录、失败与帮助次数、指标及问题—改动证据 | T12，按课标同类任务对照首轮与第二轮，报告样本与局限 | P3 |
| [17](https://ai.openkub.com/courses/ai-interaction-ux/#week-17) | 基于证据改进与个人模块迁移 | ❌ 未完成 | 可迁移取消/提醒模块，既有 Git 和软件回归可复用 | [交接](AI_HANDOFF.md)、[路线](NEXT_STEPS.md) | 未见个人项目中的可运行迁移、个人修改证据、前后对照和发布候选 | 学生解释、独立小修改、失败排查和迁移后的功能回归 | P3 |
| [18](https://ai.openkub.com/courses/ai-interaction-ux/#week-18) | 现场验收、联合复盘与成果归档 | ❌ 未完成 | 有可启动原型及历史实物/模型证据 | [总体审计](PROJECT_AUDIT.md)、[共同验收清单](VERIFICATION_CHECKLIST.md) | 未见现场签认、同版本正常/异常任务、完整源码/版本与部署说明、合并报告、个人贡献迁移索引 | 老师和学生现场验正常与异常、核对真实位置/来源/版本，登记遗留和补验 | P3 |

| ✅ 已完成并验证 | 🟡 已实现待验证 | 🟠 部分完成 | ❌ 未完成 | 🔴 存在故障 | ⚪ 无法判断 |
|---:|---:|---:|---:|---:|---:|
| 1 | 2 | 9 | 5 | 1 | 0 |

开发主线到第 9 周。第 10、12、14、15 周已有部分相关代码，跨周共用底座不自动计作整周完成。第 1 周实物通过的是本机/LAN 路径，缺授权 VPS 证据。因此从第 1 周开始的严格连续通过为 **0 周**。整周审计通过为 **1/18（5.6%）**。这个数按周卡证据判定，不代表功能实现率或学校成绩。各周任务数量和权重不同，本次未定义可计算的功能实现率分母，也未推算课程分数。

公开标准的总评为过程性 70%（基础与语言 20、视觉与多源 20、联调恢复 15、测试记录 15），成果性 20%（最终原型 15、报告与迁移 5），综合性 10%（个人解释、修改、复盘）。第 9、15、18 周分别检查中期、联合联调与最终验收。最终交付是一套板端/VPS/Web 工程、部署和版本说明、接口与状态、合并测试报告、个人迁移与贡献索引。至少要有语言/语音、视觉、实体输入和两类反馈，其中一种来自真实实体，另有至少一条真实目标端本地推理。第 18 周现场运行正常任务并抽测异常恢复。 [考核与评价](https://ai.openkub.com/courses/ai-interaction-ux/#standard) · [取证、归档与审核](https://ai.openkub.com/courses/ai-interaction-ux/#plan)
## WAS-W10-FINAL 收尾记录（2026-12-09）

W10 软件及回放经浏览器复核，此前真实 QMA 串口样本再次显示；本轮没有新采样。独立个人项目迁移、热点 HTTP 直传和教师二验待补验，保持 🟠 部分完成。待办列入期末清单，不阻塞后续课程开发。[本周报告](week-10/WEEK10_REPORT.md)
