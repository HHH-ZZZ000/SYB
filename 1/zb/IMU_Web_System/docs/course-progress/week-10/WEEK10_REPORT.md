# 第 10 周交付报告

2026-12-11 复核。下文记录 W10 当轮 schema 8 与真实 USB 注入。当前代码 schema 9，多源页面可显示补传标识。真实 GNSS 与教学服务器真板直传仍待验。[当前进度](../COURSE_PROGRESS.md)

2026-12-09（北京时间） · 分支 `main` · 开发基线 `4eec2dd2914eec923cf61b66959f745bc30b28ce` · 本轮未提交。

**整周状态：🟠 部分完成。** 多源状态页、时序用例和至少一种真传感源的现场复验已有证据。实物复验走 USB；手机热点 HTTP 直传未通过现场验证。独立个人项目迁移及教师二次验收待完成。

## 课程要求与交付

依据用户提供的第 10 周任务卡原文。沿用第 1 周链路，独立解释来源、观测时间、接收时间、最近尝试与最近有效值。缺来源允许标明并使用有出处的回放。关键反例是补传旧值、网络有接触但定位未更新、旧位置后出现 no_fix。 [课程任务卡](https://ai.openkub.com/courses/ai-interaction-ux/#week-10)

| 教学验收项 | 本次交付与结果 |
|---|---|
| 已验证来源独立观测 | 现有 QMA6100P 上传记录、网络 HTTP 接触、单帧图像和任务结果；新增网络轮询证据。各源独立，无同采假设。 |
| 多源状态页及用户提示对照 | 侧栏「多源状态」。实物、未接入及教学回放页面已在浏览器核对。见[字段与提示](SENSOR_STATUS_MAPPING.md)。 |
| 未尝试、失败、成功、新鲜度 | 最近尝试与有效值可分别查看。IMU 读取/接触证据、失败原因、最后到达时间及年龄分列。 |
| 无有效解及无依据的位置 | 回放 no_fix 保留旧坐标，实际设备 GNSS 卡没有坐标、不报告故障。 |
| 原时间、乱序和补传 | 隔离库经原上传接口收到晚到记录；历史保留两条，当前有效值仍为较新的一条。 |
| 现场复验一项真实源 | COM3 原始 QMA 三轴 → 本机串口验证适配器 → 临时 SQLite → Flask → 实际浏览器。板端热点直传另列待验。 |
| 个人项目迁移 | 可复用函数、实际主项目调用、固定时间测试及迁移示例已有；尚无已确认的独立个人项目改动。[迁移说明](PERSONAL_PROJECT_MIGRATION.md) |

## 改动与数据流

原系统的固件会在采样时记录北京时间，上传时服务端另记接收时间，首页依最近 10 秒有无新入库记录判断在线；数据表、图像任务和历史记录均已存在。此前没有统一的多源状态页和 no_fix 教学路径。

| 范围 | 文件与实现 |
|---|---|
| 数据库与服务 | [database.py](../../../server/database.py) 同一事务升级到 v8；[observations.py](../../../server/observations.py) 的 `install`、`record_poll`、`live_sources`、`summary` 和 `register`。新增独立事件表和索引，旧 IMU/图像原表继续使用。 |
| 现有接口接入 | [app.py](../../../server/app.py) 注册只读 `GET /api/observations?device=ESP32_S3_EYE`；[tasks.py](../../../server/tasks.py) 仅在已验证设备编号的命令轮询事务中记录网络接触。打开新页面只读，不领取命令。 |
| 教学输入 | [week10_replay.json](../../../server/week10_replay.json) 保留五个有独立事件/到达时间的自编回放步骤。服务端按步骤读取原始记录，使用相同汇总规则，不写设备库。 |
| 前端 | [router.js](../../../web/router.js)、[Sidebar.js](../../../web/components/Sidebar.js)、[platform.css](../../../web/platform.css)、[SourceStatus.js](../../../web/pages/SourceStatus.js) 的 `mount`、[sourceState.js](../../../web/models/sourceState.js) 的 `freshness/sourceState`。复用现有设备选择、API 客户端、日期格式及卡片样式。 |
| 验证 | [Python 用例](../../../server/test_observations.py)、[JS 用例](../../../tests/test_source_state.mjs)、[COM 读取脚本](../../../tests/verify_week10_serial.ps1)、[隔离串口查看器](../../../tests/week10_serial_view.py)。[整套测试与原始证据](TIME_PROCESSING_TESTS.md) |
| 交接 | 本目录四份 Markdown、两张浏览器截图及原始样本 JSON；上一级 COURSE_PROGRESS、VERIFICATION_CHECKLIST、NEXT_STEPS、AI_HANDOFF 均保留旧审计并补记。 |

设备 HTTP 上传仍走原 `/api/upload`。状态 API 在同一 SQLite 读快照中分别选取各源的最后尝试、最后有效观测和最后到达记录。浏览器以服务端取数时间对齐本地单调时钟，每秒更新年龄、每 3 秒刷新状态。回放可以手动换步，使用画面标明的教学时刻。现有固件、助手和视觉模型未改。

## 现场网络与验证边界

电脑 WLAN 连到手机热点；Windows 配置文件为 Public，电脑该次连接为 5 GHz/WPA3。不能据此判断热点是否同时开放兼容的 2.4 GHz 或存在客户端隔离。现场开始时端口 5000 无监听；常规启动入口仍绑定 `0.0.0.0:5000`。

本地板端仍配置为原局域网及其 5000 端口接收端。固件源包含私有配置头并使用 RAM Wi-Fi 配置。COM3 的 ESP32-S3 启动/采样日志显示取得原局域网地址，随后校时和命令请求均报 `HTTP=0 / ESP_ERR_HTTP_CONNECT`。仅凭该 IP 不能证明所连 SSID，也未回读 Flash 判定源码与在板镜像逐字节一致。按用户确认保持热点，未改防火墙、SSID 或固件。

## 打开与二次验收

从工程根 `D:\SYB\1\zb\IMU_Web_System` 执行。前端由 Flask 同源提供，使用既有 venv，无需前端构建或安装依赖。

1. **实物串口现场复验**：运行 `./tests/verify_week10_serial.ps1 -Port COM3`。关闭占用 COM3 的监视器；5070 需空闲。脚本等候最多 20 秒，只取一条格式完整的真实 ACC 行，释放串口，在临时库开本机查看器。打开 [串口多源页](http://127.0.0.1:5070/#/sources)。前台运行时 Ctrl+C 结束。部分 USB 设备打开端口时会重启。
2. **常规软件验收**：在 PowerShell 中使用下列命令新建一个隔离数据库。打开 [多源状态](http://localhost:5000/#/sources)，或在现有导航点击「多源状态」。切换「自编教学回放」查看五个时刻；切回「设备观测」确认没有回放坐标。
3. **正式库**：正常入口未设置 `IMU_DATABASE` 时会迁移默认数据库。此次仅操作临时库及只读复制件。正式启用前先备份，按使用者授权迁移。没有历史数据的新隔离库显示空值是预期行为。

```powershell
$env:IMU_DATABASE = Join-Path $env:TEMP ("was-w10-" + [guid]::NewGuid() + ".db")
& ./.venv/Scripts/python.exe server/app.py
```

待办仅为热点直传复验、独立个人项目落地和教师二验。既有迁移/相机隔离断言与长期 PENDING 行为继续保留历史记录。本轮没有安装依赖、下载模型或进入第 11 周。
## WAS-W10-FINAL 收尾复验（2026-12-09 23:30 北京时间）

工作区 D:/SYB/1/zb，课程工程为其下 IMU_Web_System，Git 根 D:/SYB，main / 4eec2dd2914eec923cf61b66959f745bc30b28ce。依据课程交接和 ESP32、Flask、Web 代码确认，仓库保留既有未提交改动。

127.0.0.1:5070 隔离服务仍可访问。页面再次显示先前 COM3 真实样本 seq 3546，接收时间 23:17:41，原观测时间及年龄未知；本轮未重新采集。真实设备视图 GNSS 无接入证据。自编回放「补传较早的定位」显示 no_fix、10:00 历史位置及 602 秒陈旧，网络接触年龄 2 秒。切回设备观测后 GNSS 无坐标。[设备截图](final-device.jpg) · [回放截图](final-replay.jpg)

逐项对照任务卡，独立来源及年龄、尝试与有效值、观测与接收时间、no_fix、乱序与缺源均有软件或回放证据。此前真 QMA 经 USB、临时数据库和浏览器复验。真实 GNSS 未接入，回放为自编。固定时间测试明细见 [测试记录](TIME_PROCESSING_TESTS.md)。本轮 freshness 测试 2/2，迁移示例返回 stale 和 10001 ms。独立个人项目实迁及教师验收待完成，整周保持部分完成。

电脑热点与此前设备所在局域网不同。校时和命令请求 HTTP=0 / ESP_ERR_HTTP_CONNECT；本轮未重新读取设备。热点直传待网络恢复后按 [现场步骤](TIME_PROCESSING_TESTS.md) 补验。期末待办见 [清单](../VERIFICATION_CHECKLIST.md)。
