# Memory Pendant 综合评测报告

**姓名：** 胡楚宁
**学号：** 2023400131
**学院：** 信息与通信学院
**班级：** 智能创造实验班
**日期：** 2026-12-30
**工程目录名：** memory_pendant

---

## 1️⃣ 功能自测（对应评分表 A）

### 1.1 👂 语音唤醒
- 现象与日志证据：
  ```
  2026-12-29T15:57:33.282+08:00 I (80935) mp_voice: [VOICE] wake=ESP_OK word_index=1 model_index=1 wake_count=1 volume=-19.0 state=LISTENING
  2026-12-29T15:57:33.282+08:00 I (80945) mp_controller: [STATE] from=IDLE to=LISTENING session=1 source=wakenet command=0 error=ESP_OK
  ```
  正式固件在 `components/mp_voice/mp_voice.c` 中加入了 `[WAKE] DETECTED` 标记（提交 `ee95098`）。**证据边界说明**：该标记已存在于源码并编入正式固件二进制（`build/memory_pendant.bin` 中可检出该字符串，P8 启动日志 `stage=MP_FINAL` 证明烧录运行的是含该代码的正式固件），但现有实机日志（`evidence/` 全量检索）中未出现该指定格式的输出样本；实机日志里可见的唤醒证据是 `[VOICE] wake=ESP_OK …`。因此本报告不声称 `[WAKE] DETECTED` 已在实机日志中验证，只确认“代码存在 + 编译入固件 + 唤醒功能实测通过”。唤醒词为 WakeNet9 的 `Hi ESP`（`wn9_hiesp`，srmodel 分区）。
- 验证方式：真实人声说“嗨 ESP”，日志进入 `LISTENING`；多次独立启动均复现（P6 期间共 8 次真实唤醒）。LCD 状态标签由 `main/app_main.cpp` 的 `render_state()` 按当前状态名刷新（`mp_flow_state_name()` 对 `MP_FLOW_LISTENING` 返回 `LISTENING`，见 `main/app_main.cpp:319`、`mp_state_machine.c:227`）；实机日志中与屏幕相关的直接记录为 `[LCD_PREVIEW] result=ESP_OK`（预览图），LCD 文本内容本身没有逐状态日志，此处为代码路径推断，非日志实测证据。

### 1.2 🗣️ 自定义命令词
- 注入方式与命令清单：不使用 Kconfig 自带词库，而是在运行时调用 `esp_mn_commands_alloc` → `esp_mn_commands_clear` → `esp_mn_commands_add` → `esp_mn_commands_update` 注册 3 条命令（`components/mp_voice/mp_voice.c:kCommands`）：

  | id | 中文短语 | 拼音 | 绑定动作 |
  |---:|---|---|---|
  | 1 | 拍照 | `pai zhao` | `START_MEMORY_FLOW`（完整记忆流程） |
  | 2 | 记录 | `ji lu` | `START_MEMORY_FLOW`（完整记忆流程） |
  | 3 | 取消 | `qu xiao` | `CANCEL`（LISTENING → FEEDBACK 取消路径） |

- 日志证据（正式固件启动 `evidence/P8/final-boot.log`）：
  ```
  [VOICE] command_inject id=1 text=拍照 pinyin="pai zhao" result=ESP_OK
  [VOICE] command_inject id=2 text=记录 pinyin="ji lu" result=ESP_OK
  [VOICE] command_inject id=3 text=取消 pinyin="qu xiao" result=ESP_OK
  [VOICE] commands_update=ESP_OK active=3
  [VOICE] init=ESP_OK model=mn7_cn duration_ms=8000 commands=3 (pai zhao/ji lu/qu xiao) wake_word=Hi ESP
  ```
  真实识别日志（P6，三条命令均已实测）：
  ```
  [VOICE] command=ESP_OK id=1 text=拍照 pinyin=" pai zhao" wake_count=1 command_count=1
  [VOICE] command=ESP_OK id=2 text=记录 pinyin=" ji lu" wake_count=4 command_count=4
  [VOICE] command=ESP_OK id=3 text=取消 pinyin=" qu xiao" wake_count=3 command_count=3
  ```
  `[COMMAND] DETECTED` 标记同样由提交 `ee95098` 加入 `mp_voice.c` 并编入正式固件二进制；与 `[WAKE] DETECTED` 相同，现有实机日志中未找到该指定格式的输出样本，实机命令证据为 `[VOICE] command=ESP_OK …`（见上三行）。此处如实记为证据缺口：代码存在、编译通过、功能测试通过，但“指定日志实机出现”尚未取得样本。

### 1.3 📷 拍照
- 产物验证：240×240 RGB565，严格 115,200 字节。P2 通过串口 `FRAME_CHUNK` 导出原始快照并重建：
  - `evidence/P2/capture_000001.rgb565`：115,200 字节，SHA-256 `278ff48a…a676c`；
  - `evidence/P2/capture_000001.png`：46,016 字节，可正常打开查看；
  - 最终正式固件第 25 号记录：`memory_000025.rgb565` 115,200 字节，SHA-256 写入与回读一致（`1aefb5e7…ac51`）。
- 字节数、非全 0/全 FF、PNG 转换三关均通过。

### 1.4 🎙️ 录音
- 产物验证：
  - `evidence/P4/record_run2.wav`：320,044 字节 = 44 字节 WAV 头 + 320,000 字节 PCM；16 kHz / 16-bit / 单声道 / 160,000 samples / 10.000 s；
  - 固件测得实际墙钟 `wall_us=9,901,301`，与 10 s 偏差 0.99%，`read_errors=0`，回放语速正常、无快进或断续；
  - PCB PCM SHA-256 `5170bf95…384f` 与导出 WAV 内 PCM 一致；P6 语音流程录出的 `evidence/P6/live4_record.wav` 同为 320,044 字节、10.0 s、RMS 102.3。
- 验证方式：`tools/export_wav.py` 从真实 I2S 串口导出记录解码 WAV 并校验大小/SHA/RMS/峰值/非零样本数，非合成数据。

### 1.5 🔮 推理
- 结果合理性：对真实摄像头画面（实物猫/狗）推理，日志无算子缺失或 `no Conv kernel` 类报错：
  - 语音流程对猫实物：`label=cat confidence=0.991422`（P6 session 1）、`label=cat confidence=0.989672`（P6 session 2）、`label=cat confidence=0.946597`（正式固件第 25 条）；
  - 语音流程对狗实物：`label=dog confidence=0.899121`（P6 `main-p6-voice-dog2`）；
  - 模型存储方案对照（关闭语音前端的 study 固件，原始日志在 `evidence/P7/`；三种方案数据各自独立，不混用）：Embed 模式 `label=cat confidence=0.919642`（`study-embed-boot-1flow-20261229-1911.log:1682`）；SD 卡模式首次启动 `label=cat confidence=0.909907`（`study-sdcard-seeded-boot-1flow-20261229-1916.log:1684`）、重启复测 `label=cat confidence=0.893309`（`study-sdcard-seeded-reboot-1flow-20261229-1917.log:1684`）、2 流程压测 `label=cat confidence=0.914901` 与 `0.880797`（`study-sdcard-boot-2flow-stress-20261229-1923.log:1684`、`:3253`）。
- 模型为 `catdog_mobilenet_v2.espdl`，2,372,224 字节，SHA-256 `a6a75a1c…f24f`，与老师提供模型一致；输入 `[1,224,224,3]`，输出 `[1,2]`（cat/dog）。

### 1.6 💾 存卡
- 三件套清单（`/sdcard/memory_pendant/`）：`memory_NNNNNN.rgb565`、`memory_NNNNNN.wav`、`memory_NNNNNN.txt`。编号自动取已有最大值 +1，实测连续生成至 `000025`（正式固件）及 `000026`（边界测试），未覆盖任何已有记录。
- 正式固件第 25 号记录写入日志：
  ```
  [SD] write=ESP_OK path=/sdcard/memory_pendant/memory_000025.rgb565 bytes=115200 sha256=1aefb5e7…ac51
  [SD] write=ESP_OK path=/sdcard/memory_pendant/memory_000025.wav    bytes=320044 sha256=f389d38d…d48a
  [SD] write=ESP_OK path=/sdcard/memory_pendant/memory_000025.txt    bytes=975    sha256=045c2925…31a5
  [SD] save=ESP_OK index=000025 session=1 rgb565_bytes=115200 wav_bytes=320044 txt_bytes=975
  ```
- 元数据文件 `memory_000025.txt` 全文（固件 v1 模板，字段值取自同次写入日志；时间戳为固件单调时钟微秒）：
  ```text
  format=memory_pendant_metadata_v1
  record_index=000025
  session_id=1
  capture_id=1
  capture_requested_us=2325995
  capture_frame_us=2338150
  capture_elapsed_us=71239
  capture_stale_frames=2
  capture_sha256=1aefb5e7089b7d1f7a70eefdfa7de87b5754c4b1b3dab2b70545532f2f65ac51
  label=cat
  confidence=0.946597
  second_confidence=0.053403
  infer_preprocess_us=15346
  infer_model_us=3131196
  infer_postprocess_us=561
  infer_elapsed_us=3147160
  record_samples=160000
  record_sample_rate=16000
  record_channels=1
  record_bits=16
  record_wall_us=9900948
  record_rms=73
  record_peak=577
  record_pcm_sha256=fe2f408ae672cb0de0c1b14fd37b5be82c78fad5cb54baf69755d5b347cdb8d1
  rgb565_file=memory_000025.rgb565
  rgb565_bytes=115200
  rgb565_sha256=1aefb5e7089b7d1f7a70eefdfa7de87b5754c4b1b3dab2b70545532f2f65ac51
  wav_file=memory_000025.wav
  wav_pcm_bytes=320000
  wav_file_bytes=320044
  wav_sha256=f389d38d71d37ad2825d6d2eb3fa991f10fadca160f30d4ccda4bee3c773d48a
  time_source=monotonic_uptime_us_no_rtc
  time_uptime_us=16515339
  ```
  写入流程为：`.tmp` 写入 → `fflush` + `fsync` → 回读校验大小/SHA-256 → `rename` 原子发布；`.txt` 最后写入作为提交标记；任一环节失败只回滚本次创建的文件。
  关于 `time_uptime_us`：该字段为固件写入时刻的 `esp_timer` 单调时钟微秒值。本次未读取 SD 卡上的原始 `.txt` 文件（约束禁止操作开发板/SD 卡），日志中记录了该文件的尺寸 975 B 与 SHA-256 `045c2925…31a5`；上表其他字段均直接摘自同次写入日志，`time_uptime_us=16515339` 则是按固件元数据模板重建 975 字节全文后，对 `time_uptime_us` 做区间枚举、使整文件 SHA-256 与日志记录值 `045c2925964b4e7d7b8d303eaf9104fbd78c45143ae5f39c3280c3b3d71131a5` 完全一致所得（0～60,000,000 µs 区间内唯一命中，且与日志时间线自洽：22:48:35 复位后约 16.5 s 开始保存），属可复核的日志反验值而非实机读回的文本原文。

### 1.7 🛡️ 失败处理
- 已实测场景（真实硬件）：
  1. **唤醒后不说话 / 命令超时**（`evidence/P6/main-p6-voice-live2-20261229-1927.log`）：`IDLE → LISTENING` 后 8 s 内未识别到命令，控制器产生 `TIMEOUT`，`LISTENING → FEEDBACK error=ESP_ERR_TIMEOUT → IDLE`，系统未死机、无需重启，`mp_voice` 重新进入 `WAIT_WAKE`：
     ```
     [STATE] from=IDLE to=LISTENING session=1 source=wakenet
     [VOICE] multinet_timeout count=1 (controller LISTENING timeout closes window)
     [EVENT] type=TIMEOUT source=controller session=1
     [STATE] from=LISTENING to=FEEDBACK session=1 source=wakenet error=ESP_ERR_TIMEOUT
     [STATE] from=FEEDBACK to=IDLE session=0 source=none error=ESP_OK
     [VOICE] enabled=true flush=ESP_OK state=WAIT_WAKE wake_count=1 command_count=0
     ```
  2. **语音“取消”命令**（`evidence/P6/main-p6-voice-catdog-cancel-20261229-2022.log`）：session 3 在 LISTENING 收到 id=3 取消后进入 FEEDBACK（`ESP_ERR_NOT_FINISHED`）并回 IDLE，**紧接着** session 4 再次唤醒并完整执行拍照/录音/推理/存卡成功（`index=000008`），证明错误/取消后系统可继续听下一句命令。
  3. **忙时重复触发**（`evidence/P8/boundary-rapid-trigger.log`）：完整流程运行中连续注入 5 次触发，控制器以 `ESP_ERR_INVALID_STATE` 拒绝忙碌期间事件，不打断当前流程；当前流程仍保存 `index=000026` 并回到 IDLE。
- 尚未执行：物理拔出 SD 卡制造 SAVE 阶段硬件失败（需现场拔卡操作）；已有代码路径保证 `mount_if_mount_failed=false` 永不格式化、SAVE 挂载失败返回 `ESP_ERR_NOT_FOUND` 并走统一失败回退。该步骤列入现场补验清单。

---

## 2️⃣ 性能与资源（对应评分表 B）

### 2.1 ⏱️ 阶段耗时表（B1）

> 数据来源：语音触发为 `evidence/P6/main-p6-voice-dog2-20261229-2035.log`（真实语音 `Hi ESP` + `拍照`，识别狗）；按键路径为正式固件 `evidence/P8/final-formal-flow.log`（触发事件 `BUTTON`，与 GPIO0 回调走同一 `mp_controller_post_event` 路径，经串口测试键注入以消除人手抖动）。各列为 `[PERF] stage=… elapsed_us` 实测值。

| 触发方式 | 拍照 ms | 录音 ms | 推理 ms | 存卡 ms | 总时长 ms |
|---|---:|---:|---:|---:|---:|
| 语音触发（Hi ESP → 拍照） | 358.3 | 10627.1 | 3150.1 | 1569.2 | 15706.1 |
| 按键触发（GPIO0 同路径，正式固件） | 348.0 | 10650.9 | 3150.4 | 1694.4 | 15845.0 |

补充：
- 语音链路从唤醒到进入 LISTENING、再到识别出命令约 2.8 s，总端到端约 18.6 s；按键触发无倾听等待。
- 存卡 1.5～1.7 s 主要消耗在 115,200 + 320,044 字节写入、`fsync`、回读 SHA-256 和三次 `rename`。
- 拍照 348～358 ms 包含 240×240 抓帧稳定 + 115,200 字节串口 Base64 导出；摄像头有效抓帧约 70～83 ms。
- P7 十连压测平均：拍照 369.9 ms、录音 10643.9 ms、推理 3145.7 ms、存卡 1590.0 ms、阶段合计 15750.5 ms，波动很小。

### 2.2 🧠 内存快照表（B2）

> 来源：正式固件 `evidence/P8/final-formal-flow.log` 的 `[MEM]` 打点（单位：字节；`free` = 剩余总量，`largest` = 最大连续块）。

| 阶段 | 内部 free | 内部 largest | PSRAM free | PSRAM largest |
|---|---:|---:|---:|---:|
| 系统就绪（IDLE） | 107,615 | 31,744 | 201,052 | 108,544 |
| 拍照（CAPTURE） | 108,715 | 31,744 | 201,052 | 108,544 |
| 录音（RECORD） | 108,467 | 31,744 | 201,052 | 108,544 |
| 推理（INFER） | 108,467 | 31,744 | 201,052 | 108,544 |
| 存卡（SAVE） | 108,175 | 31,744 | 198,124 | 108,544 |
| 流程结束（IDLE） | 107,883 | 31,744 | 198,124 | 108,544 |

- 内存大头是谁？：**猫狗模型 + 语音前端**。8.39 MB PSRAM 中，启动到相机初始化后剩 7,897,968；加载猫狗模型后剩 3,523,652（模型 `total_psram=4,008,224`：参数拷贝 2,261,776 + 变量 1,705,984 + 其它）；初始化 WakeNet/MultiNet/AFE 后只剩 201,048（语音前端约 3.32 MB）。内部 RAM 也从 250,179 一路降到约 107,615，`mp_voice` 的 AFE/MultiNet 是主要消费者。
- 有没有“总量够但凑不出整块”的现象？：**有，且很明显**。IDLE 时内部 RAM 剩 107,615 字节，但最大连续块只有 31,744 字节（仅占 29.5%）；PSRAM 剩 201,052 字节，最大连续块 108,544 字节（约 54%）。这正是任务书所说的碎片化：总量看似够用，但需要 >108 KB 连续块时就会失败。存卡阶段 PSRAM free 从 201,052 降到 198,124（FATFS/SD 缓存占用约 2.9 KB），流程结束后不继续下降；正式固件因此避免在运行期做大块 PSRAM 分配，拍照缓冲区、模型和语音前端均按固定阶段顺序一次分配。

### 2.3 🗺️ Flash 报告（B3）

> 分区来自 `partitions.csv`；实际占用来自 `build/memory_pendant.bin`、`build/srmodels/srmodels.bin`、`components/mp_classifier/models/catdog_mobilenet_v2.espdl` 的实测字节数。

| 分区/区域 | 类型 | 偏移 | 容量（字节） | 实际占用（字节） | 余量（字节） |
|---|---|---:|---:|---:|---:|
| bootloader + 分区表 | 系统 | 0x000000 | 0x009000（36,864） | 20,944 + 3,072 = 24,016 | 12,848 |
| nvs | data/nvs | 0x009000 | 0x006000（24,576） | 保留；约 14.9 KB 非 0xFF（出厂/历史数据） | 约 9.7 KB |
| phy_init | data/phy | 0x00F000 | 0x001000（4,096） | 0（全 0xFF） | 4,096 |
| factory（固件） | app | 0x010000 | 0x2D6000（2,973,696） | 2,916,944（0x2C8250） | 56,752（1.9%，构建脚本报 2%） |
| model（语音模型） | data/spiffs | 0x2E6000 | 0x2D6000（2,973,696） | 2,972,489（`srmodels.bin`） | 1,207 |
| catdog（猫狗模型） | data/spiffs | 0x5BC000 | 0x244000（2,375,680） | 2,372,224 | 3,456 |

- 8MB Flash 总账本：容量 8,388,608 字节，分区已铺满至 0x800000。业务实际占用约 8.30 MB（app 2.92 MB + 语音模型 2.97 MB + 猫狗模型 2.37 MB + bootloader/分区表 0.024 MB + NVS 约 0.015 MB），剩余约 88 KB（约 1.05%）。其中 factory 只剩 56,752 字节，model 分区只剩 1,207 字节，catdog 分区剩 3,456 字节——最终方案能跑但几乎没有扩展余量；若再增加功能必须重新规划分区（例如把猫狗模型移到 SD 卡或增大 Flash）。
- 保护措施：烧录正式固件只写了 `0x0`、`0x8000`、`0x10000`、`0x2E6000`，未整片擦除，未写 `0x5BC000` catdog 分区；烧录前后核对板上 `0x5BC000` 区域前 2,372,224 字节与老师模型完全一致（SHA-256 `a6a75a1c…f24f`）。完整备份 `evidence/P7/flash-backup-full-pre-study.bin` 已核验：8,388,608 字节，SHA-256 `34c100508e39817207225a69a398b8a1de0feded257a7a89b07d3898683de40d`。

---

## 3️⃣ 稳定性评估（对应评分表 C）

### 3.1 🔥 压力测试记录表（C1）

> 数据来源：`evidence/P7/stress-10flows-20261229-2100.log` 与 `stress-10flows-20261229-2100.json`。触发方式为串口测试键 `t`（固件 `[TEST_TRIGGER] source=serial_test`，注入的事件类型与 GPIO0 按键相同：`BUTTON`，全流程真实执行）。共 10 次连续完整流程，未重启。

| 序号 | 触发方式 | 时刻（开始） | 成败 | 失败原因 |
|---:|---|---|---|---|
| 1 | 按键事件（测试键） | 15:59:32.354 | PASS | — |
| 2 | 按键事件（测试键） | 15:59:51.226 | PASS | — |
| 3 | 按键事件（测试键） | 16:00:10.147 | PASS | — |
| 4 | 按键事件（测试键） | 16:00:29.004 | PASS | — |
| 5 | 按键事件（测试键） | 16:00:47.910 | PASS | — |
| 6 | 按键事件（测试键） | 16:01:06.821 | PASS | — |
| 7 | 按键事件（测试键） | 16:01:25.945 | PASS | — |
| 8 | 按键事件（测试键） | 16:01:44.838 | PASS | — |
| 9 | 按键事件（测试键） | 16:02:03.756 | PASS | — |
| 10 | 按键事件（测试键） | 16:02:22.785 | PASS | — |

- 失败分析：10/10 全部 PASS，失败 0 次。全部输出 `label=cat`（置信度 0.9497～0.9809），每次 `record samples=160000`、`read_errors=0`、`save=ESP_OK`，保存编号从 `000010` 连续到 `000019`。最慢阶段：第 6 次录音 10,816 ms（比平均值 10,644 ms 多 172 ms，相对 10 s 目标偏差 816 ms，仍在 1% 量级），第 10 次拍照 441 ms（比平均 370 ms 多 71 ms）；均未触发超时且后续流程未受影响。内存尾值：内部 107,679 / 31,744，PSRAM 198,120 / 108,544，与开机头值基本持平。

### 3.2 ⏳ 长时运行（C2）

> 数据来源：`evidence/P8/soak-35min.log`（正式固件，2026-12-29 22:49:35 复位后连续运行至 23:24:34，采集时长 35 分钟，期间不重启）。

- 运行时长：**35 分 00 秒**（设备 `esp_timer` 从 0 到 2,099,192 ms，约 2,099 s）。日志中仅 1 条 `rst:` 启动记录、1 条 `[BOOT] p6_ready=1`，`Guru Meditation` / `panic` / `task_wdt` / `ERROR` 关键字出现 0 次；语音空闲监听 `[VOICE] wait frame=` 从 100 持续到 65,500，无中断。
- 首次内存快照（系统就绪，t≈3.2 s）：内部 free 107,615 / largest 31,744；PSRAM free 201,052 / largest 108,544。
- 结束内存快照（t≈34 分 58 秒，`wait frame=65500`）：内部 free 108,495 / largest 31,744；PSRAM free 201,052 / largest 108,544。
- 对比结论：从 1 min 进入稳态后，5/10/15/20/25/30/35 min 各采样点的四个数字完全一致（内部 108,495 / 31,744，PSRAM 201,052 / 108,544；仅首条 100 帧因日志任务栈瞬时差 220 字节）。**没有持续变少，无内存泄漏**；内部 RAM 的 largest 始终 31,744，说明碎片化水平稳定但未恶化。

### 3.3 🎭 边界场景（C3）

#### 场景一：唤醒后不说话（命令超时）
- 操作：说“嗨 ESP”唤醒，之后保持安静约 10 秒，不再说命令词。
- 系统表现：8 s 倾听超时后控制器自动走 `LISTENING → FEEDBACK (error=ESP_ERR_TIMEOUT) → IDLE`，`mp_voice` 恢复 `WAIT_WAKE` 并继续监听下一句唤醒词（日志见 1.7 第 1 条）。未死机、无需重启，行为可接受。

#### 场景二：快速连发命令（忙时重复触发）
- 操作：完整流程执行期间（拍照/录音阶段）以 300 ms 间隔连续发送 5 次触发键。
- 系统表现：第 1 次被受理并完整走完流程（保存 `index=000026`）；后续 3 次在日志中明确 `[EVENT] type=BUTTON … result=rejected` + `[TEST_TRIGGER] result=ESP_ERR_INVALID_STATE`，不打断当前流程、不产生并发写卡。5 次中另有 1 次因串口正在密集输出 `FRAME_CHUNK` 未在固件侧留下记录（`triggers_sent=5`，实际固件处理 4 次），系统最终稳定回到 IDLE。行为可接受。

#### 场景三：语音“取消”打断（附加）
- 操作：说出唤醒词后在 LISTENING 状态说“取消”。
- 系统表现：`LISTENING → FEEDBACK (ESP_ERR_NOT_FINISHED) → IDLE`；随后再次说“嗨 ESP + 拍照/记录”仍能完整保存记录（P6 `main-p6-voice-catdog-cancel` session 3 取消 → session 4 成功保存 `index=000008`）。行为可接受。

---

## 4️⃣ 🤔 开放思考：模型存放策略（不占分，认真写）

三种存储方式的实测数据（为保证可比性，Embed 与 SDCard 测于关闭语音前端的对照固件；分区模式使用正式固件，但模型本身的 `MODEL_MEM` 与 `init_us` 可直接比较）：

| 方案 | Flash 占用 | 模型加载后 PSRAM 可用 / 模型占用 | 模型加载耗时 `init_us` | 单次推理 `model_us` | 结论 |
|---|---:|---|---:|---:|---|
| 独立 Flash 分区（最终方案） | app 2.92 MB + catdog 2.37 MB + srmodels 2.97 MB，合计约 8.26 MB | 加载后 PSRAM free 3,523,652；`total_psram=4,008,224`，`param_copy=1` 仍拷贝参数 2,261,776 B | 456,837 µs（约 0.46 s） | 3,131,196 µs | 最快、最省 PSRAM、无 SD 依赖 |
| 嵌入固件（embed） | app 4.81 MB（含 2.37 MB 模型），加 srmodels 2.97 MB 约 7.80 MB；app 分区需 ≥5.25 MB | 加载后 PSRAM free 3,523,652；`total_psram=4,008,224`，`param_copy=1`，仍拷贝 2,261,776 B 到 PSRAM | 454,523 µs | 3,140,522 µs | 与分区几乎相同，但固件变大、升级要重编 app |
| SD 卡（SDCard seeded） | app 2.44 MB + 种子 catdog 2.37 MB（纯 SD 可去掉种子）+ srmodels 2.97 MB | 加载后 PSRAM free 3,423,044；`total_psram=4,108,832`，`fbs_psram=2,372,208`，`param_copy=0` | 2,092,603 µs（约 2.09 s） | 3,138,498 µs | 启动慢约 1.64 s，多占约 100 KB PSRAM，依赖卡 |

论证：Flash 角度，分区方案把 app 与两个模型分开，8 MB 已用到约 99%，app 只剩 56 KB、model 分区只剩 1.2 KB；embed 把模型塞进 app，app 镜像涨到 4.81 MB，剩余 tail 约 2.8 MB，看似灵活但升级任何模型都要重烧整个 app，且实测 `param_copy=1`——即使 16 字节对齐嵌入，esp-dl 仍把 2.26 MB 参数拷贝到 PSRAM，所谓“Flash 直读节省 PSRAM”并不成立。SD 卡方案 `param_copy=0` 是唯一真正避免参数拷贝的方案，但 flatbuffer 本体 `fbs_psram=2,372,208` 仍进 PSRAM，总 PSRAM 反而比前两者多约 100 KB；启动读卡 + 解析使 `init_us` 从 0.46 s 变成 2.09 s；且模型加载强依赖 SD 卡在启动时已插好，拔卡会直接失去推理能力。推理速度三者一致（约 3.13～3.14 s，差异在 0.3% 内），说明模型存放位置不影响算子执行性能。最终选择**独立 Flash 分区**：启动约 0.46 s、PSRAM 占用最低档、不依赖 SD 卡、模型可以单独烧写 `catdog` 分区更新，且 10 次压力测试 10/10 通过。代价是占掉 2.37 MB 专用 Flash，使 8 MB Flash 几乎用满（app 仅余 2%，model 分区仅余 1.2 KB），后续想加功能或换大模型必须重新分区或改用 SD 方案；另外分区模式下 `param_copy=1` 仍会拷贝参数到 PSRAM，不能宣称零拷贝。

---

## 5️⃣ 🐛 遇到的问题与解决（D4 讲解素材库）

| # | 现象 | 根因 | 修复 | 验证证据 |
|---:|---|---|---|---|
| 1 | 真实人声说“嗨 ESP”时灵时不灵，安静环境（约 -41 dBFS）下唤醒不稳定 | 板载 MEMS 麦克风电平偏低 + WakeNet 默认阈值偏高 | commit `edac32c`：仅在 AFE 前端加 +12 dB 饱和增益（`MP_VOICE_MIC_GAIN=4`），唤醒阈值设为 0.45，录音链路保持原始标定 | P6 日志 `wake_threshold=0.45 mic_gain=4`；修复后多次真实唤醒 `wake=ESP_OK`（volume -4.4～-21.0），三条命令均识别 |
| 2 | 10 秒录音最初出现 `read_error` / 局部读取超时，墙钟时长偏长、回放语速异常 | I2S 读取缓冲区与 DMA 20 ms 帧边界不对齐，一次 read 横跨两个 DMA buffer | commit `d5d58bf`：DMA 缓冲按 `320 samples × 32-bit` 整块对齐，整块读取不足即超时重试；单所有者独占 I2S + 暂存区按整块补货 | P4 两次独立录音：`samples=160000 bytes=320000 wall_us=9,901,301`，`read_errors=0`，偏差 0.99%，回放正常 |
| 3 | 日志成功但串口/屏幕看起来没反应：相机偶发取到旧帧、驱动丢失后一直超时 | 取流与抓拍并发，帧时间戳未校验；驱动异常后未重建 | commit `1c556ad`：相机单所有者串行化，比较 `requested_us` 与帧时间戳丢弃 stale frame，驱动丢失后自动 deinit/init 并记录 recovery_count | P2 Unity 3/3 通过：`repeated_capture=PASS`、`stop_start_capture=PASS device_reboot=false`、`real_driver_loss_recovery=PASS original_failure=ESP_ERR_TIMEOUT` |
| 4 | MultiNet7 启动后仍打印空调/灯具类自带词库，Kconfig 注入不生效 | MultiNet7 命令表必须在运行时用 `esp_mn_speech_commands` API 重建 | commit `31b33bd`：`esp_mn_commands_alloc/clear/add/update` 注册 `pai zhao/ji lu/qu xiao` 三条命令 | 启动日志 `command_inject id=1..3 result=ESP_OK`、`commands_update=ESP_OK active=3`，三条命令均真实命中 |
| 5 | GCC 14.2 在 `-Og` 下编译 SDK 的 `esp_lcd_panel_rgb.c` / `dspi_conv_f32_ansi.c` 报 IRA ICE | 编译器 14.2 对这两个 SDK 源文件在低优化等级下的已知内部错误；SDK 只读不能改源码 | 根 `CMakeLists.txt` 仅给这两个组件加 scoped `-O1` 编译选项，不改 SDK 文件 | P0/P2 构建日志编译通过，目标固件正常运行 |
| 6 | Embed 方案按 16 字节对齐嵌入模型，仍出现 `param_copy=1` | esp-dl FbsLoader 对 embedded model 仍执行参数拷入 PSRAM 的路径 | 不做无谓优化，改用实测数据选择分区方案；SD 方案验证 `param_copy=0` 作为对照 | `MODEL_MEM` 日志：embed `param_copy=1 parameter_copy_psram=2261776`；sdcard `param_copy=0 fbs_psram=2372208` |
