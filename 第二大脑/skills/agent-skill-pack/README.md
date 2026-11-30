> 状态：2026-11-30 · 8 个外部 Agent Skill 的安装 / 调用 / 排障手册

# Agent Skill 包（agent-skill-pack）

从 GitHub 上收的一批通用 Agent Skill，解决"每次都要重新交代一遍做法"的问题。本目录是**手册**（装法、调用话术、踩坑）；skill 本体已原样入库到上一级的 `skills/<name>/`，出处与 commit 见 [`VENDORED.md`](VENDORED.md)。

- 本机安装位置：`~/.claude/skills/<skill-name>/`（Claude Code 个人 skill 目录，全项目可用）
- 仓库里的位置：`第二大脑/skills/<skill-name>/`（原样副本，可直接拷到 `~/.claude/skills/`）
- 重装/换机：`powershell -ExecutionPolicy Bypass -File install.ps1`（从上游重拉，推荐）
- 装完验证：Claude Code 里 `/skills`，或直接说触发语；命令行工具用 `agent-browser --version`、`agent-reach version`

## 一、八个 skill 总览

| # | Skill（调用名） | 一句话用途 | 来源仓库 | 形态 |
| --- | --- | --- | --- | --- |
| 1 | `find-skills` | 有任务但不知道装什么技能时，先搜再从官方目录装 | `vercel-labs/skills` | 纯 SKILL.md |
| 2 | `skill-creator` | 把重复流程做成新 skill，并用样例评测/改进 | `anthropics/skills` | SKILL.md + 脚本 |
| 3 | `self-improvement` | 把纠正、历史错误、新经验记下来供后续复查 | `pskoett/pskoett-ai-skills` | SKILL.md + 模板 |
| 4 | `agent-browser` | 让 Agent 真的开浏览器：点击、填写、截图、抓数据 | `vercel-labs/agent-browser` | CLI + skill |
| 5 | `agent-reach` | 只读接入各平台内容：网页/字幕/帖子/行情/职位 | `Panniantong/Agent-Reach` | CLI + skill |
| 6 | `humanizer-zh` | 中文去套话、去机械句式，保留事实与语气 | `op7418/Humanizer-zh` | 纯 SKILL.md |
| 7 | `grilling`（`/grill-me`） | 分轮追问，把没想透的需求问到清楚 | `mattpocock/skills` | 纯 SKILL.md ×2 |
| 8 | `design-taste-frontend` | 网页/前端审美升级，去 AI 模板感 | `Leonxlnx/taste-skill` | SKILL.md + 39MB 资源 |

## 二、逐个：什么场景用、怎么喊

> 原则：**先说任务，再找工具**。不要为了用 skill 而用 skill——任务对上了才调。

### 1. find-skills —— 不知道装哪个技能时

- **场景**：手上有活，但没有现成 skill 覆盖；想先看看生态里有没有别人写好的。
- **喊法**：「用 find-skills 帮我找能把 PDF 表格转成 Excel 的技能，比较是否支持扫描件、要什么环境，给候选和来源链接。」
- **边界**：它只负责**找 + 装**，不负责干活；装完再让对应的 skill 上场。

### 2. skill-creator —— 同一套要求说了三遍以上

- **场景**：某个流程（周报、复盘、报告排版）每次都要重新交代一遍；或已有 skill 触发不准、想评测。
- **喊法**：「用 skill-creator 把我的周报流程做成技能。我会给你工作记录和一份满意的周报，先确认规则，再用另一份记录测试。」
- **本机状态**：脚本要 Python 3（已具备 3.12），`scripts/run_eval.py` 等可直接跑。
- **注意**：做出来的 skill 若真要长期用，落到本仓库 `skills/` 下，并在此表登记一行。

### 3. self-improvement —— 同类错误犯第二次

- **场景**：被用户纠正、发现自己的知识过期、反复踩同一个坑，希望把经验留下来。
- **喊法**：「用 self-improvement 记录这次表格整理的教训：订单编号要按文本保留，不能丢开头的 0。把错误原因和正确做法记下来。」
- **产物**：`.learnings/` 下的 `LEARNINGS.md` / `ERRORS.md` / `FEATURE_REQUESTS.md`（按项目目录放）。
- **与本仓库的关系**：项目级经验进 `.learnings/`；跨项目、可复用的才提炼到 `第二大脑/`。

### 4. agent-browser —— 需要看真实页面并动手

- **场景**：要打开网页、点按钮、填表、截图、抓取页面上渲染后的数据；或做探索测试、QA。
- **喊法**：「用 agent-browser 打开我给的 3 个产品链接，比较页面上的价格、规格和交付条件，整理成表并附来源；没写的信息留空说明。」
- **核心工作法**（别看截图猜，先拿快照）：
  ```bash
  agent-browser open <url>
  agent-browser snapshot -i      # 拿 @eN 元素引用
  agent-browser click @e3
  agent-browser snapshot -i      # 页面变了必须重新快照
  ```
- **必守**：每个任务用**自己的 session**（`agent-browser session id --scope worktree --prefix <任务名>`，之后每条命令带 `--session`），否则会抢别人/上次遗留的浏览器窗口。
- **本机状态**：CLI 0.45.0 + Chrome 158 已装（`agent-browser install` 下载约 205MB 到 `~/.agent-browser/browsers/`）。实测打开 example.com 并取标题通过。

### 5. agent-reach —— 从多个平台找材料（只读）

- **场景**：调研一个主题，要抓网页正文、B站/YouTube 字幕、X/Reddit 帖子、雪球行情、招聘岗位等；或内置搜索拿不到正文。
- **喊法**：「用 Agent Reach 查企业知识库的入门资料，优先官方网页和可获取的视频字幕，按'适合谁、准备什么、怎样开始'整理，附原链接。」
- **边界**：**只读**。发帖、评论、点赞、私信一律不做；不替用户登录、不索要密码。
- **常用命令**（全部输出 JSON，读 `ok` / `result` / `error.hint`）：
  ```bash
  agent-reach channels              # 有哪些渠道/动作
  agent-reach <channel> <action>    # 例：agent-reach github search "关键词"
  agent-reach read <url>            # 自动挑渠道读一个链接
  agent-reach doctor --text         # 各渠道状态（离线）
  agent-reach check <channel> --text --search   # 真联网测一次
  agent-reach add <channel>         # 加渠道（微博客/Boss/雪球等需登录）
  ```
- **本机状态**：v1.6.1（uv tool 安装），默认渠道 github / youtube / v2ex / web 就绪；`check github`、`check web` 实测 PASS。B站渠道装不上（见排障）。
- **坑**：PyPI 上那个 `agent-reach` **不是**这个项目，只能从 GitHub 装。

### 6. humanizer-zh —— 初稿信息没问题，但读起来像机器写的

- **场景**：通知、公众号、报告中文本要去掉套话、排比堆砌、机械句式，同时**不许改事实和语气强度**。
- **喊法**：「用 humanizer-zh 改这篇通知，保留时间、地点和报名方式，删掉套话，语气直接自然。给修改稿，并说明改了哪里。」
- **边界**：只做润色，**不**判断作者身份、**不**承诺通过 AI 检测器。

### 7. grilling / grill-me —— 需求还没想透就动手

- **场景**：要做一个方案、办一场活动、开一个新项目，但目标/约束/边界都模糊。
- **喊法**：「用 grill-me 帮我想清楚一场线下读书会。围绕参与者、目标、预算和时长分轮追问，等我回答后继续，最后整理成活动简报。」
- **工作法**：把决策画成**设计树**，每轮只问"前置条件都已定"的那批问题（frontier），每题给出推荐答案，等回答后再进下一轮。别一次抛 20 个问题。
- **注意**：`grill-me` 是**手动触发**（`disable-model-invocation`），要你主动喊，或者直接 `/grill-me`。

### 8. design-taste-frontend —— 做出来的网页"能用但有 AI 味"

- **场景**：落地页、公司/产品站、店铺页的重做或打磨；或你说"这页看着很模板化"。
- **喊法**：「用 Taste Skill 优化这个读书会介绍页，保留活动信息和报名入口，改善排版、配色、字体和留白，减少 AI 模板感，给我可预览的页面。」
- **硬约束**（skill 自带验收门）：单系统（一套色板/字阶/圆角）、一屏一节、边缘对齐、真照片与真产品 UI、首屏入场动效 + 全页 1–2 个"记忆点"；着色器/3D 场景**只在科技、游戏、软件页面**用。
- **本机状态**：需要 Node 22+（本机 24）与 Chrome/Edge/Chromium；脚本无 npm 依赖，10 个 `.mjs` 语法校验通过。产物落 `.taste-skill/`。

## 三、本机安装清单（2026-11-30）

| 目录 `~/.claude/skills/` | 内容 | 依赖 |
| --- | --- | --- |
| `find-skills/` | SKILL.md | — |
| `skill-creator/` | SKILL.md + `scripts/` + `references/` + `agents/` | Python 3 |
| `self-improvement/` | SKILL.md + `references/` + `assets/` + `scripts/` | — |
| `grill-me/`、`grilling/` | 两个 SKILL.md（配套调用） | — |
| `humanizer-zh/` | SKILL.md + `tests/` | — |
| `design-taste-frontend/` | SKILL.md + `scripts/` + `assets/` + `library/`（约 39MB） | Node 22+、Chrome |
| `agent-browser/` | SKILL.md（正文由 CLI 提供） | `npm i -g agent-browser` + `agent-browser install` |
| `agent-reach/` | SKILL.md + `references/`（由 `agent-reach setup` 写入） | `uv tool install` |

全局命令行工具：`agent-browser` 0.45.0、`agent-reach` 1.6.1、`ffmpeg`（agent-reach 私有版 0.8.2）。

## 四、排障记录

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| `agent-reach add bilibili` 报 `UPSTREAM_BROKEN: bili-cli:pip_packages failed: lxml` | 其内部 pip 装 `lxml` 失败；换清华镜像（`PIP_INDEX_URL` / `UV_DEFAULT_INDEX`）**无效**，说明是包内固定下载路径问题，不是镜像 | 先跳过，B站只是可选渠道；隔段时间重跑 `agent-reach add bilibili`，或等上游修 |
| `agent-browser open ... --headless` 报 unknown flag | 该版本没有 `--headless` 这个位置参数 | 不加 headless；需要无头时用 `agent-browser browser` 相关子命令或默认会话 |
| `Agent Reach` 所有渠道显示 `unverified` | `doctor` 是离线快照，不代表坏了 | 用 `agent-reach check <channel> --text --search` 真测一次 |
| 装完 `/skills` 里看不到 | Claude Code 在会话启动/扫描时加载 skills 目录 | 重启会话，或确认文件确实落在 `~/.claude/skills/<name>/SKILL.md` 且 frontmatter `name` 与目录同名 |
| taste-skill 体积 39MB | 内置组件/着色器/素材库 | 正常；**不要**提交进本仓库 |

## 五、维护规则

1. 升级：`agent-browser` 走 `npm i -g agent-browser@latest`；`agent-reach` 走 `agent-reach update`；其余重跑 `install.ps1`（会连仓库里的副本一起刷新）。
2. 仓库里的 `skills/<name>/` 是上游原样副本（许可以 MIT / Apache-2.0 为主，LICENSE 随文件夹），**不要在那儿改**；要改就改上游或在 `skills/` 下另建自己的 skill。
3. 新增/删除 skill 时同步改：本目录第一张表、`skills/README.md` 索引、`VENDORED.md` 出处表。
4. 本仓库公开：示例文本要脱敏，不出现真实账号、手机号、含用户名的绝对路径（统一写 `~/`）。
