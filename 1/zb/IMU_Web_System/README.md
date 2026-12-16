# IMU Web System · 智能传感监控平台

本项目用于《AI交互原型与用户体验设计》课程。ESP32-S3-EYE 读取 QMA6100P 三轴加速度，并可按需用 OV2640 拍照。Flask 提供数据、任务和图像接口，SQLite 存储记录，浏览器展示实时和历史数据。第 1～18 周的实现与验收状态见[课程进度](docs/course-progress/COURSE_PROGRESS.md)。

## 当前运行状态

- **12-16 候选版**　支持任务取消、重送去重与到期检查。后端 161/161、前端 146/146。真实模型回放和模拟设备联调通过，同版本真板联调通过，已确认执行的动作无法中途停止。同伴测试待补。[第 15 周异常验证](docs/course-progress/week-15/WEEK15_REPORT.md) · [第 16 周体验记录](docs/course-progress/week-16/WEEK16_REPORT.md) · [第 17 周内部参考接口](docs/course-progress/week-17/WEEK17_REPORT.md) · [第 18 周验收与版本](docs/course-progress/week-18/WEEK18_REPORT.md)

- **第 14 周现场记录**　真板从 Wi-Fi 发送三轴到隔离教学版，已核对 SQLite 和网页。按需单拍、Wi-Fi 重连、满载 256 条回补、溢出告警和回执去重通过。[实物证据](docs/course-progress/week-14/REMOTE_01_EVIDENCE.md) · [第 14 周报告](docs/course-progress/week-14/WEEK14_REPORT.md)
- **教学部署**　12-16 下午 [REMOTE-03](docs/course-progress/week-18/WEEK18_REPORT.md) 增量更新并保留原 720 条和旧图。现有 812 条三轴、2 张照片。MENU 实测 #808。板端已退出临时登录。要重新上线请按[USB 会话说明](device/README.md#教学服务器会话)操作。网页通过临时本机转发验证，Edge 直接登录待验。[上轮远端实物报告](docs/course-progress/week-14/REMOTE_02_EVIDENCE.md)
- **软件回归** 12-15 最终前端 138/138、后端 172/172。旧版迁移断言和摄像头隔离处理见[验收清单](docs/course-progress/VERIFICATION_CHECKLIST.md)。

## 隔离演练

在本工程根目录运行 `& .\.venv\Scripts\python.exe -B tests/course_acceptance.py`，使用临时库、模拟设备与真实本机画质模型。加 `--serve --fail-first` 打开本机网页演练，访问打印的地址，关闭自动播报，选设备，发送“看看当前画面是否可用”，失败后点重新拍摄。结束按 Ctrl+C。只使用合成图案，无需板卡或远端登录。

## 启动本地版

在本工程目录运行 `run.bat`，或使用现有 Python 3.11 环境。首次安装依赖需要能访问软件包源。已有数据库会在启动时自动迁移至 schema 10，首次升级前请停服备份数据库和图像目录。

```powershell
py -3.11 -m venv .venv
& ./.venv/Scripts/python.exe -m pip install -r server/requirements.txt
& ./.venv/Scripts/python.exe server/app.py
```

浏览器访问 [本地工作台](http://localhost:5000/)。设备在同一局域网时使用电脑的 LAN IPv4 和端口 5000。数据默认写入 `server/sensor.db`，图片写入同目录下的 `images/`。运行调试或验收时可把 `IMU_DATABASE` 设为单独的本机绝对路径。数据文件、验收日志和板卡私有配置由 Git 忽略。

工作台支持首页总览、设备监控、实时数据、多源状态、历史数据、智能助手、推理能力和系统设置。助手接受“查看上次数据”“重新采集一次”“拍一张照片”等输入。语音使用浏览器 Web Speech，麦克风需安全上下文与授权，本机优先用 localhost。近端 BRISQUE 提供画质和拒识，人工纠正可影响提醒。可选 ESP-DL 固件用于 USB 串口运行课程正弦模型。[Web 架构](web/ARCHITECTURE.md) · [助手用法](server/ASSISTANT.md) · [视觉说明](server/VISION.md) · [推理运行位置](docs/course-progress/week-13/RUNTIME_LOCATION_MATRIX.md)

## 目录

| 路径 | 用途 |
|---|---|
| [device/](device) | ESP32-S3 固件、Wi-Fi 配置和可选板端推理 |
| [server/](server) | Flask API、SQLite 迁移、任务、图像、多源与交付状态 |
| [web/](web) | 原生 JavaScript、HTML/CSS 和随包 ECharts |
| [deploy/classroom/](deploy/classroom) | Linux x86_64 / CPython 3.12 打包、入口及 SFTP 部署说明 |
| [tests/](tests) | 前端回归与本地联调夹具，后端测试在 `server/test_*.py` |
| [docs/course-progress/](docs/course-progress) | 周任务、历史证据、复验和交接 |

## 设备和接口

设备的局域网配置、传感器、摄像头和刷写步骤见[板端与数据通信说明](device/README.md)。本地启动和教学部署各有配置，教学版依赖平台网关 Basic 认证，使用 `/data`、HTTP 轮询，当前停用连续视频和服务端视觉推理。设备接入条件见[部署说明](deploy/classroom/README.md)。

| 用途 | API 路径 |
|---|---|
| 上传与时钟 | `POST /api/upload`、`GET /api/time` |
| 状态与历史 | `GET /api/status`、`/api/latest`、`/api/devices`、`/api/history?live=1`、`/api/records`、`/api/records/export` |
| 多源与补传 | `GET /api/observations`、`GET /api/delivery`、`POST /api/device/delivery` |
| 任务 | `POST /api/task/create`、`GET /api/task/<request_id>`、`POST /api/task/<request_id>/cancel`、`GET /api/device/command`、`POST /api/device/task/<request_id>/status` |
| 单拍与近端视觉 | `POST /api/device/task/<task_id>/image`、`GET /api/images/<record_id>`、`POST /api/vision/infer`、`POST /api/vision/feedback` |

教学客户端的 API 在上述路径前添加 `/groups/huchuning`。教学服务器和本地候选代码均使用 schema 10。数据区分原始观测时间、服务器接收时间及补传接收时间。历史补传不进入实时曲线，同一设备同一观测 ID 的重试只入库一次。[任务协议](server/TASKS.md) · [图像接口](server/IMAGES.md) · [缓存与状态规则](docs/course-progress/week-14/QUEUE_STATUS_MAPPING.md)

[测试与复验命令](docs/course-progress/VERIFICATION_CHECKLIST.md) · [交接](docs/course-progress/AI_HANDOFF.md) · [课程 V2.1 周任务卡](https://ai.openkub.com/courses/ai-interaction-ux/#weeks)
