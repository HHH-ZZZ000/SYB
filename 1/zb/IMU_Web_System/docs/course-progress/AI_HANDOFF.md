# 项目交接

2026-12-11 更新。IMU Web System 位于 SYB 仓库的 `1/zb/IMU_Web_System/`。代码基线 `e081bc2`，当前文档覆盖课程 V2.1 第 1～14 周。课程第 15～18 周仍未完成。[课程进度](COURSE_PROGRESS.md)

| 需要了解的内容 | 文件 |
|---|---|
| 启动、项目结构和 API 索引 | [项目 README](../../README.md) |
| ESP32-S3-EYE、QMA6100P、OV2640、串口与构建 | [固件说明](../../device/README.md) |
| 路由、数据流和部署差异 | [Web 架构](../../web/ARCHITECTURE.md) |
| 教学发布、状态复核及待验 | [部署说明](../../deploy/classroom/README.md) |
| 回归、证据及补验步骤 | [验证清单](VERIFICATION_CHECKLIST.md) |
| 历史实物数据和课初报告 | [局域网验收](HARDWARE_HISTORY.md) · [第 1～9 周记录](WEEKS_01_09.md) |

本地入口是 `server/app.py`，教学入口是 `deploy/classroom/launch.py` 和 `server/classroom.py`。SQLite 代码 schema 9。板端用 256 条 RAM FIFO 暂存已对时三轴；已知设备且相同观测 ID 的重试去重，服务器确认后出队。补传保留原始时间，写入历史而不进入实时图。未被设备领取的命令到 30 秒后将在下次领取事务中置超时。完整任务取消仍属于 W15 待办。[队列协议](week-14/QUEUE_STATUS_MAPPING.md) · [任务协议](../../server/TASKS.md)

教学部署的最近平台日志为 `running`。教师网关 Basic 登录前返回 401，用户报告登录后设备离线且累计 0 条。远端认证后 API、数据库写读、真实 ESP32 三轴和单拍链路均待独立验收。COM3 真三轴已有串口证据。该教学入口的 HTTPS、设备凭据和实际设备认证方式待确认。远端 CPU、内存待测。[部署证据](../../deploy/classroom/README.md)

2026-12-11 全量复跑为前端 138/138、后端 167/172。后端 5 次失败分属 3 个用例，涉及 schema 旧断言和摄像头测试隔离。W13 真主机模型及板端构建有记录，板端推理灯效待现场验证。W14 通过软件、构建和浏览器注入，实物断网恢复及容量待测。[验收清单](VERIFICATION_CHECKLIST.md) · [W13](week-13/WEEK13_REPORT.md) · [W14](week-14/WEEK14_REPORT.md)

本地测试用隔离 SQLite 和测试输入。现场测试先确认授权的网络、固件版本、恢复方式及数据范围，分别记录设备 ID、任务或观测 ID、原始时间、接收时间和网页数据。密码、令牌、板卡私有配置和正式库由各自的本地流程管理。历史证据注明日期和设备所在链路，课程进度以逐周可复核结果为准。
