# 项目交接

IMU Web System 位于 SYB 仓库的 `1/zb/IMU_Web_System/`。最新现场记录为 SYB-REMOTE-03，现场基于 `main / 7150d68`。源码与当前发布索引见[第 18 周](week-18/WEEK18_REPORT.md)。[课程进度](COURSE_PROGRESS.md)

| 需要了解的内容 | 文件 |
|---|---|
| 启动、项目结构和 API 索引 | [项目 README](../../README.md) |
| ESP32-S3-EYE、QMA6100P、OV2640、串口与构建 | [固件说明](../../device/README.md) |
| 路由、数据流和部署差异 | [Web 架构](../../web/ARCHITECTURE.md) |
| 教学发布、状态复核及待验 | [部署说明](../../deploy/classroom/README.md) |
| 回归、证据及补验步骤 | [验证清单](VERIFICATION_CHECKLIST.md) |
| 历史实物数据和课初报告 | [局域网验收](HARDWARE_HISTORY.md) · [第 1～9 周记录](WEEKS_01_09.md) |

本地入口是 `server/app.py`，教学入口是 `deploy/classroom/launch.py` 和 `server/classroom.py`。板端用 256 条 RAM FIFO 暂存已对时三轴；已知设备且相同观测 ID 的重试去重，服务器确认后出队。补传保留原始时间，写入历史而不进入实时图。[队列协议](week-14/QUEUE_STATUS_MAPPING.md) · [任务协议](../../server/TASKS.md)

**当前开发断点**　12-16 候选版 `7f54b88`。后端 161/161，前端 146/146。本地正式库只读复核为 schema 8，教学服务器已停服冷备、增量发布并原地升级至 10，历史行保留。真板已验。后续按[验收单](week-18/WEEK18_REPORT.md)补 T05、T10、T11 与联合现场。T12 使用[同伴记录](week-16/WEEK16_REPORT.md)，不得将自动化结果填为真人数据。第 17 周仅使用 [IMU 内部接口](week-17/WEEK17_REPORT.md)。卫安哨处于 P0，严格只读，禁止写入、提交或推送。

**最近现场记录**　12-16 下午 [REMOTE-03](week-18/WEEK18_REPORT.md) 新增 92 条三轴和 1 张照片，合计 812 条及 2 张。MENU #808 与灯效已验。任务 #7 取消拦截采样，#8 已获执行确认，仍采样但迟到上传 409。两次临时会话均已注销，平台 running、设备 offline，COM3 等待登录。按[教学会话](../../device/README.md#教学服务器会话)重新连接，无需重新刷写。教学模式 HTTP Basic 仅供授权非隐私测试。ESP32 直接访问网关。上轮自动化 Edge 直连受阻，使用临时本机转发加载真实远端网页，脚本已结束。[上轮远端实物报告](week-14/REMOTE_02_EVIDENCE.md)

**已补验**　12-15 刷写教学应用前已全片备份并回读校验。课堂构建周期上传约 1 Hz，RAM 队列 256 条。Wi-Fi 中断后 #167～171 回补、真实载荷重送去重。单拍 #1 已持久化。摄像头时钟与服务端有约 0.54 秒偏差。旧局域网结果见 [REMOTE-01](week-14/REMOTE_01_EVIDENCE.md)。

2026-12-15 最终前端 138/138、后端 172/172。旧 schema 断言和隔离相机发现的冲突已处理。后续待验普通浏览器直开、平台资源指标、W13 真板推理与灯效、W14 独立工程迁移和长断网命令过期。勿将日志和私有备份入库。[验收清单](VERIFICATION_CHECKLIST.md)

本地测试用隔离 SQLite 和测试输入。现场测试先确认授权的网络、固件版本、恢复方式及数据范围，分别记录设备 ID、任务或观测 ID、原始时间、接收时间和网页数据。密码、令牌、板卡私有配置和正式库由各自的本地流程管理。历史证据注明日期和设备所在链路，课程进度以逐周可复核结果为准。
