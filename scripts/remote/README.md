# 远程脚本包

这个目录是自包含的。迁移到其他项目时，复制 `scripts/remote/`，然后修改本机的 `config.local.sh` 即可。

## 目录结构

- `config.sh`: 通用默认值及本机配置加载入口。
- `config.local.example.sh`: 可提交的通用配置示例；复制为 `config.local.sh` 后填写私有参数。
- `lib.sh`: 共享的 SSH、rsync、重试和日志辅助函数。
- `ssh_proxy.py`: 独立 SSH 反向代理转发及 macOS 后台重连。
- `proxy.sh`: 读取统一配置的代理启动、状态、停止和临时远程 Shell 入口。
- `push_to_server.sh`: 将本地项目同步到服务器。
- `pull_from_server.sh`: 将服务器项目同步回本地。
- `push_to_server_mirror.sh`: 使用 `--delete` 将本地内容镜像到服务器。
- `run_remote.sh`: 在 `REMOTE_DIR` 中运行命令，结束后拉取日志。
- `pull_logs.sh`: 拉取远程日志。
- `nsd_progress.sh`: 检查服务器上的 NSD 下载进度。
- `compute_laion20k_embeddings.sh`: 使用配置好的路径计算 LAION embeddings。
- `bootstrap_openimages_from_laion.sh`: 使用配置好的路径生成兼容 OpenImages 格式的 embeddings。

所有 Bash 入口位于 `scripts/remote/`，共用 `config.sh`。独立的 `ssh_proxy.py` 也可直接接受 SSH 地址和电脑代理端口，不依赖项目配置。

## SSH 代理转发

仅依赖 Python 3.8+ 和系统 SSH。电脑端需已有可用 HTTP 或 SOCKS 代理。

```bash
python3 scripts/remote/ssh_proxy.py user@server 7890
# 自定义服务器端口、SSH 端口
python3 scripts/remote/ssh_proxy.py user@server 7890 --remote-port 17890 --ssh-port 2222
```

第二个位置参数始终是电脑代理端口，服务器端口默认相同。转发只绑定服务器 `127.0.0.1`。默认动作 start 在 macOS 安装当前用户的 launchd 服务，登录后启动、断线自动重连，不修改服务器 sshd 或全局代理。Linux 可用 `--action run` 前台建立转发，目前不安装 Linux 后台服务。

后台运行需要免交互 SSH 认证。先使用普通 SSH 确认服务器身份与登录方式；支持现有 `~/.ssh/config` 中的 Host 别名和密钥配置。

### 与统一配置配合

本机 `config.local.sh` 可配置：

```bash
LOCAL_PYTHON_BIN="python3"
PROXY_LOCAL_PORT="7890"
PROXY_REMOTE_PORT=""     # 空值表示与电脑端口相同
PROXY_SSH_PORT=""        # 空值沿用 SSH 配置
PROXY_TYPE="http"        # 纯 SOCKS 代理可设 socks5h
```

SSH 地址沿用 `REMOTE_USER_HOST`。显式命令行参数优先于这些默认值：

```bash
bash scripts/remote/proxy.sh start user@server 7890
bash scripts/remote/proxy.sh status user@server 7890 --check-url https://auth.openai.com/
bash scripts/remote/proxy.sh env user@server 7890
bash scripts/remote/proxy.sh shell user@server 7890
bash scripts/remote/proxy.sh stop user@server 7890
```

配置好后也可省略地址和端口，例如 `bash scripts/remote/proxy.sh status`。使用自定义服务器端口时，后续 status / shell / stop 都应传入相同的 `--remote-port`。`PROXY_SSH_PORT` 只配置代理工具的 SSH 连接；原同步脚本沿用原有 SSH 配置，可共用 SSH Host 别名。

### 服务器程序使用代理

隧道建立后，服务器程序仍须连接对应代理入口。`env` 动作只输出可在服务器终端执行的 HTTP_PROXY / HTTPS_PROXY / ALL_PROXY 及大小写兼容变量；`shell` 动作直接进入带这些变量的远程临时 Bash，不加载 Bash 启动文件，退出后不修改服务器登录环境。VS Code 扩展等独立进程应在自己的代理配置里填写 `http://127.0.0.1:服务器端口`。

`status` 检查 SSH 隧道；追加 `--check-url` 后还通过服务器代理访问指定 HTTP(S) 网页，输出真实 HTTP 状态。这不能代替具体应用的登录或模型请求验证。`stop` 停止该通道并取消登录自动启动，保留小型脚本副本及日志。

服务按 SSH 地址、SSH 端口与服务器监听端口分别管理。更换同一远程监听端口对应的电脑端口时，应先停止旧配置。端口冲突会报告失败，不会关闭他人的连接。电脑睡眠、离线或代理关闭期间无法转发，网络恢复后后台服务重试。

macOS 服务配置位于 `~/Library/LaunchAgents/com.ssh-proxy.*.plist`，日志位于 `~/Library/Logs/SSHProxy/`，独立脚本副本位于 `~/.local/share/ssh-proxy/`。自动服务不依赖原仓库目录长期保持原位。

## 使用方法

先执行 `cp scripts/remote/config.local.example.sh scripts/remote/config.local.sh`，编辑本机参数后运行：

```bash
bash scripts/remote/push_to_server.sh
bash scripts/remote/run_remote.sh "python train.py --help"
bash scripts/remote/pull_logs.sh
```

任意配置都可以在单次命令中通过环境变量覆盖：

```bash
REMOTE_USER_HOST=user@host REMOTE_DIR=/srv/project bash scripts/remote/push_to_server.sh
```

## 同步范围

默认同步范围由 `config.sh` 中的这几个变量决定：

```bash
REMOTE_USER_HOST="user@server"
REMOTE_DIR="/srv/project"
LOCAL_DIR="${项目根目录}"
```

- `push_to_server.sh`: 将 `LOCAL_DIR/` 同步到 `REMOTE_USER_HOST:REMOTE_DIR/`。
- `pull_from_server.sh`: 将 `REMOTE_USER_HOST:REMOTE_DIR/` 同步回 `LOCAL_DIR/`。
- `pull_logs.sh`: 只拉取 `REMOTE_LOG_DIR/` 到 `LOCAL_LOG_DIR/`。

普通 `push` 和 `pull` 都是增量同步，不会删除目标目录里多出来的文件。`push_to_server_mirror.sh` 会使用 `--delete`，会让远程目录严格镜像本地目录，远程多余文件会被删除，运行前会要求输入 `YES` 确认。

## 核心配置

实际参数保存在被忽略的 `config.local.sh`，公开 `config.sh` 提供通用默认值。常用项如下：

```bash
REMOTE_USER_HOST="user@host"
REMOTE_DIR="/remote/project/path"
LOCAL_DIR="/local/project/path"
REMOTE_LOG_DIR="${REMOTE_DIR}/logs"
LOCAL_LOG_DIR="${LOCAL_DIR}/logs/server"
```

- `REMOTE_USER_HOST`: SSH 连接目标，格式通常是 `用户名@服务器地址`。
- `REMOTE_DIR`: 服务器上的项目目录，也是 `run_remote.sh` 执行命令时进入的目录。
- `LOCAL_DIR`: 本地项目目录，默认自动解析为当前项目根目录。
- `REMOTE_LOG_DIR`: 远程日志目录。
- `LOCAL_LOG_DIR`: 本地保存远程日志的目录。

## Rsync 配置

同步行为由这些配置控制：

```bash
RSYNC_TIMEOUT=60
RSYNC_CONTIMEOUT=15
RSYNC_RETRIES=3
RSYNC_RETRY_DELAY=5
RSYNC_MAX_SIZE_MB=100
```

- `RSYNC_TIMEOUT`: rsync 传输 I/O 超时时间，单位秒。
- `RSYNC_CONTIMEOUT`: rsync 连接超时时间，单位秒。
- `RSYNC_RETRIES`: 同步失败后的重试次数。
- `RSYNC_RETRY_DELAY`: 每次重试前等待的秒数。
- `RSYNC_MAX_SIZE_MB`: 单个文件最大同步大小，默认超过 `100MB` 的文件不会同步。

默认排除规则在 `RSYNC_EXCLUDES` 中，包括私有配置、环境文件、密钥文件及下列缓存/数据文件：

```bash
.git/
.DS_Store
__MACOSX/
._*
images/
cache/
logs/
ckpt/
__pycache__/
*.ckpt
*.pth
*.pt
*.bin
*.zip
*.tar
*.tar.gz
*.tgz
*.7z
*.rar
*.mp4
*.mov
*.avi
*.mkv
*.jpg
*.jpeg
*.png
*.gif
*.pdf
```

如果需要同步模型、图片、压缩包或大文件，需要在 `config.sh` 中调整 `RSYNC_EXCLUDES` 和 `RSYNC_MAX_SIZE_MB`。

## SSH 和远程运行

SSH 连接超时由下面的配置控制：

```bash
SSH_CONNECT_TIMEOUT=15
```

`run_remote.sh` 会在远程服务器上执行命令：

```bash
bash scripts/remote/run_remote.sh "python train.py --config config.yaml"
```

实际行为是：

1. SSH 到 `REMOTE_USER_HOST`。
2. 进入 `REMOTE_DIR`。
3. 执行传入的命令。
4. 将输出写入 `REMOTE_LOG_DIR/run_时间戳.log`。
5. 命令结束后自动拉取远程日志到 `LOCAL_LOG_DIR`。

## 数据脚本配置

下面这些配置用于项目里的数据辅助脚本：

```bash
NSD_OUT_DIR="/srv/datasets/nsd"
LAION_IMG_ROOT="/srv/datasets/images"
LAION_EMBEDDING_OUT_DIR="/srv/features/laion"
LAION_BOOTSTRAP_SRC="${LAION_EMBEDDING_OUT_DIR}/laion20k.npy"
LAION_BOOTSTRAP_SRC_PATHS=""
OPENIMAGES_BOOTSTRAP_OUT="/srv/features/openimages"
CLIP_BATCH_SIZE=128
```

- `NSD_OUT_DIR`: `nsd_progress.sh` 检查的 NSD 数据目录。
- `LAION_IMG_ROOT`: `compute_laion20k_embeddings.sh` 读取的图片目录。
- `LAION_EMBEDDING_OUT_DIR`: LAION embedding 输出目录。
- `LAION_BOOTSTRAP_SRC`: `bootstrap_openimages_from_laion.sh` 使用的源 `.npy` 文件。
- `LAION_BOOTSTRAP_SRC_PATHS`: 可选的源图片路径列表。如果为空，脚本会尝试使用和源 `.npy` 同名的 `_paths.txt`。
- `OPENIMAGES_BOOTSTRAP_OUT`: OpenImages 兼容格式输出目录。
- `CLIP_BATCH_SIZE`: 计算 CLIP embedding 时的 batch size。

Python/conda 运行环境由下面的配置控制：

```bash
REMOTE_CONDA_BASE="/opt/conda"
REMOTE_CONDA_ENV="base"
REMOTE_PYTHON_BIN="python3"
```

如果存在 `${REMOTE_CONDA_BASE}/etc/profile.d/conda.sh`，数据脚本会自动激活 `REMOTE_CONDA_ENV`，否则使用 `REMOTE_PYTHON_BIN`。

## 单次覆盖配置

不想修改本机配置文件时，可以只对当前命令覆盖配置：

```bash
REMOTE_USER_HOST=user@host \
REMOTE_DIR=/srv/project \
LOCAL_DIR=/tmp/project \
RSYNC_MAX_SIZE_MB=500 \
bash scripts/remote/push_to_server.sh
```

## 迁移方法

把这个目录复制到新项目：

```bash
mkdir -p scripts
cp -R scripts/remote /path/to/new-project/scripts/
```

然后从示例创建 `/path/to/new-project/scripts/remote/config.local.sh` 并填写本机参数。

### 网络暂不可达时预先配置

追加 `--defer` 可在 SSH 目前不可达时先安装 macOS 自动重试服务，例如：

```bash
bash scripts/remote/proxy.sh start user@server 7890 --remote-port 17890 --defer
```

这只表示重试服务已经配置，不表示隧道已经连通。网络与免交互认证可用后会继续连接，不会跳过 SSH 主机身份校验。服务器侧应用代理设置仍需在服务器可连接时写入。
