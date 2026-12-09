# 第 10 周验收与时间处理实验

2026-12-09（北京时间） · 分支 `main` · 基线 `4eec2dd2914eec923cf61b66959f745bc30b28ce`。

时间相关断言使用固定时钟；测试客户端写入临时 SQLite。原始教学时刻在 [五步回放](../../../server/week10_replay.json)，不是教师采集或学校真实位置。

| 用例 | 输入与预期 | 本次实际结果及层级 |
|---|---|---|
| W10-T01 正常定位 | 10:00:00 取得教学坐标，应有有效值和年龄 | 回放 API 返回 (30°, 110°)，该时刻年龄 0；非真实 GNSS |
| W10-T02 旧位＋no_fix | 10:10:01 无有效解，应保留十分钟前的位置 | 回放尝试 no_fix，尝试值为空，历史有效值年龄 601 s；浏览器补传下一步仍显示当前定位未知 |
| W10-T03 网络独立 | 无 IMU 样本，有命令轮询；或老位置后新网络事件 | 隔离接口返回 command=none，网络有记录，IMU/GNSS 不变。浏览器同时显示网络近期有接触及旧定位 |
| W10-T04 延迟 | 10:00 采，10:05 收，10:05:05 看 | 隔离 HTTP＋SQLite 测得 IMU 年龄 305 s；服务端网络接触年龄 5 s |
| W10-T05 乱序补传 | 先收 10:00:08 的观测，再收 10:00:01 的观测 | 实际调用原 `/api/upload`；两条时间保留在历史，attempt/valid 仍指向第一条，last_receipt 指向第二条。教学 GNSS 旧补传也未覆盖较新 no_fix |
| W10-T06 未尝试/缺来源 | 空库的已知板型与缺失 GNSS | 已接入能力但无观测显示尚未记录尝试；GNSS 无接入依据、无坐标 |
| W10-T07 单源失败 | IMU 错误但网络有事件；隔离采样任务上报 sensor_or_clock_error | 通过；保留本次原因和独立的网络成功。故障是软件注入，未人为损坏设备 |
| W10-T08 自动陈旧 | 不改变样本，将判读时钟从边界推后 1 ms | JS 时间模型在 10,000 ms 仍有效、10,001 ms 转为陈旧；页面每秒重算 |
| W10-T09 无效时间 | 缺失、坏格式、无时区、未同步、未来、误传数值秒/毫秒；两种明确时区的同一时刻 | 不可信时间不产生年龄；UTC 与 +08 表示同一时刻。晚到的旧值不能解除较新的时间未知尝试；摄像头未来时间不替代上一次可信图片 |
| W10-T10 来源隔离 | 同一启动实例切换真实 USB 快照和自编回放；隔离测试再检查其他设备及模拟标记 | 浏览器切回后显示原真实三轴、GNSS 空；API 回放不向设备表写入事件；测试实例可显示 simulation |
| W10-T11 no_fix 不判故障 | 有过定位，最新尝试无解 | 前后端测试及浏览器均保留“未获得有效定位/当前定位未知”，没有硬件故障断言 |
| W10-T12 实物源 | 现场通过 COM3 接收 QMA 三轴，保留原始行并核对 SQLite、API、Web | **真实串口路径通过**。记录 #1，seq=3546。固件自行经手机热点向 /api/upload 直传 **待验** |

## 实际运行

工程根 PowerShell；依赖使用现有 venv、Node。下面给出定向命令，重复的测试不累计为额外成果。

```powershell
$env:PYTHONPATH = "server"
& ./.venv/Scripts/python.exe -B -m unittest -v test_observations test_app test_tasks
node --check web/pages/SourceStatus.js
node --check web/router.js
node --check web/components/Sidebar.js
node --test tests/test_source_state.mjs tests/test_platform.mjs
& ./.venv/Scripts/python.exe -B -m unittest -v test_observations test_tasks.TaskTests.test_v3_migration_and_repeated_startup_preserve_all_sensor_values_and_sequence test_upgrade.UpgradeTests.test_nonempty_v2_migration_keeps_every_original_value_and_id_on_restart test_upgrade.UpgradeTests.test_test_instances_ignore_production_camera_environment_and_never_discover
& ./.venv/Scripts/python.exe -B -m unittest -v test_images.ImageTests.test_v5_migration_preserves_samples_tasks_and_running_deadlines test_vision.VisionTests.test_additive_v6_migration_preserves_image
./tests/verify_week10_serial.ps1 -Port COM3
```

- 第一批 Python 50/50（当时 9 个 W10＋41 个既有回归）。最终补充相机未来时间边界后，W10 **10/10**。含 v3 迁移和两项历史故障的定向批次为 11 通过、2 失败；另一个迁移批次 1 通过、1 失败。
- Node **16/16**，其中 W10 两项各含多个边界断言，既有平台 14 项。三个 JS 入口语法检查通过。项目使用原生 ES 模块，没有前端打包步骤；真实浏览器已加载路由并切换回放。
- 三项明确复现的**历史失败**：`test_upgrade.py:84` 仍期待 schema 5，当前为 8；`test_images.py:188` 仍期待 6，当前为 8；`test_upgrade.py:126` 禁用预览时相机对象仍缓存地址。原审计在 v7 即复现这三项，本轮未修改断言。v6 到当前版本保留图片的既有测试通过。重复发现及长期未领取任务另见历史审计，本轮未重跑全量或改任务策略。
- SQLite 迁移检查：正式库确认无 WAL 后以 `mode=ro&immutable=1` 打开，用 SQLite backup 复制到临时目录，在副本执行应用启动。v7 → v8，quick_check 为 ok。按 rowid 顺序对六张原表逐行计算 SHA-256，迁移前后各表计数、摘要相同：318918 条传感器数据、30 个任务、8 条图像、11 条推理、4 条反馈、30 条运行时记录。两条 IMU 选择查询的 EXPLAIN 命中 idx_imu_valid / idx_imu_attempt。副本 GET 状态返回 HTTP 200，读到原始样本 #318918（11-08 23:00:16），没有当作新数据。

## 硬件现场记录

串口实际读到 `WIFI_CONNECTING (2.4 GHz)`、`WIFI_CONNECTED ip=192.168.3.14`、`CLOCK_SYNC_FAILED HTTP=0 error=ESP_ERR_HTTP_CONNECT` 和 `COMMAND_POLL_FAILED HTTP=0 error=ESP_ERR_HTTP_CONNECT`。电脑热点地址为 `10.63.129.183/24`；用户选择维持现有网络。COM3 初次打开时还看到 ESP-ROM 启动行。第一次导入遇到两段串口输出拼接，被校验拒绝；随后把读取端匹配收紧到完整行，重新读取真板并成功。

```text
I (358676) IMU: ACC seq=3546 X=-0.06616 g Y=-0.12207 g Z=-0.97852 g MAG=0.98832 g
```

本机验证后端接收时刻为北京时间 **2026-12-09 23:17:41.090**，SQLite `source_events.id=1`；USB 行只有启动后计时，原始日历观测时间与年龄为 null。浏览器按现有三位小数规范显示 X −0.066、Y −0.122、Z −0.979 g，显示“真实设备 · USB 串口”和“观测时间无法确认”。同一实例的教学场景显示 602 秒旧位置、2 秒网络接触及 no_fix，再切回实物视图不残留坐标。 [原始样本及 API 证据](usb-observation.json) · [实物页面截图](usb-source.jpg) · [补传与 no_fix 截图](replay-no-fix.jpg)

**现场待验步骤。** 如之后选择测试板端热点直传，先确认热点提供 ESP32 可用的 2.4 GHz 与兼容认证，两端在同一网络；重新读取当时的主机 WLAN IP。授权后才更新本地私有设备配置及烧录。后端先指向隔离库，核实监听和其他客户端的局域网可达性，再看串口拿 IP、校时成功、HTTP 201。按返回 ID 对照数据库原观测时间、接收时间、三个轴和多源页年龄；历史 IMU 行及串口导入行均不能替代这条新 HTTP 记录。没有同热点第二客户端验证隔离策略。
