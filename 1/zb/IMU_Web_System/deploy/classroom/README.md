# 教学服务器部署

## 当前状态

2026-12-16 下午 [REMOTE-03](../../docs/course-progress/week-18/WEEK18_REPORT.md) 已在冷备后增量更新 4 个后端和 6 个前端文件。平台 running，schema 10，原有 720 条和图片保留，真板补验后累计 812 条、2 张。两次 USB 会话均已注销。旧包不包含此次更新，勿直接用旧包降级。

## REMOTE-02 历史记录

2026-12-16 08:54（北京时间）本组状态为 `running`，Gunicorn 监听 `0.0.0.0:8000`。12-15 对 562 个运行文件、发布配置和数据库做备份，经 stop、更新 `server/camera.py` 与 `server/app.py`、回读、start 完成增量发布。保留示例、依赖及 /data。旧部署包不包含此次增量。

[教学入口](http://123.58.43.162/groups/huchuning/)和状态、交付、任务、图片接口匿名 401，组认证后 200。实物上报 720 条，单拍 1 张。Edge 直开受阻，网页通过临时本机转发验证。板端测试会话已结束。[远端报告](../../docs/course-progress/week-14/REMOTE_02_EVIDENCE.md) · [重新上线](../../device/README.md#教学服务器会话)

## SYB-REMOTE-01 历史状态

SYB-REMOTE-01 仅复核本组运行环境，未停服、重发或更改服务器文件。当前公网验收停在网关前。断网补传、图片和网页的成功记录来自[局域网真板补验](../../docs/course-progress/week-14/REMOTE_01_EVIDENCE.md)。

| 层级 | 最近证据 |
|---|---|
| 平台运行 | 通过固定 ED25519 指纹的只读 SFTP 复核。`status.json` 的 `checked_at=1797329740`，状态 `running`。日志显示 Gunicorn 27.0.1 在 `0.0.0.0:8000` 启动，一个 gthread worker，日志只有启动信息。部署入口与本地 `launch.py`、`classroom.py`、`app.py`、`database.py`、`delivery.py`、`images.py` 逐文件比较一致（统一换行）。 |
| 网关与页面 | [个人入口](http://123.58.43.162/groups/huchuning/)、同前缀的 `api/time` 和 `api/delivery` 不带凭据均返回 401 Basic。此前用户报告登录后离线、累计 0。本轮未在明文 HTTP 登录，401 只证明网关要求认证。 |
| 数据库 | 两次读取本组 `/workspace/data/sensor.db`，均为 135,168 字节，SHA-256 相同。用 SQLite 只读打开本地副本，`quick_check=ok`、schema 9。样本、回执、队列报告、图片各 0 行，有 1 条既存 `capture_once / PENDING`，未领取或修改。未通过认证 API 验证写入。 |
| TLS 与资源 | 原 IP 的 HTTPS 连接失败，curl 退出码 7，未取得证书。SFTP `df -h` 显示 230 MB、已用 24.2 MB、可用 202 MB、容量占比 10%。平台 `/status` 仅有状态 JSON 与运行日志，均无 CPU 或内存实测值。 |

本机复核材料为 `.qa/remote-01/` 下的 `inspection.log`、`status.json`、`runtime.log`、`gateway.txt`、`snapshot.log`、`db-check.json`。数据库副本仅在受限目录中核查，非平台在线一致性快照。历史首次启动曾因示例 `server.py` 被误导入失败，加入[包标识](../../server/__init__.py)后已解决。

原始日志保存在本机忽略提交的 `.qa/deploy-02/`，主要文件为 `status06-after.json`、`runtime06-after.log`、`after06.log`。DEPLOY-06 的旧 HTTP 测试未取得可复核结果。旧版本本地受限环境压测曾完成 270 个请求和 200 条合成入库，峰值约 59.5 MiB，平均 0.058 核，P95 15.83 ms，约 20.32 秒。该记录用于容量参考，实机教学运行占用待测。

## 运行约定

| 项目 | 当前配置 |
|---|---|
| 入口与依赖 | Linux x86_64 / CPython 3.12。随包依赖经可复现版本锁构建。Gunicorn 一个工作进程、四线程、端口 8000。 [入口](launch.py) · [依赖锁](requirements.lock) |
| 目录和持久化 | SFTP 程序在 `/workspace/app`，发布配置在 `/workspace/control`。容器内程序目录只读，数据库与图片默认使用 `/data/sensor.db` 和 `/data/images`。教学版使用 DELETE 日志模式。远端已随 REMOTE-03 从 schema 9 升级到 10。[备份与迁移](../../server/TASKS.md) |
| 容量 | 教师文档配额为 256 MiB 共享存储、384 MiB 内存、0.25 核、64 个进程或线程、32 MiB 临时内存盘。应用限制主库 96 MiB、JPEG 目录 16 MiB、最近 8 张及近期保护窗口，单次 CSV 导出最多 5,000 条。 |
| 路径与认证 | 外部前缀为 `/groups/huchuning/`，平台代理转发时剥离前缀。网关为网页、静态资源和 API 提供本组 Basic 认证，应用依赖容器只能从该网关访问。应用校验设备接口上的 `ESP32_S3_EYE` 和网页写请求的 Origin。 [教学应用](../../server/classroom.py) |
| 环境参数 | `IMU_DATA_DIR` 和 `IMU_PUBLIC_ORIGIN` 为可选覆盖项。默认 Origin 是当前 HTTP 教学入口的源，配置值不带路径。平台为应用提供端口 8000，无应用级私有凭据注入要求。 |
| 功能边界 | 实时数据通过 HTTP 轮询，教学版停用 WebSocket、连续视频和服务端 BRISQUE。单拍 API 保留。语音、USB 和麦克风受客户端安全上下文及权限约束。 |

### REMOTE-01 当时的联调条件（历史）

当时的局域网固件没有组网关凭据。下列为当时拟定的联调方案。REMOTE-02 已按用户授权在教学 HTTP 环境执行，使用 USB 临时会话，禁止将密码写进固件、URL 或日志。

1. 取得管理员确认的安全入口、受信证书、设备认证方式与权限，验证主机名、证书链、时钟和网关转发。HTTPS 上线时同时确认 `IMU_PUBLIC_ORIGIN` 与实际浏览器源一致。保持 Origin 和设备 ID 校验。
2. 先经认证核对网页和静态资源。以 `/groups/huchuning/` 为前缀，通过 `api/upload` 写入获准的合成样本，核对返回 ID、`api/history` 和只读库记录，不与实物混计。不要用设备领取命令接口探活。
3. 按网关实际支持的安全方案适配设备。核对 `GET api/time`、`POST api/upload`（JSON 含 device、sensor、acc_x/y/z、timestamp、observation_id、delivery_mode）、`POST api/device/delivery` 以及 `GET api/delivery`。用同一观测 ID 对照串口、201、库行与网页。先核对已有任务年龄，避免误执行旧命令。
4. 在获准的无隐私场景另行验证 `image_capture`。核对设备领取、RUNNING、`POST api/device/task/<id>/image`（JPEG 和设备、拍摄时刻请求头）、图像记录、持久文件与网页哈希。最后向平台获取同一时段 CPU 和内存用量。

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
