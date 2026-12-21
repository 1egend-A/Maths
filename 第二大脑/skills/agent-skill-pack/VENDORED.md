> 状态：2026-11-30 · 第三方 skill 的入库清单与出处

# VENDORED —— 本仓库里这些 skill 从哪来

`第二大脑/skills/` 下的下列文件夹是**上游原样复制**（含上游 LICENSE），只用于"换机 / 新会话直接可用"。上游更新后以 `install.ps1` 重装为准，本地副本不保证跟着更新。

抓取时间：2026-11-30。下表 SHA 为抓取时上游 `main` 的 head。

| 本地文件夹 | 上游仓库 | 上游路径 | commit | 许可 | 复制范围 |
| --- | --- | --- | --- | --- | --- |
| `find-skills/` | `vercel-labs/skills` | `skills/find-skills/` | `caee8805f0` | MIT | 全部 |
| `skill-creator/` | `anthropics/skills` | `skills/skill-creator/` | `e4bb5d960d` | Apache-2.0 | 全部（含 scripts/ agents/ references/） |
| `self-improvement/` | `pskoett/pskoett-ai-skills` | `.agents/skills/self-improvement/` | `d8fab5ed2e` | MIT | 全部 |
| `grill-me/`、`grilling/` | `mattpocock/skills` | `skills/productivity/{grill-me,grilling}/` | `255351f0a1` | MIT | 全部（两个需配套） |
| `humanizer-zh/` | `op7418/Humanizer-zh` | 仓库根 | `f4518a8eab` | MIT | 全部（含 tests/） |
| `design-taste-frontend/` | `Leonxlnx/taste-skill` | `skills/taste-skill/` | `952435f63a` | MIT | 全部（约 39MB，含 assets/ 素材库 1631 个文件） |
| `agent-browser/` | `vercel-labs/agent-browser` | `skills/agent-browser/` | `3f43a2affd` | Apache-2.0 | 只有 `SKILL.md` 存根——上游就是这么发的，正文由 CLI `agent-browser skills get core` 提供 |
| `agent-reach/` | `Panniantong/Agent-Reach` | `agent_reach/skill/` | `8d9ecc1f55` | MIT | 全部（SKILL.md + references/） |

## 怎么用这份副本

```powershell
# 换机后二选一
git clone https://github.com/1egend-A/Maths.git
Copy-Item -Recurse Maths\第二大脑\skills\* $HOME\.claude\skills\      # 方式一：直接拷（agent-browser/agent-reach 还需装 CLI）
powershell -File Maths\第二大脑\skills\agent-skill-pack\install.ps1    # 方式二：从上游重装（推荐，含 CLI）
```

注意：
- 方式一里 `agent-skill-pack/`、`figure-beautify/` 也在 `skills/` 下，拷进 `~/.claude/skills/` 后 Claude 也会把它们当 skill 索引——`figure-beautify` 正常可用，`agent-skill-pack` 没有 `SKILL.md`，会被忽略，无副作用。
- `design-taste-frontend/` 39MB 是上游素材库（照片/图标/场景/组件），不是冗余；删了 skill 就跑不起来。

## 升级

不要在这个副本上改。要改就改上游、发 PR，或者在本仓库另建自己的 skill；升级统一走 `install.ps1` 重新拉。

## 2026-12-21 增补：简历技能包（resume-skill pack）

抓取时间：2026-12-21。来源 `Paramchoudhary/ResumeSkills`（3708★，MIT），上游 `main` head = `74ae19e7c6`（2026-06-19）。该仓库共 20 个 skill，这里只挑与"简历编写"直接相关、实用性最高的 6 个原样入库（每个目录含 `SKILL.md` + 上游 `LICENSE`）；其余未装：封面信 / LinkedIn / 面试 / 谈薪 / 高管 / 学术 CV / 创意作品集等方向不匹配。

| 本地文件夹 | 上游仓库 | 上游路径 | commit | 许可 | 复制范围 |
| --- | --- | --- | --- | --- | --- |
| `resume-bullet-writer/` | `Paramchoudhary/ResumeSkills` | `skills/resume-bullet-writer/` | `74ae19e7c6` | MIT | `SKILL.md` + `LICENSE` |
| `resume-quantifier/` | `Paramchoudhary/ResumeSkills` | `skills/resume-quantifier/` | `74ae19e7c6` | MIT | `SKILL.md` + `LICENSE` |
| `resume-tailor/` | `Paramchoudhary/ResumeSkills` | `skills/resume-tailor/` | `74ae19e7c6` | MIT | `SKILL.md` + `LICENSE` |
| `job-description-analyzer/` | `Paramchoudhary/ResumeSkills` | `skills/job-description-analyzer/` | `74ae19e7c6` | MIT | `SKILL.md` + `LICENSE` |
| `resume-ats-optimizer/` | `Paramchoudhary/ResumeSkills` | `skills/resume-ats-optimizer/` | `74ae19e7c6` | MIT | `SKILL.md` + `LICENSE` |
| `resume-formatter/` | `Paramchoudhary/ResumeSkills` | `skills/resume-formatter/` | `74ae19e7c6` | MIT | `SKILL.md` + `LICENSE` |

注意：这套 skill 的示例偏英文/美式简历（1 页、ATS 安全版式等）；中文简历可借鉴其方法，但版式仍以本地 `桌面\简历\github\` 的两页 A4 HTML 模板为准。升级：上游有更新时按上表路径重新拉取覆盖即可。
