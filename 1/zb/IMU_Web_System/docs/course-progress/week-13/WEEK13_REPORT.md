# SYB-W13 交付报告

**2026-12-11 复核。** 教学服务启动有平台日志，12-11 入口返回 Basic 认证挑战。板端 ESP-DL 编译和主机真推理有证据；板端模型运行和 GPIO 灯效待实测。教学服务器停用 BRISQUE，当前 COM3 三轴采样不能作为推理验收。[部署记录](../../../deploy/classroom/README.md)

2026-12-10，北京时间。工程 `D:/SYB/1/zb/IMU_Web_System`，提交基线 `c825b45`。开始时工作区已有未提交的第 12 周改动。

**第 13 周整周为部分完成。** 课程 ESP-DL 目标端模型已接入现有固件并可构建，真实近端 BRISQUE 与浏览器反馈已复验。当前 ESP32 使用旧采集固件，第 13 周命令实测不识别。目标端真实推理、实体灯效及关闭外网后的实物联调待刷写授权和现场验证。

| 老师任务项 | 本次证据 |
|---|---|
| 分配与列明运行位置，读取同期模型、接口与性能 | 已核实 ESP-DL 正弦模型、编译依赖、串口和边缘主机材料。Orange Pi 文档地址连接超时，VPS 当前缺已确认的入口。 |
| 接入目标端推理并保留现有系统 | 可选组件在原 ESP32 设备工程中按需加载原模型。浏览器经 USB 提交输入，按本次 nonce 校验回执并显示数值与耗时。指示灯复用已有反馈通道。默认构建仍使用原设备入口。 |
| 本地反馈与联网增强区分 | 能力页区分 ESP32、Flask 主机和云端。助手画质回复记录主机位置与处理耗时。无联网语言服务配置时显示不可用，现有文本规则可用。 |
| 关闭外网验证 | 对验收 Python 进程实际阻止非回环连接后，真 BRISQUE 推理 5 次通过，浏览器另一次通过。整机断外网和目标端实体反馈待验。 |
| 个人迁移 | 已选定断网时查看已有图片与本地画质分析，课程示范已通过。 |

[教师 V2.1 第 13 周课卡](https://ai.openkub.com/courses/ai-interaction-ux/#week-13) · [T09](https://ai.openkub.com/courses/ai-interaction-ux/#plan)

## 入口与构建

[本地验收页面](http://127.0.0.1:5073/#/inference)。点击「在助手中分析已有图片」，选设备，发送「分析图片记录 1」。该实例为临时库，输入有验收标识。主机使用实际 OpenCV 模型。若需重开实例，从工程根执行：

```powershell
$env:PYTHONPATH = 'server'
& ./.venv/Scripts/python.exe -B tests/week13_offline_demo.py --serve
```

ESP32 可选构建从 `device/` 在已有 ESP-IDF 环境执行 `idf.py -B build-w13 -D IMU_TARGET_INFERENCE=ON build`。默认读取同一 Git 仓库的微课模型；路径变化时用 `-D IMU_SIN_MODEL=<模型文件绝对路径>`。须有 ESP-DL 3.3.12 及其依赖和既有摄像头组件。编译输出使用实际本地配置前，按原项目方式检查 `config.local.h`。本次隔离构建采用占位值，临时产物仅用于证明编译链接。

## 修改与验证

- 设备端 `device/CMakeLists.txt`、`device/main/CMakeLists.txt`、`device/main/main.c`、`led_feedback.c/.h` 及 `device/target_inference/`。
- Web `InferenceRuntime.js`、`targetInference.js`、路由、导航和助手推理详情。Flask 的 `vision.py` 复用既有推理原始字段记录耗时与运行位置，数据库结构不变。
- 新增串口协议测试及隔离验收脚本。定向 Python 32/32，Node 59/59。编译与真正运行的位置及局限见下文。

[运行位置清单](RUNTIME_LOCATION_MATRIX.md) · [断网与性能证据](OFFLINE_INFERENCE_TESTS.md) · [个人迁移](PERSONAL_PROJECT_MIGRATION.md)
