# remote-sync-toolkit

SSH / rsync 远程同步、命令执行、日志拉取，以及将电脑代理转发给服务器的工具包。

## 本机配置与隐私

公开的 `config.sh` 只包含通用默认值，不包含实际服务器地址、用户名或数据路径。需要保存参数时：

```bash
cp scripts/remote/config.local.example.sh scripts/remote/config.local.sh
```

只编辑本机 `config.local.sh`。它会自动加载并被 Git 和默认 rsync 规则排除；环境变量与显式命令行参数仍可覆盖配置。不要把密钥、令牌或实际服务器参数写进公开代码和说明。

## 代理转发：两个参数启动

在电脑上执行：

```bash
python3 scripts/remote/ssh_proxy.py user@server 7890
```

服务器 `127.0.0.1:7890` → SSH 隧道 → 电脑 `127.0.0.1:7890` → 电脑代理。服务器端口默认等于电脑端口；可以追加 `--remote-port 17890`，SSH 非默认端口可追加 `--ssh-port 2222`。Python 3.8+，无第三方 Python 依赖；macOS 自动安装用户级后台服务，登录后启动、断线重连。Linux 支持 `--action run` 前台转发。

也可复用统一的 `config.sh`：

```bash
bash scripts/remote/proxy.sh start user@server 7890
bash scripts/remote/proxy.sh status user@server 7890
bash scripts/remote/proxy.sh shell user@server 7890
bash scripts/remote/proxy.sh stop user@server 7890
```

首次使用新服务器，先完成普通 SSH 登录、主机身份确认和免交互认证。电脑需保持联网、代理开启。`shell` 会进入带代理变量的临时远程 Bash；VS Code 扩展等独立程序需要在自己的设置里使用服务器代理端口。隧道本身不会接管服务器全部流量。

## 文件同步、远程执行与日志

原有功能保留在 `scripts/remote/`，先按实际项目配置 `config.local.sh` 中的 SSH 地址、本地目录和远程目录，再运行：

```bash
bash scripts/remote/push_to_server.sh
bash scripts/remote/pull_from_server.sh
bash scripts/remote/run_remote.sh "python train.py --help"
bash scripts/remote/pull_logs.sh
```

普通 push / pull 是增量同步；`push_to_server_mirror.sh` 会删除远程多余文件并要求确认。项目相关数据助手仍可使用，参数见配置文件。

完整用法、代理配置及生命周期：[scripts/remote/README.md](scripts/remote/README.md)。

验证命令：

```bash
python3 -B -m unittest discover -s scripts/remote/tests
```
