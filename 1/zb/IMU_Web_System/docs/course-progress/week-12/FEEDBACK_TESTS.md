# 反馈、去重、冷却与回退测试

2026-12-10，北京时间。项目基线 `main/c825b45`。输入为合成图像、模拟设备回复或固定时钟。

| 场景 | 实际结果 |
|---|---|
| 重放同一图像 | 冷却结束后再次推理仍按原观测去重，刷新记录可读，不开新任务。Node 和浏览器通过。 |
| 忽略与冷却 | Node 模拟时钟下，忽略期间同设备同类新图静默，过期后的新图可提示。同一张历史图仍去重。浏览器确认忽略后卡片收起。 |
| 修改前后对照 | 相同的 3 张不确定图像，默认配置提示 3 次，首次标为「可用」后只提示 1 次。两组均为 0 个新任务 POST。 |
| 显式纠正 | 浏览器先保存人工纠正，隔离库有 1 条纠正记录。后续另一张不确定图像静默。Node 验证再改为遮挡时，新图恢复按配置评估。 |
| 稍后 | 浏览器设 3 秒，看到「已延后至」，到期同一提醒卡重新出现。Node 验证到期前静默、设备离线或请求被替换时无旧提示。 |
| 确认与任务结果 | Node 模拟流程中，稍后和到期均为 0 个任务，随后确认创建 1 个新任务并得到该新任务关联的画质结果。浏览器验收路径只查看已有合成图像，因此 4 条种子任务仍为 4 条。 |
| 关闭、清除、默认及回退 | 浏览器关闭画质询问立即收起当前卡，新图也静默。恢复默认后未曾显示的同图可以提醒。清除偏好后重放已展示过的同图仍去重。回退 v2 生成 v4 并显示来源版本。 |

浏览器使用带模拟标识的 5072 回环服务。初次运行发现夹具模拟函数参数与既有模型接口签名不同，修正夹具后继续。随后发现浏览器原生计时器调用报错，修正后用实际 3 秒计时复验通过。[浏览器截图](browser-reminders.jpg)

```powershell
$env:PYTHON = (Resolve-Path '.venv/Scripts/python.exe').Path
node --test tests/test_visual_events.mjs tests/test_assistant_requests.mjs tests/test_assistant_voice.mjs tests/test_assistant_images.mjs tests/test_vision.mjs tests/test_interaction_context.mjs
$env:PYTHONPATH = 'server'
& ./.venv/Scripts/python.exe -B -m unittest test_vision test_interaction_context test_assistant
& ./.venv/Scripts/python.exe -B tests/week12_browser_fixture.py
```

Node **87/87**，最终浏览器计时修正后同一批再次通过。Python **41/42**，唯一失败 `test_images.py:188` 仍预期 schema 6，实际为 8，是此前已记录的迁移断言。本轮没有调整数据库结构或修复该断言。真实硬件和真人语音未纳入验证。
