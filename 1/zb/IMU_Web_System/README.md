# IMU Web System · 智能传感监控平台

本项目用于《AI交互原型与用户体验设计》课程。ESP32-S3-EYE 读取 QMA6100P 三轴加速度，并可按需用 OV2640 拍照。Flask 提供数据、任务和图像接口，SQLite 存储记录，浏览器展示实时和历史数据。第 1～14 周的实现与验收状态见[课程进度](docs/course-progress/COURSE_PROGRESS.md)。

## 当前运行状态

- **本地**已有真实采集、远程命令和 JPEG 取证。最新 COM3 记录证明板卡仍能采到三轴读数。第 14 周缓存与补传已通过软件、浏览器状态注入及编译，真实板卡断网恢复待验。[局域网实机记录](docs/course-progress/HARDWARE_HISTORY.md) · [第 14 周报告](docs/course-progress/week-14/WEEK14_REPORT.md)
- **教学部署**在 2026-12-10 的平台记录中为 `running`，Gunicorn 监听 8000。12-11 复核显示入口要求 Basic 登录。使用者报告登录后设备离线、累计采样 0 条。远端数据读写、真实 ESP32 上传和远端单拍仍待验。[教学版部署与证据](deploy/classroom/README.md)
- **软件回归**在 2026-12-11 复跑，前端 138/138，后端 167/172。5 次失败涉及 3 个用例，分别为旧 schema 断言和摄像头测试隔离。[验收清单](docs/course-progress/VERIFICATION_CHECKLIST.md)

## 启动本地版

在本工程目录运行 `run.bat`，或使用现有 Python 3.11 环境。首次安装依赖需要能访问软件包源。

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
| 任务 | `POST /api/task/create`、`GET /api/task/<request_id>`、`GET /api/device/command`、`POST /api/device/task/<request_id>/status` |
| 单拍与近端视觉 | `POST /api/device/task/<task_id>/image`、`GET /api/images/<record_id>`、`POST /api/vision/infer`、`POST /api/vision/feedback` |

教学客户端的 API 在上述路径前添加 `/groups/huchuning`。SQLite 当前代码 schema 为 9。数据区分原始观测时间、服务器接收时间及补传接收时间。历史补传不进入实时曲线，同一设备同一观测 ID 的重试只入库一次。[任务协议](server/TASKS.md) · [图像接口](server/IMAGES.md) · [缓存与状态规则](docs/course-progress/week-14/QUEUE_STATUS_MAPPING.md)

[测试与复验命令](docs/course-progress/VERIFICATION_CHECKLIST.md) · [交接](docs/course-progress/AI_HANDOFF.md) · [课程 V2.1 周任务卡](https://ai.openkub.com/courses/ai-interaction-ux/#weeks)
