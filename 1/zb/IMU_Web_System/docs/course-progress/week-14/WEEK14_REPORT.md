# 第14周 · 断网提示与恢复补传

**SYB-REMOTE-03 补验（12-16 下午）**　[第 18 周实测与校验值](../week-18/WEEK18_REPORT.md)记录本次增量发布。原 720 行及原图保留。USB 发出 wifi-reconnect 后真板 Wi-Fi 中断 3.900 秒，串口显示队列由 1 增至 5，重连后首次上传写失败，保留原编号重试。#748～752 按原时间补传，队列归零；PC 重送 #752 获原主键。恢复后新任务落库 #758。断网瞬间 API 仍显示 online，未验证这段时间的网页提示。另在板端未登录期间让命令自然过期，登录后未执行，未做持续 30 秒以上的物理断网。

**SYB-REMOTE-02 公网实测（12-15 至 12-16）**　教学服务器已持久化 720 条真板观测及一次 OV2640 单拍。真实 Wi-Fi 中断约 3.97 秒，队列增至 5，恢复后 #167～171 保留原始时间，全部确认为历史补传。相同载荷再次提交返回原 #171。网页通过临时转发加载远端数据。详见[实物、回归与证据索引](REMOTE_02_EVIDENCE.md)。

**SYB-REMOTE-01 补验。** 当前工程 `main / c9309b0` 加上传连接修正。真板与局域网隔离教学版已完成三轴、断开 Wi-Fi、满队列、自动回补、回执丢失去重、实拍和网页核对。公网仅完成 SFTP 只读检查和无凭据网关检查，远端库没有样本及图片。[实物证据与日志索引](REMOTE_01_EVIDENCE.md) · [部署记录](../../../deploy/classroom/README.md)

初版日期为 2026-12-10（北京时间）。工程 `D:/SYB/1/zb/IMU_Web_System`，初版开发基线 `main` / `5a3a87a`。课程 V2.1 要求在端侧缓存与网络恢复基础上分列本地、远端状态，并按 T10 记录原始时间、补传和异常。 [第14周任务卡](https://ai.openkub.com/courses/ai-interaction-ux/#week-14) · [授课计划及 T10](https://ai.openkub.com/courses/ai-interaction-ux/#plan)

**课程状态为 🟠 部分完成。** 局域网和教学服务器 T10 观测链路已验。独立个人项目迁移及受控的板端命令过期试验待补。

| 验收项 | 交付 | 实际证据 |
|---|---|---|
| 断网时保存周期 IMU 观测 | RAM FIFO 保留已对时三轴，串口报告待发 | 真板 Wi-Fi 断开 4.015 秒，串口显示 5、15、25、36 条，重连后 40 条对应观测均进入历史 |
| 待发与已接收分开 | 设备监控页独立展示实时链路、队列、回执和最近补传 | 接收端中断后网页标明“上次上报”，恢复中显示 233/256 待发、#1453 已接收、实时窗口 0 点 |
| 恢复后重试及补传 | 设备匹配回执后出队，SQLite 按观测 ID 去重 | 丢弃一次真实提交后的响应，板端重试仍为 #729，库中 1 行。长中断恢复监听约 54.23 秒后待发归零 |
| 原始时间、补传时间、来源 | 历史和实时 API 分开处理 | 本轮序号 1369～1624 共 256 条全部回补。网页 #1456 原始 18:28:07，接收 18:28:43，标为设备历史补传 |
| 队列满、丢失、发送失败 | 满载保留较早观测，丢弃新观测 | 单独中断本地设备接收端 37.971 秒。串口达 256/256，最终溢出 131，与序号缺口和网页一致 |
| 观测保留与控制期限 | 未领取命令满 30 秒时在领取事务中标记超时，历史继续接收 | 同一时刻的补传、过期命令、新命令测试通过 |
| 迁移到个人项目 | 独立状态投影模块已用于设备监控页，准备可运行迁移示例 | 示例语义测试通过。独立项目入口待确定 |

## 修改位置

- 固件 [main.c](../../../device/main/main.c) 使用有界缓存、确认出队、受控重试及串口 `queue-status`。
- 后端 [app.py](../../../server/app.py)、[database.py](../../../server/database.py)、[delivery.py](../../../server/delivery.py)、[records.py](../../../server/records.py)、[observations.py](../../../server/observations.py)、[tasks.py](../../../server/tasks.py) 增加回执与状态接口、增量表、历史来源、补传隔离及领取前有效期。
- 前端 [DeliveryPanel.js](../../../web/components/DeliveryPanel.js)、[deliveryState.js](../../../web/models/deliveryState.js)、[DeviceMonitor.js](../../../web/pages/DeviceMonitor.js)、[HistoryData.js](../../../web/pages/HistoryData.js)、[DataTable.js](../../../web/components/DataTable.js)、[SourceStatus.js](../../../web/pages/SourceStatus.js)、[sourceState.js](../../../web/models/sourceState.js)、[interactionContext.js](../../../web/models/interactionContext.js)、[shared.js](../../../web/pages/shared.js)、[api.js](../../../web/services/api.js)、[platform.css](../../../web/platform.css) 负责状态展示、实时过滤和历史来源。上下文规则升至 `w11.2`。
- 测试新增 [test_delivery.py](../../../server/test_delivery.py)、[test_delivery_state.mjs](../../../tests/test_delivery_state.mjs)、[week14_recovery_demo.py](../../../tests/week14_recovery_demo.py)，同步更新 CSV、命令超时及规则版本回归。

## 本地运行

在工程根目录的两个 PowerShell 窗口分别运行下面两条演示命令。演示使用回环地址、临时 SQLite 和教学标识。窗口退出后可重新启动。

```powershell
$env:PYTHONPATH = 'server'
& ./.venv/Scripts/python.exe tests/week14_recovery_demo.py offline --port 5074
```

```powershell
$env:PYTHONPATH = 'server'
& ./.venv/Scripts/python.exe tests/week14_recovery_demo.py recovery --port 5075
```

[断网队列满](http://127.0.0.1:5074/#/monitor) · [恢复接收](http://127.0.0.1:5075/#/monitor) · [恢复后历史记录](http://127.0.0.1:5075/#/history) · [多源状态](http://127.0.0.1:5075/#/sources)

实际板卡联调需使用本周固件和 schema 9 隔离接收库。可使用 `IMU_DATABASE` 指向专用测试库，再按项目现有说明启动本地版并配置设备可达的地址。最初开发阶段仅做编译和软件验证。REMOTE-01 已备份、校验并更新板端应用，未迁移正式库、重发教学服务或推送。

## 本轮边界

缓存保留在板端 RAM，持续供电的网络中断属于其适用场景。重启会失去未确认队列及本次启动的计数。未对时样本有跳过告警，原始时间精度沿用秒。当前没有该设备已验证的双链路能力，4G 切换使用标注的教学状态注入覆盖恢复提示，真实切换待具备条件时另验。完整命令重复、取消与迟到生命周期留在第15周。本轮停止在第14周。

[定向测试和现场步骤](OFFLINE_RECOVERY_TESTS.md) · [队列接口与状态语义](QUEUE_STATUS_MAPPING.md) · [个人项目迁移](PERSONAL_PROJECT_MIGRATION.md)

## 12-16 归档复核（REMOTE-03 之前）

**已完成**　对照 [REMOTE-02 实物证据](REMOTE_02_EVIDENCE.md) 的 SHA-256，确认本地留存的远端库快照及单拍一致。快照为 schema 9，711 条 live、9 条 backfill、2 个任务、1 张图片。只升级了快照的临时备份，7 张关联表逐行不变，详见[最终报告](../week-18/WEEK18_REPORT.md)。

**进行中**　领取前过期、迟到拒绝与历史补传共存已在[第 15 周](../week-15/WEEK15_REPORT.md)用模拟设备验证。**未验证**　真实长断网后的控制命令过期、双链路切换及普通浏览器直接登录。**外部条件阻塞**　现有板端处于上次退出会话后的待复验状态，缺少可控的同版本实物环境。第 17 周只在 IMU 内部验证故障事件去重接口，未迁移板端队列。
