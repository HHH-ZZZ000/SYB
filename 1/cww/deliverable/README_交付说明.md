# 交付说明（最终状态）

## 1. 已完成的交付物

| 交付物 | 位置 | 状态 |
|---|---|---|
| 最终演示视频 | `D:\SYB\1\cww\deliverable\video.mp4` | 已完成：1920×1080、60 FPS、H.264 High / yuv420p、AAC 48 kHz 立体声、时长 3:57.97（237.97 s）、35,129,235 B，全片 14,278 帧解码无错 |
| 视频制作报告 | `D:\SYB\1\cww\deliverable\video_production_report.md` | 已完成：制作方法、复现命令、逐条真实数据来源、真实性声明、与老师现场拍摄要求的差异说明、质检记录 |
| 视频工程源码 | `D:\SYB\1\cww\deliverable\video_source\` | 已完成：`src/` 9 个 Python 模块（2,604 行）、`assets/` 真实帧与真实 WAV 副本、`audio/` 旁白与混音、`README.md` 复现说明 |
| 最终报告 | `D:\SYB\1\cww\deliverable\report.md` | 已填写：**姓名 胡楚宁 / 学号 2023400131 / 学院 信息与通信学院 / 班级 智能创造实验班**；老师模板、章节、技术内容与实测数据未改 |
| 最终 ZIP | `D:\SYB\1\cww\deliverable\2023400131_胡楚宁.zip` | 已生成；结构 `2023400131_胡楚宁/{memory_pendant/（含 .git/，19 次提交）, report.md, video.mp4}`；已解压到 `deliverable/_zip_audit_20261230` 逐项核验 |
| 验收与文档 | `P0-P8验收表.md`、`模型存储方案对比报告.md`、`视频拍摄脚本.md`、`最终目录结构与文件清单.md`、`Git提交记录.md` | 已同步至最终状态（P8 已完成；视频脚本补充程序化成片对照与差异表） |
| 证据 | `D:\SYB\1\cww\evidence\P0..P8` | 原样保留，未删除、未改动 |

## 2. 视频制作方式（摘要）

- **画面**：Python 3.12 + `skia-python 144.1` CPU 光栅渲染，1920×1080 每帧 BGRA 8,294,400 B，60 FPS；预渲染深色科技背景 + 矢量卡片/等轴测 ESP32-S3/状态机环/流水线/波形/柱状图；20 进程分块（每块 180 帧）并行渲染，管道喂给 ffmpeg `libx264` 编码（`-preset medium -crf 18 -profile:v high -level 4.2 -g 120 -bf 2 -movflags +faststart`，BT.709）。
- **旁白**：`edge-tts 7.4.3`，`zh-CN-YunxiNeural`，rate `+12%`，31 段（总语音 213.41 s），48 kHz 单声道 PCM，首尾静音裁剪 + 峰值归一化。
- **配乐与音效**：`NumPy` 程序化合成（Am9 / Fmaj7 / Cmaj9 / G6 四和弦 pad + 低音 + 稀疏拨音 + 高频微光噪声；whoosh/tick/bloom 音效），旁白期间按包络自动 ducking（约 -8.4 dB）；混音为 48 kHz 立体声 16-bit WAV（`audio/mix.wav`，237.97 s，45,690,284 B，peak 0.950，RMS -30.2 dBFS）。
- **时间线**：由实测旁白时长自动排布（`LEAD=1.15 s`、段间 `GAP=0.38 s`、尾部 `TAIL=0.65 s`），9 章总长 237.97 s。
- **字幕**：按旁白段逐句显示在底部半透明深色圆角条（34/30 px，超宽自动两行，金色左边条 + 细青描边 + 阴影）；中文字形使用 `msyh/msyhbd`，数字/等宽字体遇中文逐字回退，已确认无缺字方框。
- **诚实标注**：左下角常驻「程序化技术演示 · 数据源自真实实测日志」；各章局部标注「三维结构原理示意」「流程可视化」「声波与模型流为原理示意」「原理示意」「流程与图表为原理可视化」「非实时回放」「实测数据」「WAV 波形图来自真实录音」「真实日志字段」「柱状图为真实实测值」「图表为实测数据可视化」；片尾声明「本片为程序化技术演示……动画为原理可视化，不代表实机录像」。

## 3. 真实数据来源（全部可在 `D:\SYB\1\cww\evidence` 与 `deliverable` 复核）

- `deliverable/report.md`（1 章、2 章、4/5/6/7 节：性能、内存、压测、三方案、边界场景）
- `deliverable/模型存储方案对比报告.md` 与 `memory_pendant/docs/model_storage_comparison.md`（三方案 app/PSRAM/init/infer/param_copy/Flash 余量）
- `evidence/P8/final-boot.log`（`p6_ready=1`、8 子系统 ESP_OK、`init_us=456837`、`commands_update=ESP_OK active=3`、`duration_ms=8000`、`wake_word=Hi ESP`）
- `evidence/P8/final-formal-flow.log`（`memory_000025`：rgb565 115,200 B + SHA-256 `1aefb5e7…2f65ac51`、wav 320,044 B、txt 975 B、cat 0.946597、`infer_elapsed_us=3,147,160`、`record_wall_us=9,900,948`）
- `evidence/P8/soak-35min.log`（35:00 单次启动、0 panic、0 WDT、654 条 `int_free=108495` 恒定；头值 IDLE 107,615 / 尾值 108,495）
- `evidence/P8/boundary-rapid-trigger.log`（5 次触发、3 次 `rejected`/`ESP_ERR_INVALID_STATE`）
- `evidence/P7/stress-10flows-20261229-2100.json/.log`（10/10 PASS、置信度 10 值、记录 000010–000019、阶段均值 369.9/10643.9/3145.7/1590.0/15750.5 ms、最慢录音 10,816 ms）
- `evidence/P6/frames/cap1/capture_000001.png`（猫真实帧，置信度 0.9466 对应正式固件第 25 条）、`evidence/P6/frames/dog/capture_000001.png`（狗真实帧，P6 0.899121）、`evidence/P6/frames/cap3/capture_000003.png`（人脸真实帧）
- `evidence/P4/record_run2.wav`（320,044 B、16 kHz/16-bit/mono/10.0 s、160,000 samples、`wall_us=9,901,301`、`read_errors=0`）
- `memory_pendant` Git 历史 19 次提交（`5775bd2`…`28d3d85`，其中 `edac32c` 为语音增益修复，`ee95098` 为 `[WAKE]/[COMMAND] DETECTED` 标记，`28d3d85` 为按原始日志的数据修正）

## 4. 最终 ZIP 与解压检查

- 路径：`D:\SYB\1\cww\deliverable\2023400131_胡楚宁.zip`
  - 大小 **38,238,049 字节**，ZIP 条目 **312 个**（`report.md` + `video.mp4` + `memory_pendant/` 59 个跟踪文件 + `.git/` 251 个文件），SHA-256 `dd02c4532e5b917c5ec6e8ab663fe9cd5cb75b909d48cb2132049a844e85410b`；`zipfile.testzip()` 无损坏条目。
- 打包脚本：`memory_pendant/tools/package_submission.py --student-id 2023400131 --name 胡楚宁 --video ... --report ...`（未修改脚本本体）。
- 结构：根目录 `2023400131_胡楚宁/`，仅含 `memory_pendant/`（含 `.git/`、`.gitignore`、`CMakeLists.txt`、`partitions.csv`、`sdkconfig.defaults`、`dependencies.lock`、`main/`、`components/`（7 个组件，含 2,372,224 B 模型）、`study/`、`tests/`、`tools/`、`docs/`、`report.md`）、`report.md`、`video.mp4`；不含 `build*/`、`managed_components/`、`.venv/`、依赖缓存、临时文件。
- 解压核验：`deliverable/_zip_audit_20261230/2023400131_胡楚宁/` 下 `report.md` 与 `video.mp4` 均与源文件哈希一致；`memory_pendant/.git/HEAD` 存在且 `git log` 可读 19 条提交、`git status` 干净、`git fsck` 无错误；`report.md` 无 `★`/`（提交前填写）` 占位；模型 SHA-256 与老师文件一致（`a6a75a1c…a64f24f`，2,372,224 B）。

## 5. 还需要用户决定的事项（非阻塞）

1. **是否上传**：将 `2023400131_胡楚宁.zip` 上传到课程提交链接（`04-提交与视频指南.md` 所列飞书/云端链接），截止 2027-01-08 12:00；上传后建议下载解压复验一次。
2. **是否需要现场互拍版视频**：若任课老师坚持 D3/D4“两两互拍、一条过、镜头拍到板子与操作者”，则需按 `视频拍摄脚本.md` 第 0～3 节补拍现场版替换 `video.mp4` 后重新打包；程序化版可作为补充材料保留。此为本任务书明确不要求用户参与的部分，故未做。
3. **可选加强项**：现场 SD 拔卡失败恢复日志（`evidence/P8/failure-sd-removed.log`）与正式固件人声语音复验，需要操作开发板；本次任务约束不烧录/不擦板/不操作开发板，故未执行。
