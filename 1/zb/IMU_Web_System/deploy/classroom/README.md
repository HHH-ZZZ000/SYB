# 教学服务器部署

## 当前状态

| 层级 | 最近证据 |
|---|---|
| 平台运行 | 2026-12-10 22:19（北京时间）SFTP 下载的 `status.json` 为 `running`，日志显示 Gunicorn 27.0.1 在 `0.0.0.0:8000` 启动。首次发布因原示例 `server.py` 被误导入而失败，加入包标识后重启成功。 [包标识](../../server/__init__.py) |
| 网关与页面 | 2026-12-11 无凭据请求返回 HTTP 401 和组 Basic 挑战。使用者报告登录后能打开首页，设备离线、累计采样 0 条。本次未重新登录。 [教学入口](http://123.58.43.162/groups/huchuning/) |
| 数据和设备 | 网页显示的计数尚未用认证 API 与远端 SQLite 独立复核。合成数据上传查询、真实 ESP32 上传、远端 JPEG 单拍均待验。COM3 曾被动读到真实三轴串口输出。 |
| TLS 与资源 | 12-11 从本机探测该 IP 的 443 端口连接失败。SFTP 上次显示工作区使用约 24.1 MB、可用约 202 MB，远端进程实际 CPU 与内存尚未测得。 |

原始日志保存在本机忽略提交的 `.qa/deploy-02/`，主要文件为 `status06-after.json`、`runtime06-after.log`、`after06.log`。DEPLOY-06 的旧 HTTP 测试未取得可复核结果。旧版本本地受限环境压测曾完成 270 个请求和 200 条合成入库，峰值约 59.5 MiB，平均 0.058 核，P95 15.83 ms，约 20.32 秒。该记录用于容量参考，实机教学运行占用待测。

## 运行约定

| 项目 | 当前配置 |
|---|---|
| 入口与依赖 | Linux x86_64 / CPython 3.12。随包依赖经可复现版本锁构建。Gunicorn 一个工作进程、四线程、端口 8000。 [入口](launch.py) · [依赖锁](requirements.lock) |
| 目录和持久化 | SFTP 程序在 `/workspace/app`，发布配置在 `/workspace/control`。容器内程序目录只读，数据库与图片默认使用 `/data/sensor.db` 和 `/data/images`。SQLite 代码 schema 9，教学版使用 DELETE 日志模式。 |
| 容量 | 教师文档配额为 256 MiB 共享存储、384 MiB 内存、0.25 核、64 个进程或线程、32 MiB 临时内存盘。应用限制主库 96 MiB、JPEG 目录 16 MiB、最近 8 张及近期保护窗口，单次 CSV 导出最多 5,000 条。 |
| 路径与认证 | 外部前缀为 `/groups/huchuning/`，平台代理转发时剥离前缀。网关为网页、静态资源和 API 提供本组 Basic 认证，应用依赖容器只能从该网关访问。应用校验设备接口上的 `ESP32_S3_EYE` 和网页写请求的 Origin。 [教学应用](../../server/classroom.py) |
| 环境参数 | `IMU_DATA_DIR` 和 `IMU_PUBLIC_ORIGIN` 为可选覆盖项。默认 Origin 是当前 HTTP 教学入口的源，配置值不带路径。平台为应用提供端口 8000，无应用级私有凭据注入要求。 |
| 功能边界 | 实时数据通过 HTTP 轮询，教学版停用 WebSocket、连续视频和服务端 BRISQUE。单拍 API 保留。语音、USB 和麦克风受客户端安全上下文及权限约束。 |

ESP32 真机验收沿用已约定的凭据边界，只有 HTTPS 或明确获准的临时独立凭据可用于设备认证。平台说明当前网页网关使用 Basic，固件中的可选教学配置实现 HTTPS Bearer，实际设备认证入口和兼容方式仍需确认。教学 HTTP 只用于合成数据或经授权的联调；SFTP 连接须使用已核对的 SSH 指纹。

## 打包与发布

从工程目录，在 Linux x86_64 的 CPython 3.12 中准备依赖和归档。构建阶段需要软件包源，运行阶段使用随包依赖。

```sh
stage=$(mktemp -d)
python3 -m pip install --only-binary=:all: --no-compile --target "$stage/vendor" -r deploy/classroom/requirements.lock
python3 -B deploy/classroom/build_package.py "$stage/vendor" .qa/deploy-02/SYB-DEPLOY-06-linux-x86_64-py312.zip
```

DEPLOY-06 最终本机包有 562 个文件，压缩 8,471,682 字节，SHA-256 为 `b6d092e58f9811cb72b8446f90df6ade18738f9772a4ec08139afa65c200c719`。包清单从源码选取运行文件，历史数据库、设备配置和现场日志放在本地。

1. 通过 SFTP 检查运行状态、空间和待覆盖文件，先备份本组已知部署文件。更新正在运行的应用前提交 `action=stop` 并检查平台状态。
2. 解压后上传 `launch.py`、`server/`、`web/`、`vendor/` 及锁文件到 `/workspace/app/`，保留原示例。上传完整发布清单的临时文件，再在控制目录重命名为 `deploy.json`。清单使用 `{"action":"start","runtime":"python","entry":"launch.py"}`。 [发布清单](deploy.json)
3. 平台约每 20 秒处理，启动请求至少间隔 60 秒。读取 `/status/status.json` 和 `/status/runtime.log` 确认进程，再核对认证后首页、静态资源、状态 API。授权合成样本用返回的记录 ID 查询同一行，记录来源和观测时间。
4. 联调真实设备时，对照串口、HTTP 回执、远端记录和网页，分别记录三轴观测与图片任务。使用专门的测试输入与测试时段。

本机回归可用 `test_classroom` 核对网关转发后的应用路由、Origin、设备 ID、JPEG 保留与容量结构。仓库中的 [verify_package.py](verify_package.py) 保留旧的应用 Basic/Bearer 压测条件，其鉴权断言不适用于当前网关版。最新测试口径见[验收清单](../../docs/course-progress/VERIFICATION_CHECKLIST.md)。
