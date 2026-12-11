# 18 周课程进度

复核日期为 2026-12-11（北京时间），代码基线为 `e081bc2`。依据公开 V2.1 修订建议稿，周次认定参考课程交付要求，正式成绩由教师确认。表内“历史”给出当时已实际运行的证据，后续版本及远端环境分别验收。[课程标准](https://ai.openkub.com/courses/ai-interaction-ux/#standard) · [授课计划](https://ai.openkub.com/courses/ai-interaction-ux/#plan)

| 周 | 学习任务 | 当前进度 | 已验证与待完成事项 |
|---|---|---|---|
| [1](https://ai.openkub.com/courses/ai-interaction-ux/#week-01) | 传感采集与 Web 展示 | 部分完成 | 历史局域网真 IMU 到数据库与网页已验，教学服务进程已运行。COM3 当前采样有证据，真板到教学服务器的入库和显示待验。 [实物记录](HARDWARE_HISTORY.md) |
| [2](https://ai.openkub.com/courses/ai-interaction-ux/#week-02) | 远程采集和结果反馈 | 已实现，现版实物待验 | 历史本地真板任务关联成功，现版命令、回执和超时有软件覆盖。教学服务器执行、同版本断电和超时待验。 [协议和实测](../../server/TASKS.md) |
| [3](https://ai.openkub.com/courses/ai-interaction-ux/#week-03) | 按键与实体反馈 | 部分完成 | MENU、GPIO 灯和按键触发采集已实现。教学求助、同伴远端回应与取消闭环待完成。 [早期周任务记录](WEEKS_01_09.md) |
| [4](https://ai.openkub.com/courses/ai-interaction-ux/#week-04) | 自然语言查询与采集 | 部分完成 | 中文规则解释、参数澄清、查询和采集分流通过软件验证。授权运行时语言模型接入待完成。 [助手](../../server/ASSISTANT.md) |
| [5](https://ai.openkub.com/courses/ai-interaction-ux/#week-05) | 按键说话与播报 | 已实现，真人待验 | 浏览器语音输入、TTS、文字回退与权限异常有软件覆盖，需在安全上下文复查真人识别及听感。 [助手](../../server/ASSISTANT.md) |
| [6](https://ai.openkub.com/courses/ai-interaction-ux/#week-06) | 澄清与停止 | 部分完成 | 当前轮隔离、停止播报与迟到回复屏蔽通过软件验证。真人语音取消时序和服务端取消生命周期待完成。 [助手](../../server/ASSISTANT.md) |
| [7](https://ai.openkub.com/courses/ai-interaction-ux/#week-07) | 按需环境拍照 | 已实现，历史局域网实物已验 | 历史 JPEG 下载、任务关联和相机不可用已验。当前教学环境下单拍上传与同一图片核对待验。 [按需拍照](../../server/IMAGES.md) |
| [8](https://ai.openkub.com/courses/ai-interaction-ux/#week-08) | 视觉推理与可理解反馈 | 部分完成 | 近端 BRISQUE 真模型、拒识、纠正与重拍关联已验，有半遮挡漏检反例。可靠遮挡识别与课程认可待补。 [视觉](../../server/VISION.md) |
| [9](https://ai.openkub.com/courses/ai-interaction-ux/#week-09) | 视觉事件与主动询问 | 部分完成 | 确认、忽略、冷却及历史真实重拍有记录。同版本真人语音、实体联调和首次同伴原始记录待补。 [视觉事件](../../server/VISUAL_EVENTS.md) |
| [10](https://ai.openkub.com/courses/ai-interaction-ux/#week-10) | 区分观测与当前状态 | 部分完成 | 多源状态页、独立年龄、来源标注与 no_fix 教学回放已实现。真实串口样本进隔离库与页面已验证。真实 GNSS、热点直传和个人迁移待验。 [交付与证据](week-10/WEEK10_REPORT.md) |
| [11](https://ai.openkub.com/courses/ai-interaction-ux/#week-11) | 多源证据与交互上下文 | 部分完成 | 三层上下文、规则版本、来源时间窗及冲突处理经软件和回放复核。真实多源联调及个人迁移待补。 [交付与证据](week-11/WEEK11_REPORT.md) |
| [12](https://ai.openkub.com/courses/ai-interaction-ux/#week-12) | 用户纠错与后续提醒 | 部分完成 | 五类反馈、去重、暂缓、撤回和版本回退已用软件和浏览器验收。独立工程迁移及现场验收待补。 [交付与证据](week-12/WEEK12_REPORT.md) |
| [13](https://ai.openkub.com/courses/ai-interaction-ux/#week-13) | 目标端推理与联网服务 | 部分完成 | 主机真模型在隔离网络运行，可选 ESP-DL 固件已编译，教学服务已启动。真板推理、灯效、联网增强和真实设备到远端均待验。 [交付与证据](week-13/WEEK13_REPORT.md) |
| [14](https://ai.openkub.com/courses/ai-interaction-ux/#week-14) | 断网提示和恢复补传 | 部分完成 | RAM FIFO、匹配回执、去重、时间保留和告警已实现，软件、编译与浏览器注入通过。真板断网、满队列、恢复与个人迁移待验。 [交付与证据](week-14/WEEK14_REPORT.md) |
| [15](https://ai.openkub.com/courses/ai-interaction-ux/#week-15) | 重复、迟到和过期任务 | 未完成 | 已有终态约束、事件幂等、迟到 UI 隔离与 30 秒未领命令过期。服务端取消、全任务生命周期及联合现场验收待完成。 |
| [16](https://ai.openkub.com/courses/ai-interaction-ux/#week-16) | 任务与数据评估体验 | 未完成 | 已有自动测试与历史运行数据。两轮可比较的匿名同伴测试和前后对照待完成。 |
| [17](https://ai.openkub.com/courses/ai-interaction-ux/#week-17) | 项目改进与个人迁移 | 未完成 | 已有可运行的迁移示例。独立目标工程的真实迁移、改动证据和回归待完成。 |
| [18](https://ai.openkub.com/courses/ai-interaction-ux/#week-18) | 现场验收和联合复盘 | 未完成 | 同版本现场正常与异常演示、教师确认、归档和个人贡献索引待完成。 |

第 1～14 周有 1 周具备核心历史实物验证（W7），2 周实现后待补现版实物（W2、W5），11 周部分完成。第 15～18 周均未完成。后端回归存在 3 个已知失败用例，见[验证清单](VERIFICATION_CHECKLIST.md)；这些失败与课程交付进度分别记录。
