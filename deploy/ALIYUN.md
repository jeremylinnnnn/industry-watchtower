# 阿里云 ECS 部署教程（行业瞭望哨）

本文档说明如何将本项目部署到 **阿里云 ECS**，通过 **Git** 拉取代码，并用 **systemd** 实现每天定时推送飞书简报。按章节顺序操作即可。

---

## 0. 部署前检查（在本机完成）

### 0.1 确认本地能跑通

```bash
cd industry-watchingtower
source .venv/bin/activate   # Windows: .\.venv\Scripts\activate
python src/main.py --run-once
```

日志应出现 `Fetched N news item(s)` 和 `Message sent to Feishu successfully`，飞书群收到简报。

### 0.2 把代码推到 GitHub（勿提交密钥）

```bash
git status
git add .
git commit -m "chore: prepare cloud deployment"
git push origin main
```

若默认分支是 `master`，把上面最后一行改为 `git push origin master`。

**切勿** 将 `.env` 提交到仓库。确认 `.gitignore` 包含 `.env`。

### 0.3 准备三样密钥（抄到记事本，部署时粘贴）

| 变量 | 获取方式 |
|------|----------|
| `NEWS_API_KEY` | [NewsAPI](https://newsapi.org) 注册 |
| `DEEPSEEK_API_KEY` | [DeepSeek 开放平台](https://platform.deepseek.com) |
| `FEISHU_WEBHOOK_URL` | 飞书群 → 设置 → 群机器人 → 添加自定义机器人 → 复制 Webhook |

远程仓库地址（公开库可直接 clone）：

```text
https://github.com/jeremylinnnnn/industry-watchingtower.git
```

---

## 1. 购买并创建阿里云 ECS

### 1.1 进入控制台

1. 登录 [阿里云控制台](https://www.aliyun.com/)
2. 打开 [ECS 实例列表](https://ecs.console.aliyun.com/server/region)

### 1.2 创建实例（推荐配置）

点击 **创建实例**，主要选项建议如下：

| 配置项 | 建议 |
|--------|------|
| 付费模式 | 包年包月（长期）或按量付费（试用） |
| 地域 | **香港、新加坡**（需稳定访问 NewsAPI 时优先）；仅 DeepSeek+飞书可用大陆地域 |
| 实例规格 | **ecs.e-c1m1.large** 或任意 **1 核 2G**（1 核 1G 也可） |
| 镜像 | **Ubuntu 22.04 64 位** |
| 系统盘 | 40 GB |
| 网络 | 默认 VPC 即可 |
| 公网 IP | **分配公网 IPv4 地址** |
| 带宽 | 按使用流量，峰值 1～5 Mbps 足够 |
| 安全组 | 新建或选择已有（下一步改规则） |
| 登录方式 | **密钥对**（推荐）或 **自定义密码** |

创建完成后，在实例列表记下：

- **公网 IP**（例如 `47.96.xxx.xxx`）
- 实例状态为 **运行中**

### 1.3 配置安全组（入方向）

1. 点击实例 ID → **安全组** → **安全组规则** → **入方向** → **手动添加**
2. 添加规则：

| 授权策略 | 协议 | 端口 | 授权对象 | 说明 |
|----------|------|------|----------|------|
| 允许 | TCP | 22 | 你的公网 IP/32 | SSH 登录（更安全） |
| 允许 | TCP | 22 | 0.0.0.0/0 | 仅调试期可临时全开 |

**不需要** 开放 80、443 端口（本项目无 Web 服务，只向外访问 API）。

### 1.4 密钥对登录（若创建实例时选了密钥对）

1. 创建密钥对时下载 `.pem` 文件，保存到本机，例如 `C:\Users\你的用户名\.ssh\aliyun-ecs.pem`
2. Windows 上若提示权限问题，可在 PowerShell 中：

```powershell
icacls "C:\Users\你的用户名\.ssh\aliyun-ecs.pem" /inheritance:r
icacls "C:\Users\你的用户名\.ssh\aliyun-ecs.pem" /grant:r "$($env:USERNAME):(R)"
```

---

## 2. 从本机 SSH 登录服务器

### 2.1 使用密钥对

```powershell
ssh -i "C:\Users\你的用户名\.ssh\aliyun-ecs.pem" root@你的ECS公网IP
```

### 2.2 使用密码

```powershell
ssh root@你的ECS公网IP
```

首次连接输入 `yes` 接受主机指纹。登录成功后提示符类似 `root@iZxxxx:~#`。

### 2.3 若连接失败

| 现象 | 处理 |
|------|------|
| Connection timed out | 检查安全组是否放行 22；实例是否有公网 IP |
| Permission denied | 密钥路径是否正确；或改用密码登录 |
| 阿里云控制台「远程连接」 | 实例页 → **远程连接** → **Workbench** 可浏览器登录，用于排错 |

---

## 3. 服务器环境初始化

以下命令均在 **ECS 上** 执行（已 SSH 登录）。

```bash
apt update
apt upgrade -y
apt install -y python3 python3-venv python3-pip git curl
python3 --version
```

应显示 `Python 3.10.x` 或更高。

---

## 4. 用 Git 克隆项目

```bash
mkdir -p /opt
cd /opt
git clone https://github.com/jeremylinnnnn/industry-watchingtower.git
cd industry-watchingtower
ls -la
```

应能看到 `src/`、`deploy/`、`docs/`、`README.md` 等。

### 4.1 若仓库为私有

**方式 A：GitHub Personal Access Token**

1. GitHub → Settings → Developer settings → Personal access tokens → 生成 token（勾选 `repo`）
2. 克隆：

```bash
git clone https://你的GitHub用户名:你的token@github.com/jeremylinnnnn/industry-watchingtower.git
```

**方式 B：SSH 密钥**

```bash
ssh-keygen -t ed25519 -C "ecs-deploy" -f ~/.ssh/id_ed25519 -N ""
cat ~/.ssh/id_ed25519.pub
```

将输出公钥添加到 GitHub → Settings → SSH and GPG keys，然后：

```bash
git clone git@github.com:jeremylinnnnn/industry-watchingtower.git
```

---

## 5. 创建虚拟环境并安装依赖

```bash
cd /opt/industry-watchingtower
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r src/requirements.txt
```

无报错即成功。

---

## 6. 配置环境变量 `.env`

```bash
cd /opt/industry-watchingtower
cp src/.env.example src/.env
nano src/.env
```

填入真实值（示例结构，不要照抄占位符）：

```env
NEWS_API_KEY=你的NewsAPI密钥
DEEPSEEK_API_KEY=你的DeepSeek密钥
FEISHU_WEBHOOK_URL=https://open.feishu.cn/open-apis/bot/v2/hook/xxxx

DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-v4-pro

NEWS_QUERY=artificial intelligence OR generative AI
NEWS_PAGE_SIZE=8
NEWS_LANGUAGE=en

SCHEDULE_TIME=08:00
```

保存：`Ctrl+O` 回车，`Ctrl+X` 退出。

限制文件权限：

```bash
chmod 600 src/.env
```

**时区说明**：每天 **北京时间 08:00** 由 systemd 中的 `TZ=Asia/Shanghai` 保证（见第 8 节），无需在 `.env` 里单独写 `TZ`。

---

## 6.5 NewsAPI 网络与访问策略（部署前必读）

本项目请求的是 **`https://newsapi.org`**（见 `fetcher.py`）。部署时要区分 **两类问题**，不要和「没配密钥」混在一起。

### A. 大陆网络访问（和本地是否要「梯子」相关）

| 环境 | 能否直连 newsapi.org |
|------|----------------------|
| 本机大陆网络（无代理） | 往往 **不能** 或极不稳定，需要代理 |
| 阿里云 ECS **中国大陆地域**（华东、华北等） | 与本地类似，**通常也不能直连** |
| 阿里云 ECS **香港 / 新加坡** 等境外地域 | 一般 **可以直连**，无需在服务器上再挂梯子 |

**结论**：若你本地抓新闻必须开梯子，不要把 ECS 买在 **大陆地域** 就指望自动变好；应优先选 **香港或新加坡节点**，或在服务器上配置 HTTP 代理（见下）。

### B. NewsAPI 账号策略（和梯子无关）

即使网络能通，**免费开发者计划** 对 `/v2/everything` 常有「仅允许开发环境 / localhost」类限制；代码跑在 **任意云服务器** 上时，可能返回业务错误（HTTP 200 但 `status` 不是 `ok`）。

处理方式（任选）：

1. 升级 NewsAPI **付费计划**（允许在服务器调用）；
2. 换可在境内或云上稳定访问的新闻源（RSS、其他 API）；
3. 保留「本机（有代理）抓取 + 云端只负责摘要/推送」的拆分架构（需改代码，当前未实现）。

### C. 部署前在 ECS 上做的连通性测试

登录服务器后（将 `你的KEY` 换成真实 key）：

```bash
# 1）仅测能否连上站点（大陆机可能一直卡住或超时）
curl -I --connect-timeout 10 https://newsapi.org

# 2）测 API 是否真正可用（看 JSON 里 status 与 message）
curl -s --connect-timeout 15 \
  "https://newsapi.org/v2/everything?q=AI&pageSize=1&apiKey=你的KEY" | head -c 500
```

- **超时 / Could not resolve**：网络问题 → 换境外地域或配置代理。
- **`"status":"error"` 且 message 提到 localhost / upgrade**：这是账号套餐限制，需要升级付费计划或更换新闻源，单纯加代理解决不了。

DeepSeek（`api.deepseek.com`）与飞书（`open.feishu.cn`）在大陆 ECS 上 **通常可访问**，瓶颈多在 **NewsAPI**。

### D. 若必须使用大陆地域 ECS + 代理

可在 `.env` 中增加代理地址（需项目代码支持 `HTTP_PROXY`/`HTTPS_PROXY` 传给 `requests`；当前版本 **未内置**，可自行在 `fetcher.py` 的 `requests` 调用中增加 `proxies=`，或通过 `export HTTPS_PROXY=...` 配合支持环境变量的库）。**更省事的做法仍是：ECS 选香港/新加坡，免维护梯子。**

---

## 7. 单次联调（必须成功后再做常驻）

```bash
cd /opt/industry-watchingtower
source .venv/bin/activate
python src/main.py --run-once
```

### 7.1 成功标志

- 终端：`Fetched N news item(s)` → `Message sent to Feishu successfully`
- 飞书群：收到「行业瞭望哨」简报

### 7.2 失败排查

```bash
# 测试外网
curl -I https://newsapi.org
curl -I https://api.deepseek.com
curl -I https://open.feishu.cn

# 检查 .env 是否被读取（不要 cat 全文到公网截图，会泄露密钥）
grep -E '^[A-Z_]+=' src/.env | sed 's/=.*/=***/'
```

| 错误信息 | 可能原因 |
|----------|----------|
| 未获取到新闻 | 密钥错误；**大陆机无法访问 newsapi.org**；或免费版不允许在云主机调用 |
| `curl newsapi.org` 超时 | 换 **香港/新加坡** 地域，或配置 HTTPS 代理 |
| API 返回 upgrade/localhost | NewsAPI **付费计划** 或更换新闻源，非网络问题 |
| 摘要接口失败 | `DEEPSEEK_API_KEY`、模型名、网络 |
| Feishu API error | Webhook 地址错误或机器人被删 |
| ModuleNotFoundError | 未 `source .venv/bin/activate` 或未 `pip install` |

---

## 8. 使用 systemd 常驻运行（每天自动执行）

### 8.1 安装服务文件

项目已提供模板，直接复制：

```bash
cp /opt/industry-watchingtower/deploy/industry-watchtower.service /etc/systemd/system/
systemctl daemon-reload
```

服务文件要点：

- `WorkingDirectory=/opt/industry-watchingtower`
- `EnvironmentFile` 加载 `.env`
- `Environment=TZ=Asia/Shanghai` → **08:00 为北京时间**
- `ExecStart` 运行 `python src/main.py`（**不要** 加 `--run-once`）

### 8.2 启动并设置开机自启

```bash
systemctl enable industry-watchtower
systemctl start industry-watchtower
systemctl status industry-watchtower
```

期望输出包含 **`Active: active (running)`**。

### 8.3 查看运行日志

```bash
journalctl -u industry-watchtower -f
```

按 `Ctrl+C` 退出跟踪。应看到类似：

```text
Scheduled daily job at 08:00 (server local time)
```

---

## 9. 验证定时任务（不必等到第二天早上）

### 9.1 临时改执行时间

```bash
nano /opt/industry-watchingtower/src/.env
```

将 `SCHEDULE_TIME` 改为 **当前北京时间 2～3 分钟后**（24 小时制，如 `14:35`）。

```bash
systemctl restart industry-watchtower
journalctl -u industry-watchtower -f
```

到点后飞书应自动收到简报。

### 9.2 改回正式时间

```bash
nano /opt/industry-watchingtower/src/.env
# SCHEDULE_TIME=08:00
systemctl restart industry-watchtower
```

---

## 10. 日常运维命令

| 操作 | 命令 |
|------|------|
| 查看状态 | `systemctl status industry-watchtower` |
| 重启服务 | `systemctl restart industry-watchtower` |
| 停止服务 | `systemctl stop industry-watchtower` |
| 最近 100 行日志 | `journalctl -u industry-watchtower -n 100 --no-pager` |
| 手动跑一次 | `cd /opt/industry-watchingtower && source .venv/bin/activate && python src/main.py --run-once` |

### 10.1 更新代码（本机 push 后，在 ECS 执行）

```bash
cd /opt/industry-watchingtower
git pull
source .venv/bin/activate
pip install -r src/requirements.txt
systemctl restart industry-watchtower
```

---

## 11. 部署验收清单

- [ ] 阿里云 ECS 实例 **运行中**，有公网 IP
- [ ] 安全组仅必要端口（22）
- [ ] `python main.py --run-once` 在服务器上成功
- [ ] `systemctl status industry-watchtower` 为 **active (running)**
- [ ] `TZ=Asia/Shanghai` 且 `SCHEDULE_TIME=08:00`
- [ ] 至少验证过一次「到点自动推送」（临时改时间或次日早上）
- [ ] 本机关机后，飞书仍能收到简报
- [ ] 截图留存：ECS 控制台、systemctl 状态、journalctl 成功日志、飞书消息

---

## 12. 成本参考（粗略）

| 项目 | 费用 |
|------|------|
| ECS 1 核 2G | 约 30～80 元/月（视活动与地域） |
| 公网流量 | 本项目极小，可忽略 |
| NewsAPI / DeepSeek | 按平台免费额或用量，通常每月几元以内 |
| 飞书 Webhook | 免费 |

---

## 13. 常见问题 FAQ

**Q：实例重启后还会自动跑吗？**  
A：执行过 `systemctl enable` 后会随系统启动。

**Q：能否用 `cron` 代替 `schedule`？**  
A：可以。例如每天 8 点：`0 8 * * * cd /opt/industry-watchingtower && .venv/bin/python src/main.py --run-once`。当前项目默认用 `src/main.py` 内建 `schedule` + systemd 常驻。

**Q：本地要梯子才能用 NewsAPI，云上怎么办？**  
A：大陆地域 ECS 往往同样访问不了 `newsapi.org`。优先买 **香港/新加坡** 实例；部署后用第 6.5 节的 `curl` 测 API。若 JSON 提示 localhost/upgrade，是 NewsAPI 套餐限制，需付费或换新闻源。

**Q：NewsAPI 在服务器上报错？**  
A：先看 `curl` 是 **超时（网络）** 还是 **`status":"error"`（套餐）**，再查 `journalctl` 里 fetcher 日志。

**Q：如何卸载？**

```bash
systemctl stop industry-watchtower
systemctl disable industry-watchtower
rm /etc/systemd/system/industry-watchtower.service
systemctl daemon-reload
# 可选：rm -rf /opt/industry-watchingtower
```

---

## 14. 目录与文件对照

| 路径 | 说明 |
|------|------|
| `/opt/industry-watchingtower` | 项目根目录 |
| `/opt/industry-watchingtower/src/.env` | 密钥配置（勿泄露） |
| `/opt/industry-watchingtower/.venv` | Python 虚拟环境 |
| `/etc/systemd/system/industry-watchtower.service` | systemd 服务 |
| `deploy/industry-watchtower.service` | 仓库内服务模板 |
| `deploy/ALIYUN.md` | 本文档 |

---

部署完成后，你的电脑可以关机；云服务器会在每天 **北京时间 08:00** 自动抓取新闻、生成摘要并推送到飞书。
