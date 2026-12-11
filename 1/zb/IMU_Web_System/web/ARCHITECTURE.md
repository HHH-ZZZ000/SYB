# Web 架构与数据流

应用由 [index.html](index.html)、[app.js](app.js) 和 [Hash 路由](router.js) 组成。浏览器直接加载 ES Modules 和随包 ECharts 5.6.0。`package.json` 为 Node 回归声明 ES Module 类型。

| 路由 | 内容 |
|---|---|
| `#/dashboard` | 服务器与设备概况、在线数量、累计采样 |
| `#/monitor` | 设备与任务、接收/待发/补传状态、摄像头 |
| `#/realtime` | 至多 2,000 条共享缓存中的实时样本，曲线窗口和轴可配置 |
| `#/sources` | 多源观测、原始时间、年龄、规则与标记回放 |
| `#/history` | 历史查询、分页、排序与 CSV |
| `#/assistant` | 查询、采集、单拍、推理反馈和提醒设置 |
| `#/inference` | 本地 USB 目标端推理及服务能力说明 |
| `#/settings` | 本机偏好和设备信息 |
| `#/cameras` | 保留可直接访问的相机路由，当前导航不单列 |

路由按需导入页面。卸载会注销订阅和页面计时，释放图表和视频。共享 [TelemetryStore](services/telemetry.js) 用设备与请求版本隔离迟到结果，以记录 ID 去重。局域网版优先使用 WebSocket，并在失败时退回增量查询。教学版使用 HTTP 轮询。[教学部署差异](../deploy/classroom/README.md)

实时查询使用 `/api/history?live=1`，设备状态根据最近实时接收时间判定，超过 10 秒显示离线。网络失败时保留已有数据显示并区分服务状态。历史查询按服务器接收时间筛选，原始观测时间与补传接收时间可分别查看。实时曲线从实时样本构造，补传仅进入历史。[数据模型](models/Device.js) · [交付状态](models/deliveryState.js)

教学版由服务端注入部署前缀与运行模式，[appPath](lib/appPath.js) 和 [ApiClient](services/api.js) 统一处理静态与 API 路径。已有图片、CSV 和遥测链接也尊重该前缀。浏览器只走同源；由教学网关完成 Basic 认证。

## 接口与状态

- `GET /api/devices` 读取库存及默认板卡。传感器值缺失时保留空值。设备的在线状态与相机模式独立，相机支持待确认、按需成功、预览中及不可用。
- `GET /api/records` 按北京时间范围搜索服务器接收时间，每页 1–100 条，可用相同筛选参数导出。教学版单次导出上限 5,000 行。[历史服务](../server/records.py)
- `GET /api/observations` 返回各来源可用性、时间与当前状态。规则负责冲突解释和信息追问。教学回放有单独标识，真实 GNSS 尚未接入。[多源状态](models/sourceState.js) · [规则](models/interactionContext.js)
- `GET /api/delivery` 分列设备报告和服务器提交回执，设备断网时网页只能展示最后一次上报的队列状态。USB `queue-status` 可读取板端现场值。[交付组件](components/DeliveryPanel.js)
- 用户设置及 W12 提醒偏好属于浏览器。设置中的用户显示字段不承担登录认证。自然语言、任务和图像关联由同一助手会话入口处理。[助手协议](../server/ASSISTANT.md)

旧六模块阶段的浏览器记录保留在本机 `.qa/module-upgrade/`，其测试数和页面数量属于历史版本。当前回归与证据见[验证清单](../docs/course-progress/VERIFICATION_CHECKLIST.md)。
