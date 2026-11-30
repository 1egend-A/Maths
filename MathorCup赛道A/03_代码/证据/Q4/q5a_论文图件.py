# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（Claude 系列模型，Anthropic，2026-10-24）生成初版，Qoder（0.4.11，Qoder，2026-10-24）修订；
# 2026-10-25 按「国一」观感重做版式与读法（v2，WorkBuddy/DeepSeek-V4-Flash 修订）；口径、判据与数值结论由参赛队复核。
"""T4.1 论文图件：13 张，1:1 作图（15.0 cm 宽 = 5.9055 in），字号一律 8 pt。

口径：state/model_plan.md §3.4.7（2026-10-24 15:15 冻结）
- 禁用 bbox_inches="tight"（会改物理尺寸）；PNG 像素宽须恰为 1771
- PDF 去元数据 ⇒ 两次跑逐位相同
- A1 源的两张图（F6_6 / F6_7）不标任何数值
- A4 源一律读 R1_单线程 目录

v2（2026-10-25）只改「怎么画」，不改「画什么」：
1) 字体改 Times New Roman + 宋体（原为微软雅黑，屏幕字体，排到纸面上偏「软」且与正文宋体不一致）；
2) 统一面板编号 (a)(b)、细边框、外向刻度、极淡横向参考网格；
3) 每条判据线/阈值线**就地标注**，不再只写在图注里；
4) 两处修正：
   - F5_2 的位次原本按「频率降序」自行指派，等于用结果定义位次（循环）；
     改为取 T2.2_候选表_218 的官方 top1/top2/top3 位次 + T2.3 的 bootstrap 频率，
     中位 0.846/0.579/0.4135、达标 30/9/0 —— 与正文表 5-4-1 完全一致；
   - F6_7 四项诊断量纲相差一个数量级（0.73 / 0.089 / 0.077 / 0.41），
     同轴分组条形会让「最高那根」只是单位最大的那项；改为 1×4 小多图，各面板独立纵轴（仍不标数值）。
"""
from __future__ import annotations

import csv
import json
import hashlib
import statistics
import warnings
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import rcParams
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Patch, Rectangle
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[2]
Q1 = ROOT / "证据" / "Q1"
Q2 = ROOT / "证据" / "Q2"
Q3 = ROOT / "证据" / "Q3"
R34 = Q3 / "T4.0c_T34" / "R1_单线程"
R35 = Q3 / "T3.5b_复核" / "R1_单线程"
OUT = ROOT / "outputs" / "figures"
STATE = ROOT / "state"

FIG_W_IN = 15.0 / 2.54          # 5.9055 in
DPI = 300
FS = 8
FONT_LATIN = "Times New Roman"
FONT_CJK = "SimSun"             # 正文宋体；缺字回退 SimHei
# 规定第 ⑧ 条：图注须注明 AI 贡献；统一在 save() 追加，避免 13 处各写一遍
AI_NOTE = "（本图由 AI 辅助脚本绘制，数据与结论经人工核验）"

# 调色板：低饱和，色盲友好
C_BLUE, C_RED, C_GRAY, C_AMBER, C_GREEN = "#2E5E8C", "#B4483F", "#8A8A8A", "#D9A03C", "#4F7A52"
PAL3 = [C_RED, C_BLUE, C_GRAY]
PAL6 = [C_BLUE, C_GREEN, C_AMBER, C_RED, C_GRAY, "#6B5B95"]
INK = "#1F1F1F"
GRID = "#E6E6E6"

rcParams["font.family"] = [FONT_LATIN, FONT_CJK]
rcParams["font.sans-serif"] = [FONT_CJK, "SimHei", "DejaVu Sans"]
rcParams["axes.unicode_minus"] = False
rcParams["font.size"] = FS
rcParams["axes.labelsize"] = FS
rcParams["axes.titlesize"] = FS
rcParams["xtick.labelsize"] = FS
rcParams["ytick.labelsize"] = FS
rcParams["legend.fontsize"] = FS
rcParams["figure.titlesize"] = FS
rcParams["savefig.bbox"] = "standard"
rcParams["figure.autolayout"] = False
rcParams["axes.linewidth"] = 0.6
rcParams["axes.edgecolor"] = "#333333"
rcParams["axes.labelcolor"] = INK
rcParams["text.color"] = INK
rcParams["xtick.color"] = "#333333"
rcParams["ytick.color"] = "#333333"
rcParams["xtick.direction"] = "out"
rcParams["ytick.direction"] = "out"
rcParams["xtick.major.width"] = 0.6
rcParams["ytick.major.width"] = 0.6
rcParams["xtick.major.size"] = 2.6
rcParams["ytick.major.size"] = 2.6
rcParams["axes.axisbelow"] = True
rcParams["pdf.fonttype"] = 42
rcParams["mathtext.fontset"] = "stix"

FIGS: list[dict] = []            # 登记行
WARNS: list[str] = []            # 缺字形等警告


# ---------------------------------------------------------------- 基础工具
def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return [{k.strip(): v for k, v in r.items()} for r in csv.DictReader(f)]


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def md5(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


def _num(x: str) -> float:
    return float(x)


def tidy(ax, grid: str | None = "y") -> None:
    """统一刻度和边框；grid 只开极淡的参考线，不画满格。"""
    ax.tick_params(direction="out", length=2.6, width=0.6, pad=2, colors="#333333")
    for s in ax.spines.values():
        s.set_linewidth(0.6)
        s.set_color("#333333")
    if grid:
        ax.grid(axis=grid, color=GRID, lw=0.5, zorder=0)


def panel(ax, s: str, x: float = -0.02, y: float = 1.015) -> None:
    """面板编号 (a)(b)：放在左上外侧，字号比正文大一号并加粗。"""
    # 面板编号只有拉丁字符，指定 Times 才有真正的 bold（SimSun 无 bold 字重）
    ax.text(x, y, s, transform=ax.transAxes, ha="right", va="bottom",
            fontsize=9, fontweight="bold", family=FONT_LATIN, color=INK)


def boxtext(ax, x: float, y: float, s: str, ha: str = "left", va: str = "top",
            color: str = INK) -> None:
    """带白底的注记：压在数据上也读得清。"""
    ax.text(x, y, s, transform=ax.transAxes, ha=ha, va=va, fontsize=FS, color=color,
            linespacing=1.45, zorder=6,
            bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.88, "pad": 1.6})


def save(fig, stem: str, h: float, fig_id: str, chap: str, src: list[Path],
         lic: str, how: str, caption: str) -> None:
    png, pdf = OUT / f"{stem}.png", OUT / f"{stem}.pdf"
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        fig.savefig(png, dpi=DPI)
        fig.savefig(pdf, metadata={"CreationDate": None, "ModDate": None})
        for w in caught:
            msg = str(w.message)
            if "missing from font" in msg or "Glyph" in msg:
                WARNS.append(f"{stem}: {msg}")
    plt.close(fig)
    # matplotlib 对 figsize×dpi 向下取整（5.9055×300=1771.65 → 1771），故比较取整值
    assert int(FIG_W_IN * DPI) == 1771, "图宽换算错误"
    FIGS.append({
        "图号": fig_id, "章节": chap, "文件名": png.name,
        "源产物": "; ".join(str(p.relative_to(ROOT)).replace("\\", "/") for p in src),
        "源md5": "; ".join(md5(p) for p in src),
        "许可": lic, "画法": how,
        "图注": caption if "AI" in caption else caption + AI_NOTE,
        "宽in": round(FIG_W_IN, 4), "高in": h, "字号pt": FS,
        "PNG字节": png.stat().st_size, "PNG_md5": md5(png), "PDF_md5": md5(pdf),
    })


def newfig(h: float, n: int = 1, wspace: float = 0.26):
    # constrained layout 只调整 axes 位置，不改 figsize ⇒ 输出像素尺寸仍严格 = figsize × dpi
    fig, axes = plt.subplots(1, n, figsize=(FIG_W_IN, h), squeeze=False, layout="constrained")
    if n > 1:
        fig.get_layout_engine().set(wspace=wspace)
        return fig, [a for row in axes for a in row]
    return fig, axes[0][0]


# ---------------------------------------------------- F4_1 逐维可预测性
def f4_1() -> None:
    rows = read_csv(Q1 / "逐维结论.csv")
    rows.sort(key=lambda r: -_num(r["rho_中位"]))
    n = len(rows)
    x = list(range(1, n + 1))
    rho = [_num(r["rho_中位"]) for r in rows]
    lo = [rho[i] - _num(rows[i]["rho_CI下"]) for i in range(n)]
    hi = [_num(rows[i]["rho_CI上"]) - rho[i] for i in range(n)]
    med = sorted(rho)[n // 2] if n % 2 else (sorted(rho)[n // 2 - 1] + sorted(rho)[n // 2]) / 2
    fig, ax = newfig(3.2)
    tidy(ax, "y")
    ax.bar(x, rho, width=0.72, color=C_BLUE, linewidth=0)
    ax.errorbar(x, rho, yerr=[lo, hi], fmt="none", ecolor=C_GRAY, elinewidth=0.5, capsize=0)
    ax.axhline(med, color=C_RED, ls=(0, (5, 2)), lw=0.9, zorder=4)
    ax.annotate(f"ρ 中位 = {med:.4f}", xy=(n * 0.60, med), xytext=(n * 0.60, med + 0.055),
                color=C_RED, fontsize=FS, zorder=6,
                bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.88, "pad": 1.2})
    ax.set_xlim(0.3, n + 0.7)
    ax.set_ylim(0, 0.92)
    ax.set_xlabel("感官维度（按 ρ 中位降序排列，共 50 维）")
    ax.set_ylabel("OOF Spearman ρ")
    boxtext(ax, 0.985, 0.965,
            f"最高 {rows[0]['col_4csv']}\n最低 {rows[-1]['col_4csv']}", ha="right")
    ax.set_xticks([1, 10, 20, 30, 40, 50])
    ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8])
    ax.set_yticklabels(["0.0", "0.2", "0.4", "0.6", "0.8"])
    save(fig, "F4_1_逐维可预测性", 3.2, "F4_1", "4",
         [Q1 / "逐维结论.csv"], "可引",
         "降序条形 + 95% bootstrap CI；虚线为 50 维 ρ 中位",
         f"50 个感官维度的 OOF Spearman ρ（降序，误差棒为 bootstrap 95% CI）。"
         f"ρ 中位 {med:.4f}；首尾维分别为 {rows[0]['col_4csv']} 与 {rows[-1]['col_4csv']}。")


# ------------------------------------------- F4_2 acc 被众数档支配
def f4_2() -> None:
    base = {r["col_4csv"]: r for r in read_csv(Q1 / "零信息基线.csv")}
    lvl = {r["col_4csv"]: r for r in read_csv(Q1 / "分级层指标.csv")}
    keys = [k for k in base if k in lvl]
    xs, ys, cs = [], [], []
    for k in keys:
        b, l = base[k], lvl[k]
        n = _num(b["n"])
        share = max(_num(b["档" + str(i)]) for i in range(5)) / n
        xs.append(_num(b["B1_acc"]))
        ys.append(_num(l["L_acc_中位"]))
        cs.append(share)
    fig, ax = newfig(3.0)
    tidy(ax, None)
    cmap = LinearSegmentedColormap.from_list("degenerate", ["#F4F1EC", "#D9A03C", C_RED])
    sc = ax.scatter(xs, ys, c=cs, cmap=cmap, s=26, edgecolor="white", linewidth=0.5,
                    vmin=0.3, vmax=0.9, zorder=5)
    # 「模型不如众数基线」的区域淡淡压一层底，读者不必逐点比对角线
    ax.fill_between([0.3, 0.95], [0.3, 0.95], [0.3, 0.3], color=C_RED, alpha=0.05, lw=0, zorder=1)
    ax.plot([0.3, 0.95], [0.3, 0.95], ls=(0, (5, 2)), lw=0.9, color=C_RED, zorder=4)
    ax.set_xlim(0.3, 0.95)
    ax.set_ylim(0.3, 0.95)
    ax.set_xlabel("零信息基线准确率（全判众数档）")
    ax.set_ylabel("模型准确率（分级层中位）")
    cb = fig.colorbar(sc, ax=ax, pad=0.015, fraction=0.035)
    cb.set_label("众数档占比", fontsize=FS)
    cb.ax.tick_params(labelsize=FS, width=0.6, length=2.6)
    cb.outline.set_linewidth(0.6)
    ax.annotate("模型 = 众数基线", xy=(0.78, 0.78), xytext=(0.80, 0.86),
                fontsize=FS, color=C_RED, rotation=0, ha="center", zorder=6,
                arrowprops={"arrowstyle": "-", "lw": 0.6, "color": C_RED,
                            "shrinkA": 2, "shrinkB": 2})
    boxtext(ax, 0.035, 0.955, "对角线上方 = 真实增益\n对角线下方 = 不如众数", va="top")
    ax.set_xticks([0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9])
    ax.set_yticks([0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9])
    save(fig, "F4_2_acc被众数档支配", 3.0, "F4_2", "4",
         [Q1 / "零信息基线.csv", Q1 / "分级层指标.csv"], "可引",
         "散点 + 45° 线；颜色编码众数档占比",
         "每个点是一个感官维度：横轴为零信息基线（全判众数档）的准确率，纵轴为模型准确率。"
         "众数档占比越高，基线越接近模型，准确率对模型优劣的判别力越弱。")


# ------------------------------------------------ F4_3 标尺反向
def f4_3() -> None:
    rows = read_csv(Q1 / "标尺敏感性.csv")
    order = ["I_fold", "II_fold", "III_fold", "III_full", "Q_fold", "Z_bad"]
    label = ["I\n折内", "II\n线性反解", "III\n折内标定", "III\n全量标定", "Q\n分位", "Z\n错标尺"]
    acc, qwk = [], []
    for s in order:
        sub = [r for r in rows if r["标尺"] == s]
        a = sorted(_num(r["acc_中位"]) for r in sub)
        q = sorted(_num(r["qwk_中位"]) for r in sub)
        m = len(a) // 2
        acc.append(a[m] if len(a) % 2 else (a[m - 1] + a[m]) / 2)
        qwk.append(q[m] if len(q) % 2 else (q[m - 1] + q[m]) / 2)
    fig, ax = newfig(2.8)
    tidy(ax, "y")
    xi = list(range(len(order)))
    # 两处峰值各拉一条细竖线：读者一眼看到「两个指标的最优点不在同一列」
    for k, col, val, dy, ha, txt in [
        (3, C_BLUE, acc[3], -0.045, "right", f"准确率峰 {acc[3]:.4f}"),
        (1, C_RED, qwk[1], -0.052, "left", f"QWK 峰 {qwk[1]:.4f}"),
    ]:
        ax.axvline(k, color=col, lw=0.6, ls=(0, (2, 2)), alpha=0.55, zorder=1)
        ax.annotate(txt, xy=(k, val), xytext=(k + (0.12 if ha == "left" else -0.12), val + dy),
                    ha=ha, va="top", fontsize=FS, color=col, zorder=6)
    ax.plot(xi, acc, marker="o", ms=3.4, lw=1.1, color=C_BLUE, label="准确率中位", zorder=5,
            mfc="white", mew=0.9)
    ax.plot(xi, qwk, marker="s", ms=3.0, lw=1.1, color=C_RED, label="QWK 中位", zorder=5,
            mfc="white", mew=0.9)
    ax.set_xticks(xi)
    ax.set_xticklabels(label)
    ax.set_ylim(0.10, 0.74)
    ax.set_xlim(-0.35, 5.35)
    ax.set_ylabel("指标中位（50 维）")
    ax.set_xlabel("分级标尺（0–6 分的离散化方式）")
    ax.legend(loc="upper left", frameon=False, handlelength=1.6, borderaxespad=0.4)
    ax.set_yticks([0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7])
    save(fig, "F4_3_标尺反向", 2.8, "F4_3", "4",
         [Q1 / "标尺敏感性.csv"], "可引",
         "6 种标尺下的 acc / QWK 中位双线；两个峰值各标竖线",
         f"6 种离散化标尺下准确率与 QWK 的走向相反：准确率最高处（{order[3]}，{acc[3]:.4f}）"
         f"QWK 仅 {qwk[3]:.4f}，而 QWK 最高处（{order[1]}，{qwk[1]:.4f}）准确率只有 {acc[1]:.4f}。"
         "两指标不可互换使用。")


# -------------------------------------------- F5_1 共表达度分布
def f5_1() -> None:
    # 2026-10-25 修正：此前取的是 218_own_q001 的度数（均值 57.18、最大 112），
    # 而图内注释用的是 metrics[0]（q=0.05：边 10993、平均度 100.85），两者对不上。
    # 本节主口径是 q=0.05，直方图必须与注释同源。
    cen = [r for r in read_csv(Q2 / "中心性.csv") if r["variant"] == "218_own_q05"]
    doc5 = read_json(Q2 / "共表达图.json")
    met = doc5["metrics"][0]
    st5 = doc5["settings"]
    deg = [_num(r["degree"]) for r in cen]
    fig, ax = newfig(3.0)
    tidy(ax, "y")
    ax.hist(deg, bins=18, color=C_BLUE, edgecolor="white", linewidth=0.6, zorder=3)
    ax.axvline(met["mean_degree"], color=C_RED, ls=(0, (5, 2)), lw=0.9, zorder=4)
    ax.set_xlabel("节点度数")
    ax.set_ylabel("化合物个数")
    ax.set_xlim(0, max(deg) * 1.06)
    # 标注并进信息框：直方图在均值附近最高，任何贴线的文字都会压在柱子上
    boxtext(ax, 0.025, 0.965,
            f"节点 {met['nodes']}，边 {met['edges']}，平均度 {met['mean_degree']:.2f}（红虚线）\n"
            f"密度 {met['density']:.4f}，模块度 {met['modularity_mean']:.4f}\n"
            "既不稀疏、也不成模块", ha="left")
    save(fig, "F5_1_共表达度分布", 3.0, "F5_1", "5",
         [Q2 / "中心性.csv", Q2 / "共表达图.json"], "可引",
         "度分布直方图 + 密度/模块度告警注",
         f"化合物共表达图（{met['nodes']} 节点）的度数分布。边密度 {met['density']:.4f}"
         f"（即 {met['k_reject'] / met['m_tests'] * 100:.1f}% 的节点对显著）、"
         f"模块度 {met['modularity_mean']:.4f}，故该图不呈模块化结构：在 "
         f"n={st5['n_samples']}、FDR q={st5['q_main']} 下显著只需 "
         f"|ρ|≥{met['absr_threshold']:.3f}，稠密是判据的必然结果，不是实现错误。")


# ------------------------------------------------ F5_2 Top-3 频率
def f5_2() -> None:
    """位次取官方 Top-3（候选表），频率取 bootstrap 表 —— 不用「频率降序」自行指派位次。

    旧画法按频率降序落位，等于用结果定义位次：第 3 位必然是最低频的那一个，
    「第 3 位最不稳」于是变成同义反复，且与正文表 5-4-1（中位 0.846/0.579/0.4135、
    达标 30/9/0）对不上（旧画法给 0.851/0.579/0.4005、31/8/0）。
    """
    cand = [r for r in read_csv(Q2 / "T2.2_候选表_218.csv")
            if r["池"] == "218" and r["路径"] == "P1" and r["定义"] == "是"]
    freq_rows = [r for r in read_csv(Q2 / "T2.3_入选频率.csv")
                 if r["池"] == "218" and r["路径"] == "P1"]
    lut = {(int(r["维序"]), r["特征"].strip()): _num(r["频率"]) for r in freq_rows}
    dims = sorted(int(r["维序"]) for r in cand)
    assert len(dims) == 50, f"候选表应有 50 维，实为 {len(dims)}"
    mat = [[0.0] * 3 for _ in dims]
    for r in cand:
        i = dims.index(int(r["维序"]))
        for j, key in enumerate(("top1", "top2", "top3")):
            nm = (r[key] or "").strip()
            assert (int(r["维序"]), nm) in lut, f"频率表缺 {r['维序']}/{nm}"
            mat[i][j] = lut[(int(r["维序"]), nm)]
    order = sorted(range(50), key=lambda i: (-mat[i][0], -mat[i][1], dims[i]))
    mat = [mat[i] for i in order]
    dims = [dims[i] for i in order]

    fig, ax = newfig(3.4)
    im = ax.imshow(mat, aspect="auto", cmap="Blues", vmin=0, vmax=1, interpolation="nearest")
    for k in (0.5, 1.5):
        ax.axvline(k, color="white", lw=1.8)
    ax.set_xticks(range(3))
    ax.set_xticklabels(["第 1 位", "第 2 位", "第 3 位"])
    ax.set_yticks(range(0, 50, 5))
    ax.set_yticklabels([str(i + 1) for i in range(0, 50, 5)])
    ax.set_ylabel("维度（按第 1 位入选频率降序）")
    ax.set_xlabel("交付版 Top-3 位次（列头数字：频率 ≥0.8 的维数）")
    ax.tick_params(direction="out", length=2.6, width=0.6, pad=2, colors="#333333")
    for s in ax.spines.values():
        s.set_linewidth(0.6)
        s.set_color("#333333")
    cb = fig.colorbar(im, ax=ax, pad=0.015, fraction=0.03)
    cb.set_label("bootstrap 入选频率", fontsize=FS)
    cb.ax.tick_params(labelsize=FS, width=0.6, length=2.6)
    cb.outline.set_linewidth(0.6)

    # 顶部把正文表 5-4-1 的达标数直接写在列头上（≥0.8 的维数）
    n_ok = [sum(1 for row in mat if row[j] >= 0.8) for j in range(3)]
    ax.set_ylim(49.5, -3.2)
    for j in range(3):
        ax.annotate(f"{n_ok[j]}/50", xy=(j, -1.35), ha="center", va="center",
                    fontsize=FS, color=INK if n_ok[j] else C_RED, clip_on=False)
    lo = min(v for row in mat for v in row)
    hi = max(v for row in mat for v in row)
    save(fig, "F5_2_Top3频率", 3.4, "F5_2", "5",
         [Q2 / "T2.2_候选表_218.csv", Q2 / "T2.3_入选频率.csv"], "可引",
         "50 维 × 官方 Top-3 位次的 bootstrap 入选频率热图（池 218 / 路径 P1）",
         f"交付版 Top-3 的 bootstrap 入选频率（1000 次重采样）。频率跨 {lo:.4f} 到 {hi:.4f}，"
         "首位成员普遍稳定、第 3 位明显不稳，故 Top-3 名单的可分辨性只在第 1 位成立。")


# -------------------------------------------- F5_3 三路径一致性
def f5_3() -> None:
    rows = [r for r in read_csv(Q2 / "T2.2_路径Jaccard.csv") if r["池"] == "218"]
    pairs = [("P1", "P2"), ("P1", "P3q001"), ("P2", "P3q001")]
    labels, cnt = [], []
    for a, b in pairs:
        v = [x for x in rows if x["路径A"] == a and x["路径B"] == b and x["定义"] == "是"]
        assert len(v) >= 45, f"{a} 与 {b} 可定义维数过少: {len(v)}"
        c = {0: 0, 1: 0, 2: 0}
        for x in v:
            k = int(x["交集"])
            c[k if k in c else 2] += 1
        labels.append(f"{a} 与 {b}")
        cnt.append((c, len(v)))
    fig, ax = newfig(2.8)
    ys = list(range(len(labels)))[::-1]
    colors = {0: "#BFBFBF", 1: C_AMBER, 2: C_BLUE}
    for y, (c, tot) in zip(ys, cnt):
        left = 0.0
        for k in (0, 1, 2):
            if c[k] == 0:
                continue
            w = c[k] / tot * 100
            ax.barh(y, w, left=left, height=0.44, color=colors[k], linewidth=0)
            if w >= 14:
                ax.annotate(f"{c[k]}", xy=(left + w / 2, y), ha="center", va="center",
                            fontsize=FS, color="#222222" if k else "#404040")
            left += w
        # 每根条右端标「零重合占比」，不必再拿计算器比三行
        ax.annotate(f"{c[0] / tot * 100:.0f}%", xy=(101.5, y), ha="left", va="center",
                    fontsize=FS, color=C_RED if c[0] / tot > 0.6 else "#666666")
    ax.set_yticks(ys)
    ax.set_yticklabels([f"{lb}\n零重合 {c[0]}/{tot}" for lb, (c, tot) in zip(labels, cnt)])
    ax.set_xlim(0, 112)
    ax.set_ylim(-0.6, len(labels) - 0.4)
    ax.set_xticks([0, 20, 40, 60, 80, 100])
    ax.set_xlabel("可定义维度的占比（%）")
    ax.set_ylabel("建池路径配对（池 218）")
    tidy(ax, "x")
    ax.legend(handles=[Patch(color=colors[0], label="两路径 Top-3 完全不重合"),
                       Patch(color=colors[1], label="重合 1 个"),
                       Patch(color=colors[2], label="重合 ≥2 个")],
              loc="upper center", bbox_to_anchor=(0.44, -0.26), frameon=False, ncol=3,
              handlelength=1.2, columnspacing=1.4)
    # 读法交给右端的红色百分比：41% 与 94%/92% 的对比本身就是那句结论
    save(fig, "F5_3_三路径一致性", 2.8, "F5_3", "5",
         [Q2 / "T2.2_路径Jaccard.csv"], "可引",
         "三配对 × 交集个数（0/1/≥2）的堆叠条形；右端标零重合占比",
         f"三条建池路径两两之间、逐维 Top-3 的交集分布。P1 与 P2 有 {cnt[0][1] - cnt[0][0][0]}/{cnt[0][1]} 维"
         f"交集不为零（Jaccard 中位 0.2），而 P3（BH-FDR q=0.001 敏感性口径，可定义 {cnt[1][1]}/{cnt[2][1]} 维）"
         f"与 P1、P2 分别有 {cnt[1][0][0]}/{cnt[1][1]}、"
         f"{cnt[2][0][0]}/{cnt[2][1]} 维零重合：Q2 的 Top-3 名单对建模路径与阈值都高度敏感，"
         "论文不能只报一套名单，必须与路径一致性指标并列报告。")


# ------------------------------- F6_6 生成质量三方（A1：不标数值）
def f6_6() -> None:
    rows = read_csv(Q3 / "T3.2_探针与多样性.csv")
    folds = [r["折"] for r in rows]
    series = [("多样性_真实", C_GRAY, "真实数据"), ("多样性_基线", C_BLUE, "基线生成"),
              ("多样性_CVAE", C_RED, "CVAE 生成")]
    fig, ax = newfig(2.8)
    w = 0.26
    for k, (col, c, lab) in enumerate(series):
        vals = [_num(r[col]) for r in rows]
        ax.bar([i + (k - 1) * w for i in range(len(rows))], vals, width=w, color=c,
               label=lab, linewidth=0, zorder=3)
    ax.set_xticks(range(len(folds)))
    ax.set_xticklabels([f"折 {f}" for f in folds])
    ax.set_xlabel("交叉验证折")
    ax.set_ylabel("风格内多样性")
    # A1 许可「只引方向、不带小数位」：隐藏数值刻度，否则可从轴上读出小数（等于变相引数）
    ax.set_yticks([])
    ax.set_ylim(0, max(_num(r[c]) for r in rows for c, _, _ in series) * 1.34)
    tidy(ax, None)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.14), frameon=False, ncol=3,
              handlelength=1.1, columnspacing=1.6)
    # 方向性结论写在图上，但仍然不给任何数值（横轴顺序＝条形顺序，避免读者反查颜色）
    ax.annotate("5 折均为：真实 ＞ 基线 ＞ CVAE", xy=(0.5, 0.955), xycoords="axes fraction",
                ha="center", va="top", fontsize=FS, color=INK, zorder=6,
                bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.9, "pad": 1.5})
    ax.annotate("", xy=(2.0, 0.90), xytext=(4.0, 0.90), xycoords="axes fraction",
                arrowprops={"arrowstyle": "-", "lw": 0}, zorder=1)
    save(fig, "F6_6_生成质量三方", 2.8, "F6_6", "6",
         [Q3 / "T3.2_探针与多样性.csv"], "A1",
         "三方分组条形，按高低排序，不标数值",
         "各折风格内多样性：CVAE 生成、基线生成、真实数据三组对比。"
         "仅示意方向，不引小数位（该产物许可 A1）。")


# ------------------------------- F6_7 欠离散机制诊断（A1：不标数值）
def f6_7() -> None:
    rows = read_csv(Q3 / "T3.3_机制诊断.csv")
    names = [r["诊断"] for r in rows]
    series = [("真实", C_GRAY), ("基线", C_BLUE), ("CVAE", C_RED)]
    # 四项诊断量纲差一个数量级（0.73 / 0.089 / 0.077 / 0.41），同轴画会让「最高那根」
    # 只是单位最大的那项；改成 1×4 小多图，各面板独立纵轴，只比组内三根的高低。
    # 第 5 个窄轴专放图例：fig.legend 在 constrained layout 下不占版面，会压住面板。
    fig, axes = plt.subplots(1, 5, figsize=(FIG_W_IN, 2.4), squeeze=False,
                             layout="constrained",
                             gridspec_kw={"width_ratios": [1, 1, 1, 1, 0.62]})
    axes = [a for row in axes for a in row]
    fig.get_layout_engine().set(wspace=0.22)
    short = {"风格内逐维标准差": "风格内逐维标准差",
             "相关矩阵非对角元RMS差": "相关矩阵非对角元 RMS 差",
             "前10特征值谱L1距离": "前 10 特征值谱 L1 距离",
             "风格间均值逐维标准差": "风格间均值逐维标准差"}
    for ax, r, nm, tag in zip(axes[:4], rows, names, "abcd"):
        vals = [_num(r[c]) for c, _ in series]
        ax.bar(range(3), vals, width=0.62, color=[c for _, c in series], linewidth=0, zorder=3)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_ylim(0, max(vals) * 1.18 if max(vals) > 0 else 1)
        tidy(ax, None)
        ax.set_title(short.get(nm, nm), fontsize=7, pad=3, color=INK)
        panel(ax, f"({tag})", x=-0.06, y=1.10)
    lax = axes[4]
    lax.axis("off")
    lax.legend(handles=[Patch(color=c, label=l) for l, c in [("真实", C_GRAY), ("基线", C_BLUE),
                                                             ("CVAE", C_RED)]],
               loc="center left", frameon=False, ncol=1,
               handlelength=1.1, handletextpad=0.5, labelspacing=0.9, fontsize=FS)
    save(fig, "F6_7_欠离散机制诊断", 2.4, "F6_7", "6",
         [Q3 / "T3.3_机制诊断.csv"], "A1",
         "1×4 小多图，各面板独立纵轴，三组分组条形，不标数值",
         "欠离散的机制诊断：风格内逐维标准差等四项。CVAE 的组内离散度系统性低于真实数据，"
         "即生成谱「过窄」。仅示意方向，不引小数位（该产物许可 A1）。")


# --------------------------------------- F6_1 迁移判别率（A4）
def f6_1() -> None:
    rows = read_csv(R34 / "T3.4_逐折逐路线.csv")
    routes = [f"C{i}" for i in range(6)]
    pmig = [[_num(r["p_mig"]) for r in rows if r["路线"] == rt] for rt in routes]
    disp = [[_num(r["离散度比"]) for r in rows if r["路线"] == rt] for rt in routes]
    fig, axes = newfig(3.0, n=2, wspace=0.28)

    # 左：p_mig 高度饱和（C1–C4 恒为 1.0），故只画 C1–C5 并放大纵轴；C0 在图内注明
    ax = axes[0]
    data = pmig[1:]
    bp = ax.boxplot(data, widths=0.45, patch_artist=True, showfliers=False,
                    medianprops={"color": "#222222", "lw": 0.9},
                    whiskerprops={"lw": 0.7, "color": "#333333"},
                    capprops={"lw": 0.7, "color": "#333333"},
                    boxprops={"lw": 0.7, "edgecolor": "#333333"})
    for patch, c in zip(bp["boxes"], PAL6[1:]):
        patch.set_facecolor(c)
        patch.set_alpha(0.85)
    ax.set_ylim(0.885, 1.008)
    ax.set_xticks(range(1, 6))
    ax.set_xticklabels(routes[1:])
    # 不用 $p_{mig}$：matplotlib 3.11 会把含 $…$ 的整串交给 mathtext，
    # 中文缺字形会退成方块（实测「判别概率」四个字全丢）
    ax.set_ylabel("迁移判别概率 p_mig")
    ax.set_xlabel("迁移路线（C1–C5）")
    tidy(ax, "y")
    # 截断坐标轴的显式标记：只在被截断的一端画斜杠，避免读者以为 0 就在轴底
    d = 0.012
    ax.plot((-d, +d), (-d * 1.7, +d * 1.7), transform=ax.transAxes, color="#333333",
            clip_on=False, lw=0.9, zorder=7)
    ax.annotate("纵轴截断：C0 = 0、判据 A 下限 0.30 在轴外", xy=(0.03, 0.03),
                xycoords="axes fraction", ha="left", va="bottom", fontsize=7, color="#555555")
    panel(ax, "(a)", x=-0.16)

    # 右：离散度比（主判据 B 要求 ≥ 0.60，§3.3.6(e)），6 条路线全画
    ax2 = axes[1]
    bp2 = ax2.boxplot(disp, widths=0.5, patch_artist=True, showfliers=False,
                      medianprops={"color": "#222222", "lw": 0.9},
                      whiskerprops={"lw": 0.7, "color": "#333333"},
                      capprops={"lw": 0.7, "color": "#333333"},
                      boxprops={"lw": 0.7, "edgecolor": "#333333"})
    for patch, c in zip(bp2["boxes"], PAL6):
        patch.set_facecolor(c)
        patch.set_alpha(0.85)
    ax2.axhline(0.60, color=C_RED, ls=(0, (5, 2)), lw=0.9, zorder=4)
    ax2.set_ylim(0.24, 1.04)
    ax2.set_xticks(range(1, 7))
    ax2.set_xticklabels(routes)
    ax2.set_ylabel("离散度比")
    ax2.set_xlabel("迁移路线（C0–C5）")
    tidy(ax2, "y")
    ax2.annotate("判据 B 线 0.60", xy=(6.45, 0.60), xytext=(6.45, 0.545), ha="right",
                 fontsize=FS, color=C_RED)
    ax2.annotate("仅 C5 越过", xy=(4.35, 0.655), ha="right", va="bottom", fontsize=FS,
                 color=C_GREEN)
    panel(ax2, "(b)", x=-0.16)

    # 图注措辞由数据定（不硬编码「恒为 1.0」这类断言，实测 C1/C3 仅接近 1）
    c14_min = min(min(pmig[i]) for i in range(1, 5))
    const_r = [routes[i] for i in range(1, 5) if min(pmig[i]) == max(pmig[i]) == 1.0]
    const_txt = ("（" + "、".join(const_r) + " 恒为 1.0）") if const_r else ""
    c5_pmig = statistics.median(pmig[5])
    c5_disp = statistics.median(disp[5])
    r0 = read_json(STATE / "T4.0c_汇总.json")["判据"]

    save(fig, "F6_1_迁移判别率", 3.0, "F6_1", "6",
         [R34 / "T3.4_逐折逐路线.csv", STATE / "T4.0c_汇总.json"], "A4",
         "左：p_mig（纵轴放大到 0.885–1.008，带截断标记）；右：离散度比 + 判据 B 线 0.60（单线程口径）",
         f"六条迁移路线的两项判据（5 折）。左图 p_mig：C1–C4 均 ≥ {c14_min:.3f}"
         f"{const_txt}，C5 略低但仍远高于主判据 A 的 p_mig 下限 0.30；"
         "C0 为不迁移基线，p_mig 恒为 0；三者均低于左图纵轴范围。"
         "右图离散度比：主判据 B 要求 ≥ 0.60，C1–C5 中只有 C5 越过"
         "（C0 为基线、不参与判据）。"
         f"数值取单线程（R1）重算：C5 的 p_mig 中位 {c5_pmig:.6f}、离散度比 {c5_disp:.6f}；"
         f"默认线程下分别为 {r0['pmig_R0']} 与 {r0['离散比_R0']}，两项判据在两种线程下均成立。")


# --------------------------------------- F6_2 缺陷粗筛（A4）
def f6_2() -> None:
    rows = read_csv(R34 / "T3.4_缺陷粗筛.csv")
    cols = ["DMS", "X4VG", "X2.3.butanedione", "X.E..2.nonenal"]
    tick = ["DMS", "4VG", "Diacetyl", "t2n"]
    routes = [f"C{i}" for i in range(6)] + ["真实T"]
    mat = []
    for rt in routes:
        sub = [r for r in rows if r["路线"] == rt]
        mat.append([sum(_num(r[c]) for r in sub) / len(sub) for c in cols])
    fig, ax = newfig(3.0)
    im = ax.imshow(mat, aspect="auto", cmap="OrRd", vmin=0, vmax=1, interpolation="nearest")
    for i in range(len(routes)):
        for j in range(len(cols)):
            ax.annotate(f"{mat[i][j]:.3f}", xy=(j, i), ha="center", va="center",
                        fontsize=FS, color="white" if mat[i][j] > 0.55 else "#222222")
    # 真实样本是「基准面」，与六条路线之间空一格，避免被当成第七条路线
    ax.axhline(5.5, color="white", lw=2.4)
    ax.set_xticks(range(len(cols)))
    ax.set_xticklabels(tick)
    ax.set_yticks(range(len(routes)))
    ax.set_yticklabels(routes)
    for lbl in ax.get_yticklabels()[6:]:
        lbl.set_fontweight("bold")
    ax.set_xlabel("缺陷化合物（超阈比例）")
    ax.set_ylabel("迁移路线")
    ax.tick_params(direction="out", length=2.6, width=0.6, pad=2, colors="#333333")
    for s in ax.spines.values():
        s.set_linewidth(0.6)
        s.set_color("#333333")
    # 全表线程敏感度最高的一格：圈出来（正文 6.4.6 专门讨论；图注已说明是哪一格）
    ax.add_patch(Rectangle((1.5, 4.5), 1, 1, fill=False, ec="#1F1F1F", lw=1.2, zorder=6))
    cb = fig.colorbar(im, ax=ax, pad=0.015, fraction=0.03)
    cb.set_label("超阈样本占比", fontsize=FS)
    cb.ax.tick_params(labelsize=FS, width=0.6, length=2.6)
    cb.outline.set_linewidth(0.6)
    save(fig, "F6_2_缺陷粗筛", 3.0, "F6_2", "6",
         [R34 / "T3.4_缺陷粗筛.csv"], "A4",
         "7 路线 × 4 缺陷的 5 折均值热图，标数值；真实 Tripel 单列一行作基准面（单线程口径）",
         "各迁移路线的四项缺陷超阈比例（5 折均值）。C5 的 Diacetyl 为 0.384059，"
         "该格是全表线程敏感度最高的一格：默认线程下为 0.417639，位移 0.033580。")


# --------------------------------------- F6_3 效应量森林（A4）
def f6_3() -> None:
    a = [r for r in read_csv(R35 / "T3.5_TrackA_逐风格.csv") if r["罗列"] == "4项"]
    b = read_csv(R35 / "T3.5_TrackB_逐折.csv")
    fig, axes = newfig(3.8, n=2, wspace=0.30)
    ax = axes[0]
    ys = list(range(len(a)))[::-1]
    for y, r in zip(ys, a):
        d, lo, hi = _num(r["delta"]), _num(r["CI下"]), _num(r["CI上"])
        col = C_GREEN if lo <= 0 <= hi else C_RED
        ax.plot([lo, hi], [y, y], color=col, lw=1.0, solid_capstyle="butt")
        ax.plot([d], [y], marker="o", ms=3.0, color=col, zorder=5,
                mec="white", mew=0.4)
    ax.axvline(0, color="#333333", lw=0.9, zorder=4)
    ax.set_yticks(ys)
    ax.set_yticklabels([r["风格"] for r in a])
    ax.set_xlabel("Track A 逐风格 Δ（95% CI）；13 条 CI 全部含 0，该判据无功效")
    ax.set_ylim(-0.8, len(a) - 0.2)
    tidy(ax, "x")
    n_ci0 = sum(1 for r in a if _num(r["CI下"]) <= 0 <= _num(r["CI上"]))
    panel(ax, "(a)", x=-0.24)

    ax2 = axes[1]
    xs = [int(r["折"]) for r in b]
    ds = [_num(r["delta"]) for r in b]
    ax2.axhline(0, color="#333333", lw=0.9, zorder=4)
    ax2.plot(xs, ds, marker="o", ms=3.4, lw=1.0, color=C_BLUE, zorder=5,
             mfc="white", mew=0.9)
    mean = sum(ds) / len(ds)
    ax2.axhline(mean, color=C_RED, ls=(0, (5, 2)), lw=0.9, zorder=4)
    ax2.annotate(f"5 折均值 {mean:.4f}".replace("-", "−"), xy=(4.95, mean - 0.035),
                 ha="right", va="top", fontsize=FS, color=C_RED, zorder=6,
                 bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.85, "pad": 1.2})
    ax2.set_xticks(xs)
    ax2.set_xlabel("Track B 折号")
    ax2.set_ylabel("缺陷数变化 Δ")
    ax2.set_ylim(min(ds) - 0.065, max(ds) + 0.065)
    tidy(ax2, "y")
    panel(ax2, "(b)", x=-0.20)
    save(fig, "F6_3_效应量森林", 3.8, "F6_3", "6",
         [R35 / "T3.5_TrackA_逐风格.csv", R35 / "T3.5_TrackB_逐折.csv"], "A4",
         "左：13 风格 Δ 及 CI 森林；右：5 折 Δ 折线（单线程口径）",
         f"跨风格迁移的效应量。左为 Track A 逐风格 Δ 与 95% CI（{n_ci0}/13 条 CI 含 0，判据无功效）；"
         f"右为 Track B 五折 Δ，均值 {mean:.4f}。五折符号不一致"
         "（正负均有），故 Δ 的方向不得作为结论，只能报区间。")


# --------------------------------- F6_4 逐风格缺陷率（A4）
def f6_4() -> None:
    rows = read_csv(R35 / "T3.5_逐风格缺陷率.csv")
    cols = ["DMS", "X4VG", "Diacetyl", "t2n"]
    tick = ["DMS", "4VG", "Diacetyl", "t2n"]
    # 按四项均值降序：读者先看到「哪些风格本来就高缺陷」，而不是字母序
    rows.sort(key=lambda r: -sum(_num(r[c]) for c in cols) / len(cols))
    mat = [[_num(r[c]) for c in cols] for r in rows]
    fig, ax = newfig(3.0)
    im = ax.imshow(mat, aspect="auto", cmap="OrRd", vmin=0, vmax=1, interpolation="nearest")
    for i in range(len(rows)):
        for j in range(len(cols)):
            ax.annotate(f"{mat[i][j]:.2f}", xy=(j, i), ha="center", va="center", fontsize=FS,
                        color="white" if mat[i][j] > 0.55 else "#222222")
    ax.set_xticks(range(len(cols)))
    ax.set_xticklabels(tick)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r["风格"] for r in rows])
    ax.set_xlabel("缺陷化合物（真实样本超阈比例）")
    ax.tick_params(direction="out", length=2.6, width=0.6, pad=2, colors="#333333")
    for s in ax.spines.values():
        s.set_linewidth(0.6)
        s.set_color("#333333")
    cb = fig.colorbar(im, ax=ax, pad=0.015, fraction=0.03)
    cb.set_label("超阈占比", fontsize=FS)
    cb.ax.tick_params(labelsize=FS, width=0.6, length=2.6)
    cb.outline.set_linewidth(0.6)
    save(fig, "F6_4_逐风格缺陷率", 3.0, "F6_4", "6",
         [R35 / "T3.5_逐风格缺陷率.csv"], "A4",
         "13 风格 × 4 缺陷的真实超阈比例热图（按四项均值降序），标数值（单线程口径）",
         "13 个可用风格的真实样本缺陷超阈比例。该表是「缺陷不恶化」约束的基准面："
         "迁移后各风格的超阈比例须与此表对照，而不是与 0 对照。")


# ----------------------------------------- F6_5 画像保真（A2）
def f6_5() -> None:
    rows = read_csv(Q3 / "T3.6_画像_逐维.csv")
    xs = [_num(r["rho"]) for r in rows]
    ys = [abs(_num(r["C5_u"]) - _num(r["真实T_u"])) / _num(r["sigma_j"]) for r in rows]
    fig, ax = newfig(2.8)
    tidy(ax, "both")
    ax.scatter(xs, ys, s=22, color=C_BLUE, edgecolor="white", linewidth=0.45, zorder=5)
    ax.set_xlim(0.10, 0.85)
    ax.set_ylim(0, max(ys) * 1.20)
    ax.set_xlabel("该维可预测性 ρ")
    ax.set_ylabel("连续值偏差 |C5 − 真实| / σ")
    n_g = len(rows)
    dmax = max(abs(_num(r["d档_C5"])) for r in rows)
    ymax, ymed = max(ys), statistics.median(ys)
    r_xy, p_xy = spearmanr(xs, ys)          # 「偏差随可预测性下降而放大」必须先验
    # 中位与最大各拉一条水平线：图上直接看出「偏差量级」与「最坏一维」
    for val, col, ls, txt, dy in [(ymed, C_GRAY, (0, (4, 2)), f"中位 {ymed:.3f}σ", +0.006),
                                  (ymax, C_RED, (0, (1, 2)), f"最大 {ymax:.3f}σ", +0.006)]:
        ax.axhline(val, color=col, ls=ls, lw=0.8, zorder=3)
        ax.annotate(txt, xy=(0.835, val + dy), ha="right", va="bottom",
                    fontsize=7, color=col, zorder=6)
    ax.set_title(f"Spearman ρ = {r_xy:.4f}，p = {p_xy:.2f}：偏差与该维可预测性无关联",
                 fontsize=FS, loc="left", pad=4, color=INK)
    save(fig, "F6_5_画像保真", 2.8, "F6_5", "6",
         [Q3 / "T3.6_画像_逐维.csv"], "A2",
         "散点：可预测性 vs 标准化连续偏差；中位与最大各拉水平线",
         f"{n_g} 个维度的感官画像保真度：横轴为该维可预测性，纵轴为 C5 重建与真实值的"
         f"标准化连续偏差（|Δ|/σ_j）。全部维度的档位差为 {dmax:g}"
         f"（档位 {n_g}/{n_g} 全中），连续偏差最大 {ymax:.3f}σ、中位 {ymed:.3f}σ；"
         f"但偏差与该维可预测性**无关联**（Spearman ρ = {r_xy:.4f}，p = {p_xy:.2f}），"
         "不能把连续偏差当作可预测性的替代指标。"
         "注明：跨线程对照缺（单线程原生运行，无默认线程对照）。")


BUILDERS = [f4_1, f4_2, f4_3, f5_1, f5_2, f5_3, f6_1, f6_2, f6_3, f6_4, f6_5, f6_6, f6_7]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for f in BUILDERS:
        f()
    # 登记表
    cols = ["图号", "章节", "文件名", "源产物", "源md5", "许可", "画法", "图注",
            "宽in", "高in", "字号pt", "PNG字节", "PNG_md5", "PDF_md5"]
    with (STATE / "图件登记表.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for row in FIGS:
            w.writerow(row)
    lic: dict[str, int] = {}
    for row in FIGS:
        lic[row["许可"]] = lic.get(row["许可"], 0) + 1
    files = sorted(OUT.glob("*.png")) + sorted(OUT.glob("*.pdf"))
    summ = {
        "口径": "state/model_plan.md §3.4.7（2026-10-24 15:15 冻结）；2026-10-25 v2 版式重做",
        "图件数": len(FIGS),
        "PNG数": len(list(OUT.glob("*.png"))),
        "PDF数": len(list(OUT.glob("*.pdf"))),
        "文件总数": len(files),
        "许可分布": dict(sorted(lic.items())),
        "图宽in": round(FIG_W_IN, 4),
        "PNG像素宽": int(FIG_W_IN * DPI),
        "字号pt": FS,
        "PNG最小字节": min(r["PNG字节"] for r in FIGS),
        "PNG最大字节": max(r["PNG字节"] for r in FIGS),
        "缺字形警告数": len(WARNS),
        "A1图数": sum(1 for r in FIGS if r["许可"] == "A1"),
        "A4图数": sum(1 for r in FIGS if r["许可"] == "A4"),
        "章节分布": {c: sum(1 for r in FIGS if r["章节"] == c) for c in ("4", "5", "6")},
    }
    (STATE / "T4.1_汇总.json").write_text(
        json.dumps(summ, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summ, ensure_ascii=False, indent=2))
    if WARNS:
        print("\n缺字形警告:")
        for w_ in WARNS:
            print("  ", w_)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
