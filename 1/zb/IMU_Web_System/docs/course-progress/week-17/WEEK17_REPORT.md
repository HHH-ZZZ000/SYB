# 第 17 周 · IMU 内部事件去重与迁移方案

[任务卡](https://ai.openkub.com/courses/ai-interaction-ux/#week-17) · [体验证据](../week-16/WEEK16_REPORT.md) · [版本索引](../week-18/WEEK18_REPORT.md)

**已完成**　按重复执行风险、错误原因误导、首次推理失败依次修复。IMU 内部去重模块由现有提醒和参考接口共用，4 项测试通过。**进行中**　个人讲解和修改练习。**未验证**　真实 UART、手机送达、重启后防重。**外部条件阻塞**　卫安哨处于 P0，只读。实际接入不在本次交付范围，个人抽测待教师组织。

## 一个模块的输入、状态和输出

候选版本 [SYB 7f54b88](https://github.com/HHH-ZZZ000/SYB/commit/7f54b88205f6cbb6402a31232cf72eb4553f9f53)。所有交付文件在 IMU_Web_System 内，参考接口不依赖其他仓库、不连接设备、不外发通知。

| 环节 | 原 [VisualEventLog](../../../web/services/visualEvents.js) | 提取后 [EventHistory 和 createFaultReceiver](../../../web/services/eventDedup.js) |
|---|---|---|
| 输入 | device_id、事件类型、图像任务等证据 | device、fault、eventId、seq、open 或 resolved |
| 判断 | identity → suppression → shown | receive 先验字段，再查编号和序号，最后判断是否新一次故障 |
| 状态 | 标签页最近 200 个提醒键、冷却和偏好 | 进程内最近 200 个消息键，各设备各故障独立记录最新序号和状态 |
| 输出 | 是否展示一次询问 | notify 和 reason，测试只观察返回值 |
| 异常 | 已展示则抑制，不自动重拍 | invalid、conflict、duplicate、late 不修改状态。持续故障更新序号但不重复提醒 |

**代码对照**　原 shown(event) 通过 retain 更新 Map。现在调用 EventHistory.remember，读取和保存仍用原键值对格式。参考接口复用同一个类，额外比较消息序号和故障状态。可运行 `git diff dd59fea 7f54b88 -- web/services/visualEvents.js web/services/eventDedup.js` 核对。

**关键改动**　仅去重消息编号仍会对每次心跳生成的新编号反复提示。现在只有首次进入 open 才通知，恢复后的旧 open 也不能覆盖更新的 resolved。参考协议要求同一来源序号持续递增，当前没有跨进程存储，不可直接当作实际告警系统使用。

## 复现与独立修改

**12-16 联合核对**　教学站点认证读取 eventDedup.js 返回 200，字节与候选版相同。取 [REMOTE-03](../week-18/WEEK18_REPORT.md) 的真实补传 #752 和同载荷重送回执，在本机 Node 用 device 与 observation_id 组成键，依次调用 EventHistory.has，首次用 remember 保存。实得 first → duplicate，仅留 1 个键，见本机 `.qa/remote-03/after/event.log`。该步骤验证共享类处理真实编号的能力。数据库去重由后端独立完成。未把 Wi-Fi 断线当作 UART 故障，未接入其他项目。

```powershell
Set-Location D:\SYB\1\zb\IMU_Web_System
node --test tests/test_event_dedup.mjs
```

[用例](../../../tests/test_event_dedup.mjs)实跑输出为 `new_fault → duplicate → ongoing → resolved → late → new_fault`。顺序 1、1、2、4、3、5，预期提醒两次，实得两次，意外提醒 0。另验无效和冲突、来源隔离、淘汰后迟到帧、原有键值格式。Node 24.24.0，4/4 通过。仅为脚本输出。

**未来接入卫安哨**　仅在日后允许开发、设备格式确定后，由适配层把非隐私的通信状态映射为 `{device:"bench01", fault:"uart_timeout", eventId:"event-1", seq:1, state:"open"}`。用新的编号和更大序号表达恢复。先在参考接收端检查重复、重启、序号回绕和通知失败，再决定是否连接实际通知渠道。不改变 P0 技术方案。

**个人练习，尚未代做**　仅修改 IMU 内部参考接口与测试。　先增加一条 bench_link_loss 首次出现、同包重送和现有 uart_timeout 彼此独立的测试，运行并保存失败。只改允许类型集合，再次运行，预期原 4 项和新 1 项通过。保留 git diff、两次输出，解释第 4 帧恢复后为何不接受第 3 帧。用[同伴任务 D](../week-16/WEEK16_REPORT.md)检验对提醒含义的理解。
