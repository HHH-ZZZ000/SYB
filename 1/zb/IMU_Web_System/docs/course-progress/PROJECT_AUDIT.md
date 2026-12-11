# 学期项目审计

这份文件保留 2026-12-09 的审计快照。最新 schema、各周状态和远端部署证据见[课程进度](COURSE_PROGRESS.md)和[交接](AI_HANDOFF.md)。

审计日期：2026-12-09（北京时间）。Git 基线：`main`，`4eec2dd2914eec923cf61b66959f745bc30b28ce`，本地 `origin/main` 跟踪引用同点（未 fetch）。上一提交 `21d111b`。工程根为 `D:\SYB\1\zb\IMU_Web_System`，Git 根为 `D:\SYB`。进入审计时已有工程 `README.md` 修改和工作区 `.workbuddy/` 未跟踪内容，均保留。

工程为 ESP32-S3-EYE 智能传感监控平台。按公开 V2.1 任务卡，开发主线到第 9 周，后续若干机制已有底座。Windows 本地程序可启动，软件测试有可复现的红项。历史实物记录支持加速度、命令下发和抓图。本次没有现场测量，新鲜度和部署状态见下。 [逐周对照与判定口径](COURSE_PROGRESS.md)

## 实际技术栈和入口

| 层 | 已查到的实现 | 入口与依赖 |
|---|---|---|
| 板端 | ESP-IDF 5.4.4、C、FreeRTOS、Wi-Fi 2.4 GHz、HTTP、USB 串口、PSRAM；QMA6100P 三轴加速度（±2 g），OV2640 JPEG/MJPEG，MENU ADC 和 GPIO3 灯反馈 | [主程序](../../device/main/main.c#L590)、[驱动](../../device/main/qma6100p.c)、[摄像头](../../device/main/camera_monitor.c)、[按钮](../../device/main/button_capture.c)、[构建清单](../../device/main/idf_component.yml) |
| 服务 | Python 3.11.1，Flask 3.1.3、flask-sock 0.7.0 / simple-websocket 1.1.0；SQLite（本库 schema 7，代码使用 WAL，连接锁等待 5 秒） | [app factory](../../server/app.py#L107)、[数据库初始化](../../server/database.py#L31)、[任务状态机](../../server/tasks.py)、[推送](../../server/telemetry.py)、[依赖](../../server/requirements.txt) |
| Web | 原生 ES modules、CSS、Hash 路由、ECharts 5.6.0 本地包。总览、监控、实时、历史、助手、设置，保留摄像头路由实现 | [页面入口](../../web/index.html)、[路由](../../web/router.js)、[实时订阅和回退](../../web/services/telemetry.js)、[架构约定](../../web/ARCHITECTURE.md) |
| 语言与语音 | 服务端正则/规则解释中文，Web 工具层校验后提交查询/任务。浏览器 Web Speech ASR/TTS，文字继续可用 | [意图解释](../../server/assistant.py#L79)、[任务工具](../../web/services/assistantTools.js)、[请求归属](../../web/services/assistantSession.js)、[语音](../../web/services/assistantVoice.js) |
| 图像与视觉 | Pillow 12.3.0 验证 JPEG，真实 OpenCV BRISQUE LIVE-R2（opencv-contrib-python-headless 4.10.0.84、NumPy 2.2.6、主机 CPU、模型文件校验）；记录人工纠正/重拍；20 张/设备加 10 分钟近期保护 | [图像](../../server/images.py)、[模型](../../server/vision_model.py)、[模型和反馈 API](../../server/vision.py)、[事件与冷却](../../web/services/visualEvents.js) |
| 运行与配置 | Windows `run.bat` 可自动检查并尝试安装依赖。审计使用已有 venv，避免触发安装。服务入口 `server/app.py`，默认监听 `0.0.0.0:5000`。开发配置由 `device/configure.py` 生成被忽略的 `device/main/config.local.h` | [运行入口](../../run.bat)、[配置脚本](../../device/configure.py)、[启动说明](../../README.md#启动本地版) |

## 接口与数据流

```text
QMA6100P → sensor_task → RAM 最新样本槽 → POST /api/upload
  → SQLite sensor_data → /api/latest、/api/status、/api/history、/api/records、CSV 导出
  → /ws/telemetry 或 HTTP 增量轮询 → 浏览器图表

文字 / 浏览器 ASR → AssistantSession.send → POST /api/assistant/interpret
  → 查询已有记录，或 POST /api/task/create → tasks
  → 板端 GET /api/device/command → 状态回执 → 本次新样本或 JPEG 上传
  → 设备、任务、结果 ID 和时间核验 → Web 回复 / TTS

OV2640 → image_capture → POST /api/device/task/<id>/image → JPEG + image_records
  → /api/vision/infer → vision_inferences → 视觉事件 → 用户确认或忽略
  → 只有明确确认才建新 task；/api/vision/feedback 记录人工判断和重拍关联
```

采样和上传目标周期均为 100 ms，命令轮询基础周期 1 s，失败退避最高 8 s。服务端用最近接收时间判定新鲜度（10 s），老记录保留原时间。陀螺仪列为预留字段，当前库非空 `gyro_x` 行数为 0。服务器任务编号在协议里名为 `request_id`，助手交互 UUID 和设备任务 UUID 同时存在，前端将后者显示为 `task_id`。分别使用 `result_sample_id` 和 `result_image_id`，周期样本不能自动完成任务。SENT 代表服务端提交下发，RUNNING 才有设备回执；SENT 30 秒、RUNNING 60 秒进入服务端超时判定，扫描每 5 秒。浏览器等待预算和数据库终态是两个概念。 [任务协议](../../server/TASKS.md) · [接口实现](../../server/app.py#L180)

环境变量仅核对名字和用途。 `IMU_DATABASE` 指定 SQLite，`IMU_CAMERA_PREVIEW` 默认关闭，`IMU_CAMERA_URL` 指定预览上游，`IMU_ASSISTANT_DEVICE_ALIASES` 和相关应用配置限定别名，`IMU_VISION_GOOD_MAX` / `IMU_VISION_POOR_MIN` 配置应用分段。板端网络配置未读出秘密，没有发现产品端 LLM 客户端或凭据配置样例。跨电脑语音需要已受信 HTTPS 或浏览器认可的安全环境，本机使用 localhost。 [助手说明](../../server/ASSISTANT.md) · [视觉说明](../../server/VISION.md)

## 目录与版本关系

- `device/`、`server/`、`web/` 是产品实现，`tests/` 与 `server/test_*.py` 是各层测试，`README.md`、`design.md`、`server/*.md` 和 `web/ARCHITECTURE.md` 提供说明。Git 已跟踪代码与许可证。ECharts 及 BRISQUE 权重是第三方依赖。
- `.qa/` 存历史快照、实机日志、旧版本 DB、副本、隔离夹具和截图。优先核对包含终态、关联 ID 或串口时间的证据。早期 Phase 2 只验证 SENT，Phase 3 才有闭环。留存的旧固件/DB/脚本不属于当前运行入口，禁止用旧副本覆盖当前库。`.venv/`、`device/build/`、`managed_components/`、私有配置和缓存都不计入课程新增功能。
- `web/pages/CameraManage.js` 仍是可加载路由，侧栏入口和主流程不同，属于保留实现。旧 MJPEG 代理和新按需图像任务有独立语义，预览默认关闭。
- 同 Git 根的 `1/cww/mvp/microcourses/03_run_sin_model` 是独立 ESP-DL 示例，有单独固件工程及模型。邻近 RKLLM 的部署脚本也只对应其项目。两者均未被本工程引用，不计入第 13 周或 VPS 证据。工作区 `.workbuddy/memory/2026-10-09.md` 是历史分析补充，裁决以实跑和源码为准。
- 递归搜索业务目录、配置和 Git 跟踪路径后，未发现本工程的 VPS部署清单、反代/服务单元、已授权 VPS 运行记录、GNSS 驱动、持久补传队列或运行时 LLM 适配。当前范围无法证明同学、老师或外部空间中不存在相关资料。公开站点可读，课组私有源未访问。

## 审计时的运行证据

常用端口 5000 未发现监听。Windows 枚举到通用 USB 串行设备 COM3，未打开串口、识别板载版本或发送命令。正式 `server/sensor.db` 以只读 immutable 模式打开（未见 WAL 文件），`quick_check = ok`、`user_version = 7`。存量统计如下。

| 表 | 行数及观察 |
|---|---|
| `sensor_data` | 318,918；单一设备标识 ESP32_S3_EYE、单一传感器 QMA6100P；最后 ID 318918，采样 2026-11-08 23:00:16，北京时间接收 23:00:16.449652 |
| `tasks`、`task_running_times` | 各 30。采集成功 20 / 失败 1，图像成功 8 / 失败 1。任务表状态不能单独证明硬件验收 |
| `image_records` | 8，表中均未标记清理；本次未逐个核对文件 |
| `vision_inferences`、`vision_feedback` | 11 条推理（5 accepted/quality_poor、6 unknown），4 条反馈（纠正 2、重拍 2） |

最新历史采样不是当前设备在线证据。临时库的服务 HTTP 冒烟通过，正式库未被作为测试后端。当前实例在本地可以运行，学生 VPS 工作空间和设备到 VPS 的链路仍待核实。 [实跑清单](VERIFICATION_CHECKLIST.md)

## 问题与技术债

| 优先级 | 证据与判断 | 影响 |
|---|---|---|
| P0 | 一小时模拟时钟实验复现 `PENDING → SENT`；领取函数不判创建年龄，超时 worker 仅检查下发后的状态。助手取消后的 UI 有隔离，后台仍可能执行。 [领取与时限](../../server/tasks.py#L116) · [取消](../../web/services/assistantSession.js#L144) | 恢复联网可能执行失去时效的旧任务，阻塞第 14–15 周恢复联调 |
| P0 | 149 次后端测试 5 次失败，3 个不同失败用例。迁移测试旧断言要求 v5/v6，而当前 schema 为 7；前置断言失败意味着未完整跑到后续数据保全断言。 [v2 断言](../../server/test_upgrade.py#L84) · [v5 断言](../../server/test_images.py#L188) | 不能只改版本数字就宣布迁移通过。应在副本逐项核对采样值、ID、任务关联和时限 |
| P0 | 隔离摄像头测试期望 `camera._url` 为空，调用 `discover()` 后记住地址，即使 enabled 为 false；断言在检查线程前终止。 [失败用例](../../server/test_upgrade.py#L119) · [发现逻辑](../../server/camera.py#L122) | 需要区分生产预览关闭时记住上游与测试实例禁止发现的契约。此结果未证明测试连接了真实设备 |
| P0/P1 | 本机任务和图像操作接口未见应用级认证或 VPS 访问边界配置。教师授权 VPS、白名单设备和实际部署入口未取得 | 共享环境接入前先确认访问边界和权限。**当前无法复核 VPS**，不把 LAN 调通当成 VPS |
| P1 | 10 月 README 记录三个 SQLite 跨实例并发用例不稳定。本次一次全量测试均通过这些用例 | 历史不稳定仍追踪，根因未证实。修复后做三类专项重复测试，记录延迟与失败，不将单次通过当成解决 |
| P1 | W3 使用物理键触发采样而非教学求助；W4 规则解析；W5 真实语音缺证且旧浏览器尝试超时；W8 半遮挡样本评为 quality_good | 课程前半主要缺口。模型能力描述、用户状态和实际输出必须对应 |
| P2 | 接收新鲜度不能代表 GNSS/网络/传感器独立状态；周期样本只有 RAM 最新值，普通样本无跨重传观测 ID | 与后续补传、多源状态和去重需要统一字段语义。先扩展现起点，不改原传感器驱动 |
| P3 | 旧说明和当前实现局部不一致，如较早语音 UI 章节及历次测试计数；`.qa` 证据量大且不跟踪 | 冻结最终版本时增加可复现索引和脱敏记录，避免复制旧版本结论 |

本次实际改动仅为五份审计文档。临时验证使用系统临时目录、已有工具链和已缓存组件。未安装依赖、改业务或测试、改设备配置、启动 VPS、刷板、提交代码或写入正式数据库。
