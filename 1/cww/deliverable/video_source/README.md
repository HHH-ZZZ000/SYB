# Memory Pendant 程序化演示视频工程（`video_source`）

本目录是 `D:\SYB\1\cww\deliverable\video.mp4` 的完整可复现源码。成片为 1920×1080、60 FPS、H.264 High / yuv420p、AAC 48 kHz 立体声、时长 3:57.97（237.97 s）的简体中文程序化技术演示片，共 9 章。制作方法、逐条数据来源、真实性声明与质检记录见上一级 `../video_production_report.md`。

> 说明：本片是程序化技术演示（旁白 + 字幕 + 配乐 + 真实采集帧 + 真实日志字段 + 矢量/原理示意动画），**不是**课程指南 D3/D4 所要求的真人现场互拍一条过实机录像；动画均标注“原理示意 / 流程可视化 / 非实时回放”，片尾有明确声明。

## 目录结构

```text
video_source/
├── README.md                 本文件
├── assets/
│   ├── frames/               来自 D:\SYB\1\cww\evidence 的真实采集帧副本（只读副本，未改像素）
│   │   ├── cat_capture_000001.png    evidence/P6/frames/cap1/capture_000001.png
│   │   ├── dog_capture_000001.png    evidence/P6/frames/dog/capture_000001.png
│   │   ├── face_capture_000003.png   evidence/P6/frames/cap3/capture_000003.png（备用）
│   │   └── p2_capture_000001.png     evidence/P2/capture_000001.png（备用）
│   └── audio/
│       └── record_run2.wav           evidence/P4/record_run2.wav 副本（真实 10 s 录音，320,044 B）
├── audio/                    生成物：seg_<章>_<段>.mp3/.wav、timing.json、mix.wav
├── preview/                  抽帧检查用 PNG（preview_*.png、final/f_*.png、final2/f_*.png），不参与成片
├── src/                      全部源码（9 个模块，2,604 行）
│   ├── script_data.py        学生信息、9 章/31 段旁白与字幕、经核实的真值表（性能/内存/压测/模型/三方案/Flash/提交）
│   ├── make_tts.py           edge-tts 生成旁白 → 解码/裁剪/归一化 → seg_*.wav + timing.json
│   ├── timeline.py           按实测旁白时长自动排布章节时间线（LEAD 1.15 / GAP 0.38 / TAIL 0.65）
│   ├── audio.py              NumPy 程序化配乐（Am9/Fmaj7/Cmaj9/G6 pad + 低音 + 拨音 + 微光噪声）、whoosh/tick/bloom 音效、旁白 ducking → mix.wav
│   ├── theme.py              设计系统：调色板、字体（含逐字 CJK 回退）、绘制原语、卡片/药丸/进度条/箭头/打字效果、预渲染背景
│   ├── scenes_a.py           01 项目介绍（吊坠海报）、02 硬件架构（等轴测 ESP32-S3）、03 启动与状态机
│   ├── scenes_b.py           04 语音交互（WakeNet/MultiNet + 统一业务流程 + edac32c 修复带）、05 视觉 AI 推理
│   ├── scenes_c.py           06 十秒录音与存储（真实 WAV 波形/元数据/原子写入）、07 模型存储对比、08 性能与稳定性、09 总结
│   └── render.py             渲染器与 CLI：抽帧预览、并行分块、字幕/进度/淡入淡出、ffmpeg libx264/AAC 封装
└── .venv/                    本工程独立虚拟环境（Python 3.12.15；不进入最终 ZIP）
```

## 依赖

- Python 3.12（本目录 `.venv`）
- `skia-python==144.1`、`edge-tts==7.4.3`、`imageio-ffmpeg==0.8.2`（自带 ffmpeg 9.0.2，含 libx264 与 AAC）、`numpy==2.6.0`、`pillow==13.0.0`
- 字体：直接只读引用 Windows 系统字体 `C:\Windows\Fonts\` 下的 `msyh.ttc`、`msyhbd.ttc`、`bahnschrift.ttf`、`consola.ttf`、`consolab.ttf`、`Deng.ttf`
- 无系统级 ffmpeg 依赖（使用 imageio-ffmpeg 自带二进制）；纯 CPU 渲染，无需 GPU
- 生成旁白时需要访问 edge-tts 在线服务；若只重渲染画面，可跳过 `make_tts.py`（已有 `audio/seg_*.wav` 与 `audio/timing.json`）

## 复现步骤（在 `D:\SYB\1\cww\deliverable\video_source` 下执行）

```text
# 1) 生成旁白（31 段，约 1 分钟；需要网络）
.venv\Scripts\python.exe src\make_tts.py

# 2) 合成配乐/音效/混音（约 36 秒）
.venv\Scripts\python.exe src\audio.py

# 3) 抽帧预览检查（绝对秒数，输出到 preview/）
.venv\Scripts\python.exe src\render.py --preview 3,30,70,88,103.5,135,150,180,212,226

# 4) 全片渲染（默认输出 ..\video.mp4；20 进程约 6.7 分钟）
.venv\Scripts\python.exe src\render.py --workers 20 --crf 18 --preset medium

# 可选：分段渲染 / 指定输出 / 保留临时分块
.venv\Scripts\python.exe src\render.py --start 0 --end 3600 --out ..\part1.mp4 --workers 12
.venv\Scripts\python.exe src\render.py --tmp render_tmp --keep-tmp
```

`render.py` 默认参数：`--out ..\video.mp4`、`--workers 8`、`--crf 17`、`--preset medium`（成片实际使用 `--workers 20 --crf 18 --preset medium`）。渲染为每 180 帧（3 s）一个分块写入 `render_tmp/chunk_%04d.bgra`，各 worker 独立 `Renderer`（含预渲染背景与资产），主进程按顺序经管道喂给 ffmpeg：

```text
-f rawvideo -pix_fmt bgra -video_size 1920x1080 -framerate 60 -i pipe:0
-i audio/mix.wav
-c:v libx264 -preset medium -crf 18 -pix_fmt yuv420p -profile:v high -level 4.2
-g 120 -bf 2 -movflags +faststart -color_primaries bt709 -color_trc bt709 -colorspace bt709 -r 60
-c:a aac -b:a 192k -ar 48000 -shortest
-metadata title="Memory Pendant - Project Demonstration" -metadata artist="胡楚宁 (2023400131)"
```

渲染完成后临时分块自动删除；`preview/` 与 `audio/` 中的中间文件不参与最终 ZIP。

## 修改指引

- **改旁白/字幕**：编辑 `src/script_data.py` 的 `SEGMENTS`（`speech` 给 TTS，`sub` 为屏幕字幕），重跑 `make_tts.py` → `audio.py` → `render.py`；时间线由 `timing.json` 自动重排，场景内所有分段时间点均从 `ch["segs"][i]["start"]` 读取，无需手改。
- **改数据**：`PERF`、`MEM`、`STRESS_CONF`、`MODEL`、`STORAGE_MODE`、`FLASH` 集中在 `script_data.py` 顶部；修改前请回到 `D:\SYB\1\cww\evidence` 与 `deliverable/report.md` 核对原始日志，不得改动已验收的实测值。
- **改配色/字体**：`src/theme.py` 的 `HEX` 调色板、`FONTS` 与 `text()`；中文字形在数字/等宽字体下会自动逐字回退到 `msyhbd/msyh`，如需新增字体加在 `FONTS` 中。
- **改分镜**：`src/scenes_a.py`（01～03）、`src/scenes_b.py`（04～05）、`src/scenes_c.py`（06～09），入口函数签名统一为 `scene_xxx(c, tl, ch, S, assets)`，`tl` 为章内秒数，`ch["segs"]` 给出各段旁白起始时间与字幕。
- **画面内置真实性标注**：每个场景右上/卡内的 `draw_local_badge(...)` 与底部常驻“程序化技术演示 · 数据源自真实实测日志”请保留；新增示意动画请同步加“原理示意/流程可视化”类标注。

## 资产来源与哈希

| 文件 | 来源 | SHA-256（与 evidence 逐字节一致） |
|---|---|---|
| `assets/frames/cat_capture_000001.png` | `evidence/P6/frames/cap1/capture_000001.png` | `2b7333e7247c0a90fbca1be324c02b1357cb02640d2d0109b290780b2f605cae` |
| `assets/frames/dog_capture_000001.png` | `evidence/P6/frames/dog/capture_000001.png` | `93aaee14c8ef78e0beb0c384dd67f7d2d78da22f53e4178f0f56b157c8219984` |
| `assets/frames/face_capture_000003.png` | `evidence/P6/frames/cap3/capture_000003.png` | 备用，未入片 |
| `assets/frames/p2_capture_000001.png` | `evidence/P2/capture_000001.png` | 备用，未入片 |
| `assets/audio/record_run2.wav` | `evidence/P4/record_run2.wav`（320,044 B） | `b4b52558e0b3407f7e6ba810d03730bc59a86c20faa0c9aebb03323be3f4f207` |

`src/render.py` 当前直接读取 `D:\SYB\1\cww\evidence\` 下的同名资产（`P6/frames/cap1/capture_000001.png`、`P6/frames/dog/capture_000001.png`、`P2/capture_000001.png`、`P4/record_run2.wav`）；`assets/` 下为同哈希副本，便于脱离 evidence 目录审阅或归档。

## 成片校验（2026-12-30 最终修正版）

- 大小 35,129,235 B，SHA-256 `f0ea449f379552b065facb655063e363e4a33654815d1cec25f1b9e4e2ee97e2`
- 时长 00:03:57.97（237.97 s），视频 14,278 帧；`ffmpeg -v error -i ..\video.mp4 -f null -` 退出码 0；`volumedetect` mean −30.2 dB / max −0.4 dB
- `moov` 位于 `mdat` 之前（faststart：`ftyp(32) → moov(344,715) → free(8) → mdat(34,784,480)`）
- 抽帧复核见 `preview/final2/f_*.png` 与 `../video_production_report.md` 第 7 节
- 本轮相对上一版（SHA `7ed11bb3…`）的改动：07 章 SD 卡实测结果改为 4 个真实置信度 0.9099 / 0.8933 / 0.9149 / 0.8808（自适应 14 px + 注释行）；04 章标记改为实机日志字段 `wake=ESP_OK` / `[VOICE] command=ESP_OK id=1 text=拍照` 并加两行证据注；05/07 章 SD 加载时间由 2.10 s 统一为 2.09 s（与旁白、字幕、`report.md` 首次启动值 2,092,603 µs 一致）
