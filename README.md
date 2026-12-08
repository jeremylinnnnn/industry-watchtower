# Industry Watchtower（行业瞭望哨）

一个用 Python 写的 AI 行业每日简报工具。定时从 NewsAPI 拉取人工智能相关新闻，调 DeepSeek（OpenAI 兼容接口）整理成中文摘要，通过飞书自定义机器人 Webhook 发到群里。

## 推送效果

| 上半部分 | 下半部分 |
| :---: | :---: |
| ![卡片上半部分](assets/feishu-card-part1.png) | ![卡片下半部分](assets/feishu-card-part2.png) |

## 做了哪些事

- 调 NewsAPI `/v2/everything` 按关键词抓新闻，条数限制在 5～10 条，按 URL（无 URL 时按标题）去重。
- 调 DeepSeek 生成约 800～1000 字的中文简报，固定分「今日重点、关键信息、趋势判断、关注建议」四段。接口按 OpenAI `/v1/chat/completions` 格式请求，改环境变量就能换其他兼容模型。
- 默认发飞书交互卡片（`card_builder.py` 按 1800 字符切块，附参考链接和原文按钮）；卡片发送失败时自动改发纯文本，也可以开开关在卡片后补发全文。
- NewsAPI、DeepSeek、飞书三个请求都走同一套指数退避重试（`1s / 2s / 4s`），只重试超时、429 和 5xx，遇到 400/401 直接报错。
- 抓不到新闻或摘要报错时，会把截断后的错误信息发到飞书群里提醒，方便无人值守时及时发现问题。

## 本地运行

需要 Python 3.9+。

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r src/requirements.txt
cp src/.env.example src/.env     # Windows: copy src\.env.example src\.env
```

编辑 `src/.env`，填好下面三个必填项（真实 `.env` 已在 `.gitignore` 中忽略，不要提交）：

| 变量 | 必填 | 说明 |
| :--- | :---: | :--- |
| `NEWS_API_KEY` | 是 | [NewsAPI](https://newsapi.org) API Key |
| `DEEPSEEK_API_KEY` | 是 | [DeepSeek](https://platform.deepseek.com) API Key |
| `FEISHU_WEBHOOK_URL` | 是 | 飞书群自定义机器人 Webhook 地址 |
| `DEEPSEEK_BASE_URL` | 否 | 默认 `https://api.deepseek.com` |
| `DEEPSEEK_MODEL` | 否 | 默认 `deepseek-v4-pro`（按实际使用的模型修改） |
| `NEWS_QUERY` | 否 | 检索关键词，默认 `artificial intelligence OR generative AI` |
| `NEWS_PAGE_SIZE` | 否 | 抓取条数（自动限制在 5～10），默认 `8` |
| `SCHEDULE_TIME` | 否 | 每日运行时间（按机器本地时区），默认 `08:00` |
| `FEISHU_USE_CARD` | 否 | 是否发交互卡片，默认 `true` |
| `FEISHU_APPEND_FULL_TEXT` | 否 | 卡片后是否追加一条纯文本全文，默认 `false` |

运行方式：

```bash
# 立即跑一次，调试或手动触发用
python src/main.py --run-once

# 常驻进程，每天到 SCHEDULE_TIME 自动执行
python src/main.py
```

## 云服务器部署

仓库里附了一份 Ubuntu + systemd 的阿里云 ECS 部署步骤和服务文件模板：

- [deploy/ALIYUN.md](deploy/ALIYUN.md)
- [deploy/industry-watchtower.service](deploy/industry-watchtower.service)

注意：NewsAPI 在大陆服务器上大多直连不上，部署时建议选香港或新加坡节点；systemd 模板里设置了 `TZ=Asia/Shanghai`，保证定时按北京时间触发。

## 目录结构

```text
.
├── src/
│   ├── main.py              # 入口：--run-once 与每日定时调度
│   ├── config.py            # 读 .env 配置与时间格式校验
│   ├── fetcher.py           # NewsAPI 抓取与去重
│   ├── summarizer.py        # DeepSeek 摘要请求
│   ├── card_builder.py      # 飞书交互卡片组装与分块
│   ├── notifier.py          # 飞书 Webhook 发送与返回码检查
│   ├── retry_utils.py       # HTTP 指数退避重试
│   ├── requirements.txt
│   └── .env.example
├── deploy/
│   ├── ALIYUN.md
│   └── industry-watchtower.service
├── assets/
│   ├── feishu-card-part1.png
│   └── feishu-card-part2.png
├── .gitignore
├── LICENSE
└── README.md
```

## License

[MIT](LICENSE)
