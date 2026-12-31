# P0～P8 验收表

| 阶段 | 任务 | 状态 | 关键证据 | 备注 |
|---|---|---|---|---|
| P0 | 工具链与最小工程 | 编译通过 / 实机运行（P1 起） | `evidence/P0/build-result.txt`、`build.log`、`artifact-hashes.txt` | ESP-IDF v5.4.4，`idf.py` 构建成功，初始 app 199,120 B |
| P1 | 单控制器状态机 | 编译通过 / 实机运行 / 验收通过 | `evidence/P1/host-state-machine.log`（6/6）、`target-unity-o1-serial.log`（6 tests, 0 failures）、`main-p1-gpio0-flow-result.log`（GPIO0 2 flows） | LCD 显示 IDLE，GPIO0 按键两次走完 `IDLE→COMMAND→CAPTURE→RECORD→INFER→SAVE→FEEDBACK→IDLE` |
| P2 | 相机安全快照 | 编译通过 / 实机运行 / 验收通过 | `evidence/P2/camera-test-serial-fix-20261229-1457.log`（3/3 Unity）、`capture_000001.rgb565` 115,200 B、`capture_000001.png` 46,016 B、`capture_000001-result.json` | 重复拍摄、stop/start 无需重启、真实驱动丢失后 `ESP_ERR_TIMEOUT` → 自动恢复并拍到有效帧（`real_driver_loss_recovery=PASS`） |
| P3 | 真实猫狗推理 | 编译通过 / 实机运行 / 验收通过 | `evidence/P3/main-p3-infer-run2-20261229-1540.log`（早期 partition 固件 `stage=P3`，cat 0.909907）；`evidence/P7` 三方案对照日志：Embed `study-embed-boot-1flow-20261229-1911.log`（cat 0.919642）、SD 首次 `study-sdcard-seeded-boot-1flow-20261229-1916.log`（cat 0.909907）、SD 重启 `study-sdcard-seeded-reboot-1flow-20261229-1917.log`（cat 0.893309）、SD 2 流程 `study-sdcard-boot-2flow-stress-20261229-1923.log`（cat 0.914901 / 0.880797） | 无算子缺失报错；模型 SHA-256 与老师文件一致；三种存储方案均真实推理成功。注意：P3 早期固件的 0.909907 与 SD 卡首次测试数值相同但属不同固件/方案，不得互相引用 |
| P4 | 十秒录音 | 编译通过 / 实机运行 / 验收通过 | `evidence/P4/record_run2.json`、`record_run2.wav`（320,044 B，16 kHz/16-bit/mono/10.0 s，`wall_us=9,901,301`，`read_errors=0`） | 两次独立录音；DMA 对齐修复局部读超时，回放语速正常 |
| P5 | SD 安全保存 | 编译通过 / 实机运行 / 验收通过 | `evidence/P5/main-p5-save-run1/2*.log`（index 000001/000002，三文件 SHA 回读一致）、`evidence/P8/final-formal-flow.log`（index 000025）与 `boundary-rapid-trigger.log`（index 000026） | 自动编号、`.tmp`+`fsync`+SHA 回读+`rename`、`.txt` 最后提交、失败回滚；未格式化、未覆盖已有记录 |
| P6 | 语音识别 | 编译通过 / 实机运行 / 验收通过（指定标记日志样本存在证据缺口） | `evidence/P6/main-p6-voice-catdog-cancel-20261229-2022.log`、`main-p6-voice-dog2-...log`、`main-p6-voice-live2-...log`（实机 `[VOICE] wake=ESP_OK` 共 8 次、`[VOICE] command=ESP_OK` 覆盖 id=1/2/3）；正式固件 `evidence/P8/final-boot.log`（`commands_update=ESP_OK active=3`、`wake_word=Hi ESP`）；`[WAKE] DETECTED` / `[COMMAND] DETECTED` 字符串存在于 `components/mp_voice/mp_voice.c`（commit `ee95098`）及 `build/memory_pendant.bin`，但现有实机日志未出现该指定格式样本 | 四态说明：①代码存在；②编译入正式固件；③语音唤醒与三条命令功能实测通过；④指定格式日志实机出现＝无样本（证据缺口，不得宣称已验证）。WakeNet `Hi ESP` 唤醒；运行时注入 3 条命令（拍照/记录/取消）全部真实命中；`IDLE→LISTENING→COMMAND→CAPTURE→RECORD→INFER→SAVE→FEEDBACK→IDLE` 完整；命令超时与取消后均能回 IDLE |
| P7 | 性能与稳定性 | 编译通过 / 实机运行 / 验收通过 | `evidence/P7/stress-10flows-20261229-2100.json`（10/10 PASS）、`evidence/P8/soak-35min.log`（35 min 连续、无复位无错误、内存恒定）、`boundary-rapid-trigger.log`、三方案对比日志 | 10 次连续完整流程全部成功；边界场景：命令超时、忙时快速连发、语音取消；35 min 长稳头尾内存：内部 107,615→108,495 / largest 31,744；PSRAM 201,052→201,052 / largest 108,544；存储方案对比见 `docs/model_storage_comparison.md` |
| P8 | 最终交付 | 已完成（程序化视频、身份信息、ZIP 打包均已完成；现场 SD 拔卡失败恢复为可选加强项，未实机操作） | `report.md`（已填胡楚宁 / 2023400131 / 信息与通信学院 / 智能创造实验班）、`video.mp4`（1920×1080 / 60 FPS / H.264 / 3:58.0）、`video_production_report.md`、`video_source/`、`docs/model_storage_comparison.md`、`docs/video_script.md`、`docs/final_manifest.md`、Git 历史（19 次 Conventional Commits，含 `721b2e6 docs(report): fill student name...`、`3f82343 docs(final)...`、`91a0b18 docs(final): align commit count...` 及最终数据修正提交）、`2023400131_胡楚宁.zip` | 正式分区固件已恢复并启动验证（`p6_ready=1`，所有子系统 ESP_OK）；`video.mp4` 为程序化技术演示片（非现场互拍录像，差异见 `video_production_report.md` 第 6 节）；身份信息已写入 `report.md` 与 ZIP 文件名；ZIP 已解压逐项核验 |

## 交付说明（2026-12-30）

- `video.mp4` 已按本次任务书以程序化方式制作完成（9 章、3 分 58.0 秒、简体中文旁白 + 字幕 + 配乐 + 音效），所有技术数字来自 `report.md`、`evidence/P7`、`evidence/P8` 与三方案对比报告；动画处标注“原理示意 / 流程可视化 / 非实时回放”，并非实机录像。
- 任务书中“个人信息填写 / 视频制作 / 最终 ZIP / 解压检查”四项均已完成；`2023400131_胡楚宁.zip` 已生成并解压核验，结构为 `2023400131_胡楚宁/{memory_pendant/（含 .git/，19 次提交）, report.md, video.mp4}`。
- 课程指南 `04-提交与视频指南.md` 的 D3/D4 要求“两两互拍、一条过、镜头同时拍到板子与操作者”，属于真人现场拍摄规范；本片为程序化演示视频，已在 `video_production_report.md` 与 `视频拍摄脚本.md` 中如实披露差异，不能冒充实机录像。

## 可选加强项（未执行，不影响已验收结论）

1. **现场 SD 拔卡失败恢复（A7 加强项）**：若能操作开发板，可拔出 SD 卡后触发一次流程（按键或串口 `t`），确认 `SAVE` 报错并自动回 IDLE，再插回卡重试成功，把日志保存到 `evidence/P8/failure-sd-removed.log`。当前 1.7 节已用“命令超时 / 取消 / 忙时拒绝”证明失败回退路径；本任务约束“不烧录、不擦板、不操作开发板”，故未执行。
2. **现场语音复验（可选）**：正式固件代码与二进制已含 `[WAKE] DETECTED` / `[COMMAND] DETECTED` 标记，但现有实机日志中未出现该指定格式样本；若补拍现场版视频，可在拍摄时一并完成该实机复验并留存日志。
3. **现场互拍视频（仅当老师坚持 D3/D4 形式时）**：按 `视频拍摄脚本.md` 第 0～3 节补拍，替换 `video.mp4` 后重新打包。
