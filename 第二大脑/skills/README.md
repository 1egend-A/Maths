> 状态：2026-11-30 · 可复用 skill 索引

# Skills

本目录存放可跨项目复用的技能包。每个 skill 一个文件夹，入口是 `SKILL.md`，配套 `references/` 与 `CHANGELOG.md`。

| Skill | 用途 | 版本 | 最近更新 |
| --- | --- | --- | --- |
| [`figure-beautify/`](figure-beautify/SKILL.md) | 学术论文图表美化：多色柱状图、网格减法、统一色板、MATLAB/matplotlib 配方 | v1.0.0 | 2026-11-29 |
| [`agent-skill-pack/`](agent-skill-pack/README.md) | 8 个外部 Agent Skill 的装法+调用话术+排障（find-skills / skill-creator / self-improvement / agent-browser / agent-reach / humanizer-zh / grilling / design-taste-frontend） | v1.0.0 | 2026-11-30 |

## 维护规则

- 新 skill 先建 `SKILL.md`（frontmatter 的 `name` 用 kebab-case，与文件夹同名），再补 references。
- 例外是 `agent-skill-pack/`：那种是**对外部 skill 的安装手册**（不 vendor 第三方源码），入口是 `README.md` + `install.ps1`。
- 每次升级在 skill 自己的 `CHANGELOG.md` 记一条，并更新上表版本与日期。
- 只写**可复用**的方法与踩坑；项目结论留在 `projects/`，不要混进 skill。
- 本仓库公开：skill 里的示例也要脱敏，不写真实队号、学校、账号、含用户名的绝对路径。
