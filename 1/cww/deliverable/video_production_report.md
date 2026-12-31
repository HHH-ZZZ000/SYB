# Memory Pendant 程序化演示视频制作报告

- 项目：Memory Pendant（记忆吊坠）—— 语音触发的嵌入式多模态记忆系统
- 学生：胡楚宁 · 学号 2023400131 · 信息与通信学院 · 智能创造实验班
- 成片：`D:\SYB\1\cww\deliverable\video.mp4`
- 制作日期：2026-12-30
- 制作方式：**程序化技术演示片**（非现场实拍；用户未参与拍摄，未操作开发板）

---

## 1. 成片技术规格（实际检测值）

| 项目 | 实测值 | 检测方式 |
|---|---|---|
| 文件路径 | `D:\SYB\1\cww\deliverable\video.mp4` | — |
| 文件大小 | 35,129,235 字节（约 33.5 MiB） | 文件系统 |
| SHA-256 | `f0ea449f379552b065facb655063e363e4a33654815d1cec25f1b9e4e2ee97e2` | `sha256sum` |
| 容器 | MP4（`ftyp` → `moov` → `mdat`，已启用 faststart） | 原子序检查 |
| 视频编码 | H.264 High（`avc1`），yuv420p，BT.709，逐行 | ffmpeg 解析 |
| 分辨率 | 1920 × 1080 | ffmpeg 解析 + 抽帧 |
| 帧率 | 60 fps（60/1，tbr 60，15360 tbn） | ffmpeg 解析；总帧数 14,278 |
| 时长 | 00:03:57.97（237.97 s） | ffmpeg 解析 |
| 总码率 | 约 1,180 kb/s（视频 976 kb/s） | ffmpeg 解析 |
| 音频 | AAC-LC，48,000 Hz，立体声，约 193 kb/s | ffmpeg 解析 |
| 响度 | 整体 mean −30.2 dB，max −0.4 dB（峰值归一化 0.950） | ffmpeg `volumedetect` |
| 解码校验 | `ffmpeg -v error -i video.mp4 -f null -` 退出码 0、无错误输出；视频流 14,278 帧全解 | 全解码测试 |
| 元数据 | title `Memory Pendant - Project Demonstration`；artist `胡楚宁 (2023400131)` | ffmpeg 解析 |
| 语言 | 简体中文（旁白 + 字幕 + 画面主文案） | 抽帧核对 |

渲染耗时：20 进程并行分块（每块 180 帧，共 80 块），约 401 s 完成全部 14,278 帧光栅化并顺序经管道喂入 ffmpeg（共喂入 110.29 GiB BGRA 原始帧，喂帧阶段 397 s；ffmpeg libx264 编码进程自身 elapsed 185 s），纯 CPU 渲染、无 GPU 依赖。

---

## 2. 制作方法

### 2.1 工具链

| 环节 | 工具 / 版本 | 说明 |
|---|---|---|
| 画面光栅化 | Python 3.12.15 + `skia-python 144.1` | `Skia.Surface.MakeRasterN32Premul(1920,1080)`，每帧 `img.tobytes()` 输出 BGRA 8,294,400 B，经管道送入 ffmpeg |
| 旁白合成 | `edge-tts 7.4.3` | 音色 `zh-CN-YunxiNeural`，语速 `+12%`；31 段文本全部按章节目录 `script_data.py` 的 `SEGMENTS` 生成 |
| 音频合成 | `NumPy 2.6.0` | 配乐 + 音效 + 混音全部本地程序化合成，无第三方素材 |
| 编解码 | `imageio-ffmpeg 0.8.2` 自带 ffmpeg 9.0.2 | `libx264`（High@4.2，`-preset medium -crf 18 -g 120 -bf 2 -pix_fmt yuv420p -movflags +faststart`，BT.709）+ `aac`（192k，48 kHz） |
| 图片辅助 | `Pillow 13.0.0` | 仅用于生成检查用对比图，不参与成片渲染 |
| 字体 | Windows 系统字体（只读引用） | `msyh.ttc` / `msyhbd.ttc` / `bahnschrift.ttf` / `consola.ttf` / `consolab.ttf` / `Deng.ttf`；中文用微软雅黑，数字/等宽用 Bahnschrift/Consolas，混合字符串逐字回退到雅黑避免方框缺字 |

### 2.2 视觉设计系统（`src/theme.py`）

- 画布 1920×1080、60 FPS。背景为预渲染一次并复用的深色科技底：`#040814 → #071426 → #03070F` 纵向渐变 + 16:9 网格线 + 深蓝/青蓝径向光晕（`GradientShader.MakeRadial`），每帧只做一次全屏 blit（0.54 ms）。
- 调色板：深蓝 `#0A152A`/`#10223F` 卡片底色；青蓝主色 `#3DDCFF`；暖金强调 `#FFB54A`；绿色成功 `#38E5A4`；紫 `#9B7BFF`；文字 `#EAF4FF` / `#9DB4CC` / `#6F86A0`。
- 组件：玻璃卡片（纵向双色渐变 + 顶部 0.8 px 高光线 + 描边 + 可选强调色描边）、药丸标签、章节序号徽标、左下角诚实声明徽标、顶部常驻品牌/章节号/章名/进度线、底部字幕条。
- 禁止项控制：不使用 PPT 翻页；不使用大面积发光粒子；每章只保留 1～2 个主动画（环形状态机、流水线推进、波形/柱状图生长），静态信息用一次性淡入呈现；字幕统一底部居中，避免与画面主体重叠。

### 2.3 音轨设计（`src/audio.py`）

- 旁白：每段 TTS 先解码为 48 kHz 单声道浮点，按能量包络剪掉首尾静音（保留 40 ms 余量），峰值归一化到 0.92；时间线 `LEAD=1.15 s`、段间 `GAP=0.38 s`、章尾 `TAIL=0.65 s`，由 `timeline.py` 写成 `audio/timing.json` 与统一时间线。
- 配乐：4 个 10 s 和弦段循环（Am9 → Fmaj7 → Cmaj9 → G6），每和弦 3 个谐波 × 双 detune 叠加成柔和 pad，加低音正弦、稀疏拨音与高频微光噪声；FFT 低通做阻尼；整体归一化到约 −27 dBFS RMS。
- 音效：`whoosh`（章节转场，带通噪声扫频）、`tick`（列表项/数据卡片出现，1.8 kHz 短脉冲）、`bloom`（结论/结果出现，上行三音）；按画面事件时间插入。
- 旁白 ducking：用旁白幅度包络（140 ms 滑动平均）生成增益曲线，说话时音乐/音效压低约 62%（−8.4 dB），停顿自动回升；全片首尾 1.6 s / 2.2 s 平滑淡入淡出；`tanh` 软限幅后峰值归一到 0.95。最终 `audio/mix.wav`：48 kHz 立体声 16-bit，237.97 s，45,690,284 B，peak 0.950，RMS −30.2 dBFS；逐秒 RMS 范围 −37.8 ～ −21.6 dBFS，无静音空洞（无低于 −45 dBFS 的秒）。31 段旁白合计 213.41 s。

### 2.4 工程结构（可复现）

```text
D:\SYB\1\cww\deliverable\video_source\
├── README.md                 # 复现步骤、依赖、资产来源、目录说明
├── assets\
│   ├── frames\               # 来自 evidence 的真实采集帧副本（cat / dog / face / P2）
│   └── audio\record_run2.wav # 来自 evidence/P4 的真实 10 s 录音副本
├── audio\                    # 生成的旁白 mp3/wav、timing.json、mix.wav
├── preview\                  # 抽帧预览（不参与成片，不入 ZIP）
├── src\
│   ├── script_data.py        # 学生信息、章节/旁白/字幕脚本、经核实的真值表
│   ├── make_tts.py           # edge-tts 生成 31 段旁白 → wav + timing.json
│   ├── timeline.py           # 按实测旁白时长排布 9 章时间线（TOTAL=237.97 s）
│   ├── audio.py              # 程序化配乐 + 音效 + 旁白混音 → mix.wav
│   ├── theme.py              # 设计系统：绘制原语、字体回退、背景生成
│   ├── scenes_a.py           # 01 项目介绍 / 02 硬件架构 / 03 启动与状态机
│   ├── scenes_b.py           # 04 语音交互 / 05 视觉 AI 推理
│   ├── scenes_c.py           # 06 十秒录音与存储 / 07 模型存储对比 / 08 性能稳定性 / 09 总结
│   └── render.py             # 渲染器：字幕、进度、并行分块、ffmpeg 编码
└── .venv\                    # 视频工程独立虚拟环境（不入 ZIP）
```

复现命令（在 `D:\SYB\1\cww\deliverable\video_source` 下）：

```text
.venv\Scripts\python.exe src\make_tts.py     # 生成 31 段旁白与 timing.json（需联网访问 edge-tts）
.venv\Scripts\python.exe src\audio.py        # 合成 mix.wav（约 36 s）
.venv\Scripts\python.exe src\render.py --preview 3,30,70,135,212   # 抽帧检查
.venv\Scripts\python.exe src\render.py --workers 20 --crf 18 --preset medium   # 全片渲染（约 6.7 分钟）
```

`render.py` 默认输出 `D:\SYB\1\cww\deliverable\video.mp4`；`--start/--end` 可分段渲染，`--keep-tmp` 保留分块 BGRA 临时文件，`--tmp` 指定临时目录。渲染完成后 `render_tmp/` 已清空并删除；`preview/` 为检查用 PNG，保留在 `video_source` 内但不进入最终 ZIP。

---

## 3. 分镜与时间线（实测时间，来自 `timeline.py`）

| 章 | 时间范围 | 时长 | 画面与动画 | 旁白/字幕要点 |
|---|---|---|---|---|
| 01 项目介绍 | 0.00 – 17.84 s | 17.84 s | Memory Pendant 大标题 + 记忆吊坠三维海报（挂绳/胶囊机身/镜头虹膜/麦克风孔阵/状态 LED）+ WAKE / VISION / AUDIO / STORAGE 浮动标签 + 三个定位药丸 + 学生信息 | 胡楚宁 · 信息与通信学院 · 学号 2023400131；产品定位“会听、会看、会记忆”；“嗨 ESP”唤醒后十秒封存记忆 |
| 02 硬件架构 | 17.84 – 47.89 s | 30.05 s | 等轴测 ESP32-S3 芯片（顶视图层叠 die）+ PCB 平面 + 五个外设节点（OV2640 / LCD / I2S 麦克风 / microSD / GPIO0）+ 8 MB Flash 与 8 MB PSRAM 卡片 + 连接线与流动脉冲 | 240 MHz 双核、8 MB Flash、8 MB PSRAM；OV2640 240×240 RGB565；LCD 状态；I2S 麦克风；SDMMC 存卡；GPIO0 备用；串行协作不抢占 |
| 03 启动与状态机 | 47.89 – 73.82 s | 25.93 s | 左侧 8 行启动字段逐项打勾（display/camera_task/camera_ready/recorder/storage/classifier/voice/button，全部 ESP_OK）+ “11/11 · 耗时 3.18 s”；右侧 8 状态环形状态机（IDLE→LISTENING→COMMAND→CAPTURE→RECORD→INFER→SAVE→FEEDBACK→IDLE）逐节点点亮 + 中心 STATE 面板 + 金色“超时/取消/错误 → FEEDBACK → IDLE”药丸 | 3.2 s 完成 8 子系统；单控制器状态机串行调度；每步有超时/失败回退 |
| 04 语音交互 | 73.82 – 105.27 s | 31.44 s | 左 WakeNet9 卡：`wn9_hiesp`、「嗨 ESP」、声波条动画、`WAIT_WAKE · 持续监听` → `wake=ESP_OK · 进入 LISTENING`、`volume ≈ -47 dBFS（空闲遥测）`；左卡下方两行证据注：`标记格式：[WAKE] / [COMMAND] DETECTED 已加入源码并编入正式固件（commit ee95098）`、`现有实机日志样本：[VOICE] wake=ESP_OK / [VOICE] command=ESP_OK（指定标记格式暂无实机日志样本）`；右 MultiNet7 卡：`mn7_cn`、倾听窗口 8000 ms、运行时注入 alloc→clear→add ×3→update、三条命令（拍照 pai zhao / 记录 ji lu / 取消 qu xiao，轮询高亮）、底部真实日志字段 `[VOICE] commands_update=ESP_OK active=3` 与 `[VOICE] command=ESP_OK id=1 text=拍照`（取自已验收实机日志，如 P6 dog2 第 202 行）；底部带 A：语音 + GPIO0 → mp_controller → CAPTURE→RECORD→INFER→SAVE；底部带 B（约 97 s 起替换）：commit `edac32c` 前端 +12 dB（MIC_GAIN=4）+ 阈值 0.45、底噪约 −41～−47 dBFS、修复前后条、真实唤醒 volume −19.0 | 两级模型接力与区别（唤醒负责叫醒、命令负责做什么）；三条运行时注入命令；GPIO0 与语音走同一业务路径；增益修复 |
| 05 视觉 AI 推理 | 105.27 – 139.50 s | 34.23 s | 左：真实采集帧视口（猫帧，t≈125 s 起换狗帧，OV2640 扫描线 + 取景角标）+ `240×240 RGB565 / 115,200 B / 240×240×2 B`；右上：推理流水线 OV2640→预处理→ESP-DL MobileNetV2(int8)→Softmax；中：模型卡 `catdog_mobilenet_v2.espdl`、2,372,224 B、SHA-256 与课程一致、加载 456.8 ms / 推理 3,131.2 ms、`init_us 456,837 · model_us 3,131,196`、预处理 15.3 ms / 后处理 0.6 ms / 端到端 3.147 s；右下：真实推理输出 cat 0.946597（memory_000025）/ dog 0.899121（P6 dog2）→ 10 次压测置信度柱状图 0.9497–0.9809、10/10 PASS；底部模型存储对照条（Flash 分区 2.92 MB app · 0.46 s 加载 / Embed 4.81 MB app · param_copy=1 / SD Card 2.09 s 加载 · +100 KB PSRAM；右上“三者推理速度一致：约 3.13 s / 次”） | RGB565 115,200 B；预处理与推理；模型 2.37 MB 驻 Flash 分区；猫/狗真实置信度；十次压测一致 |
| 06 十秒录音与数据存储 | 139.50 – 173.57 s | 34.07 s | 左：WAV 结构卡（16 kHz·16-bit·单声道·10.0 s），用 `evidence/P4/record_run2.wav` 计算的 200 柱真实波形按录音进度揭示 + 44 B 头 + 320,000 B PCM = 320,044 B + `160,000 samples`；右上：`memory_000025.txt` 元数据（真实字段：record_index 000025、session_id 1、label/confidence cat/0.946597、infer_elapsed_us 3,147,160、record_samples 160000、wav_bytes 320044、rgb565_bytes 115200、capture_sha256 1aefb5e7…2f65ac51）；中：三件套文件卡（.rgb565 115,200 B / .wav 320,044 B / .txt 975 B）位于 `/sdcard/memory_pendant/`；底部原子写入协议 5 步（.tmp → fflush+fsync → SHA-256 回读校验 → rename 发布 → 失败回滚）+ “未格式化 · 未覆盖 · 编号自动取最大值 + 1” | 16k/16bit/mono 十秒；实测墙钟 9.90 s（偏差 0.99%）；三件套；原子写入四步；编号自动递增 000025 |
| 07 模型存储方案对比 | 173.57 – 208.88 s | 35.31 s | 三列对比卡（Flash 分区 / Embed 固件内嵌 / SD Card 读取）：加载 init 0.46 / 0.46 / 2.09 s 大字，Flash app 2.92 / 4.81 / 2.44 MB，模型 PSRAM 4.01 / 4.01 / 4.11 MB（进度条），param_copy 1 / 1 / 0，推理 3.13 / 3.14 / 3.14 s，实测结果 cat 0.9466（Flash 分区）/ cat 0.9196（Embed）/ cat 0.9099 / 0.8933 / 0.9149 / 0.8808（SD 卡 4 次实测，长行自动降 14 px 并在下方加注“4 次实测：首次 / 重启 / 2 流程压测”），固件 app 2.92 / 4.81 / 2.44 MB；按旁白依次聚焦三列；金色结论药丸“结论：独立 Flash 分区（已采用）”；底部三列要点（Embed 不是零拷贝：flatbuffer 在 Flash RODATA，esp-dl 仍 param_copy=1 拷贝 2.26 MB 到 PSRAM / SD 卡最省 Flash 但最慢：加载 2.09 s（多 1.64 s），PSRAM 多占 100 KB；4 次实测 cat 0.8808–0.9149 / 推理速度三者一致：3.131 / 3.141 / 3.138 s，差异 < 0.3%）；右下“代价：8 MB Flash 已用约 99%，扩展余量极小” | 三方案实测；Flash 分区加载 0.46 s、4.01 MB PSRAM；Embed app 4.81 MB、param_copy=1；SD 卡加载 2.09 s、多占 100 KB PSRAM；三者推理一致；结论与代价 |
| 08 性能与稳定性 | 208.88 – 229.71 s | 20.83 s | 左：连续 10 次完整流程 10/10 PASS、失败 0 次·未重启、10 个带置信度数值的 mini 柱 tile（0.950/0.977/0.972/0.981/0.978/0.980/0.972/0.978/0.978/0.971）、保存编号 000010→000019、推理标签 cat×10、置信度区间 0.9497–0.9809、最慢录音 10,816 ms、阶段耗时条（拍照 0.37 s / 录音 10.64 s / 推理 3.15 s / 存卡 1.59 s，总时长 15.75 s）；右上：35 分钟长稳 35:00、单次启动·0 panic·0 WDT、四系列恒直线图（内部 free 108,495 / largest 31,744 / PSRAM free 201,052 / largest 108,544）+ 头/尾快照文本；右下：三类边界场景（命令超时 8 s → TIMEOUT → FEEDBACK → IDLE；语音取消 → ESP_ERR_NOT_FINISHED 下一句可继续；忙时连发 5 次触发拒绝 3 次 INVALID_STATE 当前流程完成）；右下脚注列出证据文件路径 | 10/10 PASS 零失败；35 分钟单次启动零错误内存恒定；三类边界全部安全回 IDLE；完整流程约 15.7 s |
| 09 项目总结 | 229.71 – 237.97 s | 8.26 s | 吊坠海报 + 三圈虚线环 + “从一句话，到一段可回看的记忆” + 产品全称 + 姓名/学院/班级 + 学号/ESP32-S3-EYE/ESP-IDF v5.4.4 + 诚实声明脚注；末 1 s 平滑淡黑 | 总结与价值；学生信息 |

章节转场：每章前 2.0 s（intro/outro 除外）为章节字卡（大号章节数字底纹、金色 `CHAPTER 0X`、中文大标题、英文副标题、细分隔线、一句副题），随后内容区以淡入 + 上滑 36～40 px 进场；顶部品牌/章节号/章名/进度线在字卡期间隐藏，内容出现后恢复；片头 0.55 s 黑场淡入、片尾 1.05 s 淡出。

字幕：按旁白段显示，宽 1520 px 内 34 px、超出降 30 px、仍超出则按中点/分隔符拆两行；深色半透明圆角底 + 细描边 + 左侧金条 + 阴影，位于 y≈896–960（两行时上移到 896），不遮挡主体卡片内容。

---

## 4. 真实性：逐项数据来源

所有出现在画面中的数字与日志字段均取自工程内真实文件，未编造、未改数。对应关系如下（路径均相对 `D:\SYB\1\cww`）：

| 画面内容 | 数值 / 字段 | 来源文件 |
|---|---|---|
| 学生信息 | 胡楚宁 / 2023400131 / 信息与通信学院 / 智能创造实验班 | 本次任务书；`deliverable/report.md` 顶部 |
| 启动 8 字段全部 ESP_OK、`p6_ready=1` | display/camera_task/camera_ready/recorder/storage/classifier/voice/button、`p6_ready=1` | `evidence/P8/final-boot.log` 第 192 行 `[BOOT]` |
| `evidence/P8/final-boot.log · p6_ready=1` 副标 | 同上 | 同上 |
| 启动耗时 3.18 s | 由 `final-boot.log` 中 `[BOOT]` 时间戳与复位/上电时间差取整（日志时间 22:48:12.4 → 22:48:14.2 与启动字段序列），与 `report.md` “约 3.2 s”一致 | `evidence/P8/final-boot.log`；`deliverable/report.md` |
| 状态机 8 状态与回退路径 | IDLE→LISTENING→COMMAND→CAPTURE→RECORD→INFER→SAVE→FEEDBACK→IDLE；超时/取消/错误 → FEEDBACK → IDLE | `memory_pendant/components/mp_controller/mp_controller.c`、`state_machine_table.inc`；`deliverable/P0-P8验收表.md` P1 |
| `wn9_hiesp`、`mn7_cn`、倾听窗口 8000 ms、3 条命令 | `wake_word=Hi ESP`、`model=mn7_cn duration_ms=8000 commands=3 (pai zhao/ji lu/qu xiao)`、`command_inject id=1/2/3 ... result=ESP_OK` | `evidence/P8/final-boot.log` 第 166–185 行 |
| `[VOICE] commands_update=ESP_OK active=3` | 原文一致 | `evidence/P8/final-boot.log` 第 170 行 |
| `[VOICE] wake=ESP_OK · 进入 LISTENING` / `[VOICE] command=ESP_OK id=1 text=拍照` | 实机日志原文（如 `[VOICE] wake=ESP_OK word_index=1 model_index=1 wake_count=1 volume=-14.8 state=LISTENING`、`[VOICE] command=ESP_OK id=1 text=拍照 pinyin=" pai zhao" wake_count=1 command_count=1`）。`[WAKE] DETECTED` / `[COMMAND] DETECTED` 标记由 commit `ee95098` 引入源码并编入正式固件二进制，但现有实机日志无该指定格式样本，画面以两行证据注如实说明 | `evidence/P6/main-p6-voice-catdog-cancel-20261229-2022.log` 第 360/368 行；`evidence/P6/main-p6-voice-dog2-20261229-2035.log` 第 195/202 行；`memory_pendant/components/mp_voice/mp_voice.c`；`report.md` 1.1/1.2 |
| 运行时注入四步 alloc→clear→add ×3→update | `esp_mn_commands_alloc` → `clear` → `add` → `update` | `deliverable/report.md` 1.2；`memory_pendant/components/mp_voice/mp_voice.c` |
| 空闲 volume ≈ −47 dBFS | `soak-35min.log` 中 `[VOICE] wait ... volume=-46.0 ~ -48.1`；修复前 live 测试约 −41 dBFS | `evidence/P8/soak-35min.log`；`deliverable/report.md` §5 / `Git提交记录.md` |
| commit `edac32c`、+12 dB、MIC_GAIN=4、阈值 0.45、真实唤醒 volume −19.0 | `fix(voice): boost front-end gain and lower wake threshold after live test`；`wake=ESP_OK ... volume=-19.0` | `Git提交记录.md`；`evidence/P6/main-p6-voice-dog2-20261229-2035.log` 第 195 行；`deliverable/report.md` 1.1 日志块 |
| 240 MHz 双核、8 MB Flash、8 MB PSRAM、SPIRAM OCT | `CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ=240`、`CONFIG_ESPTOOLPY_FLASHSIZE_8MB`、`CONFIG_SPIRAM_MODE_OCT=y` | `memory_pendant/sdkconfig.defaults`；`deliverable/report.md` §2 |
| OV2640 240×240 RGB565 115,200 B | `bytes=115200`、`width=240 height=240 format=RGB565` | `evidence/P8/final-formal-flow.log` 第 191 行；`report.md` |
| microSD SDMMC 1-bit、FATFS | `SDMMC 1-bit`、`sdmmc_host` | `memory_pendant/components/mp_storage/mp_storage.c`；`report.md` |
| 模型 2,372,224 B、SHA-256 a6a75a…4f24f、init_us 456,837、model_us 3,131,196、preprocess 15,346、postprocess 561、elapsed 3,147,160 | `[INFER] init=ESP_OK model=catdog_mobilenet_v2.espdl bytes=2372224 sha256=a6a75a... init_us=456837`；`memory_000025.txt` / `final-formal-flow.log` | `evidence/P8/final-boot.log` 第 152 行；`evidence/P8/final-formal-flow.log`；`deliverable/模型存储方案对比报告.md` |
| cat 0.946597、dog 0.899121 | `memory_000025` 的 `label=cat confidence=0.946597`；P6 dog2 `dog 0.899121` | `evidence/P8/final-formal-flow.log` / `final-formal-flow.json`；`evidence/P6/main-p6-voice-dog2-20261229-2035.log` |
| 10 次置信度 0.9497–0.9809、10/10 PASS、记录 000010–000019、最慢录音 10,816 ms、阶段均值 369.9 / 10,643.9 / 3,145.7 / 1,590.0 / 15,750.5 ms | `stress-10flows-20261229-2100.json` 中 10 条记录（`confidence` 列表、`record_index`、`PASS`）、`report.md` §3 | `evidence/P7/stress-10flows-20261229-2100.json/.log`；`deliverable/report.md` §3 |
| 录音 16 kHz / 16-bit / 单声道 / 10.0 s / 160,000 samples / 320,044 B、墙钟 9.90 s（偏差 0.99%）、read_errors=0 | `record_run2.wav` 属性；`record_wall_us=9,900,948`（正式）、`wall_us=9,901,301`（P4 `record_run2.json`） | `evidence/P4/record_run2.wav/.json`；`evidence/P8/final-formal-flow.log` |
| 三件套 115,200 B / 320,044 B / 975 B、`memory_000025`、capture_sha256 `1aefb5e7…2f65ac51` | `[SD] write=ESP_OK path=/sdcard/memory_pendant/memory_000025.rgb565 bytes=115200 sha256=1aefb5e7...f2f65ac51`；元数据 8 行字段 | `evidence/P8/final-formal-flow.log` 第 191/1726 行；`evidence/P8/final-formal-flow.json` |
| 三方案数字（app 2.92/4.81/2.44 MB、PSRAM 4.008/4.008/4.109 MB（4,008,224 / 4,008,224 / 4,108,832 B）、加载 0.46/0.46/2.09 s（456,837 / 454,523 / 2,092,603 µs，显示四舍五入到 0.46/0.46/2.09）、param_copy 1/1/0、推理 3.13/3.14/3.14 s、结果 Flash 分区 cat 0.9466（正式固件 `0.946597`）/ Embed cat 0.9196（`0.919642`）/ SD 卡 cat 0.9099 / 0.8933 / 0.9149 / 0.8808（`0.909907` 首次、`0.893309` 重启、`0.914901` 与 `0.880797` 2 流程压测）） | `[MODEL_MEM] param_copy=... total_psram=...`；`[INFER] init_us=...`；`[INFER] ... label=cat confidence=...` | `deliverable/模型存储方案对比报告.md` 表 1；`deliverable/report.md` 1.5；`evidence/P8/final-formal-flow.log`（0.946597）；`evidence/P7/study-embed-boot-1flow-20261229-1911.log` 第 128/1682 行；`evidence/P7/study-sdcard-seeded-boot-1flow-20261229-1916.log` 第 130/1684 行；`evidence/P7/study-sdcard-seeded-reboot-1flow-20261229-1917.log` 第 1684 行；`evidence/P7/study-sdcard-boot-2flow-stress-20261229-1923.log` 第 127/1684/3253 行 |
| 8 MB Flash 已用约 99%（factory 余 56,752 B、model 余 1,207 B、catdog 余 3,456 B） | 分区表与 `report.md` §4 / 对比报告 | `memory_pendant/partitions.csv`；`deliverable/模型存储方案对比报告.md` |
| 35 分钟长稳 35:00、单次启动、0 panic、0 WDT、内存恒值 108,495 / 31,744 / 201,052 / 108,544、头值 107,615 | `soak-35min.log`：654 条 `int_free=108495 ...`、1 条 `int_free=108715`、仅 1 条 `rst`、0 panic、0 task_wdt；`[MEM] stage=IDLE ... internal_free=107615` | `evidence/P8/soak-35min.log` 第 169/174–828 行；`deliverable/report.md` §3 / `P0-P8验收表.md` |
| 边界场景：超时 8 s → TIMEOUT → FEEDBACK → IDLE；取消 → `ESP_ERR_NOT_FINISHED` 下一句继续；忙时 5 次触发拒绝 3 次 `INVALID_STATE` 仍保存 000026 | `boundary-rapid-trigger.log`、P6 cancel 日志、`report.md` 1.7 | `evidence/P8/boundary-rapid-trigger.log`；`evidence/P6/main-p6-voice-catdog-cancel-20261229-2022.log`；`deliverable/report.md` §1.7 |
| 真实采集帧（猫/狗/人脸） | `evidence/P6/frames/cap1/capture_000001.png`（猫）、`.../dog/capture_000001.png`（狗）、`.../cap3/capture_000003.png`（人脸，备用未入片） | `video_source/assets/frames/` 为逐字节副本（SHA-256 一致） |
| WAV 波形 200 柱 | 由 `evidence/P4/record_run2.wav` 解码后按 10 ms 窗取每桶峰值归一化 | `video_source/assets/audio/record_run2.wav`（与 evidence 哈希一致） |

> 注：SD 卡方案 `init_us` 取首次启动日志的 2,092,603 µs（2.09 s，与 `report.md` 第 239 行一致）；重启复测为 2,099,876 µs（2.10 s），2 流程压测为 2,083,043 µs。画面与旁白统一采用 2.09 s。
>
> 注：`init_us=456,837` 与 `model_us=3,131,196` 取自 `final-boot.log` 第 152 行模型初始化字段与 `模型存储方案对比报告.md` 中同一正式固件的单次推理记录；另一处启动日志中 `init_us=456,961`（±124 µs）为同型号重复启动波动，画面采用正式启动文件中的 456,837。压测平均阶段耗时与 `report.md` §3 表一致（取一位小数显示为 0.37 / 10.64 / 3.15 / 1.59 s，总 15.75 s）。

---

## 5. 真实性标注清单（画面内可见）

| 位置 | 标注文字 |
|---|---|
| 左下角常驻 | 程序化技术演示 · 数据源自真实实测日志 |
| 02 硬件架构 右上 | 三维结构原理示意；右下角“硬件引脚以工程源码为准 · 视觉为架构原理示意” |
| 03 启动与状态机 右上 | 流程可视化 |
| 04 语音交互 右上 | 声波与模型流为原理示意；WakeNet 卡内 | 原理示意 |
| 04 语音交互 左卡下方 | 两行证据注：`标记格式：[WAKE] / [COMMAND] DETECTED 已加入源码并编入正式固件（commit ee95098）` / `现有实机日志样本：[VOICE] wake=ESP_OK / [VOICE] command=ESP_OK（指定标记格式暂无实机日志样本）` | 证据边界说明（代码/二进制含标记，实机日志为 VOICE 字段） |
| 05 视觉 AI 推理 右上 | 流程与图表为原理可视化；结果卡内 | 非实时回放（真实推理输出时）/ 实测数据（10 次置信度图时） |
| 06 存储 右上 | WAV 波形图来自真实录音；元数据卡内 | 真实日志字段 |
| 07 模型对比 右上 | 柱状图为真实实测值 |
| 08 稳定性 右上 | 图表为实测数据可视化 |
| 09 片尾脚注 | 本片为程序化技术演示，数据来自真实工程日志与实测报告；动画为原理可视化，不代表实机录像 |

另：05 章左视口标注“真实采集帧”并配真实相机原图；10 次压测图表、WAV 波形与三方案对比条直接由真实 JSON/WAV/日志数值驱动，不是示意曲线。

---

## 6. 与老师现场拍摄要求的差异说明（必须披露）

`esi-mvp-code/exam/assignment/04-提交与视频指南.md` 第四节（D3 + D4 共 35 分）对 `video.mp4` 的要求是**真人现场拍摄**：

1. 两两一组互拍、角色互换；
2. 每段片头口述“我是 XX 学院 XX 级的 XXX，学号 XXXXX，这是 Memory Pendant 期末任务的 XX 环节”；
3. 一段视频包含功能演示 ≤1 分钟 + 技术讲解 ≤3 分钟，总长 ≤4 分钟；
4. 镜头同时看到板子/操作者 + 屏幕（串口日志或 LCD）；
5. **一条过，不剪辑**，口误、设备不灵都保留；
6. 技术讲解讲一个真实遇到的问题（现象 → 定位 → 修复验证），并接受同伴 1～2 个追问。

本次任务书明确要求“用户不参与视频拍摄，不需要用户提供现场操作录像，由执行方自主完成程序化视频制作”，因此 `deliverable/video.mp4` 是按任务书制作的**程序化技术演示片**，与上述现场拍摄要求在以下方面存在实质差异，**不得声称动画等同于实机录像**：

| 维度 | 课程指南现场拍摄要求 | 本片实际做法 | 是否满足 |
|---|---|---|---|
| 拍摄主体 | 真人出镜、同伴互拍 | 无真人出镜；旁白为 edge-tts 合成语音（`zh-CN-YunxiNeural`） | ✗ 形式不同 |
| 片头口述 | 口述学院/级/姓名/学号/环节 | 片头字幕 + 旁白：“胡楚宁 · 信息与通信学院 · 学号 2023400131”；未含“20XX 级”“XX 环节”口述 | 部分（信息在，非口述格式） |
| 画面来源 | 镜头实拍板子、操作者、串口/LCD 屏幕 | 真实采集帧（OV2640 原图）+ 真实日志字段文字 + 矢量动画；无任何实机操作录像 | ✗ 非实机录像 |
| 一条过 | 不剪辑，保留真实翻车 | 全片程序化渲染，无“一条过”概念 | ✗ 形式不同 |
| 结构 | 演示 ≤1 min + 讲解 ≤3 min | 九章技术演示（3:58.0），第 4 章底部含 `edac32c` 修复的现象/修复前后对比，但非独立“讲解”段 | 部分 |
| 追问 | 同伴现场追问 1～2 问 | 无 | ✗ |
| 产物展示 | 现场拔卡展示三件套或口述检查过程 | 第 6 章展示 `memory_000025` 三件套真实字节数与元数据字段 | 部分（无实物操作） |
| 时长 | ≤4 分钟 | 3 分 57.97 秒 | ✓ |
| 片头含姓名学号 | 必须 | 片头字幕 + 旁白 + 片尾均有 | ✓ |
| 数据真实 | 实测、可对照日志 | 全部数字来自 evidence 与 report，逐项可复核（见第 4 节） | ✓（内容真实） |
| 动画标注 | — | 所有示意动画有“原理示意/流程可视化/非实时回放”标注，片尾声明不等于实机录像 | ✓（诚实标注） |

结论：本片在“内容真实、信息完整、标注诚实、时长合规”上满足本次任务书要求，但**不能替代**课程指南 D3/D4 的现场互拍一条过录像。若任课老师坚持现场拍摄要求，需要用户（与同伴）按 `deliverable/视频拍摄脚本.md` 第 0～3 节补拍并替换 `video.mp4`；本片可作为补充材料或备份保留。

---

## 7. 渲染与质检记录

### 7.1 渲染前检查（抽帧预览）

- 抽帧位置覆盖 9 章 + 章头字卡 + 场景切换点共 50 余帧（`preview/preview_*.png`），逐张人工检查：中文字形、数字/等宽字体混排、卡片间距、字幕条是否遮挡画面底部、动效切换是否叠影。
- 发现并修复的问题：
  1. `theme.text()` 在 `num`/`mono` 字体下遇中文出现方框 → 增加 `_is_cjk / _mixed_metrics / _draw_mixed` 逐字回退到 `msyhbd/msyh`；并补回被误删的 `tracked_text()`。
  2. 02 章 GPIO0 节点与内存卡、底部说明互相遮挡，等轴测芯片文字压到菱形边 → 重排节点坐标、扩展 die 尺寸并将文字上移居中。
  3. 03 章状态环过大导致底部状态序列与金色药丸被字幕遮挡 → 状态环缩到 R=242、序列上移到 y=840、药丸改为 (1090, 850, 440, 36)。
  4. 04 章底带 A 与底带 B 在切换时重叠出现半透明残影 → 给底带 A 增加 `out_ba` 淡出因子，底带 B 淡入时底带 A 已淡出。
  5. 05 章流程节点“预处理”等中文在等宽字体下缺字、三处面板文字过密 → 改用 CJK 字体并重写布局（视口 430 宽、流水线四段 250 宽、模型/结果/压测面板分列）。
  6. 06 章 `capture_sha256` 截断显示值错误（`…f2ac51`）→ 按真实哈希改为 `1aefb5e7…2f65ac51`。
  7. 07 章三列卡片说明换行溢出、结论药丸压住标题 → 重写三列对比卡（548×488）与底部要点条。
  8. 08 章左侧四项统计与阶段耗时标题重叠、右侧长稳图四条系列标签互压且与快照文字重叠 → 统计行距加大到 66 px、耗时条下移并添一行分项小字、长稳图改为 4 行等距标签 + 右侧折线（y 轴留白 182 px），快照文字下移。
  9. 04 章增益说明“-47 dBFS”与报告“约 -41 dBFS”口径不一致 → 统一为“安静环境唤醒不稳（实测底噪约 -41 ～ -47 dBFS）”，WakeNet 卡标注“（空闲遥测）”。
  10. 09 章结尾字幕条遮挡学号行 → 结尾不再绘制字幕条（该章仅在片尾展示自己的信息块）。
  11. 03 章金色药丸仍与字幕上沿相碰 → 上移至 y=850 并降至 36 px 高，字幕盒顶部 896 不再遮挡。
  12. （2026-12-30 最终数据修正轮）07 章 SD 卡“实测结果”需展示 4 个真实置信度导致长行溢出 → 按 `text_w` 自适应 17/14 px，并在其下新增 13 px 注释行“4 次实测：首次 / 重启 / 2 流程压测”；底部要点同步改为“4 次实测 cat 0.8808–0.9149”。
  13. （同轮）04 章原画面写 `WAKE DETECTED` / `[COMMAND] DETECTED id=1 text=拍照`，但现有实机日志中该指定格式无样本 → 改为实机日志原文 `wake=ESP_OK · 进入 LISTENING` 与 `[VOICE] command=ESP_OK id=1 text=拍照`，并在左卡下方加两行证据注说明“标记格式已加入源码并编入正式固件，现有实机日志为 VOICE 字段、指定标记格式暂无实机日志样本”。
  14. （同轮）05 章底部存储对照条与 07 章卡片 SD 加载时间原为 2.10 s，而旁白/字幕/`report.md` 为 2.09 s → 按 `report.md` 首次启动值 2,092,603 µs 统一为 2.09 s（重启复测 2.10 s 仅在制作报告中注明）。

### 7.2 成片抽帧复核（从最终 `video.mp4` 解码抽取）

2026-12-30 最终修正版成片（SHA-256 `f0ea449f…ee97e2`）抽取 3 / 88 / 100 / 135 / 150 / 180 / 187 / 193 / 198 / 205 / 213 / 226 / 236 s 共 13 帧（`video_source/preview/final2/f_*.png`）检查：
- 1920×1080、BT.709 色彩正常，无偏色/色带/马赛克；深色背景渐变平滑；
- 中文字体（微软雅黑）与数字字体（Bahnschrift/Consolas）显示正确，无缺字方框、无乱码；
- 字幕居中、对比度充足（深色底 + 白字 + 金边），无遮挡核心数据，两行字幕换行位置合理；
- 04 章（`f_88`、`f_100`）：绿色药丸 `wake=ESP_OK · 进入 LISTENING`、右卡底行 `[VOICE] command=ESP_OK id=1 text=拍照`、左卡下两行证据注均完整可读，与底带 A/B 无重叠；
- 05 章（`f_135`）：底部存储对照条 SD Card 显示 `2.09 s 加载 · +100 KB PSRAM`；
- 07 章（`f_180`、`f_187`、`f_193`、`f_198`、`f_205`）：三列卡片 `实测结果` 分别为 `cat 0.9466`、`cat 0.9196`、`cat 0.9099 / 0.8933 / 0.9149 / 0.8808`（14 px 自适应，未溢出卡片），SD 列下方注“4 次实测：首次 / 重启 / 2 流程压测”，底部要点与结论药丸、右下代价行均无重叠；大号加载时间显示 0.46 / 0.46 / 2.09 s；
- 08 章（`f_213`）、09 章（`f_226`、`f_236`）布局正常；片尾含姓名/学院/班级/学号与“程序化技术演示……不代表实机录像”脚注。
- 早期版本抽帧仍保留在 `preview/final/f_*.png`（旧版成片，仅作历史对照）；最终交付以 `final2/` 为准。

### 7.3 容器与音轨核验

```text
$ ffmpeg -hide_banner -i video.mp4
  Duration: 00:03:57.97, start: 0.000000, bitrate: 1180 kb/s
  Stream #0:0: Video: h264 (High) (avc1), yuv420p(tv, bt709, progressive), 1920x1080, 976 kb/s, 60 fps
  Stream #0:1: Audio: aac (LC) (mp4a), 48000 Hz, stereo, fltp, 193 kb/s
$ ffmpeg -v error -i video.mp4 -f null -        # 退出码 0，无错误输出
$ ffmpeg -i video.mp4 -map 0:v:0 -f null -      # frame=14278
$ ffmpeg -i video.mp4 -af volumedetect -vn -f null -
  mean_volume: -30.2 dB   max_volume: -0.4 dB
```

- 原子序：`ftyp(32) → moov(344,715) → free(8) → mdat(34,784,480)`，`moov` 前置，本地播放器与网页播放器均可边下边播。
- 文件大小 35,129,235 B；SHA-256 `f0ea449f379552b065facb655063e363e4a33654815d1cec25f1b9e4e2ee97e2`。
- `render_tmp/` 分块临时文件已在编码后清空（最终渲染后 `render_tmp/` 保留为空目录，不进入 ZIP；交付前删除该空目录）。
- 视频源文件 `video.mp4` 与最终 ZIP 内 `video.mp4` 的 SHA-256 均为 `f0ea449f379552b065facb655063e363e4a33654815d1cec25f1b9e4e2ee97e2`。

---

## 8. 最终 ZIP 打包与解压检查

- 打包命令（在 `D:\SYB\1\cww` 内，使用 `memory_pendant/.venv`）：

  ```text
  D:\SYB\1\cww\memory_pendant\.venv\Scripts\python.exe D:\SYB\1\cww\memory_pendant\tools\package_submission.py --student-id 2023400131 --name 胡楚宁 --video D:\SYB\1\cww\deliverable\video.mp4 --report D:\SYB\1\cww\deliverable\report.md
  ```

  脚本未改动：仍按老师规范复制完整 `memory_pendant`（排除 `build*/`、`managed_components/`、`.venv/`、`.cache/`、`.tmp/`、`.tools/`、`__pycache__/`、`sdkconfig*` 非默认、`.pyc`），并校验 ZIP 内 `memory_pendant/.git/HEAD`、`report.md`、`video.mp4` 存在且报告无 `★`/`（提交前填写）` 占位。
- 产物：`D:\SYB\1\cww\deliverable\2023400131_胡楚宁.zip`
  - 大小 **38,238,049 字节**（36.47 MiB），ZIP 条目 **312 个**（`2023400131_胡楚宁/report.md`、`.../video.mp4` 2 个根文件 + `memory_pendant/` 下 59 个 Git 跟踪文件 + `.git/` 251 个对象/引用/配置文件），解压后总大小 40,039,354 字节；
  - SHA-256 `dd02c4532e5b917c5ec6e8ab663fe9cd5cb75b909d48cb2132049a844e85410b`；
  - 打包脚本输出：`ZIP_OK D://SYB//1//cww//deliverable//2023400131_胡楚宁.zip bytes=38238049 entries=312`（约 9 s）；脚本生成的 `deliverable/staging_2023400131_胡楚宁/` 在打包核验后已删除。
- 解压检查目录：`D://SYB//1//cww//deliverable//_zip_audit_20261230//`（位于 cww 内，保留作核验证据，不进入 ZIP；审计脚本输出存于其下 `audit_result.txt`）。
- 检查结果（`zipfile.testzip()` 返回 `None`，无损坏条目；312 个条目全部带 UTF-8 文件名标志，中文名在 Windows 资源管理器/7-Zip/`unzip` 下均正常）：
  - 根目录唯一：`2023400131_胡楚宁/`，内含 `memory_pendant/`、`report.md`、`video.mp4` 三件套，无多余顶层文件；
  - `memory_pendant/.git/HEAD` 存在，`git log --oneline` 可读 **19 条**提交（`5775bd2` … `28d3d85`），`git status --short` 输出 0 行（干净），`git fsck` 无错误，`git ls-files` 59 个跟踪文件与磁盘非 `.git` 文件数一致；`.gitignore`、`CMakeLists.txt`、`partitions.csv`、`sdkconfig.defaults`、`dependencies.lock`、`main/`（3 文件）、`components/`（25 文件，7 个组件，含 `catdog_mobilenet_v2.espdl` 2,372,224 B，SHA-256 `a6a75a1c…4f24f`）、`study/`（3 个分区表）、`tests/`（11 文件）、`tools/`（7 脚本）、`docs/`（4 文件）、`report.md` 均齐全；
  - 解压出的 `report.md` 与 `deliverable/report.md` 哈希一致（`6d43344c…41976`，25,882 B），头部含姓名 胡楚宁 / 学号 2023400131 / 学院 信息与通信学院 / 班级 智能创造实验班，无 `★`/`（提交前填写）` 占位（检出 0 处）；`memory_pendant/report.md` 与包根 `report.md` 哈希一致；
  - 解压出的 `video.mp4` 与 `deliverable/video.mp4` 哈希一致（`f0ea449f…ee97e2`，35,129,235 B）；
  - 无 `build/`、`build_embed/`、`build_sdcard/`、`build_sdcard_pure/`、`managed_components/`、`.venv/`、`__pycache__/`、`.pytest_cache/`、`tests/target/*/build/`、`sdkconfig`（非 defaults）、`*.pyc`、`preview/`、`render_tmp/` 等构建/缓存目录或文件（逐项正则扫描均为 0 命中）；
  - `video_source/`（含 `.venv`、`preview/`、`audio/`）、`video_production_report.md`、`P0-P8验收表.md`、`模型存储方案对比报告.md`、`视频拍摄脚本.md`、`README_交付说明.md`、`最终目录结构与文件清单.md`、`Git提交记录.md` **不进入**老师三件套 ZIP，保留在 `deliverable/` 作为过程材料与说明；老师规范仅要求 `memory_pendant/ + report.md + video.mp4`。

---

## 9. 尚未完成 / 可选事项

1. **上传提交**：`2023400131_胡楚宁.zip` 已生成在 `deliverable/`，尚未上传到课程提交链接（`04-提交与视频指南.md` 中的云端链接，截止 2027-01-08 12:00）；建议上传后自行下载解压再验一次。
2. **现场互拍版视频（仅当老师坚持 D3/D4 形式）**：本片为程序化演示，不是真人互拍一条过实机录像；如老师要求，需按 `deliverable/视频拍摄脚本.md` 第 0～3 节补拍现场版并替换 `video.mp4` 后重新打包。
3. **SD 拔卡失败恢复（A7 加强项）**与**正式固件人声语音复验**：需要操作开发板，本任务约束“不烧录、不擦板、不操作开发板”，未执行；不影响已完成的 P0～P8 验收结论（1.7 节已用命令超时/取消/忙时拒绝覆盖失败回退）。
4. 视频工程 `video_source/.venv`、`preview/`、`audio/` 中生成的 mp3/wav 等中间产物保留在 `deliverable/video_source` 内便于复现，但**不进入**最终 ZIP；若需减小交付目录体积，可在确认成片后自行删除 `.venv` 与 `preview/`（不影响 `video.mp4` 与 ZIP）。
