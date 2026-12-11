# 第14周 · 断网提示与恢复补传

**2026-12-11 复核。** 教学服务器进程启动有日志。入口要求 Basic，使用者报告登录后设备离线且累计 0 条。COM3 真实三轴来自串口，教学服务器接收、队列上报、远端补传和真实时钟对照仍待验。[部署记录](../../../deploy/classroom/README.md)

日期：2026-12-10（北京时间）。工程：`D:/SYB/1/zb/IMU_Web_System`。开发基线：`main` / `5a3a87a`，本周改动在工作区。课程 V2.1 要求在端侧缓存与网络恢复基础上分列本地、远端状态，并按 T10 记录原始时间、补传和异常。 [第14周任务卡](https://ai.openkub.com/courses/ai-interaction-ux/#week-14) · [授课计划及 T10](https://ai.openkub.com/courses/ai-interaction-ux/#plan)

**课程状态为 🟠 部分完成。** 固件和软件已实现，软件、编译及浏览器状态注入通过，真实板端断网／恢复和独立个人项目实迁待验。

| 验收项 | 交付 | 实际证据 |
|---|---|---|
| 断网时保存周期 IMU 观测 | 有界 RAM FIFO 保留已对时的三轴观测，串口报告本地待发 | ESP32-S3 编译通过，真实板端缓存待验 |
| 待发与已接收分开 | 设备监控页独立显示实时链路、队列、服务器回执、失败和最近补传 | 临时库协议测试与浏览器断网状态注入通过，无服务器回执时正确显示待确认 |
| 恢复后重试及补传 | Wi‑Fi 连接沿用原重连逻辑，上传退避，收到匹配回执后出队，SQLite 按观测 ID 去重 | 隔离接口验证恢复、回执丢失后重试及入库；真实 Wi‑Fi 恢复吞吐和排空待验 |
| 原始时间、补传时间、来源 | 历史表、CSV 及多源状态显示来源与时间，实时 API/曲线排除补传 | 历史表三条注入记录、实时零样本、短延迟补传仍为历史的测试通过 |
| 队列满、丢失、发送失败 | 满载丢弃新观测，累计报告溢出、未对时跳过、拒收及尝试失败 | 界面和接口注入测试通过；实际容量、串口反馈与丢失数待真板核对 |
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

实际板卡联调需使用本周固件和已升级为 schema 9 的隔离接收库。可使用 `IMU_DATABASE` 指向专用测试库，再按项目现有说明启动后端并配置设备可达的地址。此次未刷写板卡、迁移正式库、部署 VPS 或推送。

## 本轮边界

缓存保留在板端 RAM，持续供电的网络中断属于其适用场景。重启会失去未确认队列及本次启动的计数。未对时样本有跳过告警，原始时间精度沿用秒。当前没有该设备已验证的双链路能力，4G 切换使用标注的教学状态注入覆盖恢复提示，真实切换待具备条件时另验。完整命令重复、取消与迟到生命周期留在第15周。本轮停止在第14周。

[定向测试和现场步骤](OFFLINE_RECOVERY_TESTS.md) · [队列接口与状态语义](QUEUE_STATUS_MAPPING.md) · [个人项目迁移](PERSONAL_PROJECT_MIGRATION.md)
