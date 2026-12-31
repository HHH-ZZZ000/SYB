# 最终目录结构与文件清单

## 1. 交付包结构（按 `exam/assignment/04-提交与视频指南.md`）

```text
学号_姓名/
├── memory_pendant/                 # 完整工程（含 .git/，压缩时保留隐藏目录）
│   ├── .git/                       # Git 历史（Conventional Commits，跨两日多次里程碑提交）
│   ├── .gitignore
│   ├── CMakeLists.txt
│   ├── partitions.csv              # 正式分区表（factory/model/catdog）
│   ├── sdkconfig.defaults
│   ├── dependencies.lock
│   ├── main/
│   │   ├── CMakeLists.txt
│   │   ├── app_main.cpp
│   │   └── idf_component.yml
│   ├── components/
│   │   ├── mp_camera/              # 单所有者相机、快照、故障恢复
│   │   ├── mp_classifier/          # esp-dl 猫狗模型（含 2.37MB 模型文件）
│   │   ├── mp_controller/          # 状态机 + 控制器
│   │   ├── mp_observe/             # 内存观测打点
│   │   ├── mp_recorder/            # I2S 10 秒录音
│   │   ├── mp_storage/             # SD 原子保存 + 模型导出
│   │   └── mp_voice/               # WakeNet + MultiNet 运行时命令注入
│   ├── study/                      # 三种模型存储方案分区表
│   ├── tests/
│   │   ├── host/test_state_machine.py
│   │   └── target/{camera,state_machine}/   # 目标端 Unity 测试源码（不含 build/）
│   ├── tools/                      # 串口采集、RGB565 解码、WAV 导出、压测、打包脚本
│   ├── docs/                       # 存储方案对比、P0-P8 验收表、视频脚本、本清单
│   └── report.md                   # 工程内同步保留的报告副本
├── report.md                       # 综合评测报告（包根目录，评分读取位置；已填 胡楚宁 / 2023400131）
└── video.mp4                       # 程序化技术演示片（1920×1080 / 60 FPS / H.264 / 3:58.0，9 章）
```

> `build/`、`build_embed/`、`build_sdcard/`、`build_sdcard_pure/`、`managed_components/`、`.venv/`、`.tools/`、`.cache/`、`.tmp/`、`sdkconfig*`（`sdkconfig.defaults` 除外）均不打入 ZIP；首次编译由 ESP-IDF 组件管理器按 `dependencies.lock` 还原依赖。视频工程 `deliverable/video_source/`、制作报告 `deliverable/video_production_report.md` 与 `assets/` 保留在 `deliverable/` 内，不放入老师三件套 ZIP（老师规范仅要求 `memory_pendant/ + report.md + video.mp4`）。

## 2. 工程源文件清单（Git 跟踪）

| 目录/文件 | 说明 |
|---|---|
| `main/app_main.cpp` | 启动、LCD 预览、状态机接线路由、拍照/录音/推理/存卡动作、USB 串口导出、GPIO0 与测试键触发 |
| `components/mp_camera/mp_camera.c` | OV2640 240×240 RGB565 单所有者取流、stale-frame 丢弃、驱动丢失自动恢复 |
| `components/mp_classifier/mp_classifier.cpp` + `models/catdog_mobilenet_v2.espdl` | esp-dl MobileNetV2 猫狗推理；支持 partition/embed/sdcard 编译开关 |
| `components/mp_controller/mp_controller.c` + `mp_state_machine.c` + `state_machine_table.inc` | 单写者状态机：`IDLE→LISTENING→COMMAND→CAPTURE→RECORD→INFER→SAVE→FEEDBACK→IDLE`，失败统一回退 |
| `components/mp_recorder/mp_recorder.c` | I2S 16kHz/16bit/mono 10 s 录音，DMA 对齐整块读取，PSRAM PCM 缓冲，RMS/峰值/SHA-256 |
| `components/mp_storage/mp_storage.c` | FATFS 只挂载不格式化；`/sdcard/memory_pendant` 内自动编号、临时文件+fsync+回读校验+rename 原子保存、失败回滚、SD 模型导出校验 |
| `components/mp_voice/mp_voice.c` | AFE + WakeNet9 `Hi ESP` + MultiNet7 中文；运行时注入 3 条命令；+12dB 前端增益；`[WAKE] DETECTED` / `[COMMAND] DETECTED` 验收标记（源码与正式固件二进制均含该字符串；现有实机日志未见指定格式样本，见 `report.md` 1.1/1.2 证据边界说明） |
| `components/mp_observe/mp_observe.c` | 每阶段内部 RAM / PSRAM 的 free 与 largest 打点 |
| `study/partitions_embed.csv`、`partitions_sdcard.csv`、`partitions_sdcard_pure.csv` | 三种模型存储实验分区表 |
| `tests/host/test_state_machine.py` | 主机端状态机转发表校验（6 用例） |
| `tests/target/camera`、`tests/target/state_machine` | 目标端 Unity 测试工程 |
| `tools/capture_serial.py`、`serial_trigger.py`、`run_stress.py`、`decode_rgb565.py`、`export_wav.py`、`idf-local.ps1`、`package_submission.py` | 证据采集、解码校验、压测与打包 |
| `report.md`、`docs/*.md` | 报告、存储方案对比、P0-P8 验收表、视频脚本、文件清单 |

## 3. 复现命令（在工程目录内）

```powershell
# 正式固件（分区 + 语音 ON）
D:\SYB\1\cww\memory_pendant\tools\idf-local.ps1 build
# 三种模型存储对比构建（关闭语音，通过 CMake 开关切换）
#   需在新 build 目录或使用对应 sdkconfig；MP_MODEL_MODE=partition|embed|sdcard
# 烧录正式固件（仅指定地址，绝不整片擦除）
#   0x0 bootloader.bin / 0x8000 partition-table.bin / 0x10000 memory_pendant.bin
#   0x2e6000 srmodels.bin；catdog 模型保持在 0x5bc000
```

## 4. 证据索引（`D:\SYB\1\cww\evidence`）

| 阶段 | 关键证据文件 |
|---|---|
| P0 | `P0/build-result.txt`、`P0/build.log`、`P0/artifact-hashes.txt` |
| P1 | `P1/host-state-machine.log`、`P1/target-unity-o1-serial.log`、`P1/main-p1-gpio0-flow.log`、`main-p1-gpio0-flow-result.log` |
| P2 | `P2/camera-test-serial-fix-20261229-1457.log`、`P2/capture_000001.rgb565/.png`、`P2/capture_000001-result.json` |
| P3 | `P3/main-p3-infer-run2-20261229-1540.log`、`P3/main-p3-infer-run1-*.log` |
| P4 | `P4/record_run2.wav`、`P4/record_run2.json`、`P4/main-p4-record-run2-20261229-1635.log` |
| P5 | `P5/main-p5-save-run1-20261229-1702.log`、`P5/main-p5-save-run2-20261229-1718.log` |
| P6 | `P6/main-p6-voice-catdog-cancel-20261229-2022.log`、`main-p6-voice-dog2-20261229-2035.log`、`main-p6-voice-live2-20261229-1927.log`、`P6/live4_record.wav` |
| P7 | `P7/stress-10flows-20261229-2100.json/.log`、`P7/study-embed-boot-1flow-*.log`、`P7/study-sdcard-seeded-*.log`、`P7/study-sdcard-boot-2flow-stress-*.json` |
| P8 | `P8/final-boot.log`、`P8/final-formal-flow.log/.json`、`P8/boundary-rapid-trigger.log`、`P8/soak-35min.log`、`P8/flash-formal-restore.log`、`P8/flash-backup-verify.txt` |

## 5. 提交前自查（对应指南第五节）

- [x] 工程 `.git/` 存在且有 19 次 Conventional Commits 提交（跨 12-28、12-29、12-30，含 `721b2e6` 填写报告身份信息、`3f82343` 与 `91a0b18` 最终状态核对、`docs(final): correct storage confidences...` 原始日志数据修正）
- [x] `report.md` 表格为实测值；姓名（胡楚宁）/ 学号（2023400131）/ 学院（信息与通信学院）/ 班级（智能创造实验班）已填写，无“提交前填写”占位
- [x] 三关自检：照片 115200 B、WAV 320044 B / 10.0 s、推理 cat/dog 合理
- [x] 压力测试 10 行记录表填满（10/10 PASS）
- [x] 正式分区固件恢复并实机启动验收通过
- [x] SD 卡其他数据未触碰，仅在 `/sdcard/memory_pendant/` 追加编号记录
- [x] `video.mp4` 为程序化技术演示片（3:58.0，9 章，旁白/字幕/配乐），已放入 `deliverable/video.mp4`；**非现场互拍录像**，差异见 `video_production_report.md` 第 6 节
- [x] 已用 `tools/package_submission.py` 生成 `2023400131_胡楚宁.zip`，并解压到 `deliverable/_zip_audit_20261230` 逐项核验（结构、`.git`、报告、视频哈希一致）
