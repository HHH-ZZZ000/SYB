# 验证清单与实测记录

2026-12-11 复核，代码基线 `e081bc2`。实物、软件回归、教学回放与部署状态分别取证。课标用例见[V2.1 授课计划](https://ai.openkub.com/courses/ai-interaction-ux/#plan)。

## 当前基线

| 验证 | 结果和范围 |
|---|---|
| 前端全量，12-11 | 138/138 通过。含遥测、任务、语音替身、图像、提醒、多源和交付状态测试。 |
| 后端全量，12-11 | 172 次执行，167 次通过、5 次失败。三个不同用例，重复导入导致一个用例计失败三次。 |
| 教学启动修复，12-10 | 后端定向 27/27，平台状态 `running`，Gunicorn 在 8000 启动。这个计数来自 DEPLOY-06 的定向测试。 |
| 网页与远端数据 | 12-11 匿名 HTTP 返回 401 Basic，使用者报告登录后可浏览，设备离线且累计 0。认证 API、SQLite 库行以及合成上传查询待独立验证。 [部署记录](../../deploy/classroom/README.md) |
| 硬件 | DEPLOY-06 在 COM3 读到连续真实三轴；未取得板端远端 HTTP 回执。远端图片和部署版本的同记录比对待验。历史局域网采集和单拍有证据。 [历史实物](HARDWARE_HISTORY.md) · [历史单拍](../../server/IMAGES.md) |
| W10～W12 | 真实 COM3 样本到隔离库与多源页、上下文回放、五种提醒反馈的软件与浏览器验证有记录。W12 当轮 Python 为 41/42，旧迁移断言失败。 [W10](week-10/TIME_PROCESSING_TESTS.md) · [W11](week-11/CONFLICT_TESTS.md) · [W12](week-12/FEEDBACK_TESTS.md) |
| W13～W14 | W13 近端 BRISQUE 在隔离网络实跑，ESP-DL 板端构建通过；W14 后端 73/73、前端 25/25、普通与含模型固件编译，以及浏览器状态注入通过。真板推理、灯效、断网满载和补传待验。 [W13](week-13/OFFLINE_INFERENCE_TESTS.md) · [W14](week-14/OFFLINE_RECOVERY_TESTS.md) |

在项目根目录使用已安装依赖的虚拟环境复现全量测试。12-11 日志保存在本机 `.qa/deploy-02/doc14-python.log` 和 `doc14-node.log`。

```powershell
$env:PYTHONPATH = 'server'
& ./.venv/Scripts/python.exe -m unittest discover -s server -p 'test_*.py'
node --test tests/*.mjs tests/*.cjs
```

### 后端失败明细

| 用例 | 期待与实际 | 次数 |
|---|---|---|
| `test_v5_migration_preserves_samples_tasks_and_running_deadlines` | 断言 v6，当前 v9，版本断言后面的内容检查未跑完。 [用例](../../server/test_images.py#L188) | 3 |
| `test_nonempty_v2_migration_keeps_every_original_value_and_id_on_restart` | 断言 v5，当前 v9，仍需完整对照迁移前后数据。 [用例](../../server/test_upgrade.py#L84) | 1 |
| `test_test_instances_ignore_production_camera_environment_and_never_discover` | 隔离相机应无 URL，发现后仍记录了夹具地址。 [用例](../../server/test_upgrade.py#L126) | 1 |

## T01–T12 现场与联调补验

| 用例 | 核验项及完成条件 |
|---|---|
| T01a / W1 | 授权网络、板卡与教学网关就绪后，改变姿态，核对串口、HTTP 201、同一 SQLite 行和网页 g 值。停发超过 10 秒时应提示离线，历史时间保留。 |
| T01b/c / W2 | 暂停周期上报后触发一次真采集，对照新样本和任务 ID。重复点击、断电和超时都需留下状态轨迹。 |
| 实体闭环 / W3 | 实际按 MENU，分别验证灯反馈、教学端接收、同伴回应和取消。 |
| T02 / W4～6 | 在 localhost 或受信 HTTPS 环境，用真人语音与文字执行查询和采集，确认听感、拒权/无声、回执与响应时序。 |
| T03 / W7～9 | 授权场景内真拍 JPEG，核对图像、拍摄时间、任务与记录。分别验证禁用、遮挡反例、人工纠正和确认后重拍。 |
| T04 / W4、8 | 验证授权模型的含糊、越权和坏结构输出，验证视觉拒识及半遮挡误判。 |
| T05 / W6、15 | 取消 A 后立即发 B，核对 A 迟到时页面和 TTS，记录取消耗时。设备取消还需后台操作证据。 |
| T06 / W1、7、10 | 使用真实源与明确标记回放比较成功、失败、未尝试和陈旧，核对各自年龄、原始观测与接收时间。 |
| T07 / W10～11 | 检查 no_fix 后最后有效位置和网络证据独立，冲突/缺源时说明待确认内容。真实 GNSS 与多源联调待验。 |
| T08 / W9、12 | 复查确认、忽略、纠正、暂缓、关闭、撤回，比较提醒和真实任务数。 |
| T09 / W13、15 | 断外网后真实板端串口运行 ESP-DL，与 GPIO 灯反馈、结果和耗时对照。 |
| T10 / W14～15 | 保持板端供电，真实断网、填满队列、恢复，比对原始时间、接收时间、回执和丢失报告。验证重复 ACK 去重与命令期限。 |
| T11 / W15 | 组合验证重复、过期、乱序、取消、重启与 ACK 丢失。现有 30 秒领取前过期有软件覆盖，服务端取消与真板恢复尚待完成。 |
| T12 / W9、16 | 两轮自愿匿名同伴执行同一任务，记录版本、尝试分母、完成、恢复、误触发、帮助次数及耗时。尚无两轮可比较原始表。 |
| W17～18 | 独立个人项目迁移、同版本现场演示、教师确认、完整归档与贡献索引待完成。 |

2026-12-09 的旧审计为 144/149 后端、119/119 Node，代码与 schema 口径见[历史项目审计](PROJECT_AUDIT.md)。老版本数字保留为审计快照。
