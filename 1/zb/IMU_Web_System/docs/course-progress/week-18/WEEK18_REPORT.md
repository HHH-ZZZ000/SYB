# 第 18 周 · 最终验收报告与联合复盘

2026-12-16 · [教师 V2.1 任务卡](https://ai.openkub.com/courses/ai-interaction-ux/#week-18)公开工作稿 8bbcdbd，教学采用和成绩由教师确认。

**已完成**　本地候选版、异常序列、模型回放、浏览器演练、IMU 内部参考模块、回归和数据保护检查。**进行中**　最终归档及三课合验。**未验证**　同版本真板、真人语音、直接登录和个人现场改动。**外部条件阻塞**　缺少现场授权会话、自愿同伴、首轮同伴原始资料及教师联合评价。不能判定课程整体验收通过。

## 版本及运行位置

| 对象 | 版本、来源和边界 |
|---|---|
| 教学实物基线 | SYB main `aa98113` 加当时工作区，见 [REMOTE-02](../week-14/REMOTE_02_EVIDENCE.md)。ESP-IDF 5.4.4，classroom.bin SHA-256 `ca6932987ab2a6da5d072d5761621f67374887e820a2c78a914a1dfaad9d2319`，本轮未重编或刷写 |
| 本轮开始时 | 第 15 周已有本地改动，SHA-256 前 12 位为 main.c 7a0a0252f33c、app.py f2e6b883f995、tasks.py f4047a61e589、assistantSession.js 330d2e16351f、visualEvents.js 99bef23cfc0a |
| 本地候选代码 | [SYB dd59fea](https://github.com/HHH-ZZZ000/SYB/commit/dd59fea8a1d4a7898b473fe2df11b2e950cbc360)，含 REMOTE-02 未提交源文件、前轮取消及本次增量。Edge 执行 Web 模块，Windows 主机 Python 3.11.1、Flask 3.1.3、SQLite 3.39.4，临时库 schema 10 |
| 推理 | 本机 CPU 跑 OpenCV 4.10.0 BRISQUE LIVE-R2，模型和范围文件校验见[实现](../../../server/vision_model.py)。只估计失真，未训练新模型。文字为规则解析；教学环境未启用主机视觉，板端 ESP-DL 与灯效待验 |
| 教学环境 | [组入口](http://123.58.43.162/groups/huchuning/)，浏览器加载远端资源，网关后为 Gunicorn/Flask，数据在 /data。最后认证记录为 schema 9。此次只读匿名 GET 首页及 api/status 均 401，不能据此判定后台运行或数据现状 |
| 最终候选 | [SYB 7f54b88](https://github.com/HHH-ZZZ000/SYB/commit/7f54b88205f6cbb6402a31232cf72eb4553f9f53) 在 dd59fea 上提取事件去重并接入 IMU 提醒和参考接口。只对本工程验收。卫安哨 P0，未来接入另议 |

演练脚本补丁 [2055a54](https://github.com/HHH-ZZZ000/SYB/commit/2055a54d0985c42ac766ee646926dba26cfe7642) 仅为回环演练增加模拟标记和合成图像来源。已用 Edge 核对标识及完整恢复流程，应用代码仍为 7f54b88。

## 可复现的运行记录

在 IMU_Web_System 根目录执行以下命令。测试写入临时目录。命令行会打印模拟标志、任务和交互编号、时刻、图片哈希、模型版本、推理编号和完整性结果。每次生成的编号不同。

```powershell
$env:PYTHONPATH = 'server'
& .\.venv\Scripts\python.exe -B tests/course_acceptance.py
& .\.venv\Scripts\python.exe -B tests/course_acceptance.py --week9
& .\.venv\Scripts\python.exe -B -m unittest discover -s server -p 'test_*.py'
node --test tests/*.mjs tests/*.cjs
```

第一条使用合成图。第二条只适用于有本机授权原图 #8 的环境，启动前核对哈希，不会从网络下载或用合成图替代缺失原图。图像经模拟上传，任务时间是回放时间。真实拍摄和真实传输依据原记录单列。

| 用例 | 本轮实际记录 |
|---|---|
| 正常任务 | 回放组交互 76550192-ecda-4553-8a27-a92c16be6b17 → 任务 561eb4c5-0a89-4f30-8811-e5be3c604908 → 领取、RUNNING、重复回执、上传两次 → SUCCESS，只有样本 #2。输入为合成三轴 |
| 异常与恢复 | bb494e16… 取消后迟到上传 409，33604ea1… 满 30 秒未领取转 TIMEOUT。补传重复提交只入历史 #1。随后新任务成功。[确定性故障表](../week-15/WEEK15_REPORT.md) |
| 真模型运行 | 第 9 周 #8 原 JPEG SHA-256 `17bb030016e8efeac18e696dd2bdc06228ac4a3d2a11813c5fe9a57dc507d582`。模拟服务停用返回 503，恢复后推理 102a5708-5d99-48b4-9957-aeab454a70da，55.4669，未知，流水线单次 111.29 ms。重送同一请求只存一行。另一组合成图为 41.2542，未知 |
| 页面和日志 | 设备失败 → 手动重拍 → 真实模型拒识 → 忽略 → 重查不再打扰。记录了首次加载失败和修改，详见[第 16 周](../week-16/WEEK16_REPORT.md)。同伴样本缺失 |
| 完整回归 | Python 161/161，Node 146/146，含参考接口 4 项。此前 Python 182 次中有 160 个不同 ID，改用模块导入避免 11 个图像用例各重复两次，新增一个并发重放用例。关闭静态首页测试响应，最终未见原资源警告 |
| 数据库 | 本地正式库只读 schema 8；留存的 REMOTE-02 快照 schema 9，哈希与实物报告相符。用 SQLite backup 再复制至临时目录，按教学 DELETE 模式升级至 10。三者 integrity_check 均 ok，外键错误 0。升级前后逐行相等：sensor_data 720，sample_delivery 720，tasks 2，task_running_times 1，image_records 1，vision_inferences 和 vision_feedback 各 0。未修改原库 |
| 实体 | 仅枚举到 COM3，未开启串口或操作硬件。12-15 真板 QMA6100P → Wi-Fi → 网关 → SQLite → 浏览器的 711 条实时、9 条补传及 1 张 OV2640 图片为历史实测。RAM 掉电不保留，图像时钟差约 0.54 秒，不能用来证明亚秒延迟 |

## 现场执行单与剩余问题

1. **环境与版本**　先记录 Git 提交、板卡标签、固件校验值、实际 API 位置和数据库版本。新版需在获准环境使用配套前后端。当前教学版无新版取消和去重，不能直接当成候选版。若要在教学网关验新版，按[部署说明](../../../deploy/classroom/README.md)停服、备份应用与数据库及图片、核对文件、增量更新、回读、启动、复查历史行与外键。失败时停服恢复配套备份，保留失败后的数据副本。此次没有部署、覆盖数据库或变更固件。
2. **正常实物**　在获准的非隐私测试时段按[USB 操作](../../../device/README.md#教学服务器会话)登录现有教学固件。普通浏览器直开组入口，核对历史 #262 和图片 #1 是否保留，记录原生 Origin 与登录结果。轻转板卡并比对三轴，再按 MENU 一次，记录实体灯、请求号、RUNNING、采样 ID 和界面。对无人物测试卡按需单拍，核对 JPEG 哈希、任务和图片 ID。教学 HTTP 不加密，勿将口令入日志。
3. **异常与恢复**　仅在获准隔离链路暂停设备轮询，创建 A 并取消，创建 B 等满 30 秒再恢复。确认两者都未执行，补传进入历史，发 C 完成新采集。另测领取后取消、丢回执重送，保留第一次状态与重复结果。已获 RUNNING 确认后设备可能继续动作，须分开检查物理动作和服务端拒收。若现场无法安全隔离，运行上方软件脚本，登记待补验。测试后按 Ctrl+C 注销。
4. **模型与交互**　用本机脚本现场核对真模型版本、拒识及恢复，旁注输入来源。有本地真板接口时再跑新单拍到模型的同版闭环。真人 ASR/TTS 需自愿和安全上下文。未获板端模型版本与实测回执时不申报板端推理。
5. **个人与联合评价**　运行[IMU 参考接口和练习](../week-17/WEEK17_REPORT.md)，现场解释一次拒绝迟到事件的判断。按[同伴协议](../week-16/WEEK16_REPORT.md)补测。模型组核对输入、版本和拒识，端侧核对硬件、动作和计时，交互组核对意图、回执与误触发。按同一任务号登记结果、问题责任和补验日期，各课独立评价，待教师签认。

## 个人贡献与后续接口

本轮由 Codex 协助实现和验证。个人可据代码说明 [任务创建和终态](../../../server/tasks.py)、[写入时限](../../../server/database.py)、[助手隔离](../../../web/services/assistantSession.js)、[参考演练](../../../tests/course_acceptance.py)与 IMU 内部去重接口。未将自动生成的修改记为本人独立答辩或同伴反馈。下一阶段优先核实真实闭环、模型对半遮挡的漏检、上下文证据来源与过期时间，以及未来接入其他设备时序号重置后的去重策略。
