# 项目交接

IMU Web System 位于 SYB 仓库的 `1/zb/IMU_Web_System/`。SYB-REMOTE-01 在 `main / c9309b0` 基础上修正了上传连接，逻辑见 [main.c](../../device/main/main.c)。当前文档覆盖课程 V2.1 第 1～14 周。课程第 15～18 周仍未完成。[课程进度](COURSE_PROGRESS.md)

| 需要了解的内容 | 文件 |
|---|---|
| 启动、项目结构和 API 索引 | [项目 README](../../README.md) |
| ESP32-S3-EYE、QMA6100P、OV2640、串口与构建 | [固件说明](../../device/README.md) |
| 路由、数据流和部署差异 | [Web 架构](../../web/ARCHITECTURE.md) |
| 教学发布、状态复核及待验 | [部署说明](../../deploy/classroom/README.md) |
| 回归、证据及补验步骤 | [验证清单](VERIFICATION_CHECKLIST.md) |
| 历史实物数据和课初报告 | [局域网验收](HARDWARE_HISTORY.md) · [第 1～9 周记录](WEEKS_01_09.md) |

本地入口是 `server/app.py`，教学入口是 `deploy/classroom/launch.py` 和 `server/classroom.py`。SQLite 代码 schema 9。板端用 256 条 RAM FIFO 暂存已对时三轴；已知设备且相同观测 ID 的重试去重，服务器确认后出队。补传保留原始时间，写入历史而不进入实时图。未被设备领取的命令到 30 秒后将在下次领取事务中置超时。完整任务取消仍属于 W15 待办。[队列协议](week-14/QUEUE_STATUS_MAPPING.md) · [任务协议](../../server/TASKS.md)

**当前断点**　SFTP 核实平台 `running`，网关 401 Basic，本组两份相同只读数据库副本均为 schema 9，0 样本、0 图片、1 条既有 PENDING 采集任务。未领取或清理。443 连接失败，用户确认暂无其他安全入口。暂停公网凭据传输，等待管理员提供可信 HTTPS 和适用的设备认证方式。不要用 SFTP 主密码刷板，不要假定已有 Bearer 路径兼容 Basic，不要用设备领取接口探活。核对安全入口及 Origin 后再验证合成数据、真实三轴、网页和单拍。缺少远端 CPU、内存指标。[部署证据](../../deploy/classroom/README.md)

**已补验**　COM3 原为不支持队列的旧固件。已校验 8 MiB 备份，仅更新应用分区。板端仍指向原局域网电脑 5000 端口，上传使用 TCP_NODELAY。最终 ELF 前缀 `51e85bccc`。本地教学版隔离库实测 #1106、单拍 #1、Wi-Fi 重连、接收端中断、256 条回补、131 条溢出、#729 回执去重。恢复后待发归零。测试入口、串口记录进程已停止。未更改正式数据库。原始材料在本机 `.qa/remote-01/`，备份在 `device/.private/remote-01/`，均不提交。注意拍照时两端时钟偏差和 RAM 断电丢失。[实证及复核位置](week-14/REMOTE_01_EVIDENCE.md)

2026-12-11 历史全量复跑为前端 138/138、后端 167/172。后端 5 次失败分属 3 个用例，涉及 schema 旧断言和摄像头测试隔离。W13 真主机模型及板端构建有记录，板端推理灯效待现场验证。W14 仍需个人项目迁移、真板命令过期和公网补验。[验收清单](VERIFICATION_CHECKLIST.md) · [W13](week-13/WEEK13_REPORT.md) · [W14](week-14/WEEK14_REPORT.md)

本地测试用隔离 SQLite 和测试输入。现场测试先确认授权的网络、固件版本、恢复方式及数据范围，分别记录设备 ID、任务或观测 ID、原始时间、接收时间和网页数据。密码、令牌、板卡私有配置和正式库由各自的本地流程管理。历史证据注明日期和设备所在链路，课程进度以逐周可复核结果为准。
