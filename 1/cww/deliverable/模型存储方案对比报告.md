# 猫狗模型三种存储方案对比报告

> 对象：`catdog_mobilenet_v2.espdl`（2,372,224 字节，SHA-256 `a6a75a1c76a976015bffff6b2fc7a1a2db825c255b29accdb6c2944e9a64f24f`）
> 平台：ESP32-S3-EYE，ESP-IDF v5.4.4，8 MB Flash + 8 MB PSRAM
> 证据目录：`D:\SYB\1\cww\evidence\P7`、`D:\SYB\1\cww\evidence\P8`

## 1. 实验方法

同一工程通过 CMake 开关 `MP_MODEL_MODE=partition|embed|sdcard` 生成三套固件；为把模型加载对内存的影响与语音前端隔离，Embed 与 SDCard 对照固件关闭了 `mp_voice`（`MP_VOICE_ENABLE=OFF`），分区模式同时给出正式固件（语音 ON）实测值。三套固件均运行完整真实流程：真实拍照 + 10 s 录音 + 猫狗推理 + 写 SD 卡，并使用同一模型文件与 SHA-256 校验。

- 分区模式：`partitions.csv`（`catdog` 分区 0x5BC000，大小 0x244000），模型由 `esp_partition_mmap`/FbsLoader 按 Flash 分区读取。
- Embed 模式：`study/partitions_embed.csv`，模型通过 esp-dl 的 16 字节对齐嵌入辅助（`target_add_aligned_binary_data`）编进 app，分区 `factory` 扩大到 0x540000。
- SDCard 模式：`study/partitions_sdcard.csv`（含一次性 `catdog` 种子分区）与 `study/partitions_sdcard_pure.csv`（纯 SD，无种子分区；构建在 CMake 配置阶段中断，尚无完整固件产物，因此实测采用 seeded 固件，纯 SD 只做容量推算）。

## 2. 实测数据汇总

| 指标 | Flash 分区（partition） | 嵌入固件（embed） | SD 卡（sdcard seeded） |
|---|---:|---:|---:|
| 固件镜像（app） | 2,916,944 B（0x2C8250） | 4,806,384 B（0x4956F0） | 2,436,320 B（0x252CE0） |
| 模型 Flash 占用 | 专用分区 2,372,224 B（分区容量 2,375,680 B） | 含在 app 内（+2,372,224 B） | 种子分区 2,372,224 B；纯 SD 为 0 |
| 语音模型 `srmodels.bin` | 2,972,489 B（`model` 分区） | 对照固件未编入（正式语音固件需另占 ~2.97 MB） | 对照固件未编入（正式语音固件需另占 ~2.97 MB） |
| 模型来源日志 | `[INFER] source=flash_partition label=catdog` | `[INFER] source=flash_rodata embedded_bytes=2372224 addr=0x3c23b4b0 align16=1` | `[INFER] source=sdcard path=/sdcard/memory_pendant/models/catdog_mobilenet_v2.espdl` |
| 模型加载 `init_us` | 456,837 µs（456.8 ms） | 454,523 µs（454.5 ms） | 2,099,876 µs（2.10 s，重启复测；首次 2,092,603 µs） |
| `MODEL_MEM total_psram` | 4,008,224 B | 4,008,224 B | 4,108,832 B |
| `MODEL_MEM total_flash` | 2,372,208 B | 2,372,208 B | 0 |
| `param_copy` | 1（参数仍拷入 PSRAM 2,261,776 B） | 1（参数仍拷入 PSRAM 2,261,776 B） | 0（`param_copy_psram=0`） |
| 加载后 PSRAM free | 3,523,652 B | 3,523,652 B | 3,423,044 B |
| 单次推理 `model_us` | 3,131,196 µs | 3,140,522 µs | 3,138,498 µs |
| 单次推理端到端 `elapsed_us` | 3,147,160 µs | 3,157,340 µs | 3,154,836 µs |
| 真实推理结果 | cat 0.946597（第 25 条流程，`P8/final-formal-flow.log`） | cat 0.919642（`study-embed-boot-1flow-20261229-1911.log:1682`） | cat 0.909907（首次，`study-sdcard-seeded-boot-1flow-20261229-1916.log:1684`）/ 0.893309（重启，`study-sdcard-seeded-reboot-1flow-20261229-1917.log:1684`）/ 0.914901、0.880797（2 流程压测，`study-sdcard-boot-2flow-stress-20261229-1923.log:1684`、`:3253`） |
| SD 保存 | ESP_OK | ESP_OK | ESP_OK |
| 多启动稳定性 | 10/10 压力测试通过 | 单次启动 1/1 流程通过 | 两次独立启动 + 2 流程压测通过 |

> 说明：分区模式正式固件带语音前端，因此其整机 PSRAM free 为 201 KB；上表“加载后 PSRAM free”取自同口径的 `MODEL_MEM` 对照数据（分区模式在语音加载前的 `AFTER_MODEL_LOAD` 为 3,523,652 B）。

## 3. 三个维度的分析

### 3.1 Flash 占用
- 分区：固件 2.92 MB + 猫狗模型 2.37 MB + 语音模型 2.97 MB + bootloader/分区表 0.024 MB ≈ 8.28 MB，8 MB Flash 仅剩约 88 KB；factory 余量 56,752 B（2%），model 分区余量 1,207 B。
- Embed：不带语音时 app 4.81 MB，放在 5.25 MB 的 factory 分区里余 698,640 B（13%）；若同时启用语音需再加 2.97 MB `srmodels`，总计约 7.80 MB，仍能塞进 8 MB（约余 0.58 MB）。但模型一变就要重新链接并整包烧录 app。
- SDCard seeded：app 2.44 MB + 语音模型 2.97 MB + 种子分区 2.37 MB ≈ 7.78 MB；纯 SD 去掉种子后约 5.43 MB，可释放约 2.97 MB Flash（剩余约 2.96 MB）。这是长期演进最省 Flash 的方案，但本次纯 SD 构建中断，未形成可烧录固件。

### 3.2 PSRAM 占用
- 分区与 Embed 的 `total_psram` 完全相同（4,008,224 B）：虽然 Embed 的 flatbuffer 在 Flash RODATA，但 esp-dl 仍执行 `param_copy=1`，把 2,261,776 B 参数拷入 PSRAM；所以“嵌入固件=零拷贝省 PSRAM”的直觉不成立。
- SD 卡模式 `param_copy=0`，参数直接指到 SD 读入的 flatbuffer，但 flatbuffer 本体 `fbs_psram=2,372,208 B` 全部驻留 PSRAM，使 `total_psram` 反而达到 4,108,832 B，比前两者多 100,608 B（约 100 KB）。
- 对整机而言，最终固件剩余 PSRAM 仅约 201 KB，任何额外的 100 KB 占用都不可忽视；分区/Embed 的 PSRAM 预算更优。

### 3.3 加载与推理性能
- 模型加载（`init_us`）：分区 456.8 ms ≈ Embed 454.5 ms；SD 卡 2,092.6～2,099.9 ms，多出约 1.64 s，来自 FATFS 读取 2.37 MB 文件与解析。SD 卡读速还受卡状态、碎片影响，冷启动更不可控。
- 推理（`model_us`）：3,131～3,141 ms，三者差异 <0.3%，落在测量噪声内；模型存放位置只影响加载，不影响算子执行速度（`minimize` 后计算图结构相同）。
- 完整流程总时长：分区正式固件 15.85 s（按键路径）与 15.71 s（语音路径，`P6 dog2`）；差异主要来自存卡/串口导出抖动，不由模型存储位置决定。

### 3.4 稳定性与部署复杂度
- 分区：模型独立分区，可单独烧录升级；启动不依赖 SD 卡；正式固件全链路 10/10 压力测试通过。复杂度最低。风险是 Flash 分区几乎打满。
- Embed：一次烧录包含固件与模型，无额外分区/文件依赖；但 app 镜像 4.81 MB、编译链接时间变长，升级模型即重烧整包，且 app 分区扩大后尾部空区零散。部署复杂度中等。
- SDCard：模型在卡上，固件小、Flash 余量最大；但启动时必须保证 SD 卡在位且 `/sdcard/memory_pendant/models/catdog_mobilenet_v2.espdl` 校验通过，否则无法推理（拍照/录音仍可用但整条记忆流程在推理阶段失败）。首次部署需种子固件导出或外部拷贝；本次还观察到纯 SD 构建/配置更复杂，SD 卡文件系统异常会直接影响模型可用性。部署复杂度最高。

## 4. 推荐方案与代价

**推荐：独立 Flash 分区（partition），与正式固件一致。**

技术依据：
1. 加载最快（0.46 s，比 SD 快 1.64 s），且推理性能与其它方案持平；
2. PSRAM 占用 4.01 MB，与 Embed 并列最低，比 SD 少 100 KB；在语音前端吃掉 3.32 MB、整机只剩约 201 KB PSRAM 的情况下，这 100 KB 有实际价值；
3. 无 SD 卡启动依赖，模型损坏/缺失可在启动日志中直接发现并通过重烧 `catdog` 分区修复；
4. 已在正式固件上通过真实语音全链路和 10/10 连续压力测试，证据最完整。

代价：
- 固化占用 2.37 MB Flash，叠加 `srmodels.bin` 2.97 MB 后 8 MB Flash 几乎用满（总余量约 1%），app 分区只剩 2% 且 model 分区只剩 1.2 KB；后续增加功能或更换更大模型必须重新划分区，或把模型迁到 SD 卡（纯 SD 可释放约 3 MB Flash，但需接受启动慢、SD 依赖和多 100 KB PSRAM）。
- 分区模式 `param_copy=1`，参数仍会拷贝到 PSRAM，不能宣称零拷贝。
- Embed 方案虽在 Flash 账面上看似可行（与语音合计约 7.8 MB），但需要重链整个 app，且 PSRAM 并不比分区省，因此不作为最终选择；SDCard 方案留作后续 Flash 紧张时的备选。
