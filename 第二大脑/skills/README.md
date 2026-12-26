> 状态：2026-12-27 · 可复用 skill 索引

# Skills

本目录存放可跨项目复用的技能包。每个 skill 一个文件夹，入口是 `SKILL.md`，配套 `references/` 与 `CHANGELOG.md`。

## 自制 skill

| Skill | 用途 | 版本 | 最近更新 |
| --- | --- | --- | --- |
| [`figure-beautify/`](figure-beautify/SKILL.md) | 学术论文图表编撰：选型矩阵、精准呈现、柱状图配色、网格减法、统一色板、期刊级多面板图、MATLAB/matplotlib 配方 | v1.2.0 | 2026-12-13 |
| [`math-typesetting/`](math-typesetting/SKILL.md) | 公式与行内符号排版：LaTeX→OMML、符号表、函数名正体、验收清单，消灭 `μ_j` 式写法 | v1.0.1 | 2026-12-12 |
| [`text-layout/`](text-layout/SKILL.md) | 文本排版：有序号/并列要点逐行写，不把多条内容挤成一段；列表与表格选择、写完自查 | v1.0.0 | 2026-12-27 |

## 外部 skill（上游原样副本，可直接拷进 `~/.claude/skills/`）

装法、调用话术、排障见 [`agent-skill-pack/README.md`](agent-skill-pack/README.md)，出处与 commit 见 [`agent-skill-pack/VENDORED.md`](agent-skill-pack/VENDORED.md)。

| Skill | 用途 | 上游 | 最近同步 |
| --- | --- | --- | --- |
| [`find-skills/`](find-skills/SKILL.md) | 不知道装哪个技能时先搜再装 | `vercel-labs/skills` | 2026-11-30 |
| [`skill-creator/`](skill-creator/SKILL.md) | 把重复流程做成 skill 并做样例评测 | `anthropics/skills` | 2026-11-30 |
| [`self-improvement/`](self-improvement/SKILL.md) | 记录纠正/错误/新经验，供后续复查 | `pskoett/pskoett-ai-skills` | 2026-11-30 |
| [`grill-me/`](grill-me/SKILL.md) · [`grilling/`](grilling/SKILL.md) | 分轮追问，把没想透的需求问清楚（配套） | `mattpocock/skills` | 2026-11-30 |
| [`humanizer-zh/`](humanizer-zh/SKILL.md) | 中文去套话、去机械句式，不改事实 | `op7418/Humanizer-zh` | 2026-11-30 |
| [`design-taste-frontend/`](design-taste-frontend/SKILL.md) | 网页/前端审美升级，去 AI 模板感（39MB 素材库） | `Leonxlnx/taste-skill` | 2026-11-30 |
| [`agent-browser/`](agent-browser/SKILL.md) | 真开浏览器点击/填表/截图/抓数据 | `vercel-labs/agent-browser` | 2026-11-30 |
| [`agent-reach/`](agent-reach/SKILL.md) | 只读抓多平台内容（网页/字幕/帖子/行情/职位） | `Panniantong/Agent-Reach` | 2026-11-30 |
| [`resume-bullet-writer/`](resume-bullet-writer/SKILL.md) | 简历条目改写：X-Y-Z / STAR、动词、量化、常见错误 | `Paramchoudhary/ResumeSkills` | 2026-12-21 |
| [`resume-quantifier/`](resume-quantifier/SKILL.md) | 给缺数字的经历找指标、估算与前后对比 | `Paramchoudhary/ResumeSkills` | 2026-12-21 |
| [`resume-tailor/`](resume-tailor/SKILL.md) | 按目标 JD 定制简历（真实前提下重排/强调） | `Paramchoudhary/ResumeSkills` | 2026-12-21 |
| [`job-description-analyzer/`](job-description-analyzer/SKILL.md) | 拆 JD、算匹配分、找差距与投递策略 | `Paramchoudhary/ResumeSkills` | 2026-12-21 |
| [`resume-ats-optimizer/`](resume-ats-optimizer/SKILL.md) | ATS 兼容性检查与关键词匹配评分 | `Paramchoudhary/ResumeSkills` | 2026-12-21 |
| [`resume-formatter/`](resume-formatter/SKILL.md) | 简历版式与可扫读性规范（偏 ATS 安全版式） | `Paramchoudhary/ResumeSkills` | 2026-12-21 |

## 维护规则

- 新 skill 先建 `SKILL.md`（frontmatter 的 `name` 用 kebab-case，与文件夹同名），再补 references。
- 外部 skill 是**原样副本**，不在本仓库里改；升级走 `agent-skill-pack/install.ps1` 重拉，改完同步 `VENDORED.md` 的 commit。
- `agent-skill-pack/` 是个例外：它是**手册**不是 skill（入口 `README.md` + `install.ps1`），Claude 扫不到 `SKILL.md` 会直接忽略。
- 每次升级在 skill 自己的 `CHANGELOG.md` 记一条（外部 skill 没有 CHANGELOG 的，记在 `VENDORED.md`），并更新上表日期。
- 只写**可复用**的方法与踩坑；项目结论留在 `projects/`，不要混进 skill。
- 本仓库公开：skill 里的示例也要脱敏，不写真实队号、学校、账号、含用户名的绝对路径。
