# -*- coding: utf-8 -*-
"""Narration script, student info and verified fact sheet for the MP video.

Every number used in the film is taken from real evidence inside
D:\\SYB\\1\\cww\\evidence and deliverable docs.  Do not edit numbers without
re-checking the source logs.
"""

STUDENT = {
    "name": "胡楚宁",
    "student_id": "2023400131",
    "college": "信息与通信学院",
    "class_name": "智能创造实验班",
}

VOICE = "zh-CN-YunxiNeural"
RATE = "+12%"

# Each chapter: id, number label, Chinese title, English subtitle, target duration
CHAPTERS = [
    {"id": "intro", "no": "01", "title": "项目介绍", "en": "INTRODUCTION", "target": 19.0},
    {"id": "hardware", "no": "02", "title": "硬件架构", "en": "HARDWARE ARCHITECTURE", "target": 30.0},
    {"id": "boot", "no": "03", "title": "系统启动与状态机", "en": "BOOT & STATE MACHINE", "target": 21.0},
    {"id": "voice", "no": "04", "title": "语音交互", "en": "VOICE INTERACTION", "target": 32.0},
    {"id": "vision", "no": "05", "title": "视觉 AI 推理", "en": "ON-DEVICE VISION AI", "target": 40.0},
    {"id": "storage", "no": "06", "title": "十秒录音与数据存储", "en": "AUDIO & ATOMIC STORAGE", "target": 36.0},
    {"id": "models", "no": "07", "title": "模型存储方案对比", "en": "MODEL STORAGE TRADEOFFS", "target": 27.0},
    {"id": "stability", "no": "08", "title": "性能与稳定性", "en": "PERFORMANCE & RELIABILITY", "target": 24.0},
    {"id": "outro", "no": "09", "title": "项目总结", "en": "SUMMARY", "target": 11.0},
]

# speech = what TTS reads; sub = subtitle text (can use digits / symbols)
SEGMENTS = {
    "intro": [
        {"speech": "我是信息与通信学院的胡楚宁，学号 2023400131。",
         "sub": "胡楚宁 · 信息与通信学院 · 学号 2023400131"},
        {"speech": "Memory Pendant，一枚会听、会看、会记忆的智能吊坠。",
         "sub": "Memory Pendant —— 一枚会听、会看、会记忆的智能吊坠"},
        {"speech": "一句「嗨 ESP」唤醒，十秒之内，把眼前的画面与声音，封存成一段可以回看的记忆。",
         "sub": "一句「嗨 ESP」唤醒，十秒内把画面与声音封存成一段可回看的记忆"},
    ],
    "hardware": [
        {"speech": "核心是 ESP32-S3-EYE：240 兆赫双核主控，8 兆 Flash，8 兆 PSRAM。",
         "sub": "核心：ESP32-S3-EYE · 240 MHz 双核 · 8 MB Flash · 8 MB PSRAM"},
        {"speech": "OV2640 摄像头采集 240 乘 240 的 RGB565 画面，板载 LCD 实时显示系统状态。",
         "sub": "OV2640 采集 240×240 RGB565 画面 · 板载 LCD 实时显示状态"},
        {"speech": "I2S 数字麦克风负责拾音，microSD 卡通过 SDMMC 保存记忆，GPIO0 按键提供备用触发。",
         "sub": "I2S 数字麦克风拾音 · microSD（SDMMC）存储 · GPIO0 备用触发"},
        {"speech": "所有模块围绕一条串行数据流协作：按需取用，互不抢占。",
         "sub": "所有模块围绕同一条串行数据流协作：按需取用，互不抢占"},
    ],
    "boot": [
        {"speech": "上电后，ESP32-S3 在约 3.2 秒内完成八个子系统初始化，全部返回 ESP_OK。",
         "sub": "上电约 3.2 秒完成 8 个子系统初始化，全部返回 ESP_OK"},
        {"speech": "记忆流程由单控制器状态机串行调度：待机、倾听、命令、拍照、录音、推理、存卡、反馈，再回到待机。",
         "sub": "单控制器状态机：IDLE → LISTENING → COMMAND → CAPTURE → RECORD → INFER → SAVE → FEEDBACK → IDLE"},
        {"speech": "每一步都有明确的超时与失败回退，任何异常都不会让系统停摆。",
         "sub": "每一步都有超时与失败回退：异常只回 FEEDBACK → IDLE，不停机"},
    ],
    "voice": [
        {"speech": "语音入口由两级模型接力完成。WakeNet9 持续监听环境，只在听到唤醒词「嗨 ESP」时点亮设备。",
         "sub": "两级模型接力：WakeNet9 只在听到唤醒词「嗨 ESP」时点亮设备"},
        {"speech": "随后 MultiNet7 接管 8 秒倾听窗口，识别运行时注入的三条中文命令：拍照、记录、取消。",
         "sub": "MultiNet7 接管 8 秒窗口，识别运行时注入的 3 条命令：拍照 / 记录 / 取消"},
        {"speech": "唤醒负责叫醒，命令负责决定做什么；GPIO0 按键与语音汇入同一条业务流程。",
         "sub": "唤醒负责「叫醒」，命令负责「做什么」；GPIO0 按键与语音走同一业务路径"},
        {"speech": "针对板载麦克风电平偏低，前端增加 12 分贝增益，唤醒阈值设为 0.45，真实人声稳定唤醒。",
         "sub": "前端 +12 dB 增益、唤醒阈值 0.45（commit edac32c），真实人声稳定唤醒"},
    ],
    "vision": [
        {"speech": "拍照命令到达后，OV2640 输出 240 乘 240、115,200 字节的 RGB565 原始帧。",
         "sub": "OV2640 输出 240×240 RGB565 原始帧，恰好 115,200 字节"},
        {"speech": "图像经缩放与归一化，送入 ESP-DL 的 MobileNetV2 猫狗分类模型。",
         "sub": "缩放与归一化后，送入 ESP-DL 的 MobileNetV2 猫狗分类模型"},
        {"speech": "模型 2.37 兆，独立存放在 Flash 分区，加载耗时 0.46 秒，单次推理约 3.13 秒。",
         "sub": "模型 2.37 MB 驻独立 Flash 分区 · 加载 0.46 s · 单次推理 3.13 s"},
        {"speech": "真实相机画面对猫的置信度是 0.9466，对狗是 0.8991。",
         "sub": "真实相机帧：猫 0.9466（正式固件第 25 条）· 狗 0.8991（P6 语音流程）"},
        {"speech": "十次连续压测中，猫的置信度稳定在 0.95 到 0.98 之间，推理结果保持一致。",
         "sub": "十次连续压测：cat 置信度 0.9497–0.9809，10/10 一致"},
    ],
    "storage": [
        {"speech": "紧接着是 16 千赫兹、16 位、单声道的十秒录音：160,000 个采样，320,044 字节的 WAV 文件。",
         "sub": "16 kHz · 16 bit · 单声道 · 10 s · 160,000 samples → WAV 320,044 B"},
        {"speech": "实测墙钟 9.90 秒，误差不到百分之一；照片、录音与元数据文本组成三件套，写入 SD 卡的 memory_pendant 目录。",
         "sub": "实测墙钟 9.90 s（偏差 0.99%）· 三件套写入 /sdcard/memory_pendant/"},
        {"speech": "写入采用临时文件、落盘、回读校验、原子重命名四步；失败只回滚本次文件，绝不覆盖已有记录。",
         "sub": "写入四步：.tmp → fflush + fsync → SHA-256 回读校验 → rename；失败只回滚本次文件"},
        {"speech": "记录编号自动递增，最终固件生成的第二十五号记录，包含标签、置信度与完整哈希。",
         "sub": "编号自动递增：memory_000025 三件套（115,200 B / 320,044 B / 975 B）"},
    ],
    "models": [
        {"speech": "模型放在哪里？我们实测了三种方案。",
         "sub": "模型放在哪里？三种存储方案的真实台架对比"},
        {"speech": "独立 Flash 分区加载 0.46 秒，占用 4.01 兆 PSRAM，真实猫图置信度 0.9466；嵌入固件稍快，但 app 涨到 4.81 兆，参数仍要拷贝，置信度 0.9196。",
         "sub": "Flash 分区：加载 0.46 s、PSRAM 4.01 MB、cat 0.9466；Embed：app 4.81 MB、param_copy=1、cat 0.9196"},
        {"speech": "SD 卡方案省 Flash，加载却慢到 2.09 秒，还多占 100 KB 的 PSRAM；四次实测猫置信度在 0.88 到 0.92 之间，三者推理速度一致。",
         "sub": "SD 卡：加载 2.09 s、+100 KB PSRAM；4 次实测 cat：0.9099 / 0.8933 / 0.9149 / 0.8808"},
        {"speech": "因此选择独立 Flash 分区；代价是 8 兆 Flash 已用满 99%，几乎没有扩展余量。",
         "sub": "结论：独立 Flash 分区 · 代价：8 MB Flash 已用约 99%，扩展余量极小"},
    ],
    "stability": [
        {"speech": "稳定性来自真实压测：连续十次完整流程，十次通过，零失败。",
         "sub": "连续 10 次完整流程：10 / 10 PASS，0 失败"},
        {"speech": "35 分钟长稳运行，单次启动、零错误，内存从头到尾保持不变。",
         "sub": "35 分钟长稳：单次启动、0 panic / 0 WDT、内存基线全程恒定"},
        {"speech": "命令超时、语音取消、忙时连续触发，全部安全回到待机；完整流程稳定在 15.7 秒左右。",
         "sub": "命令超时 / 语音取消 / 忙时拒绝均安全回 IDLE · 完整流程约 15.7 s"},
    ],
    "outro": [
        {"speech": "从一句话，到一段可回看的记忆。Memory Pendant，让嵌入式 AI 走进真实世界。",
         "sub": "从一句话，到一段可回看的记忆 —— Memory Pendant"},
    ],
}

# ---------------------------------------------------------------------------
# Verified numbers (source: report.md, docs/model_storage_comparison.md,
# evidence/P7/stress-10flows-20261229-2100.json, evidence/P8/*)
# ---------------------------------------------------------------------------

PERF = {
    # ms
    "voice": {"capture": 358.3, "record": 10627.1, "infer": 3150.1, "save": 1569.2, "total": 15706.1},
    "button": {"capture": 348.0, "record": 10650.9, "infer": 3150.4, "save": 1694.4, "total": 15845.0},
    "stress_avg": {"capture": 369.9, "record": 10643.9, "infer": 3145.7, "save": 1590.0, "total": 15750.5},
}

MEM = {
    "idle": {"int_free": 107615, "int_largest": 31744, "psram_free": 201052, "psram_largest": 108544},
    "capture": {"int_free": 108715, "int_largest": 31744, "psram_free": 201052, "psram_largest": 108544},
    "record": {"int_free": 108467, "int_largest": 31744, "psram_free": 201052, "psram_largest": 108544},
    "infer": {"int_free": 108467, "int_largest": 31744, "psram_free": 201052, "psram_largest": 108544},
    "save": {"int_free": 108175, "int_largest": 31744, "psram_free": 198124, "psram_largest": 108544},
    "feedback": {"int_free": 107883, "int_largest": 31744, "psram_free": 198124, "psram_largest": 108544},
    "boot": {"int_free": 250179, "int_largest": 155648, "psram_free": 8386188, "psram_largest": 8257536},
    "after_model": {"int_free": 175727, "int_largest": 31744, "psram_free": 3523652, "psram_largest": 3473408},
    "after_voice": {"int_free": 120559, "int_largest": 31744, "psram_free": 201048, "psram_largest": 108544},
}

STRESS_CONF = [0.949669, 0.977023, 0.972415, 0.980876, 0.978385,
               0.979668, 0.972415, 0.978385, 0.978385, 0.970688]
STRESS_RECORDS = [10, 11, 12, 13, 14, 15, 16, 17, 18, 19]

MODEL = {
    "name": "catdog_mobilenet_v2.espdl",
    "bytes": 2372224,
    "sha256": "a6a75a1c76a976015bffff6b2fc7a1a2db825c255b29accdb6c2944e9a64f24f",
    "init_us": 456837,
    "infer_us": 3131196,
    "infer_elapsed_us": 3147160,
    "preprocess_us": 15346,
    "postprocess_us": 561,
    "cat_conf": 0.946597,
    "dog_conf": 0.899121,
}

STORAGE_MODE = {
    "partition": {"label": "独立 Flash 分区", "app_mb": 2.92, "init_s": 0.457, "psram_mb": 4.008,
                  "param_copy": 1, "infer_s": 3.131, "result": "cat 0.9466", "tag": "推荐 · 正式固件"},
    "embed": {"label": "Embed 固件内嵌", "app_mb": 4.81, "init_s": 0.455, "psram_mb": 4.008,
              "param_copy": 1, "infer_s": 3.141, "result": "cat 0.9196", "tag": "app 4.81 MB"},
    "sdcard": {"label": "SD Card 加载", "app_mb": 2.44, "init_s": 2.093, "psram_mb": 4.109,
               "param_copy": 0, "infer_s": 3.138, "result": "cat 0.9099 / 0.8933 / 0.9149 / 0.8808",
               "result_note": "4 次实测：首次 / 重启 / 2 流程压测", "tag": "seeded 对照"},
}

FLASH = {
    "total": 8388608,
    "boot": 24016,
    "nvs": 14900,
    "factory_cap": 2973696,
    "factory_used": 2916944,
    "factory_free": 56752,
    "model_cap": 2973696,
    "model_used": 2972489,
    "model_free": 1207,
    "catdog_cap": 2375680,
    "catdog_used": 2372224,
    "catdog_free": 3456,
}

GIT_COMMITS = [
    ("5775bd2", "chore(build): bootstrap reproducible ESP-IDF project"),
    ("456df9a", "feat(core): add single-controller memory workflow"),
    ("aae4073", "test(core): verify controller on ESP32-S3-EYE"),
    ("1c556ad", "feat(camera): serialize capture, verify recovery and export real RGB565"),
    ("bae07bc", "feat(infer): run real catdog model from dedicated flash partition"),
    ("d5d58bf", "feat(record): capture real 10-second I2S audio and export PCM"),
    ("cfadc1c", "feat(storage): save memory record atomically to SD memory_pendant/"),
    ("31b33bd", "feat(voice): integrate WakeNet+MultiNet with runtime-injected commands"),
    ("edac32c", "fix(voice): boost front-end gain and lower wake threshold after live test"),
    ("ef4b3dc", "feat(study): compare partition, embed and sdcard model storage"),
    ("ee95098", "fix(voice): emit WAKE and COMMAND detection acceptance markers"),
    ("34b2b68", "docs(report): add final report, storage comparison and acceptance docs"),
    ("15e45e2", "docs(manifest): add final directory structure and evidence index"),
    ("93b7f44", "docs(report): record 35-minute soak test results"),
    ("8ff4988", "docs(manifest): refresh post-soak checklist and commit count"),
]
