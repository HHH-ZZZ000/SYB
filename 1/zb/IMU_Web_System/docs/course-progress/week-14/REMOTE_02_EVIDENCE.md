# SYB-REMOTE-02 · 教学网关与实物验收

2026-12-15 实测，12-16 复核。时间均为北京时间。工程 `IMU_Web_System`，基线 `main / aa98113` 加本地修改，现场记录时尚未提交或推送。后续归档见[版本索引](../week-18/WEEK18_REPORT.md)。

**结论**　ESP32-S3-EYE 已经直接通过 Wi-Fi 和 HTTP Basic 向教师网关上传。720 条三轴记录及一张单拍通过 SQLite、串口、接口交叉核对。浏览器使用短时本机转发访问真实教学网页。普通浏览器在个人 URL 直接完成登录仍待验。测试后板端已注销，服务保持运行。

## 当前访问与复验

1. [个人入口](http://123.58.43.162/groups/huchuning/)使用组认证。按[USB 登录步骤](../../../device/README.md#教学服务器会话)让 COM3 上的教学固件上线。密码仅在隐藏提示中输入，板端会话不写入 Flash。HTTP Basic 没有传输加密，请限于授权的非隐私教学测试，测试后退出。泄露过的口令建议尽快更换。
2. 在首页与实时数据页核对在线数、变化的编号与三轴。在历史数据中查 12-15 21:23:49 的 #262。查看[已有图片 #1](http://123.58.43.162/groups/huchuning/api/images/1)即可复核本次拍摄，无需再次触发任务。原图按教学版保留策略可能在后续拍摄后清理。
3. 本轮限时测试于 21:31:28 执行注销。12-16 COM3 读到 `BASIC_READY`，设备等待登录。API 复核为离线，最近 #720，观测 21:31:26，接收 21:31:27.755。普通会话脚本需要手动 Ctrl+C 注销。

## 备份、发布与服务器

- 依据教师《各组自助发布使用说明》，使用已保存的 ED25519 指纹、SFTP 和组网关 Basic。发布前备份应用 562 个文件共 24,883,190 字节、发布配置和 135,168 字节数据库。发布前的库为 0 条样本。仅本组 `/workspace/app/server/{camera,app}.py` 两个程序文件有差异。
- 已确认 `stopped` 后更新两文件，SFTP 临时文件重命名、回读校验，再提交 `{"action":"start","runtime":"python","entry":"launch.py"}`。原 `server.py`、vendor 和 /data 保留。复核两文件与本地一致。12-16 08:54:13 状态 `running`，日志为 Gunicorn 27.0.1、gthread、一个 worker、监听 `0.0.0.0:8000`，无逐条请求日志。SFTP 报告已用 24.6 MB、可用 201 MB。未提供 CPU 和内存实测指标。
- 12-16 第一次 SFTP 读回会话停滞，结束该只读连接后用相同固定指纹和有时限的会话成功取证。两份 536,576 字节库逐字节相同，SHA-256 为 `6d9de0b9fdf2c5f85aad897ae42fb3718bf6d96ea0c882230dc688b95b36e552`。只读检查 schema 9，integrity_check 为 ok，foreign_key_check 无记录。未向 /data 上传数据库或文件。
- 个人入口和同前缀的 `api/status`、`api/delivery`、`api/task/<本次任务号>`、`api/images/1` 复核时匿名均为 401，本组认证均为 200。设备 API 保留设备 ID 校验，网页写入保留 Origin 校验。板端只发往配置的组 API，禁止自动跟随重定向。

## 固件与三轴证据

COM3 为 ESP32-S3 v0.2、Flash 8 MiB。原固件指向局域网，原先接收端不可达时队列已满，计数曾达 96,261 条溢出，已丢失的旧样本无法找回。将保留下来的旧队列排入本机隔离库，未计入远端。全片读回与 esptool verify_flash 摘要一致，分区表和原应用与构建比对一致。仅写入 factory 分区起点 `0x10000`，再次 verify_flash 通过。原镜像和恢复分区保存在受限的 `device/.private/remote-02/`。未实际回退。

| 文件 | SHA-256 |
|---|---|
| original-8MB.bin | `8cba655b285ed68b8157432bea902c604e4aca9897104974961a9ce7162efc69` |
| classroom.bin | `ca6932987ab2a6da5d072d5761621f67374887e820a2c78a914a1dfaad9d2319` |

启动日志确认教学地址、QMA6100P 地址 0x12、ID 0x90。Wi-Fi 获得 192.168.3.14，21:19:32.665 记录 CLOCK_SYNC_OK。传感器约 10 Hz，教学版每十条选一条入队，定时上报约 1 Hz，任务采样独立。上报协议沿用 `POST api/upload` 的 device、sensor、三轴、timestamp、observation_id 和 delivery_mode。按 201 的 id、序号、启动 ID 与三轴逐条核对，720 条全部相符，720 个唯一观测 ID，其中 live 711、backfill 9。#1～4 为首次连网等待期间的缓存，启动时已有板端时钟，首次服务器校时前的时间精度未独立验证。

| 库 ID / 板端序号 | 原始观测 | 服务器接收 | 串口与库 X / Y / Z（g） | 实时表三位小数 |
|---|---|---|---|---|
| 262 / 2611 | 21:23:48 | 21:23:49.615 | −0.06396 / −0.11450 / −0.97168 | −0.064 / −0.115 / −0.972 |
| 263 / 2621 | 21:23:49 | 21:23:50.615 | −0.07666 / −0.11353 / −0.97119 | −0.077 / −0.114 / −0.971 |

## 断网、重试和幂等

| 串口时刻 | 实测结果 |
|---|---|
| 21:22:13.532 | USB 发出 wifi-reconnect 后 STA 真实断开，reason=8。设备持续供电，网页十秒在线阈值未跨过。 |
| 21:22:17.497 | 同 IP 重连，中断约 3.97 秒。首次 HTTP 写失败，原观测留队重试。 |
| 21:22:18.485 | QUEUE_SAVED_LOCAL，pending=5。 |
| 21:22:18.542～18.808 | #167～171 的板端 201 回执均为 backfill，pending 依次为 4、3、2、1、0。 |
| 复核 | 五行原观测为 21:22:13～17，远端接收分别为 21:22:18.637、.695、.755、.817、.904。#172 恢复实时。最终报告 pending、overflow、rejected 均 0，attempt_failures=1。 |

电脑将已接收的真实 #171 原载荷向同一网关重送一次。观测 `d0b1a5d7c0850db7-000006a5` 仍返回 HTTP 201 和 #171，远端库仅一行。这次远端重复请求由电脑发起。真实丢回执、满载 256 与溢出试验见[此前局域网记录](REMOTE_01_EVIDENCE.md)。未做远端强制丢回执或满载试验。队列位于 RAM，掉电不保留。

## 单拍与网页

用户确认测试物无隐私后，浏览器从助手发送一次“拍一张照片”。解释接口 200，创建任务 201。交互 ID `be70b63c-6507-4bf0-8d2c-24d250733800`，任务号 `42774624-91d7-4e72-ad67-c3a1ca85463b`，任务表 #2 为 SUCCESS，关联图片 #1。既有 #1 旧三轴任务后来为 TIMEOUT，无新任务替代该记录。

- 设备领取并确认 RUNNING，识别 OV2640 PID 0x26。串口 `IMAGE_UPLOAD HTTP=201 accepted=1 bytes=2932`。本组图像任务和图片表各一行。服务端 `/data/images/<任务号>.jpg`、HTTP 回读和记录 SHA-256 一致，为 `3a5a76f5a65fe17f15ae5493d67d065dace57fe6b6a768fc864ca70eaadb98c0`。Pillow 和浏览器均解码为 320×240。
- 设备拍摄时间 21:23:51.694，服务器收到 21:23:52.587。设备时间比服务端 RUNNING 时间早约 0.540 秒。校时使用整秒，不能据此计算亚秒时延。核验同时依赖任务号、设备、串口顺序、图片 ID 和哈希。
- Browser plugin not available。使用本机 Playwright 1.62.1 和 Edge。Edge 自动化直开遇到 `ERR_BLOCKED_BY_CLIENT`。使用仅本机可达的短时 HTTP 转发，将网页资源和请求发到同组网关，携带 Basic，写入按真实上游 Origin 发送。浏览器显示在线 1、离线 0、20 个曲线点，实时表由 #262 增到 #263，助手显示本次图片并打开大图。网页无已记录的控制台错误。转发器已关闭，ESP32 上传始终直达网关。直接浏览器登录及其原生 Origin 流程需另验。

## 工作区变更清单

| 范围 | 路径 |
|---|---|
| 教学构建、传输与临时凭据 | `device/CMakeLists.txt`、`device/main/CMakeLists.txt`、`device/main/main.c`、`device/main/button_capture.c`、新增 `device/main/server_client.c`、`device/main/server_client.h`、`device/classroom_session.py` |
| 后端及测试 | `server/app.py`、`server/camera.py`、`server/test_camera_ui.py`、`server/test_images.py`、`server/test_upgrade.py` |
| 使用与部署 | `README.md`、`device/README.md`、`deploy/classroom/README.md` |
| `docs/course-progress/` 下交接与验收 | `AI_HANDOFF.md`、`COURSE_PROGRESS.md`、`VERIFICATION_CHECKLIST.md`、`week-14/WEEK14_REPORT.md`、新增 `week-14/REMOTE_02_EVIDENCE.md` |

## 回归与证据位置

ESP-IDF 5.4.4 教学构建和独立目录 LAN 构建均通过，只有教学版刷上真板。迁移测试检查当前 schema 常量及新增表，隔离测试与教学版禁用自动发现，独立 LAN 预览测试保留地址断言。首次后端 171/172，拆分两种相机测试前提后定向 5/5、全量 172/172。Node 前端 138/138。命令见[验收清单](../VERIFICATION_CHECKLIST.md)。

本机证据保存在 Git 忽略的 `.qa/remote-02/`。完整备份在 before，发布在 publish.log 和 publish，板端为 boot.log、board.log、verify-backup.log、verify-flash.log，恢复与去重为 recovery.log、duplicate.json。after 下的 verification.log、status.json、runtime.log、read.log、a.db、b.db、single.jpg、api.jpg 用于复核。回归为 python-tests.log、retest.log、final-python.log、node-tests.log。网页记录在本机 `%TEMP%/SYB-Remote02-remote-web/` 的 full.json、relay.log、online.png、live.png 和 single.png。未经授权不提交或转发原始备份及照片。
