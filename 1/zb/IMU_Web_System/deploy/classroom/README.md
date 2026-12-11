# SYB-DEPLOY-01 教学服务器部署说明

**2026-12-10 启动配置复核。** 教师文档规定平台网关对本组网页及 API 执行 Basic 认证。当前本地教学代码依赖该网关，不再要求应用的 `IMU_WEB_USER`、`IMU_WEB_PASSWORD` 或 `IMU_DEVICE_TOKEN`。应用保留设备 ID 和网页写请求 Origin 校验。默认 Origin 为 `http://123.58.43.162`，默认数据目录为 `/data`，可以分别通过 `IMU_PUBLIC_ORIGIN` 和 `IMU_DATA_DIR` 覆盖。先前下文中关于应用独立认证、HTTPS 必需及旧测试结果的内容属于历史记录，使用当前源码重新打包并验证后再发布。服务器须确保容器仅通过该认证网关访问。

日期：2026-12-10（北京时间）。工程：`D:/SYB/1/zb/IMU_Web_System`。本地准备的产物包含当前工作区的第14周实现和本次部署适配。

**SYB-DEPLOY-02 预检。** 已通过经固定 ED25519 指纹校验的 SFTP 只读核对平台的 `deploy.example.json`。现有模板使用 `action=start`、`runtime=python` 和 `entry`，已将本地清单入口指定为 `launch.py`。候选包在 `.qa/deploy-02/SYB-DEPLOY-02-linux-x86_64-py312.zip`。服务器还处于 `waiting`，公开 HTTP 入口由 nginx 返回 Basic 认证挑战，直接访问给定 IP 的 HTTPS 端口失败。可信 HTTPS 入口、凭据注入及设备认证透传待教学平台确认。远端文件及运行状态未修改。

## 交付产物

- 本地压缩包 `.qa/deploy-01/SYB-DEPLOY-01-linux-x86_64-py312.zip`，**8,472,056 字节（8.08 MiB）**。解压 24,884,367 字节（23.73 MiB），共 561 个文件。
- SHA-256 为 `918e95c782082132c3cf171561c6a9db94d5e09bc3b449ddf8721e648793c348`。CRC 和归档路径检查通过。
- 根目录包含 `launch.py`、`deploy.json`、依赖版本清单。程序部分仅包含运行所需的 Flask 模块、静态 Web 文件、课程自编回放及预装 Linux 依赖。运行时无需 pip、npm 或下载。历史 SQLite、图片、固件、Wi-Fi 配置和凭据均在归档范围之外。
- [deploy.json](deploy.json) 采用 SYB-DEPLOY-02 读取到的平台样例结构。SYB-DEPLOY-01 原始压缩包仍保留其旧清单，使用新版候选包可取得修正后结构。程序入口已在本地通过 `python3 -B launch.py` 验证，远端启动行为待验。

## 部署配置

| 项 | 当前设置 |
|---|---|
| 运行环境 | CPython 3.12、Linux x86_64。归档中的 Pillow 和 MarkupSafe 是 glibc manylinux 轮子。实际使用 Ubuntu 24.04、glibc 2.39 验证 |
| 服务 | Gunicorn 1 工作进程、4 线程，监听 `0.0.0.0:8000`。关闭额外的控制套接字，工作进程心跳临时文件使用数据目录 |
| 路径 | 对外 `/groups/huchuning/`。支持代理保留或剥离前缀。静态资源、API、CSV 和 JPEG 链接均使用同一前缀 |
| 写入 | 默认 `/data/sensor.db` 和 `/data/images`。程序目录可以只读，SQLite 以空库启动并使用 schema 9 |
| 存储预算 | 主数据库 96 MiB，回滚日志另计；JPEG 目录 16 MiB，正常保留最近 8 张和有效查看期内文件。数据库或 JPEG 超出应用预算时返回 HTTP 507。历史按范围单次最多导出 5,000 条 |
| 网页认证 | HTTP Basic，涵盖页面、静态资源及网页 API。网页写请求的 Origin 须匹配公开的 HTTPS 站点 |
| 设备认证 | HTTPS Bearer，限该组的 `ESP32_S3_EYE`。设备凭据用于对时、上传、领取命令和任务回执，网页登录凭据与设备凭据独立 |

通过平台提供的私有环境变量入口设置 `IMU_WEB_USER`、`IMU_WEB_PASSWORD`、`IMU_DEVICE_TOKEN` 与 `IMU_PUBLIC_ORIGIN`。网页密码至少 16 个可打印 ASCII 字符，设备令牌使用 32–128 个 URL 安全字符。公开 Origin 填 `https://实际域名`，包含端口时须一致，尾部不带路径或斜杠。发布环境保持 `IMU_DEPLOY_LOCAL_TEST` 未设置。若平台没有经认可的密钥注入或代理鉴权方式，先解决该条件再发布。

本机开发入口仍为 `python server/app.py`，默认 5000 端口，沿用本机配置。教学模式使用出站关闭的路径：WebSocket 改为轮询，禁用服务器拉取 ESP32 连续视频及服务器 BRISQUE 推理，保留设备主动上传的单张 JPEG。文字助手仍使用内置规则。云端语言能力未配置；ASR、TTS 和 USB 推理由用户浏览器运行，受浏览器、HTTPS、设备权限及语音服务可用性影响，离线可用性需分别验证。

## 获授权后的 SFTP 发布顺序

1. 向老师获取实际 SFTP 目录、服务端指纹、`deploy.json` 样例、健康检查约定、密钥注入方式和对外 HTTPS 入口。核对公开路径、代理对 `Authorization` 的透传，以及同源路径下其他小组内容的隔离。若网页与其他不受信任的应用共享同一浏览器源，应由教学平台提供对应隔离。
2. 验证本地包哈希，在本机解压。通过 SFTP 上传解压后的运行目录内容，保持 `launch.py`、`server/`、`web/`、`vendor/` 的相对位置。若平台监视清单触发发布，在授权发布时依平台说明提交对应清单。部署包无需上传历史记录或设备私有设置。
3. 核对 `/data` 可写、Python 及 glibc 兼容。配置私有环境变量，按已确认的清单规则启动。访问公开前缀，检查未登录返回 401、登录后历史和静态资源可用，分别验证设备授权和 TLS。
4. 设备联调在后续获授权时用 `python device/configure.py --teaching --server https://实际域名/groups/huchuning`。配置工具私下提示设备令牌并写入本机私有 `config.local.h`，固件随 HTTPS 请求提交 Bearer。板卡所在网络必须可达该入口。实际服务器证书链、设备 TLS、真实采集和单图上传须走实物验收。

## 本轮验证证据

| 验证 | 结果 |
|---|---|
| 后端定向回归 | **67/67**。覆盖原本机入口、代理两种路径、授权互斥、写请求 Origin 校验、设备绑定、图像任务与前缀下载、SQLite/导出约束 |
| 前端定向回归 | **34/34**。覆盖遥测、图像任务、视觉错误表达及补传状态 |
| Linux 最终归档 | 在只读挂载与仅回环网络下，以 0.25 核 CPU、384 MiB 内存限制启动。20.32 秒完成 270 次请求，含 200 条合成观测，全部入库。请求 P95 为 15.83 ms，进程组内存峰值约 59.5 MiB，平均 CPU 0.058 核，测试数据 212,992 字节。短时测试覆盖单设备及一路轮询 |
| 浏览器回环 | 已用独立夹具加载实际历史页、执行查询、检查前缀静态资源和 CSV 链接、切换到推理能力页验证降级说明。浏览器夹具由本地代理注入临时凭据。真实拒绝与授权通过前两类 HTTP 测试独立验证 |
| ESP32-S3 | ESP-IDF 5.4.4 在隔离副本中编译普通 LAN 配置及使用测试令牌的教学 HTTPS 配置。固件分别为 `0x102200`、`0x113a70` 字节，未刷写 |

本次没有连接教学服务器或执行发布。平台清单字段、私有环境注入、正式入口证书和代理行为，以及真板到服务器链路均待现场验证。资源数据只代表本地短时合成负载。

## 本地复现

在工程根目录运行：

```powershell
$env:PYTHONPATH = 'server'
& ./.venv/Scripts/python.exe -m unittest test_classroom test_delivery test_app test_web_entry test_records test_tasks
node --test tests/test_platform.mjs tests/test_assistant_images.mjs tests/test_vision.mjs tests/test_delivery_state.mjs
```

在 Linux x86_64 的工程根目录打包。此构建阶段需能访问 Python 软件包源，生成的包自带运行依赖。

```sh
stage=$(mktemp -d)
python3 -m pip install --only-binary=:all: --no-compile --target "$stage/vendor" -r deploy/classroom/requirements.lock
python3 -B deploy/classroom/build_package.py "$stage/vendor" .qa/deploy-01/SYB-DEPLOY-01-linux-x86_64-py312.zip
```

运行 [verify_package.py](verify_package.py) 时，将解压目录设为只读，使用隔离网络和同一 cgroup 限额，并保持回环接口 `lo` 开启。脚本生成一次性凭据与数据目录，退出时停止本次服务。测试系统使用 systemd 的 `MemoryMax=384M`、`CPUQuota=25%`，以及隔离的用户、网络和挂载命名空间。
