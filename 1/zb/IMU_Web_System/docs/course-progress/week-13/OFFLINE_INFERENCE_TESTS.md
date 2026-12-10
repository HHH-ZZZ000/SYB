# 断外网与推理测试证据

2026-12-10（北京时间）。三类证据的边界如下。

## 目标端检查

COM3 读到 `START device=ESP32_S3_EYE sensor=QMA6100P`、三轴采样和 `WIFI_CONNECTED ip=192.168.3.14`。发出只读操作 `sin 3cd72b15 90` 后，当前固件报告 `Unknown command`。这是板端接口尚未安装的现场证据。没有真实 `W13_SIN` 推理回执、结果、时延或指示灯验收记录。

已使用 ESP-IDF 5.4.4 和缓存组件在临时目录构建含 W13 的 ESP32-S3 版本。使用占位 Wi‑Fi 配置和本地缓存，不包含可供现场联网的固件私有配置。先定位组件扫描阶段的模型路径校验及可选组件头文件依赖问题，再完成链接。正式板卡未烧录，真实目标端 T09 待验。

最终 W13 镜像大小 `0x1db2d0`，4 MiB 应用分区剩余 54%。同一临时目录另用 `-D IMU_TARGET_INFERENCE=OFF -D COMPONENTS=main` 完成普通构建，镜像 `0x101900`，应用分区剩余 75%。构建日志位于系统临时目录，路径见 `was-w13-fw-path.txt`；带推理和普通构建的日志文件分别为 `build4.log` 和 `build-default.log`。

## 近端真实模型与网络边界

`week13_offline_demo.py` 安装进程级 Python audit hook。真实发起测试连接时，在建立连接前拒绝非回环地址，保持 Flask 与浏览器的本机回环可访问。系统 Wi‑Fi 未断开。本节验证主机模型无需外网，不报告整机断网或板端已通过。

输入为工作区原有公开水果图片缓存 `.qa/week8-public-fruits.jpg`，通过夹具导入临时 SQLite 并记录图片 #1。以下是 OpenCV BRISQUE LIVE-R2 同一输入的 5 次真实 HTTP 处理路径结果，复读推理记录确认耗时和位置字段均已入库。分数为模型的失真分数，应用分段为 quality_good，代表低失真参考。

| 次数 | 推理 ID 前缀 | 分数 | Flask 主机 CPU 处理耗时 |
|---|---|---:|---:|
| 1 | `8e69b1f0` | 0.0 | 405.383 ms |
| 2 | `3faa57b9` | 0.0 | 100.870 ms |
| 3 | `bd7bb04f` | 0.0 | 79.902 ms |
| 4 | `23aeee80` | 0.0 | 64.074 ms |
| 5 | `85d1f3f0` | 0.0 | 64.885 ms |

处理耗时包括模型函数内的校验、解码、特征与评分及初次导入，排除浏览器与网络传输。后四次中位数 72.394 ms。浏览器从「推理能力」跳到助手，发送「分析图片记录 1」，观察到 0.00、Flask 主机 CPU、117.008 ms。能力页同时显示目标端未连接、联网语言增强未配置。

## 回归与复验命令

```powershell
$env:PYTHONPATH = 'server'
& ./.venv/Scripts/python.exe -B tests/week13_offline_demo.py --image .qa/week8-public-fruits.jpg
& ./.venv/Scripts/python.exe -B -m unittest test_vision.VisionTests test_vision.RealBaselineTests test_interaction_context test_assistant
node --test tests/test_target_inference.mjs tests/test_vision.mjs tests/test_assistant_images.mjs tests/test_visual_events.mjs
```

Python 定向 32/32。Node 59/59，包括 3 项串口协议模拟及旧视觉和提醒回归。模拟只测试回执匹配、拆包、错误与超时。未重跑第 12 周的全模块旧迁移断言。

## 目标端 T09 待验

取得刷写授权并保留可恢复的现有固件后，使用现场本地私有配置编译 W13 可选固件。用已核对的 ESP32-S3 串口刷写并重启。先确认 IMU 采集、按键和原有功能，再使用本机页面或串口终端。

1. 保留 USB，关闭这次实验的外网连接，保留本机页面。
2. 输入 0°、90°、180° 和 270°。每个角度至少读到一行与本次 nonce、输入和模型版本匹配的 `W13_SIN`。90° 约为 1，270° 约为 −1，误差以实测为准。
3. 保存实际结果、推理微秒耗时和灯效观察。正常回执应有结果和耗时。模型错误应显示失败反馈。确认等待采集反馈时，推理灯效没有覆盖按键任务指示。
4. 核对云增强状态和主机 BRISQUE 能力分别显示，恢复网络后检查原采集链路。网页内 Web Serial 选择设备和实物推理均待现场复验。
