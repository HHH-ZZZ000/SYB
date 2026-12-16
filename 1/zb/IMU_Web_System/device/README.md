# ESP32-S3-EYE 固件与数据通信

工程使用 ESP-IDF 5.4.4，目标为 `esp32s3`。QMA6100P 提供 ±2 g 三轴加速度，I²C 地址 `0x12`，识别值 `0x90`；乐鑫摄像头组件驱动 OV2640，按需任务产生 JPEG。当前板端可报告 X/Y/Z 加速度，陀螺仪为预留接口。MENU 用于实体采集触发，GPIO3 LED 反馈操作状态。[采样主程序](main/main.c) · [传感器驱动](main/qma6100p.c) · [摄像头](main/camera_monitor.c) · [按键](main/button_capture.c)

## 局域网构建

先在工程根运行配置工具，使用可用的 2.4 GHz Wi-Fi。以下 IPv4 是占位符，应替换为运行 Flask 的电脑实际 LAN IPv4。脚本交互读取凭据并生成本机忽略提交的 `main/config.local.h`。

```powershell
& ./.venv/Scripts/python.exe device/configure.py --server http://LAN_IPV4:5000
cd device
idf.py set-target esp32s3
idf.py -D IMU_CLASSROOM_BASIC=OFF build
```

实际刷写前应确认板卡、端口和可恢复镜像。获授权后使用 `idf.py -p COM3 flash monitor`，COM 端口以本机枚举为准。可选板端模型使用 `idf.py -B build-w13 -D IMU_TARGET_INFERENCE=ON build`，模型文件与依赖见[第 13 周报告](../docs/course-progress/week-13/WEEK13_REPORT.md)。

## 数据和任务

- 采样循环约 100 ms。板端从 `GET /api/time` 取得墙上时钟，周期观测用 `POST /api/upload` 上传。W14 在 RAM FIFO 缓存 256 条，按观测 ID 确认出队，掉电会丢失队列。串口 `queue-status` 可查看积压和丢失计数。[队列说明](../docs/course-progress/week-14/QUEUE_STATUS_MAPPING.md)
- 命令走 `GET /api/device/command`，领取后走任务状态接口，单拍走专用 JPEG 上传。客户端应保留设备 ID `ESP32_S3_EYE`、任务编号和时间。连续预览是独立功能，本地默认关闭，教学部署停用。[任务](../server/TASKS.md) · [图片](../server/IMAGES.md)
- 教学构建使用[独立的网关客户端配置](main/server_client.c)，原有私有 Bearer 配置与它互斥。局域网和教学构建共用 Wi-Fi 配置、队列与传感器驱动。

## 教学服务器会话

2026-12-15 已在 COM3 刷入教学构建。复用这块板时不需重新编译或刷写。确认仍有已配置的 2.4 GHz 网络，退出占用 COM3 的串口监视器。在工程根目录的 ESP-IDF PowerShell 中执行下列命令。

```powershell
& "$env:IDF_PYTHON_ENV_PATH\Scripts\python.exe" .\device\classroom_session.py --port COM3
```

等到指定网关的 USB 提示后，脚本才请求隐藏输入组密码。板子收到会话后按约 10 Hz 读取 IMU，每 10 个样本选一个入队，约 1 Hz 周期上报，单次任务独立读取。出现 `Sample acknowledged` 后访问[教学首页](http://123.58.43.162/groups/huchuning/)。HTTP Basic 在传输中无加密，仅用于获准的非隐私教学测试。不要把密码放到 URL、命令行、配置头、Git 或串口日志。

按 Ctrl+C 请求结束，板端在队列为空时重启并等待登录。关闭窗口不等于注销。窗口意外关闭时在同一命令后加 `--logout`，如有积压先恢复网络。掉电会丢失 RAM 队列。12 分钟限时只用于本轮测试，日常脚本没有自动期限。

另需重新构建时，在 `device/` 执行 `idf.py -D IMU_CLASSROOM_BASIC=ON build`。构建选项会保留在 CMake 缓存中，切回局域网时明确使用 OFF。已验证教学应用的写入地址为 `0x10000`，任何后续刷写仍须重新核对目标板、分区和可恢复备份。[远端验收](../docs/course-progress/week-14/REMOTE_02_EVIDENCE.md)

2026-12-10 的 COM3 记录仅覆盖串口采样，见[历史实测](../docs/course-progress/HARDWARE_HISTORY.md)。
