# 拾光 AI · 每日简报

一份给个人使用的中文 AI 简报。默认关注办公、写作、编程、设计和副业效率，优先 ChatGPT、Gemini、DeepSeek。用自己的 GitHub 账号发布一次后，电脑关机也可以更新。

## 先看清它怎样运行

每天北京时间 **08:00**，GitHub Actions 启动临时 Linux 机器，拉取官方博客、产品更新日志与稳定版发布说明。Python 先去重、去掉明显的推广并筛出最多 16 条候选，再在这台机器上运行开源中文模型 Qwen3 4B Instruct。脚本检查模型的 JSON，把原始链接和日期填回去，存成一期简报。GitHub Pages 只发布 `site/`。访客打开网页即可阅读，已打开的页面每 5 分钟检查新版，重新切回浏览器时也会检查。

| 环节 | 费用和条件 |
| --- | --- |
| 仓库、网站 | GitHub Free 的[公开仓库支持 Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages)，可使用免费 `github.io` 地址。 |
| 定时构建 | 用[公开仓库标准 Linux 运行器](https://docs.github.com/en/billing/concepts/product-billing/github-actions)，不切换大型运行器。模型与运行包共约 2.53 GB，首次构建下载，此后尽量复用缓存。在默认 10 GB 缓存额度内，不要开启付费扩容。 |
| 大模型 | 每次在构建机本地推理，**无需模型 API Key，模型调用费 0 元**。使用 [Qwen3 4B Instruct 的量化模型](https://ollama.com/library/qwen3%3A4b-instruct-2507-q4_K_M) 和 [llama.cpp CPU 运行包](https://github.com/ggml-org/llama.cpp/releases/tag/b13678)。[GitHub Models 已在 2026 年 7 月 30 日停服](https://docs.github.com/en/github-models)。 |
| 信息源 | 下列公开源无需付费。GitHub 发布接口由 Actions 自动提供临时 `GITHUB_TOKEN`，用来提高请求限额。无需申请个人令牌或设置 Secrets。 |

按以上设置预计 **每月 0 元**，无需信用卡、数据库、服务器、域名或常开的个人电脑。首次运行下载模型只发生在 GitHub 端，浏览器不会下载模型。仓库内容和网页都公开。请勿把私人笔记、客户数据、密码或密钥放进文件。收藏、已读、主题保存在浏览器，清理网站数据后会丢失，不跨设备同步。离线预览与正式网址也各自保存。

> 时间是计划触发时刻。排队、下载、生成和发布还要花时间。整点高峰可能推迟甚至漏跑，所以还配置了 08:47 的检查。同一时间只会有一个流程写入归档。当天已出刊且线上数据一致时直接跳过。公开仓库连续 60 天没有活动可能被 GitHub 暂停定时任务。详见 [GitHub 定时任务说明](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)。

### 独立晨间检查

本站保留 GitHub 08:00 和 08:47 定时任务，同时通过 [cron.surf 公开仓库免费计划](https://cron.surf/zh/github) 调用 Morning check。只为本站仓库安装该 GitHub App 即可，无需把个人令牌交给调度服务。复制项目到新仓库时必须单独安装。

- 每天北京时间 08:00、08:15、08:35 由外部服务调用 `.github/workflows/morning.yml`，再复用 `daily.yml`。两种入口共用同一把锁，依次检查默认分支最新提交。
- 上午 8 点后还没出刊会重试，包括抓取失败、模型失败、没有入选新闻。只有符合标准的内容才会发布。若已经生成而线上简报或日志还不同步，则只重新部署已有文件。线上完全一致时跳过。
- 在 Actions 的 Morning check 里查看每次检查，结果摘要会说明具体原因。外部调度显示为 `workflow_dispatch`。需要手动检查时运行 Morning check。只有确实要再做一期，才在 AI Daily 的 Run workflow 中勾选「立即重新抓取」。
- 如要改时刻，同步修改 `morning.yml` 的 Asia/Shanghai 表达式和 `daily.yml` 的 UTC 计划。删除外部定时注释并卸载此应用可以停用独立调度，原有 GitHub 计划仍保留。
- 08:00 为触发时刻，排队、生成和发布仍需要时间。两种调度都依赖 GitHub Actions 执行和 Pages 发布，平台故障期间仍可能延迟。

## 文件夹结构

```text
ai-daily/
├── README.md
├── .gitignore
├── .github/
│   └── workflows/
│       ├── morning.yml                 独立定时调度入口
│       └── daily.yml                   定时、手动运行、缓存、回写和发布
├── config/
│   ├── profile.json                    关注领域、工具、排除词和条数
│   ├── sources.json                    10 个源和允许的原文域名
│   ├── methods.json                    16 条可修改的实战模板
│   └── prompt.txt                      完整中文系统提示词
├── scripts/
│   ├── sources.py                      RSS、Atom、DeepSeek、GitHub 采集
│   ├── engine.py                       校验并启动本地模型
│   ├── editor.py                       排序、去重、JSON Schema、成稿校验
│   ├── morning.py                      检查仓库与线上发布状态
│   └── update.py                       串联流程、更新日志和归档
├── site/
│   ├── index.html                      阅读界面
│   ├── style.css                       响应式布局、深浅色
│   ├── app.js                          搜索、归档、收藏、已读与复制
│   ├── dawn.svg                        页头插画
│   ├── mark.svg                        站点图标
│   └── data/
│       ├── latest.json                 最近一期成功发布的完整内容
│       ├── library.json                网页读取的方法库
│       ├── status.json                 信息源状态、近期运行和各期索引
│       └── archive/                    每次出刊新增一个带时间戳的 JSON
└── tests/
    ├── test_sources.py                 信息源解析、失败隔离测试
    ├── test_morning.py                 触发、补跑、补发与去重测试
    └── test_pipeline.py                去重、模型输出、归档和失败保留测试
```

完整代码按文件直接提供。部署请用整个项目。随附的 `打开即看.html` 是能双击打开的单文件快照，适合先试阅读、收藏和搜索，里面的数据不会自动改变。公开站点会从 JSON 更新。

## 订阅源与筛选方式

| 官方来源 | 接口 | 为什么保留 |
| --- | --- | --- |
| OpenAI | [News RSS](https://openai.com/news/rss.xml) | ChatGPT、模型、API 与使用政策 |
| Google Gemini | [Gemini RSS](https://blog.google/products-and-platforms/products/gemini/rss/) | Gemini 的个人使用场景 |
| DeepSeek | [官方更新日志](https://api-docs.deepseek.com/zh-cn/updates/) | 网页端、App、API、价格调整。按日期标题解析，原文链接保留章节锚点 |
| Google AI | [AI RSS](https://blog.google/innovation-and-ai/technology/ai/rss/) | 多模态、模型和新工具 |
| Google Workspace | [产品更新 RSS](https://feeds.feedburner.com/GoogleAppsUpdates) | 表格、邮件、会议、视频和办公自动化 |
| GitHub | [Changelog RSS](https://blog.github.com/changelog/feed/) | Copilot 模型上线、停用和权限变化 |
| OpenAI Codex | [最新稳定版](https://api.github.com/repos/openai/codex/releases/latest) | 编程助手的新功能 |
| Claude Code | [Releases](https://api.github.com/repos/anthropics/claude-code/releases?per_page=5) | 代码工作流 |
| Gemini CLI | [Releases](https://api.github.com/repos/google-gemini/gemini-cli/releases?per_page=10) | 命令行自动化 |
| Ollama | [Releases](https://api.github.com/repos/ollama/ollama/releases?per_page=6) | 本地运行模型和开源工具 |

内容目标是每期 **5–10 条动态、3–5 条工作流**，默认上限 7 条动态并选取 4 条工作流。合格动态不足 5 条时按实际条数显示，完全没有新内容则保留上期。实战方法从 16 条模板中按主题挑选，尽量避开最近两期用过的模板，库内可浏览全部。工具版本按网页端、文本对话等适用版本标明，日期是模板更新日，未逐款工具实测。旧方法提醒要求有明确的新旧依据，证据不足时可为零。不同账号能用的功能可能有差异。

- **模型指令**完整保存在 [config/prompt.txt](config/prompt.txt)。输入含关注偏好、候选编号与原文片段、近期已收录标题和方法编号。模型只输出 `news`、`changes`、`methods` 三个字段。严格结构由 [scripts/editor.py](scripts/editor.py) 的 `format_schema` 生成。链接、发布日期、来源、方法正文由程序按编号取回。
- **去重**先规范链接并忽略跟踪参数，比较原标题和中文标题，再请模型合并同一事件。默认只看最近 10 天，并对照至少最近 65 天的归档。跨站不同写法的同一事件仍可能漏判。
- **防编造**跳过缺发布日期、无正文、域名不匹配或还在预发布的条目。对候选编号、摘要句数、数字、免费及部分权限表述做检查。仍可能有翻译错误或事实遗漏，尤其价格、地区和配额请点原文确认。来源给出时间戳时转为北京时间，只有日期时保留该日期。首期经人工整理，采用原文标示日期，可能与北京时间相差一天。
- **容错**各源独立限时，并发抓取。暂时性错误会重试一次，额度耗尽或无效数据直接跳过。全部源失败、模型失败或整批被校验拒绝时保留 `latest.json` 和归档。网页右上方的时钟图标可以选期，横幅的「更新日志」显示最近一次源状态、上次检查和最近 30 次运行。严重错误会在发布状态页后将 Actions 标红，便于定位。若连 Git 提交、测试或 Pages 部署都失败，在线站点仍是旧版，须看 Actions 里的错误日志。

## 部署清单 · 第一次用 GitHub 也可以照做

**准备**　下载 `ai-daily.zip` 后在电脑上解压。另准备一个免费的 [GitHub 账号](https://github.com/signup)，安装 [GitHub Desktop](https://desktop.github.com/) 并用该账号登录。无需在电脑上安装 Python 或模型。下面按 Windows 界面说明。

1. **创建本地仓库。** 在 GitHub Desktop 点 `File → New repository`，Name 填 `ai-daily`，Local path 选一个空闲的父文件夹。保持 README、Git ignore 和 License 为默认空选项，点 `Create repository`。不要把解压目录选成同名嵌套目录。
2. **放入代码。** 在 Desktop 点 `Repository → Show in Explorer`，打开刚创建的仓库。再打开解压目录，进入能同时看到 `README.md`、`site` 和 `config` 的那一层，复制这一层的**全部内容**到新仓库。若看不到点号开头的文件，打开资源管理器「查看 → 显示 → 隐藏的项目」。不要覆盖 Desktop 创建的 `.git`。必须能看到 `ai-daily/.github/workflows/daily.yml`，不要只上传 ZIP 或 `site`。
3. **发布为公开仓库。** 回到 Desktop，检查左侧 Changes 中有 `.github/workflows/daily.yml`。在 Summary 输入 `First edition`，点 `Commit to main`（分支实际名称可能不同）。点 `Publish repository`，取消勾选 `Keep this code private`，确认这是自己的个人账号，点 `Publish repository`。[图文指引](https://docs.github.com/en/desktop/overview/creating-your-first-repository-using-github-desktop)
4. **开启 Pages。** 在浏览器打开 `https://github.com/你的用户名/ai-daily`，点仓库的 `Settings → Pages`。在 `Build and deployment → Source` 选择 **GitHub Actions**。不要另建示例工作流。[官方说明](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)
5. **检查定时任务和权限。** 点仓库的 `Actions`，如弹出启用提示，确认启用。左边应出现 **AI Daily**。项目已声明写入本仓库内容和发布 Pages 所需的权限，个人仓库通常无须手工打开额外权限。无需填写 Secrets、API Key 或个人令牌。`.github/workflows/daily.yml` 中已有两行定时计划，无须再添加计划。
6. **立即运行一次。** 点 `Actions → AI Daily → Run workflow`，选择默认分支并点绿色 `Run workflow`。首次要下载约 2.5 GB 模型，请留出数分钟或更久。已有当天简报时默认只检查，首次部署可勾选「立即重新抓取」。点击这次任务，先看 `build` 再看 `deploy`。[如何手动运行](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow)
7. **验收网页。** 打开 `Settings → Pages → Visit site` 或部署任务给出的链接，通常为 `https://你的用户名.github.io/ai-daily/`。点「更新日志」，确认最近检查已变为你刚刚运行的时间。点一条收藏，刷新后进「我的收藏」验证。再打开历史归档、复制一个方法提示词。没有合格新闻时上次内容更新时间不会改变，检查时间仍会变化。
8. **确认自动运行。** 次日北京时间 08:00 后到 Actions 查看触发方式为 `schedule` 的记录。08:47 的任务若快速结束且跳过部署，通常表示当天已正常更新。若整点延迟，请稍等或用第 6 步补跑。GitHub Desktop 不需要保持打开。

## 以后怎么改

在 GitHub 仓库网页打开对应文件，点右上角铅笔，修改并点 `Commit changes` 保存到默认分支。配置将在下次运行时生效，也可以再点一次 `Run workflow` 并勾选「立即重新抓取」。JSON 文件用英文双引号、英文逗号，不要加注释或末尾逗号。

| 我要做什么 | 修改哪里 |
| --- | --- |
| 调整关注领域和工具 | `config/profile.json` 的 `interests`、`tools`、`keywords`、`exclude`。例如只关注设计就把 `interests` 改成 `["设计"]`，把常用图像工具名加入 `tools`。这是排名偏好，精确只看某一类可以在网页用筛选。 |
| 调整条数 | `newsLimit` 可设 5–10，`methodCount` 可设 3–5，`lookbackDays` 可设 1–60。 |
| 增删信息源 | `config/sources.json` 删除不需要的整项，或仿照下方例子新增一项。RSS 使用 `rss`，带发布日期的 Atom 可用 `atom`。列表中不同来源用英文逗号隔开。 |
| 修改实战方法 | `config/methods.json` 中复制一整条，使用唯一的 `m-` 开头编号，修改标题、步骤、模板、工具、标签和真实更新日。避免填入真实业务资料。 |
| 调整总结口径 | 编辑 `config/prompt.txt`。保留字段、编号约束和禁止编造要求。要改字段，需同步调整 `scripts/editor.py` 和 `site/app.js`。 |
| 修改时间 | `.github/workflows/daily.yml` 最前面的两行 cron 都按 UTC。每天北京时间 09:00 和 09:47 对应 `'0 1 * * *'` 和 `'47 1 * * *'`。网页自动读取第一行的北京时间。保留每天固定时分的格式。 |

新增来源的完整示例，可将下列对象加入来源数组。仅添加可信的公开 HTTPS 订阅，不要填写带密钥的地址。若原文域名和订阅域名不同，在 `hosts` 里列出允许的原文主机名。

```json
{
  "name": "GitHub CLI",
  "type": "github",
  "url": "https://api.github.com/repos/cli/cli/releases?per_page=5",
  "keywords": ["Copilot", "agent"]
}
```

## 常见问题

| 现象 | 处理 |
| --- | --- |
| 找不到 AI Daily 或运行按钮 | 确认工作流文件处在默认分支根目录的 `.github/workflows/daily.yml`，Actions 已启用，并使用仓库所有者账号。 |
| `git push` 提示权限不足 | 查看 `Settings → Actions → General` 是否允许 GitHub 官方 Actions 和流程声明的写权限，确认默认分支允许机器人直接写入。组织策略或保护规则可能禁止回写，个人仓库最简单。 |
| Pages 404 或部署报错 | 确认选择 GitHub Actions 作为 Pages 来源，重新手动运行，等 `deploy` 完成。从 Pages 设置页打开实际网址，注意项目名这一段。 |
| 模型下载失败、超时或校验失败 | 点开 `build → Fetch, curate and validate` 看错误。网络问题可手动重试。怀疑缓存损坏可到 `Actions → Caches` 清除本项目的 `cpu-` 缓存后再跑。不要关闭校验。 |
| 某个源一直异常 | 查看「更新日志」中的状态，打开订阅源检查是否改版。GitHub 接口可能暂时限流。若只是一两个源不可用，其余源照常生成。 |
| 很久没有计划记录 | 在 `Actions → AI Daily` 检查是否出现 `Enable workflow`，启用后手动补跑，确认默认分支仍有工作流。 |
| 提交后想同步到电脑 | 在 Desktop 先点 `Fetch origin` 和 `Pull origin`，再开始本地修改，以免与每日归档提交冲突。 |

## 可选的本地开发

需要 Python 3.12，脚本只用标准库。**在项目根目录执行**。只预览网站无需下载模型。

```sh
python -m http.server 8000 --bind 127.0.0.1 --directory site
```

打开 [http://127.0.0.1:8000/](http://127.0.0.1:8000/)，按 Ctrl+C 停止。离线测试不会访问网络或改变当前简报。

```sh
python -m unittest discover -s tests -v
```

以下命令会实际抓取、生成并写入 `site/data/`。自动下载模型运行包支持 Windows x64、Linux x64，首次请预留至少 4 GB 磁盘空间和足够内存。端口 `127.0.0.1:18089` 仅在生成期间使用。`.engine/` 已被 Git 忽略，不要上传到仓库。

```sh
python -m scripts.update
```
