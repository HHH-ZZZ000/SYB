# 远程采集任务与取消

用户在设备监控页点击“采集一次最新数据”后，服务器创建 UUID4 任务；设备领取命令并回报 RUNNING；原有 `sensor_task` 再读一次 QMA6100P；设备带 `request_id` 上传结果。服务器在同一 SQLite 事务中写入新采样并把任务置为 SUCCESS，Web 查询该任务的关联记录。普通周期采集、上传和实时显示继续运行。

```text
Web POST /api/task/create → PENDING
  → ESP32 GET /api/device/command → SENT
  → ESP32 POST /api/device/task/<request_id>/status (RUNNING)
  → sensor_task 收到内部采集请求 → QMA6100P 新读取
  → ESP32 POST /api/upload (带 request_id)
  → SQLite 同一事务 INSERT sensor_data + UPDATE tasks → SUCCESS
  → Web GET /api/task/<request_id> → 显示 result_sample_id 对应的采样
  PENDING 满 30 秒 → TIMEOUT
  SENT 超过 30 秒 → TIMEOUT
  RUNNING 超过 60 秒 → TIMEOUT
  PENDING / SENT / RUNNING → Web 主动取消 → CANCELLED
```

传感器读数失败、内部等待超时或确认上传失败时，设备尝试回报 FAILED。设备不直接设置 SUCCESS；服务器只在收到有效、匹配 RUNNING 任务的新采样并成功提交时设置 SUCCESS。服务器独立检查 SENT / RUNNING 期限，不依赖设备主动回报。

## 数据库与迁移

本地代码 schema 10。启动时在事务内重建旧版任务表以扩展状态约束，保留自增序列、任务编号、历史结果、运行计时和视觉关联，提交前检查外键。迁移前先停服备份库和图像目录，若需退回旧程序请配套恢复旧备份。第 14 周远端记录仍为 schema 9。[图像协议](IMAGES.md) · [升级验证](../docs/course-progress/week-15/WEEK15_REPORT.md)

| 字段 | 说明 |
| --- | --- |
| `id` | 自增主键 |
| `request_id` | 服务器生成的小写标准 UUID4，唯一 |
| `device`、`action` | 设备 ID、`capture_once` |
| `status` | PENDING、SENT、RUNNING、SUCCESS、FAILED、TIMEOUT、CANCELLED |
| `created_at`、`sent_at`、`finished_at` | Unix 秒时间戳，尚未发生时为 null |
| `error` | 失败原因，可空 |
| `result_sample_id` | 成功采样的唯一外键，引用 `sensor_data.id` |

`request_id` 无需重复写入 `sensor_data`：由任务的 `result_sample_id` 唯一关联。带任务编号的上传在 `BEGIN IMMEDIATE` 事务内先验证设备和 RUNNING 状态，再插入采样、更新任务；任一操作失败，两项都回滚。相同上传重试返回原采样 ID，不再插入或重复推送；同一 UUID 携带不同采样内容会返回冲突。正式 `server/sensor.db` 只会在正常启动服务时执行迁移；实机验收使用独立 SQLite 文件。

版本 5 新增辅助表 `task_running_times(request_id, started_at)`，用任务 UUID 持久记录首次进入 RUNNING 的 Unix 秒时间。`sent_at` 继续表示首次下发时间，`finished_at` 仍只在终态写入。已有版本 4 的 RUNNING 任务缺少真实起算时间，迁移时从启动时刻给予完整的 60 秒宽限期，避免把可能刚开始执行的任务立即判为超时。

## 自动超时

正式服务启动时创建守护线程 `task_timeout_worker`，启动后立即检查，此后每 5 秒检查一次。SENT 使用 `sent_at`，超过 30 秒转 TIMEOUT；RUNNING 使用辅助表中的 `started_at`，超过 60 秒转 TIMEOUT。两种转换都写入 `finished_at` 与 `error: "task timeout"`，并在事务提交后记录 UUID、原状态、TIMEOUT 和 UTC 时间。重复 RUNNING 回执不会重置计时。

后台扫描也检查 PENDING，满 30 秒仍未领取时转 TIMEOUT，原因为 `command_expired_before_dispatch`。设备领取前仍检查该设备的待领命令。设备回执、取消、三轴与图片写入在 `BEGIN IMMEDIATE` 后先检查对应任务期限，已过期则只提交 TIMEOUT 并返回 409。隔离测试默认不启动后台线程。

## 接口

`POST /api/task/create`，JSON `{"device":"ESP32-S3-EYE","action":"capture_once"}`。成功为 HTTP 201，返回 `{"request_id":"<UUID4>","status":"PENDING"}`。助手可附加 UUID4 字段 `interaction_request_id`。三轴与图片均在写事务内按交互编号查询，设备和动作一致则重放原任务，返回 200、原编号、当前状态及 `replayed:true`。设备或动作冲突、历史编号有歧义返回 409。单拍仍需先通过在线检查。未带交互编号的旧客户端每次创建独立任务。仅此接口把显示名 `ESP32-S3-EYE` 映射到固件 ID `ESP32_S3_EYE`。

`POST /api/task/<request_id>/cancel` 使用任务编号和 JSON `{"device":"ESP32_S3_EYE"}`，支持三轴和单拍。成功返回 HTTP 200，包含 `request_id`、`device`、`status:"CANCELLED"` 及布尔值 `dispatched`。重复取消保留首次结束时间。设备不匹配、已成功、已失败或已超时均返回 409。教学版沿用网页 Origin 校验。

取消先提交时，未下发任务不能再领取，已下发任务的后续回执、采样和图片均返回 409。结果先提交则保留原记录。已下发只表示服务端提交了领取状态，设备可能已开始动作，取消不能保证硬件立即停止。周期上报独立运行。

`GET /api/device/command?device=ESP32_S3_EYE`，原子领取该设备最新的 PENDING 任务并置为 SENT，返回 `{"request_id":"<UUID4>","command":"capture_once"}`；没有任务时返回 `{"command":"none"}`。已领取的任务不会再次下发；其他设备不能领取。

`POST /api/device/task/<request_id>/status`，JSON `{"device":"ESP32_S3_EYE","status":"RUNNING"}` 或 `{"device":"ESP32_S3_EYE","status":"FAILED","error":"capture_timeout"}`。成功为 HTTP 200，返回 `request_id`、`status`。仅允许任务所属设备报告 RUNNING / FAILED；完全相同的回执可安全重试。不能用此接口直接报告 SUCCESS。

`POST /api/upload` 保留原字段和响应；`request_id` 为可选字段。普通周期上传发送 `"request_id":null`，旧客户端省略该字段也继续有效。远程采集发送任务 UUID4。有效关联上传成功为 HTTP 201，返回原有 `ok`、`id`、`device`，并包含 `request_id`、`status:"SUCCESS"`。

`GET /api/task/<request_id>` 返回任务字段；SUCCESS 时另有 `result` 对象，其 `id` 等于 `result_sample_id`，内容直接来自该条 `sensor_data`。查询不会拿最新的周期采样充当任务结果。Web 每秒查询活动任务，刷新页面后恢复最近任务编号；完成后停止轮询。
任务超时后，原查询接口返回 `status: "TIMEOUT"`、`error: "task timeout"` 和 `finished_at`；现有页面会显示任务超时及原因，无需新增 Web 接口。

输入格式错误为 400，任务不存在为 404，设备不匹配、非法状态迁移或同 UUID 不同采样为 409，不支持的 Content-Type 为 415。原有上传还保留已有请求大小与测试隔离限制。

## 设备实现

`command_task` 独立轮询，优先级 3、栈 8192 字节。领取任务后先用自己的 HTTP client 报告 RUNNING，再把 UUID 放进独立采集请求队列。优先级 5 的原 `sensor_task` 仍是唯一使用 QMA6100P 驱动的任务：收到内部请求后在正常读取路径完成一次新采样，同时保留周期采样队列。命令任务等待对应 UUID 的采集结果，使用独立 HTTP client 上传；失败时尝试回报 FAILED。状态回执和任务上传在网络异常时最多重试 5 次，并复用相同请求内容。原 `uploader_task` 与相机任务不参与命令流程。

## 历史验证

本节记录第 2 周当时的测试和实物条件。当前回归及教学环境待验见[验收清单](../docs/course-progress/VERIFICATION_CHECKLIST.md)。

在项目根目录运行：

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s server -v
node --test tests/test_dashboard.cjs
```

专项测试覆盖状态合法性、设备归属、旧版及 null 上传兼容、提交失败的事务回滚、重复上传幂等、重启后查询和并发重试。浏览器测试覆盖按钮重复点击、任务状态/结果显示、查询失败恢复、刷新后恢复。软件夹具不能替代真实传感器验证。

Phase 4 的隔离测试验证 30/60 秒边界、重复 RUNNING 回执不延期、SUCCESS/FAILED 终态保持、超时后迟到回执及采样被拒绝、版本 4 RUNNING 任务迁移宽限期，以及服务重启后后台线程自动检查。后端完整测试共 69 项、Web 测试共 8 项通过，其中新增的 Web 断言确认 TIMEOUT 与 `task timeout` 正确显示，并停止该任务的轮询。本阶段没有重新烧录或测试硬件。
另在正式版本 3 数据库的副本上完成 3→5 迁移，逐行核对 77,759 条 `sensor_data` 历史记录完全一致；正式数据库文件未被测试写入。
使用 Phase 3 的版本 4 实机测试数据库副本做 4→5 迁移，逐行核对 2,459 条采样及原任务记录不变；SUCCESS 任务仍关联原记录 `#1266`。

### 2026-09-23 实机验收

ESP-IDF 5.4.4 构建通过；备份旧应用后仅向 COM3 的 ESP32-S3 应用分区 `0x10000` 烧录新固件，校验通过。隔离服务与数据库接收真实设备的局域网上传。
服务器完整测试 64 项、Web 测试 7 项均通过；驱动源文件及正式 `sensor.db` 的 SHA-256 与修改前一致。

- 网页创建 UUID `8e1178e7-f1ee-4bc6-add8-2eaa325a4fb9`；服务记录 PENDING → SENT → RUNNING → SUCCESS。
- 串口记录领取同一 UUID、RUNNING 确认、内部请求入队、`sensor_task` 新采样、关联上传及 SUCCESS 确认。单调时钟 `queued_us=19358239847`，`sampled_us=19358249199`，证明读取发生在内部请求之后。
- 关联记录为 `sensor_data.id=1266`，X/Y/Z 分别 `-0.03882/0.66626/0.71240 g`；数值与设备上传正文完全一致，任务 `result_sample_id=1266`。网页显示同一 UUID 和记录编号；刷新后仍可查询结果。
- 之后仍观察到大量 `request_id:null` 的真实周期上传，且对应 HTTP 201。该实机测试未注入假采样或更改正式数据库。

### 当前限制

- SENT 表示服务器已提交领取状态。若领取响应丢失，设备收不到命令，现有一次领取规则不会重发。
- 只读查询可能在两次扫描间仍显示活动状态。迟到写入会触发期限检查，重启后后台线程也会补查。
- 如果 RUNNING 已确认而设备之后失去网络，FAILED 回执也可能发不出去；超过 60 秒后服务器会将该任务置为 TIMEOUT。
