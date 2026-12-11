# SYB-W12 交付报告

2026-12-11 复核。五类反馈与回退的定向回归、浏览器证据见下文。真人语音、实体联调和独立工程迁移仍待验。[当前进度](../COURSE_PROGRESS.md)

2026-12-10，北京时间。工程 `D:/SYB/1/zb/IMU_Web_System`，基线 `main/c825b45`。

**第 12 周状态为部分完成。** 五类反馈、主动提醒、去重、冷却和偏好版本回退均已实现并完成本地软件验证。独立个人项目接入与现场验收待完成。

| 第 12 周任务卡要求 | 结果 |
|---|---|
| 主动询问及五种反馈 | 复用结构化视觉事件和现有图像任务，新增稍后与恢复默认。保存纠正后更新该设备后续画质规则。 |
| 同一事件重放、关闭后静默 | 同图重分析仍去重。关闭某类后收起已显示的同类弹卡，后续事件只保留结果。 |
| 短期上下文、版本与回退 | 记录冷却、暂缓、反馈和配置时间。详情可查看规则版本，能清除与回退。第 11 周上下文显示查询时所用的提醒版本。 |
| 修改前后对照 | 三张同样的输入，默认 3 次提醒，首次标记可用后 1 次，两组 0 个新任务。 |
| 个人项目迁移 | 可见设置组件及可撤回示例已验证，独立工程接入待完成。 |

[教师 V2.1 第 12 周任务卡](https://ai.openkub.com/courses/ai-interaction-ux/#week-12) · [课程 T08](https://ai.openkub.com/courses/ai-interaction-ux/#plan)

## 使用与测试

打开[隔离验收助手](http://127.0.0.1:5072/#/assistant)，展开「提醒与偏好」。选择 ESP32-S3-EYE，输入「分析图片记录 1」或使用编号 2–4。隔离页面用合成图像和模拟分数。若服务已退出，在工程根用以下命令启动。

```powershell
$env:PYTHONPATH = 'server'
& ./.venv/Scripts/python.exe -B tests/week12_browser_fixture.py
```

Node 87/87，Python 41/42，唯一失败为已知旧版 schema 断言。浏览器实际验证了延后到期、忽略、纠正影响后续提醒、关闭、清除、恢复默认、回退及同图去重。正式数据库、固件和 GitHub 均未操作。

## 修改范围

- `web/services/visualEvents.js` 处理提醒门控、反馈、版本与短期上下文。 `web/services/assistantSession.js` 管理原对话的延后与确认。
- `web/components/ReminderSettings.js`、`web/pages/Assistant.js` 和 `web/assistant.css` 提供设置、反馈入口及证据展示。
- `tests/test_visual_events.mjs` 覆盖去重、关闭、纠正前后、稍后和回退。 `tests/week12_browser_fixture.py` 提供回环验收。
- 更新课程进度、验收清单与 AI 交接。本轮停在第 12 周。

[提醒规则](REMINDER_RULES.md) · [测试记录](FEEDBACK_TESTS.md) · [个人项目迁移](PERSONAL_PROJECT_MIGRATION.md)
