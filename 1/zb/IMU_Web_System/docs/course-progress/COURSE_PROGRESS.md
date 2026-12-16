# 18 周课程进度

原复核日期为 2026-12-11（北京时间），代码基线为 `e081bc2`。追加 [SYB-REMOTE-01](week-14/REMOTE_01_EVIDENCE.md) 真板记录，基线 `c9309b0` 加上传连接修正。依据公开 V2.1 修订建议稿，正式成绩由教师确认。局域网与远端环境分别验收。[课程标准](https://ai.openkub.com/courses/ai-interaction-ux/#standard) · [授课计划](https://ai.openkub.com/courses/ai-interaction-ux/#plan)

| 周 | 学习任务 | 当前进度 | 已验证与待完成事项 |
|---|---|---|---|
| [1](https://ai.openkub.com/courses/ai-interaction-ux/#week-01) | 传感采集与 Web 展示 | 实物链路已验，直接浏览器登录待验 | 局域网 #1106。远端 720 条，网页经临时本机转发，#262、#263 与串口及远端库一致。[远端实物报告](week-14/REMOTE_02_EVIDENCE.md) |
| [2](https://ai.openkub.com/courses/ai-interaction-ux/#week-02) | 远程采集和结果反馈 | 现版真板已验 | 历史本地真板任务关联成功，现版命令、回执和超时有软件覆盖。远端采集和领取前超时已验，断电待验。 [协议和实测](../../server/TASKS.md) |
| [3](https://ai.openkub.com/courses/ai-interaction-ux/#week-03) | 按键与实体反馈 | 部分完成 | MENU 触发 #808，人工确认闪烁后亮约一秒。教学求助、同伴远端回应与取消闭环待完成。 [早期周任务记录](WEEKS_01_09.md) |
| [4](https://ai.openkub.com/courses/ai-interaction-ux/#week-04) | 自然语言查询与采集 | 部分完成 | 中文规则解释、参数澄清、查询和采集分流通过软件验证。授权运行时语言模型接入待完成。 [助手](../../server/ASSISTANT.md) |
| [5](https://ai.openkub.com/courses/ai-interaction-ux/#week-05) | 按键说话与播报 | 已实现，真人待验 | 浏览器语音输入、TTS、文字回退与权限异常有软件覆盖，需在安全上下文复查真人识别及听感。 [助手](../../server/ASSISTANT.md) |
| [6](https://ai.openkub.com/courses/ai-interaction-ux/#week-06) | 澄清与停止 | 部分完成 | 当前轮隔离、停止播报、服务端取消与迟到回复屏蔽通过软件验证。真人语音取消时序和真板联调待验。 [助手](../../server/ASSISTANT.md) |
| [7](https://ai.openkub.com/courses/ai-interaction-ux/#week-07) | 按需环境拍照 | 局域网和远端实物已验 | 远端 2 个成功图像任务，320×240 JPEG，文件与 HTTP 回读一致。板端与服务器有时钟差。[远端实物报告](week-18/WEEK18_REPORT.md) |
| [8](https://ai.openkub.com/courses/ai-interaction-ux/#week-08) | 视觉推理与可理解反馈 | 部分完成 | 近端 BRISQUE 真模型、拒识、纠正与重拍关联已验，有半遮挡漏检反例。可靠遮挡识别与课程认可待补。 [视觉](../../server/VISION.md) |
| [9](https://ai.openkub.com/courses/ai-interaction-ux/#week-09) | 视觉事件与主动询问 | 部分完成 | 确认、忽略、冷却及历史真实重拍有记录。同版本真人语音、实体联调和首次同伴原始记录待补。 [视觉事件](../../server/VISUAL_EVENTS.md) |
| [10](https://ai.openkub.com/courses/ai-interaction-ux/#week-10) | 区分观测与当前状态 | 部分完成 | 多源状态页、独立年龄、来源标注与 no_fix 教学回放已实现。真实串口样本进隔离库与页面已验证。真实 GNSS、热点直传和个人迁移待验。 [交付与证据](week-10/WEEK10_REPORT.md) |
| [11](https://ai.openkub.com/courses/ai-interaction-ux/#week-11) | 多源证据与交互上下文 | 部分完成 | 三层上下文、规则版本、来源时间窗及冲突处理经软件和回放复核。真实多源联调及个人迁移待补。 [交付与证据](week-11/WEEK11_REPORT.md) |
| [12](https://ai.openkub.com/courses/ai-interaction-ux/#week-12) | 用户纠错与后续提醒 | 部分完成 | 五类反馈、去重、暂缓、撤回和版本回退已用软件和浏览器验收。独立工程迁移及现场验收待补。 [交付与证据](week-12/WEEK12_REPORT.md) |
| [13](https://ai.openkub.com/courses/ai-interaction-ux/#week-13) | 目标端推理与联网服务 | 部分完成 | 边缘主机实测，ESP-DL 构建有记录，真板远端三轴和单拍已验。真板推理、灯效和联网增强仍待验。[交付](week-13/WEEK13_REPORT.md) |
| [14](https://ai.openkub.com/courses/ai-interaction-ux/#week-14) | 断网提示和恢复补传 | 部分完成 | 局域网满载、溢出和真实丢回执重试已验。远端断连后 5 条补传、队列排空、同 ID 重送去重已验。未登录时命令过期已验，长断网待补。[报告](week-14/WEEK14_REPORT.md) |
| [15](https://ai.openkub.com/courses/ai-interaction-ux/#week-15) | 重复、迟到和过期任务 | 部分完成 | 本地取消、重复创建、期限、乱序、服务停用恢复及模型回放已验。同版本教学环境和真板已验，RUNNING 确认后无法物理中断。[报告](week-15/WEEK15_REPORT.md) |
| [16](https://ai.openkub.com/courses/ai-interaction-ux/#week-16) | 任务与数据评估体验 | 部分完成 | 已对照第 9 周工程记录并完成浏览器演练。未取得首轮同伴原始表，本轮实际参与者 0 人。[报告](week-16/WEEK16_REPORT.md) |
| [17](https://ai.openkub.com/courses/ai-interaction-ux/#week-17) | 项目改进与个人迁移 | 部分完成 | IMU 内部事件去重与参考接口 4/4，个人练习待本人操作。卫安哨 P0 只读，实际接入不在本轮范围。[报告](week-17/WEEK17_REPORT.md) |
| [18](https://ai.openkub.com/courses/ai-interaction-ux/#week-18) | 现场验收和联合复盘 | 部分完成 | 候选代码、合并报告、贡献索引和补验单已归档。REMOTE-03 教学部署和真板联调已验，812 条三轴、2 张照片。浏览器直登、同伴记录与教师评价待补。[报告](week-18/WEEK18_REPORT.md) |

第 1～14 周保留各阶段的实物与软件记录。12-16 第 15～18 周完成可在本地执行的加固、回放、体验演练和内部参考验证。后端 161/161，前端 146/146。课程最终认定待现场验收。[验证清单](VERIFICATION_CHECKLIST.md)
