# 第 18 周 · 最终验收报告与联合复盘

2026-12-16 · [教师 V2.1 任务卡](https://ai.openkub.com/courses/ai-interaction-ux/#week-18)公开工作稿 8bbcdbd，教学采用和成绩由教师确认。

**已完成**　SYB-REMOTE-03 教学环境增量发布、真板采集、拍照、命令去重、取消分段验证、领取前过期、断网补传和新照片本机推理。**进行中**　三课合验。**未验证**　真人语音、普通浏览器直接登录、板端推理和个人现场改动。**外部条件阻塞**　自愿同伴、首轮同伴原始资料及教师联合评价仍缺。不能判定课程整体验收通过。

## SYB-REMOTE-03 联合实测

2026-12-16 北京时间。工作区起点 `main / 7150d68`，运行代码为下表的 7f54b88。COM3 枚举为 Espressif USB 303A:1001，读到教学地址的 BASIC_READY。两份本地应用镜像与 REMOTE-02 留档 SHA-256 一致。固件要求服务端确认同一任务的 RUNNING 才开始操作，兼容本版。未读回芯片镜像，未重编、烧录、擦除或改动 NVS 配置。USB 临时登录，ESP32 直接通过 Wi-Fi 访问教学网关。下表为实物和认证 API 测试，未操作网页按钮。

### 增量发布与数据保护

1. 指纹校验后用 SFTP 备份本组入口、配置、server、web、数据库与旧照片。对比旧快照，只有原图查看保留时间变化，照片内容相同。本地数据库副本从 9 升到 10，七表逐行一致。定向执行 `python -B -m unittest test_tasks test_classroom test_delivery`（PYTHONPATH 包含 server），37/37 通过。本轮未重跑下文所列历史全量回归。
2. 预传临时文件并核对，停服确认 stopped，再下载冷备。仅原子替换 server 下 app、database、images、tasks 四个 Python 文件和 web 下 pages/Assistant.js、services/{assistantSession,assistantTools,captureTask,visualEvents,eventDedup}.js，逐个回读比对。未替换依赖及启动器，未上传数据库。启动后应用事务迁移至 schema 10。running，认证首页、状态、交付和 eventDedup.js 均 200。
3. 冷备到升级后再到实测后，sensor_data、sample_delivery 各 720 条旧行，tasks 2、task_running_times 1、image_records 1 均保留，两张视觉表仍为空。各快照 integrity_check 为 ok，foreign_key_check 无结果。原 JPEG 前后字节一致。

### 真实任务和异常证据

| 远端任务号与 request_id | 实测结果 |
|---|---|
| 3 · `518ec65a-2693-443b-84d7-7cd6c0443ed7` | 登录前取消，dispatched=false，重送仍 CANCELLED。真板上线后无下发、采样和结果 |
| 4 · `ebd3cbe6-9bed-4dc1-88f4-cfcf7d7cfbf5` | 保持板端未登录，30.836 秒后 TIMEOUT，command_expired_before_dispatch。重送仍超时，上线后 sent_at 为空，无板端动作 |
| 5 · `a37e3245-447d-483e-87b6-13c6f75687ed` | 重送创建返回同号。串口一次 CAPTURE_SAMPLE，seq 147，#731 为 (−0.41504, −0.17505, −0.90112) g。成功后再次重送仍为原任务 |
| 6 · `51cb3df5-8e19-4611-81be-231f5aab7cbc` | 重送复用任务。OV2640 0x30、PID 0x26、VER 0x42，单次 IMAGE_UPLOAD 201，图片 #2 为 320×240 JPEG，7,039 字节。认证 HTTP、SFTP 原图和库中摘要相符 |
| 7 · `291b51d9-1d1d-4208-b487-fc9efc85c8cf` | SENT 时取消，板端已收到命令。RUNNING 请求 409，串口 TASK_UNCONFIRMED、no capture started，无任务采样。服务端 CANCELLED |
| 8 · `3810cc46-33df-4404-87b7-5c4d56b932cb` | RUNNING 时取消。板端已有 ACK，实际采样 seq 211，上传及随后的失败回报各收到 409。重送创建仍 CANCELLED，result_sample_id 为空。**服务端拒收通过，已开始动作没有被中断**。周期观测独立继续 |
| 9 · `c5e00358-186f-4dcd-96e9-2de0508c4e5d` | 断网恢复后新任务 SUCCESS，串口 seq 409 对应 #758。任务 5、9 均将上传载荷和 SQL 结果逐字段核对 |
| 10 · `448c9ee3-9aa7-4cc5-8dbd-20f7d84baf30` | 第二次登录后由本人按 MENU，15:57:59.856 串口记录一次 button pressed，随后 BUTTON_TASK_CREATED、RUNNING、seq 460、SUCCESS，15:58:01.377 收到 BUTTON_TASK_SUCCESS #808。三轴 (−0.44067, 0.39453, −0.77441) g 与数据库相同。本人观察 GPIO3 闪烁后亮约一秒，符合[灯效逻辑](../../../device/main/led_feedback.c)，无仪器计时 |

**串口与持久化**　15:52:51 识别 QMA6100P 0x12、ID 0x90。对时前跳过 5 条。串口从 15:53:22.514 报告 Wi-Fi 断开至 15:53:26.414 重连相隔 3.900 秒，队列峰值 5。重连出现 ESP_ERR_HTTP_WRITE_DATA，命令轮询丢弃无效回复，上传保留原观测重试。#748～752 按原始 15:53:22～26 补传，PC 重送最后一条真实载荷获 201 和原 #752。恢复后队列 0、失败尝试 1、溢出和拒绝均 0。短断网期间远端快照仍为 online，不能据此认定页面显示了离线提示。

15:53:35 队列排空，注销成功，再读 COM3 为 BASIC_READY。两次下载一致，合计 761 条三轴、759 条唯一周期回执、9 个任务、2 张图。新增 39 条周期观测（34 实时、5 历史）逐条核对串口序号、三轴、模式和回执，另有 2 条成功任务采样。仅按任务结果外键核对按需采样，避免将同一时刻的周期数据误认为被取消的结果。

**第二次会话与最终计数**　为核对 MENU，15:57:14 重新登录，联网前 #762～765 四条按历史补传。15:58:04 确认注销，COM3 再次出现 BASIC_READY。平台 running，设备状态 offline，符合结束会话预期。最终两次快照一致，812 条三轴 = 原 720 + 80 实时 + 9 历史 + 3 任务采样。全库 809 个唯一周期回执（791 实时、18 历史）、10 个任务（5 成功、3 取消、2 超时）、2 张照片。两次会话新增的 89 条周期数据和 3 条任务结果均通过串口与 SQL 对照。见本机 menu.log、final/audit.log 与 final/status.json。

**真实模型**　用本次 #2 原始字节在 Windows CPU 调用 [predict 和 decide](../../../server/vision_model.py)，OpenCV 4.10.0 BRISQUE LIVE-R2，文件校验通过。失真分 36.9403457642 在 30～60 中间带，输出 unknown / uncalibrated_middle_band。只确认了真实输入与本地模型运行。教学版关闭视觉推理，未验证板端模型、自动联动或识别准确率。

**本机证据索引**　忽略提交的 `.qa/remote-03/` 下保留 board.log、events.log、baseline/down/recovered.json、duplicate.json、publish/session.txt、after/audit.log 和只读回查副本。按上表 UUID 联查串口、GET api/task/任务号 和 tasks 表。重验应生成新交互编号，只在同一意图重试时复用。竞态结果以实际 ACK 和采样日志为准。禁止把备份、原图或登录信息提交到 Git。

| 证据 | SHA-256 |
|---|---|
| publish/cold.db | `73326a27cded5de3b83c9e47018224665888d8d525c7db043ef0f70ae52ff2d9` |
| publish/up.db | `92247cdb4d6fa58a067b7624c084a17f577af8334c741758f3826fc67960717d` |
| after/a.db 与 b.db | `2b091a39f3c5892f38ac26a70cc999ee60fa2dd86c8864721b5b7ab1a5a77e7f` |
| final/a.db 与 b.db | `ac08207c5cc7c428e6b6d3ce110bdad33652ebf83edc14b8d9f44e0ec4bde0ce` |
| after/photo.jpg | `09c00fbb10a9ecb468c1f6a132c61f8815cecc4fe8f85fc752f98058d70f5db1` |

## 版本及运行位置

| 对象 | 版本、来源和边界 |
|---|---|
| 教学实物基线 | SYB main `aa98113` 加当时工作区，见 [REMOTE-02](../week-14/REMOTE_02_EVIDENCE.md)。ESP-IDF 5.4.4，classroom.bin SHA-256 `ca6932987ab2a6da5d072d5761621f67374887e820a2c78a914a1dfaad9d2319`，本轮未重编或刷写 |
| 本轮开始时 | 第 15 周已有本地改动，SHA-256 前 12 位为 main.c 7a0a0252f33c、app.py f2e6b883f995、tasks.py f4047a61e589、assistantSession.js 330d2e16351f、visualEvents.js 99bef23cfc0a |
| 本地候选代码 | [SYB dd59fea](https://github.com/HHH-ZZZ000/SYB/commit/dd59fea8a1d4a7898b473fe2df11b2e950cbc360)，含 REMOTE-02 未提交源文件、前轮取消及本次增量。Edge 执行 Web 模块，Windows 主机 Python 3.11.1、Flask 3.1.3、SQLite 3.39.4，临时库 schema 10 |
| 推理 | 本机 CPU 跑 OpenCV 4.10.0 BRISQUE LIVE-R2，模型和范围文件校验见[实现](../../../server/vision_model.py)。只估计失真，未训练新模型。文字为规则解析；教学环境未启用主机视觉，板端 ESP-DL 与灯效待验 |
| 教学环境 | [组入口](http://123.58.43.162/groups/huchuning/)，浏览器加载远端资源，网关后为 Gunicorn/Flask，数据在 /data。REMOTE-03 已认证复核 schema 10，网页直接登录仍待验 |
| 最终候选 | [SYB 7f54b88](https://github.com/HHH-ZZZ000/SYB/commit/7f54b88205f6cbb6402a31232cf72eb4553f9f53) 在 dd59fea 上提取事件去重并接入 IMU 提醒和参考接口。只对本工程验收。卫安哨 P0，未来接入另议 |

演练脚本补丁 [2055a54](https://github.com/HHH-ZZZ000/SYB/commit/2055a54d0985c42ac766ee646926dba26cfe7642) 仅为回环演练增加模拟标记和合成图像来源。已用 Edge 核对标识及完整恢复流程，应用代码仍为 7f54b88。

## 本地软件与模拟演练记录（REMOTE-03 之前）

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

1. **环境与版本**　按上方 REMOTE-03 实测核对服务器与固件。既有部署无需重做。旧打包件缺少本次增量，不能直接降级或覆盖正式数据库。见[部署说明](../../../deploy/classroom/README.md)。
2. **普通浏览器补验**　在获准的非隐私测试时段按[USB 操作](../../../device/README.md#教学服务器会话)登录现有教学固件。普通浏览器直开组入口，核对历史 #262 和图片 #1 是否保留，记录原生 Origin 与登录结果。查看 #808 与图片 #2，记录网页显示与任务关联。MENU、灯效和单拍已单独验过。教学 HTTP 不加密，勿将口令入日志。
3. **异常与恢复**　短断网、取消和未登录时过期见上表。长断网待补验。在独立测试网络保持 USB 供电，让测试接入点离线超过 30 秒。经另一网络创建采集命令，等到 TIMEOUT 再恢复接入点。对照串口确认旧命令无采样、历史补传排空、新任务能执行。不得中断共用网络。测试后按 Ctrl+C 注销。
4. **模型与交互**　用本机脚本现场核对真模型版本、拒识及恢复，旁注输入来源。有本地真板接口时再跑新单拍到模型的同版闭环。真人 ASR/TTS 需自愿和安全上下文。未获板端模型版本与实测回执时不申报板端推理。
5. **个人与联合评价**　运行[IMU 参考接口和练习](../week-17/WEEK17_REPORT.md)，现场解释一次拒绝迟到事件的判断。按[同伴协议](../week-16/WEEK16_REPORT.md)补测。模型组核对输入、版本和拒识，端侧核对硬件、动作和计时，交互组核对意图、回执与误触发。按同一任务号登记结果、问题责任和补验日期，各课独立评价，待教师签认。

## 个人贡献与后续接口

本人完成静物场景确认、MENU 按键和灯效观察。Codex 协助实现与验证、增量发布和日志核对。个人可据代码说明 [任务创建和终态](../../../server/tasks.py)、[写入时限](../../../server/database.py)、[助手隔离](../../../web/services/assistantSession.js)、[参考演练](../../../tests/course_acceptance.py)与 IMU 内部去重接口。未将自动生成的修改记为本人独立答辩或同伴反馈。下一阶段优先核实浏览器端闭环、模型对半遮挡的漏检、上下文证据来源与过期时间，以及未来接入其他设备时序号重置后的去重策略。
