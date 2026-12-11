# ESP32-S3-EYE 固件与数据通信

工程使用 ESP-IDF 5.4.4，目标为 `esp32s3`。QMA6100P 提供 ±2 g 三轴加速度，I²C 地址 `0x12`，识别值 `0x90`；乐鑫摄像头组件驱动 OV2640，按需任务产生 JPEG。当前板端可报告 X/Y/Z 加速度，陀螺仪为预留接口。MENU 用于实体采集触发，GPIO3 LED 反馈操作状态。[采样主程序](main/main.c) · [传感器驱动](main/qma6100p.c) · [摄像头](main/camera_monitor.c) · [按键](main/button_capture.c)

## 局域网构建

先在工程根运行配置工具，使用可用的 2.4 GHz Wi-Fi。以下 IPv4 是占位符，应替换为运行 Flask 的电脑实际 LAN IPv4。脚本交互读取凭据并生成本机忽略提交的 `main/config.local.h`。

```powershell
& ./.venv/Scripts/python.exe device/configure.py --server http://LAN_IPV4:5000
cd device
idf.py set-target esp32s3
idf.py build
```

实际刷写前应确认板卡、端口和可恢复镜像。获授权后使用 `idf.py -p COM3 flash monitor`，COM 端口以本机枚举为准。可选板端模型使用 `idf.py -B build-w13 -D IMU_TARGET_INFERENCE=ON build`，模型文件与依赖见[第 13 周报告](../docs/course-progress/week-13/WEEK13_REPORT.md)。

## 数据和任务

- 采样循环约 100 ms。板端从 `GET /api/time` 取得墙上时钟，周期观测用 `POST /api/upload` 上传。W14 在 RAM FIFO 缓存 256 条，按观测 ID 确认出队，掉电会丢失队列。串口 `queue-status` 可查看积压和丢失计数。[队列说明](../docs/course-progress/week-14/QUEUE_STATUS_MAPPING.md)
- 命令走 `GET /api/device/command`，领取后走任务状态接口，单拍走专用 JPEG 上传。客户端应保留设备 ID `ESP32_S3_EYE`、任务编号和时间。连续预览是独立功能，本地默认关闭，教学部署停用。[任务](../server/TASKS.md) · [图片](../server/IMAGES.md)
- 本地代码的可选教学凭据路径使用 HTTPS Bearer。教师平台当前公开文档描述 Basic 网关，现有 Bearer 代码尚无可用的已验证远端链路。可信 HTTPS 或经确认的独立设备凭据以及实际认证方式需先落实。[教学部署边界](../deploy/classroom/README.md)

2026-12-10 的 COM3 被动读取收到了真实三轴序列。该次取证能证明串口采样，远端上传、数据库行和网页比对仍待验。[本机历史实测](../docs/course-progress/HARDWARE_HISTORY.md)
