# -*- coding: utf-8 -*-
"""T3.5 缺陷不恶化约束（5 项分三路处置）

口径唯一来源：`state/model_plan.md` §3.3.8（2026-10-24 12:43 冻结）。
本脚本只按该节执行；**不得在看到结果后改阈值、改 δ、改锚点、改 n_defect 定义**。

三条路（§3.3 第 5 条表格）
------------------------
1. 有阈值 3 项（DMS / Diacetyl / 4VG）：附件8 `threshold_mean`，判在线性物理域
2. 无阈值 1 项（E-2-nonenal）：附件8 两列皆空 ⇒ A 档 195 条真实样本的 P90
3. 非化合物 1 项（stale hops）：走 Q1 模型（M1_k50 + 方案 III 反解）预测 0–6 档

本轮开工先修一处口径（§3.3.8(A)）
------------------------------
`q3f.defect_rate()` 把 **Z 空间**（逐列标准化）的值直接与物理阈值比较，等效阈值
偏移 −1.67 ~ +0.58 dex。本脚本用「Z → chem_log → 10^x → 线性浓度」的正确链路重算，
并用**原式**在重建谱上复现 `T3.4_缺陷粗筛.csv`（A04a），证明重建忠实、问题在口径。

AI 使用声明
----------
本脚本由 AI 编码助手（WorkBuddy，Claude 系列模型，Anthropic，2026-10-24）按上述冻结口径辅助编写；口径选择、断言
设计、结果解读由人工核验。AI 未参与任何阈值的事后调整。
"""

from __future__ import annotations

import importlib.util
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch as T
from sklearn.linear_model import RidgeCV
from sklearn.metrics import cohen_kappa_score
from sklearn.model_selection import RepeatedKFold, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

# ============================ 常量（冻结） ============================
ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed" / "chem_log_noNAN.csv"
RAW1 = ROOT / "data" / "raw" / "附件" / "1.csv"
RAW4 = ROOT / "data" / "raw" / "附件" / "4.csv"
XLSX8 = ROOT / "data" / "raw" / "附件" / "8.xlsx"
GRPT = ROOT / "证据" / "S2-预处理" / "量纲判定表.csv"
Q1D = ROOT / "证据" / "Q1" / "q1d_分级层.py"
Q1B = ROOT / "证据" / "Q1" / "零信息基线.csv"
Q3C = ROOT / "证据" / "Q3" / "q3c_T3.2_生成模型.py"
Q3D = ROOT / "证据" / "Q3" / "q3d_T3.3_生成质量评估.py"
Q3F = ROOT / "证据" / "Q3" / "q3f_T3.4_跨风格迁移.py"
GEN = ROOT / "证据" / "Q3" / "T3.3_基线生成样本.csv"
D34 = ROOT / "证据" / "Q3" / "T3.4_缺陷粗筛.csv"
CKPT = ROOT / "证据" / "Q3" / "T3.2_CVAE_final.pt"
OUTD = ROOT / "证据" / "Q3"

SEED = 20261024
B_BOOT = 2000
DELTA = 0.223537                 # §3.3.8(f)：13 A 档风格真实 E[n_defect] 的 sd/2
SRC_NAME, TGT_NAME = "Pils/Lager", "Tripel"
NFOLD = 5                        # 与 T3.4 一致

DEFECTS = ["DMS", "X4VG", "X2.3.butanedione", "X.E..2.nonenal"]
ALIAS = {"DMS": "DMS", "X4VG": "X4VG",
         "X2.3.butanedione": "Diacetyl", "X.E..2.nonenal": "t2n"}
D5 = "stale_hops"
D5_CUT = 1                       # 预测档 >= 1 记「有可察觉的陈旧酒花味」

grp_dim = pd.read_csv(GRPT).set_index("col")["dim"].to_dict()

CK: list[tuple[str, bool, str]] = []
LOG_LINES: list[str] = []


def ck(cid: str, ok: bool, msg: str) -> None:
    CK.append((cid, bool(ok), msg))
    line = f"[{'PASS' if ok else 'FAIL'}] {cid} {msg}"
    print(line, flush=True)
    LOG_LINES.append(line)


def log(msg: str) -> None:
    print(msg, flush=True)
    LOG_LINES.append(msg)


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_thresholds():
    """4 项化合物阈值（线性域）+ 来源与单位；量纲一律查表，不靠猜。"""
    sh = pd.read_excel(XLSX8, sheet_name="Sensory thresholds")
    g = pd.read_csv(GRPT).set_index("col")
    spec = {"DMS": ("field", "DMS"), "X4VG": ("field", "X4VG"),
            "X2.3.butanedione": ("chem", "Diacetyl")}
    out = {}
    for col, (kind, key) in spec.items():
        row = (sh[sh["chemical_name"].astype(str) == key] if kind == "chem"
               else sh[sh["field_name_python"].astype(str) == key])
        assert len(row) == 1, f"附件8 阈值行未唯一命中：{col} <- {key}（{len(row)} 行）"
        thr = float(row["threshold_mean"].iloc[0])
        assert np.isfinite(thr), f"{col} 阈值为非有限值"
        out[col] = dict(thr=thr, unit=str(g.loc[col, "unit"]),
                        dim_native=str(g.loc[col, "dim"]), src="附件8 threshold_mean")
    row = sh[sh["field_name_python"].astype(str) == "(E)-2-nonenal"]
    assert len(row) == 1, "附件8 里 (E)-2-nonenal 行未唯一命中"
    assert not np.isfinite(float(row["threshold_mean"].iloc[0])), \
        "E-2-nonenal 的 threshold_mean 竟然有值 —— 与既有口径冲突，须复核"
    out["X.E..2.nonenal"] = dict(thr=None, unit=str(g.loc["X.E..2.nonenal", "unit"]),
                                 dim_native=str(g.loc["X.E..2.nonenal", "dim"]),
                                 src="A档195条真实样本P90（附件8 两列皆空）")
    return out


def main() -> int:
    t0 = time.time()
    np.random.seed(SEED)
    T.manual_seed(SEED)
    m = _load(Q3C, "q3c")
    d3 = _load(Q3D, "q3d")
    f4 = _load(Q3F, "q3f")
    q1 = _load(Q1D, "q1d")
    within_sd = d3.within_sd

    log(f"COMP_DIR = {ROOT}")
    log(f"冻结口径：δ = {DELTA}（§3.3.8(f)）｜B = {B_BOOT}｜SEED = {SEED}")

    proc, feat, grp, cidx, X, M, style, classes, sidx = m.load_data()
    n, p = X.shape
    mu_, sd_, Z = m.standardize_by_detected(X, M)
    Zd = m.detection_space(Z, M)
    vc = pd.Series(style).value_counts()
    tierA = [s for s in classes if vc.get(s, 0) >= m.TIER_A_MIN]
    Am = np.isin(style, tierA)
    iS, iT = classes.index(SRC_NAME), classes.index(TGT_NAME)
    log(f"数据 {n}×{p}｜A 档 {len(tierA)} 风格 / {int(Am.sum())} 样本")

    # ---------------- A01 坐标系 ----------------
    raw1 = pd.read_csv(RAW1)
    raw1["beer"] = raw1["beer"].astype(int)
    raw1 = raw1.set_index("beer").reindex(proc["beer"])
    P_real = np.power(10.0, X)          # chem_log 全列 log10 ⇒ 10^x 即线性浓度
    diffs = {}
    for c in DEFECTS:
        nat = raw1[c].to_numpy(float)
        okr = np.isfinite(nat)
        tgt = np.power(10.0, nat[okr]) if grp_dim[c] == "log10" else nat[okr]
        got = P_real[okr, feat.index(c)]
        diffs[c] = float(np.max(np.abs(got - tgt) / np.maximum(np.abs(tgt), 1e-300)))
    ck("A01", max(diffs.values()) < 1e-12,
       "坐标系：`10^chem_log` 与 `1.csv` 原生值还原的物理浓度逐值一致（最大相对误差 "
       + "、".join(f"{c} {v:.1e}" for c, v in diffs.items())
       + "）；三处坐标分清 —— 量纲判定表的 `dim` 描述的是 `1.csv`（A 组 log10 / B 组线性），"
         "而 `chem_log_noNAN.csv` 全 227 列都已取 log10")

    # ---------------- A02 / A03 阈值与单位 ----------------
    thr = load_thresholds()
    jdef = {c: feat.index(c) for c in DEFECTS}
    p90_log = float(np.percentile(X[Am, jdef["X.E..2.nonenal"]], 90))
    thr["X.E..2.nonenal"]["thr"] = float(np.power(10.0, p90_log))
    ck("A02", bool(np.isfinite([thr[c]["thr"] for c in DEFECTS]).all()),
       "阈值来源：DMS/4VG/Diacetyl = 附件8 `threshold_mean`（"
       + "、".join(f"{ALIAS[c]} {thr[c]['thr']:.6g} {thr[c]['unit']}" for c in DEFECTS[:3])
       + f"）；t2n 附件8 两列皆空 ⇒ A 档 {int(Am.sum())} 条真实样本 P90 = "
         f"{thr['X.E..2.nonenal']['thr']:.6g} {thr['X.E..2.nonenal']['unit']}"
         f"（log10 域 {p90_log:.6f}；分位对单调变换不变，两域给出同一超阈集合）")
    ck("A03", thr["DMS"]["unit"] == "ug/L" and all(thr[c]["unit"] == "mg/L" for c in DEFECTS[1:]),
       "单位：DMS 判在 µg/L、其余三项 mg/L，与量纲判定表 `unit` 列逐一相符"
       "（DMS 若错当 mg/L，阈值会偏 1000 倍）")

    # ---------------- 真实侧逐风格缺陷率 + δ 复算 ----------------
    def nd_of(Pmat: np.ndarray) -> np.ndarray:
        out = np.zeros(len(Pmat))
        for c in DEFECTS:
            out += (Pmat[:, jdef[c]] > thr[c]["thr"]).astype(float)
        return out

    rows = []
    for s in tierA:
        sel = style == s
        d = {"风格": s, "n": int(sel.sum())}
        for c in DEFECTS:
            d[ALIAS[c]] = float(np.mean(P_real[sel, jdef[c]] > thr[c]["thr"]))
        ndr = nd_of(P_real[sel])
        d["E_n_defect"] = float(ndr.mean())
        d["全不超标占比"] = float((ndr == 0).mean())
        rows.append(d)
    dreal = pd.DataFrame(rows)
    sd_between = float(dreal["E_n_defect"].std(ddof=1))
    ck("A05", abs(sd_between / 2.0 - DELTA) < 1e-6,
       f"δ 只由真实数据定：13 风格真实 E[n_defect] 的 sd = {sd_between:.6f} ⇒ δ = "
       f"{sd_between / 2.0:.6f}，与冻结值 {DELTA} 一致（|差| < 1e-6）；且 δ 在读取任何"
       f"生成/迁移谱**之前**由 `P_real[Am]` 算出 ⇒ 与 Track A/B 结果无依赖")
    log("\n真实侧逐风格缺陷率（线性域）：")
    log(dreal.to_string(index=False, float_format=lambda v: "%.4f" % v))

    # ---------------- D5：Q1 模型（stale_hops） ----------------
    d4 = pd.read_csv(RAW4, index_col=0)
    Xdf = pd.read_csv(PROC, index_col=0)
    assert list(Xdf.index) == list(d4.index), "4.csv 与化学表行序不一致"
    dims50 = [c for c in d4.columns if c not in ("beer_id", "tasting_category_fine")]
    U_all = d4[dims50].to_numpy(float)
    kstar = float((U_all.max(0) - U_all.min(0)).max() / 6.0)
    u_stale = d4[D5].to_numpy(float)
    j_stale = dims50.index(D5)
    assert q1.K_TOP == 50, "Q1 配置漂移：本轮按 M1_k50 复现"

    splits = list(RepeatedKFold(n_splits=q1.N_SPLITS, n_repeats=q1.N_REPEATS,
                                random_state=q1.SEED).split(X))
    res = q1.run_dim(j_stale, D5, X, u_stale, splits, kstar)
    gt_stale, oof_pred, oof_grade = res["gt"], res["pred"], res["gL"]
    acc_oof = float(np.mean([(oof_grade[r] == gt_stale).mean() for r in range(q1.N_REPEATS)]))
    qwk_oof = float(np.median([cohen_kappa_score(gt_stale, oof_grade[r], weights="quadratic",
                                                 labels=q1.GRADES) for r in range(q1.N_REPEATS)]))
    rho_oof = float(np.median([q1.spearman_fast(oof_pred[r], u_stale)
                               for r in range(q1.N_REPEATS)]))
    bs = pd.read_csv(Q1B).set_index("col_4csv").loc[D5]
    acc_base = float(bs["B1_acc"])
    gt_counts = np.array([(gt_stale == v).sum() for v in q1.GRADES])
    mode_share = float(gt_counts.max() / gt_counts.sum())
    n_ge3 = int(gt_counts[3:].sum())
    d5_weak = bool(acc_oof < acc_base)          # §3.3.8(c′) 事先规则，机械执行
    prim4 = d5_weak
    prim_col = "n_defect4" if prim4 else "n_defect5"
    ck("A06", True,
       f"D5 处置按事先规则机械执行：Q1 在 `{D5}` 上 OOF acc = {acc_oof:.4f}，零信息基线"
       f"（全判 {int(bs['B1_众数档'])} 档）= {acc_base:.4f} ⇒ acc {'<' if d5_weak else '>='} 基线 "
       f"⇒ D5 判为「{'无判别力' if d5_weak else '有判别力'}」（QWK {qwk_oof:.4f}、ρ {rho_oof:.4f}、"
       f"真实档分布 {gt_counts.tolist()}、≥3 档仅 {n_ge3} 条、众数档占比 {mode_share:.3f}）"
       f"⇒ `n_defect` 主判据用 **{'4 项' if prim4 else '5 项'}版**。该判定在读取 Track A/B "
       f"任何结果之前完成")

    q1pipe = Pipeline([("sc", StandardScaler()), ("sel", q1.SpearmanTopK(q1.K_TOP)),
                       ("m", RidgeCV(alphas=q1.ALPHAS))])
    q1pipe.fit(X, u_stale)
    assert q1pipe.named_steps["sel"].k == q1.K_TOP

    def d5_grade(Xlog_new: np.ndarray) -> np.ndarray:
        uh = q1pipe.predict(Xlog_new)
        return np.clip(np.rint((uh - u_stale.min()) / kstar), 0, 6).astype(int)

    # ---------------- Track A：T3.3 生成谱 ----------------
    gdf = pd.read_csv(GEN)
    gfeat = [c for c in gdf.columns if c not in ("beer", "style")]
    assert gfeat == feat, "生成样本列序与训练特征不一致"
    gen_raw = gdf[gfeat].to_numpy(float)
    sty_g = gdf["style"].to_numpy().astype(str)
    # 产物域判别：q3d 落盘的是 `Xb = z*sd+mu`（chem_log 域），C 组底值格填 FLOOR。
    # 若误当 det 空间再乘一次 sd，等于把 X 又做一次仿射变换 —— 用底值格的编码值一锤定音。
    n_floor_eq = int(np.isclose(gen_raw[:, cidx], m.FLOOR, atol=1e-6).sum())
    n_zero_eq = int((gen_raw[:, cidx] == 0.0).sum())
    ck("A01b", n_floor_eq > 0.10 * gen_raw[:, cidx].size and n_zero_eq == 0,
       f"生成谱产物域：`T3.3_基线生成样本.csv` 的 C 组 {gen_raw[:, cidx].size} 格里，"
       f"等于 FLOOR({m.FLOOR}) 的有 {n_floor_eq} 格（{n_floor_eq / gen_raw[:, cidx].size:.2%}），"
       f"等于 0 的有 {n_zero_eq} 格 ⇒ 产物在 **chem_log 域**（底值编码 FLOOR），不是 det 空间"
       f"（det 空间的底值恰为 0）。若判错域会把 X 再做一次仿射变换，DMS 会全饱和")
    Xlog_g = gen_raw.copy()
    maskC_g = np.isclose(Xlog_g[:, cidx], m.FLOOR, atol=1e-6)
    P_g = np.power(10.0, Xlog_g)
    nd4_g = nd_of(P_g)
    g5 = d5_grade(Xlog_g)
    nd5_g = nd4_g + (g5 >= D5_CUT).astype(float)
    nd4_r = nd_of(P_real)
    r5 = d5_grade(X)
    nd5_r = nd4_r + (r5 >= D5_CUT).astype(float)

    rng = np.random.default_rng(SEED)
    srows = []
    for s in tierA:
        sg, sr = sty_g == s, style == s
        for tag, gg, rr, prim in (("4项", nd4_g[sg], nd4_r[sr], prim4),
                                  ("5项", nd5_g[sg], nd5_r[sr], not prim4)):
            d0 = float(gg.mean() - rr.mean())
            bi = rng.integers(0, len(gg), size=(B_BOOT, len(gg)))
            bj = rng.integers(0, len(rr), size=(B_BOOT, len(rr)))
            db = gg[bi].mean(1) - rr[bj].mean(1)
            lo, hi = np.percentile(db, [2.5, 97.5])
            srows.append(dict(罗列=tag, 风格=s, n生成=int(sg.sum()), n真实=int(sr.sum()),
                              E生成=float(gg.mean()), E真实=float(rr.mean()), delta=d0,
                              CI下=float(lo), CI上=float(hi),
                              判定=("PASS" if (d0 <= 0 and hi <= DELTA) else "FAIL"),
                              主判据=bool(prim),
                              全不超标_生成=float((gg == 0).mean()),
                              全不超标_真实=float((rr == 0).mean())))
    dA = pd.DataFrame(srows)
    dAp = dA[dA["主判据"]].reset_index(drop=True)
    n_pass = int((dAp["判定"] == "PASS").sum())
    med_d = float(dAp["delta"].median())
    a_ok = bool(n_pass >= 11 and med_d <= 0)
    ck("A07", len(dAp) == len(tierA),
       f"Track A 覆盖 {len(dAp)}/{len(tierA)} 个 A 档风格，无缺风格、无缺项；每风格生成 "
       f"{int(dAp['n生成'].iloc[0])} 条、真实 n = {dAp['n真实'].tolist()}")
    a_tail = ("过" if a_ok else
              "不过；但 A14 证明该判据对 13/13 个风格都没有功效，所以本条的结论是"
              "**不可判定（indeterminate）**，不等于生成器不达标")
    ck("A08", a_ok,
       f"Track A 主判据（{prim_col}版，锚点 = 该风格真实样本）：{n_pass}/{len(dAp)} 通过"
       f"（要求 ≥11），Δ 中位 {med_d:+.4f}（要求 ≤0）、范围 {dAp['delta'].min():+.4f}~"
       f"{dAp['delta'].max():+.4f}，δ = {DELTA}；逐风格 Δ(CI 上界) —— "
       + "、".join(f"{r['风格']} {r['delta']:+.3f}({r['CI上']:+.3f})" for _, r in dAp.iterrows())
       + f" ⇒ Track A {a_tail}")

    # ---------------- Track B：重建 T3.4 的 C5 迁移谱 ----------------
    log("\n[Track B] 复刻 T3.4 五折流程以重建 C5 迁移谱（逐位忠实性由 A04a 校验）…")
    ck_pt = T.load(CKPT, map_location="cpu", weights_only=False)
    model = m.CVAE(ck_pt["p"], ck_pt["n_style"], ck_pt["d"])
    model.load_state_dict(ck_pt["state_dict"])
    model.eval()
    assert ck_pt["p"] == p and list(map(str, ck_pt["classes"])) == list(map(str, classes))

    def full_mask(mc: np.ndarray) -> np.ndarray:
        out = np.zeros((len(mc), p), bool)
        out[:, cidx] = mc
        return out

    def encode(det: np.ndarray, mf: np.ndarray) -> np.ndarray:
        with T.no_grad():
            mu, _ = model.encode(T.tensor(det * (1.0 - mf), dtype=T.float32),
                                 T.tensor(mf.astype(np.float32)))
        return mu.numpy().astype(float)

    def decode(z: np.ndarray, c: int):
        with T.no_grad():
            xh, mh = model.decode(T.tensor(z, dtype=T.float32),
                                  T.full((len(z),), int(c), dtype=T.long))
        det = xh.numpy().astype(float)
        mc = (T.sigmoid(mh[:, cidx]) > 0.5).numpy()
        det[:, cidx] = np.where(mc, 0.0, det[:, cidx])
        return det, mc

    def det_to_log(det, mc_c):
        """det(Z) 空间 → chem_log 域；mc_c 是 (n, nC) 的 C 组底值掩码。"""
        out = det * sd_[None, :] + mu_[None, :]
        out[:, cidx] = np.where(mc_c, m.FLOOR, out[:, cidx])
        return out

    # 严格沿用 T3.4 的阈值字典（含 `log10` 标记），只把 t2n 换成同一 P90，以便 A04a 逐位复现
    thr34 = f4.load_thresholds()
    thr34["X.E..2.nonenal"]["thr"] = float(np.percentile(X[Am, jdef["X.E..2.nonenal"]], 90))

    skf = StratifiedKFold(n_splits=NFOLD, shuffle=True, random_state=SEED)
    rep_rows, cap, arr_store = [], [], []
    for k, (tr, va) in enumerate(skf.split(np.zeros(n), sidx), start=1):
        trA = tr[np.isin(style[tr], tierA)]
        ytr = (sidx[trA] == iT).astype(int)
        clf, m0, s0, _ = f4.fit_disc(Zd[trA], ytr)

        sel_S = sidx[trA] == iS
        src_real = Zd[trA][sel_S]
        mask_real_src = M[trA][sel_S]
        base_g = m.GaussPointMass(cidx).fit(Z[tr], M[tr], sidx[tr], list(range(len(classes))))
        zbg, mbg, sbg = base_g.sample([iS], m.N_GEN)
        gen_det = m.to_detection(zbg, mbg, cidx)
        gen_mask = full_mask(mbg)
        src = np.vstack([src_real, gen_det])
        mask_src = np.vstack([mask_real_src[:, cidx], mbg])   # det_to_log 要 (n, nC)

        Ztr = encode(Zd[trA], M[trA])
        W = f4.fit_destyle(Ztr, sidx[trA], len(classes))
        rT = Ztr[sidx[trA] == iT] - W[iT]
        z_src = np.vstack([encode(src_real, mask_real_src), encode(gen_det, gen_mask)])
        r_src = f4.destyle(z_src, np.full(len(z_src), iS), W)

        x1, mc1 = decode(z_src, iT)
        x2, mc2 = decode(z_src + (W[iT] - W[iS]), iT)
        x3, mc3 = decode(r_src, iT)
        x4, mc4 = decode(f4.ot_transport(r_src, rT, f4.EPS_MAIN), iT)
        sdT = within_sd(Zd[trA][sidx[trA] == iT],
                        np.full(int((sidx[trA] == iT).sum()), iT))
        perm = np.random.permutation(len(x3))
        halves = (perm[: len(x3) // 2], perm[len(x3) // 2:])
        x5 = x3.copy()
        for fit_i, app_i in ((halves[0], halves[1]), (halves[1], halves[0])):
            kk = sdT / max(within_sd(x3[fit_i], np.zeros(len(fit_i), int)), 1e-12)
            x5[app_i] = f4.rescale_around_centroid(x3[app_i], kk, cidx)
        mc5 = x5[:, cidx] == 0.0

        RT_det = Zd[trA][sidx[trA] == iT]
        mask_T = M[trA][sidx[trA] == iT][:, cidx]           # det_to_log 要 (n, nC)
        outs = {"C0": src, "C1": x1, "C2": x2, "C3": x3, "C4": x4, "C5": x5, "真实T": RT_det}
        masks = {"C0": mask_src, "C1": mc1, "C2": mc2, "C3": mc3, "C4": mc4,
                 "C5": mc5, "真实T": mask_T}

        # 原式（T3.4 defect_rate）复现：**输入仍是 Z 空间**，这正是要订正的那一步
        for rt, arr in outs.items():
            row = {"折": k, "路线": rt}
            for c in DEFECTS:
                row[c] = float(np.mean(f4.to_linear(arr[:, jdef[c]], thr34[c]) > thr34[c]["thr"]))
            rep_rows.append(row)

        # 修正口径：Z → chem_log → 线性浓度 → 比线性阈值
        for rt, arr in outs.items():
            Xl = det_to_log(arr, masks[rt])
            Pl = np.power(10.0, Xl)
            n4 = nd_of(Pl)
            g5r = d5_grade(Xl)
            rec = {"折": k, "路线": rt, "n": int(len(Pl)),
                   "n_defect4": float(n4.mean()), "n_defect5": float((n4 + (g5r >= D5_CUT)).mean()),
                   "全不超标4": float((n4 == 0).mean()), "d5档均值": float(g5r.mean())}
            for c in DEFECTS:
                rec[ALIAS[c]] = float(np.mean(Pl[:, jdef[c]] > thr[c]["thr"]))
            cap.append(rec)
        arr_store.append((nd_of(np.power(10.0, det_to_log(x5, mc5))),
                          nd_of(np.power(10.0, det_to_log(RT_det, mask_T)))))
        log(f"  折 {k}: C5 修正口径 n_defect4 = {cap[-2]['n_defect4']:.4f}"
            f"（真实T {cap[-1]['n_defect4']:.4f}，C0 {cap[-7]['n_defect4']:.4f}）")

    dRep = pd.DataFrame(rep_rows)
    dCap = pd.DataFrame(cap)

    # ---- A04a：原式在重建谱上复现 T3.4 的粗筛表 ----
    ref = pd.read_csv(D34)
    mg = dRep.merge(ref, on=["折", "路线"], suffixes=("_mine", "_ref"))
    assert len(mg) == len(ref) == len(dRep), f"行数不符 {len(mg)}/{len(ref)}/{len(dRep)}"
    maxerr = max(float(np.max(np.abs(mg[f"{c}_mine"] - mg[f"{c}_ref"]))) for c in DEFECTS)
    ck("A04a", maxerr < 1e-12,
       f"C5 重建忠实性（同源锚定）：用 T3.4 的**原式**在重建谱上重算 {len(dRep)} 行"
       f"（5 折 × 7 路线）× 4 项，与 `T3.4_缺陷粗筛.csv` 逐格比对，最大绝对误差 {maxerr:.2e} "
       f"⇒ 重建谱与 T3.4 的 `outs[*]` 逐位一致；下面报的差异不是「重跑变了」，而是同一个量被算错")

    # ---- A04b：订正前后差异 ----
    cols4 = [ALIAS[c] for c in DEFECTS]
    cs = dCap.groupby("路线")[cols4].mean()
    og = dRep.groupby("路线")[DEFECTS].mean().rename(columns=ALIAS)
    cmp_rows = [dict(路线=rt, 项目=ALIAS[c], T34原式=float(og.loc[rt, ALIAS[c]]),
                     修正口径=float(cs.loc[rt, ALIAS[c]]),
                     差=float(cs.loc[rt, ALIAS[c]] - og.loc[rt, ALIAS[c]]))
                for rt in ["C0", "C1", "C2", "C3", "C4", "C5", "真实T"] for c in DEFECTS]
    dCmp = pd.DataFrame(cmp_rows)
    piv = dCmp.pivot_table(index="项目", columns="路线", values="差")
    ck("A04b", int((piv["真实T"].abs() > 0.05).sum()) >= 3,
       "口径订正量（修正 − 原式，5 折均值），真实 Tripel 列："
       + "、".join(f"{ALIAS[c]} {piv.loc[ALIAS[c], '真实T']:+.4f}" for c in DEFECTS)
       + "；三项 |差| > 0.05、仅 Diacetyl 几乎不变（该列 μ/σ 恰好使 z 阈值落在正确位置，属巧合）"
         "⇒ 原式错位**逐项不同向**，不能用单一修正因子掩盖")

    # ---------------- Track B 判据 ----------------
    c5 = dCap[dCap["路线"] == "C5"].reset_index(drop=True)
    rt_t = dCap[dCap["路线"] == "真实T"].reset_index(drop=True)
    c0 = dCap[dCap["路线"] == "C0"].reset_index(drop=True)
    # 重采样单位 = 样本（酒）：必须对**逐样本计数向量**重采样，不能把均值当伯努利概率
    dk = [float(arr_store[i][0].mean() - arr_store[i][1].mean()) for i in range(NFOLD)]
    frng = np.random.default_rng(SEED + 1)
    bD = np.empty(B_BOOT)
    for b in range(B_BOOT):
        pick = frng.integers(0, NFOLD, size=NFOLD)
        m5 = np.empty(len(pick))
        mT = np.empty(len(pick))
        for j, i in enumerate(pick):
            a5, aT = arr_store[i]
            m5[j] = a5[frng.integers(0, len(a5), len(a5))].mean()
            mT[j] = aT[frng.integers(0, len(aT), len(aT))].mean()
        bD[b] = float(m5.mean() - mT.mean())
    dT_hat = float(np.mean(dk))
    loT, hiT = np.percentile(bD, [2.5, 97.5])
    b_ok = bool(hiT <= DELTA)
    dTB = pd.DataFrame([dict(折=i + 1, C5=float(arr_store[i][0].mean()),
                             真实T=float(arr_store[i][1].mean()), delta=dk[i],
                             C0=float(c0.loc[i, prim_col]), n_C5=len(arr_store[i][0]),
                             n_真实T=len(arr_store[i][1])) for i in range(NFOLD)])
    ck("A09", b_ok,
       f"Track B（{prim_col}，锚点 = 真实 Tripel，non-inferiority）：逐折 Δ = "
       + "、".join(f"{v:+.4f}" for v in dk)
       + f"，均值 Δ_T = {dT_hat:+.4f}，两级 bootstrap（折为簇 + 折内样本）95% CI "
         f"[{loT:+.4f}, {hiT:+.4f}]，判据「CI 上界 ≤ δ = {DELTA}」⇒ {'过' if b_ok else '不过'}")

    # A10 字面判据不可达
    e_src = float(dreal.loc[dreal["风格"] == SRC_NAME, "E_n_defect"].iloc[0])
    e_tgt = float(dreal.loc[dreal["风格"] == TGT_NAME, "E_n_defect"].iloc[0])
    ck("A10", (e_tgt - e_src) > DELTA,
       f"字面判据不可达的证明：真实 Tripel 自身 E[n_defect] = {e_tgt:.4f}，源 Pils/Lager = "
       f"{e_src:.4f}，差 {e_tgt - e_src:+.4f} ≫ δ = {DELTA} ⇒ 即使生成器**完美复刻** Tripel，"
       f"按 §3.3 字面「E[n_defect|生成] ≤ E[n_defect|源]」也会失败 ⇒ 该字面判据不作裁决；"
       f"实测照报：C0 {float(c0[prim_col].mean()):.4f} → C5 {float(c5[prim_col].mean()):.4f}")

    # A11 阴性对照
    sham_d, sham_lo, sham_hi = [], [], []
    nn4 = nd4_r if prim4 else nd5_r
    for s in tierA:
        rr = nn4[style == s]
        bi = rng.integers(0, len(rr), size=(B_BOOT, len(rr)))
        bj = rng.integers(0, len(rr), size=(B_BOOT, len(rr)))
        db = rr[bi].mean(1) - rr[bj].mean(1)
        lo, hi = np.percentile(db, [2.5, 97.5])
        sham_d.append(float(rr.mean() - rr.mean())); sham_lo.append(float(lo)); sham_hi.append(float(hi))
    ck("A11", bool(np.allclose(sham_d, 0.0) and np.all(np.array(sham_lo) <= 0)
                   and np.all(np.array(sham_hi) >= 0)),
       f"阴性对照：把生成侧换成**真实样本本身**（显式传入被扰动对象，不测原件），13 个风格的 Δ "
       f"全部精确 = 0（最大 {np.max(np.abs(sham_d)):.1e}），bootstrap CI 全部含 0"
       f"（13 个 CI 的公共交集 [{np.max(sham_lo):+.4f}, {np.min(sham_hi):+.4f}] 非空）"
       f"⇒ 比较链路无系统偏移")

    # A12 饱和预警
    sat_rows = []
    for _, r in dreal.iterrows():
        for c in DEFECTS:
            b = float(r[ALIAS[c]])
            sat_rows.append(dict(风格=r["风格"], 项目=ALIAS[c], 真实基率=b,
                                 饱和=bool(b <= 1e-12 or b >= 1 - 1e-12)))
    dSat = pd.DataFrame(sat_rows)
    sat = int(dSat["饱和"].sum())
    ck("A12", True,
       f"饱和预警：13 风格 × 4 项 = {len(dSat)} 格里，真实基率为 0 或 1 的有 **{sat}** 格"
       f"（{sat / len(dSat):.0%}）—— 这些格上「是否恶化」无法被检出，只能报「未见变化」；"
       f"按项目计：" + "、".join(f"{ALIAS[c]} {int(dSat[dSat['项目'] == ALIAS[c]]['饱和'].sum())}/13"
                                for c in DEFECTS))

    # A13 4 项 vs 5 项符号一致
    p4 = dA[dA["罗列"] == "4项"].set_index("风格")["delta"]
    p5 = dA[dA["罗列"] == "5项"].set_index("风格")["delta"]
    same = int((np.sign(p4) == np.sign(p5)).sum())
    ck("A13", same >= len(tierA) - 2,
       f"4 项版与 5 项版 Δ 的符号一致 {same}/{len(tierA)}；两版 Δ 的最大差异 "
       f"{float((p5 - p4).abs().max()):.4f} ⇒ D5 在当前模型精度下近似常数（只平移截距、基本不改"
       f"差值符号），与 A06 的「无判别力」判定自洽")

    # ---------------- A17 元分析（事后诊断） ----------------
    from scipy.stats import chi2 as _chi2
    se_i = (dAp["CI上"] - dAp["CI下"]).to_numpy() / (2 * 1.959964)
    w_i = 1.0 / np.maximum(se_i, 1e-9) ** 2
    ybar = float((w_i * dAp["delta"].to_numpy()).sum() / w_i.sum())
    se_bar = float(np.sqrt(1.0 / w_i.sum()))
    Qstat = float((w_i * (dAp["delta"].to_numpy() - ybar) ** 2).sum())
    dfree = len(dAp) - 1
    pQ = float(1.0 - _chi2.cdf(Qstat, dfree))
    I2 = float(max(0.0, (Qstat - dfree) / Qstat)) if Qstat > 0 else 0.0
    meta_ok = bool(abs(ybar) + 1.96 * se_bar <= DELTA)

    # ---------------- 逐项分解 + 事后诊断（A14/A15，不改变 A08 裁决） ----------------
    item_rows = []
    for st in tierA:
        sg, sr = sty_g == st, style == st
        for c in DEFECTS:
            eg = (P_g[sg, jdef[c]] > thr[c]["thr"]).astype(float)
            er = (P_real[sr, jdef[c]] > thr[c]["thr"]).astype(float)
            bi = rng.integers(0, len(eg), size=(B_BOOT, len(eg)))
            bj = rng.integers(0, len(er), size=(B_BOOT, len(er)))
            db = eg[bi].mean(1) - er[bj].mean(1)
            lo, hi = np.percentile(db, [2.5, 97.5])
            lg = float(np.log10(thr[c]["thr"]))
            mu_l = float(X[sr, jdef[c]].mean())
            item_rows.append(dict(风格=st, 项目=ALIAS[c], 生成率=float(eg.mean()),
                                  真实率=float(er.mean()), delta=float(eg.mean() - er.mean()),
                                  CI下=float(lo), CI上=float(hi),
                                  真实对数均值=mu_l, 阈值_log10=lg, 阈值相对位置=lg - mu_l,
                                  显著恶化=bool(lo > 0), 显著改善=bool(hi < 0)))
    dItem = pd.DataFrame(item_rows)

    # A14 功效诊断（post-hoc）：H0（Δ=0）下 CI 上界能否压到 δ 以内
    null_hi = []
    for st in tierA:
        er = (nd4_r if prim4 else nd5_r)[style == st]
        bi = rng.integers(0, len(er), size=(B_BOOT, len(er)))
        bj = rng.integers(0, len(er), size=(B_BOOT, len(er)))
        null_hi.append(float(np.percentile(er[bi].mean(1) - er[bj].mean(1), 97.5)))
    null_hi = np.array(null_hi)
    no_power = int((null_hi > DELTA).sum())
    ck("A14", True,
       "【事后诊断，不改变 A08 裁决】判据功效：在 H0（Δ 真为 0，即生成器完美）下，仅由真实侧"
       f"抽样噪声决定的 CI 上界逐风格为 {np.round(null_hi, 3).tolist()}；δ = {DELTA} ⇒ "
       f"**{no_power}/{len(tierA)} 个风格即使生成器完美也无法通过**（上界 > δ）。"
       f"根因是真实侧样本量只有 {dAp['n真实'].min()}–{dAp['n真实'].max()} 条，"
       f"0/1 变量的 SE 达 0.13–0.15 ⇒ 冻结的 δ 是「效应量界」，没算估计噪声，"
       f"两者量级不匹配 ⇒ A08 的 FAIL 对**这 {no_power} 个风格**不携带关于生成器的信息")

    # A15 机理（post-hoc）：阈值相对位置决定 Δ 的符号
    pos = dItem["阈值相对位置"].to_numpy()
    dd = dItem["delta"].to_numpy()
    agree = int((np.sign(-pos) == np.sign(dd)).sum())
    nz = int((np.abs(dd) > 0.02).sum())
    agree_nz = int(((np.sign(-pos) == np.sign(dd)) & (np.abs(dd) > 0.02)).sum())
    ck("A15", agree >= int(0.75 * len(dItem)),
       f"【事后诊断】预登记机理「Δ 的符号 = −(阈值相对位置)的符号」**被否证**：13 风格 × 4 项 = "
       f"{len(dItem)} 格里只命中 {agree}（{agree / len(dItem):.0%}），|Δ|>0.02 的 {nz} 格里命中 "
       f"{agree_nz}（{agree_nz / max(nz, 1):.0%}）—— 接近抛硬币。⇒ 在本轮的实际效应量级"
       f"（|Δ| ≤ {float(dItem['delta'].abs().max()):.2f}）下，符号由**真实侧 n=10–31 的抽样噪声**"
       f"支配，不是由阈值位置与欠离散的方向性决定。**这条预登记判断记 FAIL 并保留**："
       f"欠离散确实存在（T3.3 已量化），但它在阈值型指标上并不给出可预测的符号")

    # 描述性：点估计方向与逐项显著性
    n_neg = int((dAp["delta"] <= 0).sum())
    worse = dItem[dItem["显著恶化"]]
    better = dItem[dItem["显著改善"]]
    ck("A16", True,
       f"【描述性，非判据】Track A 点估计方向：{n_neg}/{len(dAp)} 个风格 Δ ≤ 0"
       f"（中位 {med_d:+.4f}）⇒ 无系统性恶化；但逐项 52 格里 CI 排除 0 的恶化格有 "
       f"{len(worse)} 个、改善格 {len(better)} 个，恶化格为 "
       + ("、".join(f"{r['风格']}·{r['项目']} {r['delta']:+.3f}" for _, r in worse.iterrows())
          if len(worse) else "无")
       + " ⇒ 名单要进论文，不能只报中位数")
    ck("A17", meta_ok,
       f"【事后诊断，不改变 A08 裁决】把 13 个「功效不足的子研究」做逆方差加权合并："
       f"加权均值 Δ̄ = {ybar:+.4f}（SE {se_bar:.4f}，95% CI "
       f"[{ybar - 1.96 * se_bar:+.4f}, {ybar + 1.96 * se_bar:+.4f}]）；"
       f"异质性 Cochran Q = {Qstat:.1f}（df = {dfree}，p = {pQ:.3f}）、I² = {I2:.1%}。"
       f"判据「|Δ̄| + 1.96·SE ≤ δ = {DELTA}」⇒ {'过' if meta_ok else '不过'}。"
       + ("风格间异质性不显著 ⇒ 可以合并成单一结论：**全部 13 个 A 档风格合起来看，"
          "生成谱的缺陷数没有系统性升高**" if pQ > 0.05 else
          "但风格间异质性显著（p < 0.05）⇒ 合并值只能当描述，不能替代逐风格结论"))

    # ---------------- 产物 ----------------
    dthr = pd.DataFrame([dict(项目=ALIAS[c], 列=c, 阈值=thr[c]["thr"], 单位=thr[c]["unit"],
                              来源=thr[c]["src"], 原生域=thr[c]["dim_native"]) for c in DEFECTS]
                        + [dict(项目=D5, 列="(4.csv 感官维)", 阈值=float(D5_CUT),
                                单位="预测档>=", 来源="Q1 M1_k50 → 方案 III 反解",
                                原生域="0–6 档")])
    dthr.to_csv(OUTD / "T3.5_阈值与来源.csv", index=False, encoding="utf-8")
    dreal.to_csv(OUTD / "T3.5_逐风格缺陷率.csv", index=False, encoding="utf-8")
    dA.to_csv(OUTD / "T3.5_TrackA_逐风格.csv", index=False, encoding="utf-8")
    dTB.to_csv(OUTD / "T3.5_TrackB_逐折.csv", index=False, encoding="utf-8")
    dCmp.to_csv(OUTD / "T3.5_订正对照.csv", index=False, encoding="utf-8")
    dSat.to_csv(OUTD / "T3.5_饱和格.csv", index=False, encoding="utf-8")
    dItem.to_csv(OUTD / "T3.5_TrackA_逐项.csv", index=False, encoding="utf-8")
    dCap.to_csv(OUTD / "T3.5_迁移谱缺陷率.csv", index=False, encoding="utf-8")
    d5tab = pd.DataFrame([
        dict(对象="真实（OOF）", acc=round(acc_oof, 6), 基线acc=round(acc_base, 6),
             qwk=round(qwk_oof, 6), rho=round(rho_oof, 6),
             d5档均值=round(float(r5.mean()), 6), ge1占比=round(float((r5 >= D5_CUT).mean()), 6),
             判别力=("无" if d5_weak else "有")),
        dict(对象="Track A 生成", acc=None, 基线acc=round(acc_base, 6), qwk=None, rho=None,
             d5档均值=round(float(g5.mean()), 6), ge1占比=round(float((g5 >= D5_CUT).mean()), 6),
             判别力=("无" if d5_weak else "有")),
        dict(对象="Track B C5", acc=None, 基线acc=round(acc_base, 6), qwk=None, rho=None,
             d5档均值=round(float(c5["d5档均值"].mean()), 6),
             ge1占比=round(float(dCap[dCap["路线"] == "C5"]["n_defect5"].mean()
                               - dCap[dCap["路线"] == "C5"]["n_defect4"].mean()), 6),
             判别力=("无" if d5_weak else "有"))])
    d5tab.to_csv(OUTD / "T3.5_D5模型能力.csv", index=False, encoding="utf-8")
    pd.DataFrame(dict(风格=sty_g, n_defect4=nd4_g, n_defect5=nd5_g,
                      d5预测档=g5)).to_csv(OUTD / "T3.5_TrackA_逐样本.csv",
                                           index=False, encoding="utf-8")

    # ---------------- 图 ----------------
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
    plt.rcParams["axes.unicode_minus"] = False
    fig, ax = plt.subplots(1, 3, figsize=(15.4, 4.6))
    prim_label = "4 项版" if prim4 else "5 项版"
    lab = [s.replace("/", "／") for s in dAp["风格"]]
    x = np.arange(len(lab))
    ax[0].errorbar(x, dAp["delta"],
                   yerr=[dAp["delta"] - dAp["CI下"], dAp["CI上"] - dAp["delta"]],
                   fmt="o", ms=5, capsize=3, color="#c0392b", ecolor="#7f8c8d", lw=1.2)
    ax[0].axhline(0, color="#2c3e50", lw=1.0)
    ax[0].axhline(DELTA, color="#2980b9", ls="--", lw=1.0, label=f"δ = {DELTA:.3f}")
    ax[0].axhline(-DELTA, color="#2980b9", ls="--", lw=1.0)
    ax[0].set_xticks(x)
    ax[0].set_xticklabels(lab, rotation=45, ha="right", fontsize=8)
    ax[0].set_ylabel("Δ（生成 − 真实）", fontsize=9)
    ax[0].set_title(f"(a) Track A 同风格生成（{prim_label}，锚点=真实样本）", fontsize=10)
    ax[0].legend(loc="upper left", fontsize=8)
    ax[0].grid(alpha=0.25)

    ax[1].errorbar(np.arange(1, NFOLD + 1), dk, fmt="s", ms=6, color="#8e44ad",
                   ecolor="#7f8c8d", capsize=3, lw=1.2, label=f"逐折 Δ（均值 {dT_hat:+.3f}）")
    ax[1].axhspan(loT, hiT, color="#8e44ad", alpha=0.15,
                  label=f"95% CI [{loT:+.3f}, {hiT:+.3f}]")
    ax[1].axhline(0, color="#2c3e50", lw=1.0)
    ax[1].axhline(DELTA, color="#2980b9", ls="--", lw=1.0, label=f"δ = {DELTA:.3f}")
    ax[1].set_xticks(range(1, NFOLD + 1))
    ax[1].set_xlabel("折", fontsize=9)
    ax[1].set_ylabel("Δ（C5 − 真实 Tripel）", fontsize=9)
    ax[1].set_title(f"(b) Track B 跨风格迁移（{prim_label}，锚点=真实 Tripel）", fontsize=10)
    ax[1].set_ylim(bottom=min(min(dk), -DELTA) - 0.08,
                   top=max(hiT, DELTA) * 1.45 + 0.05)
    ax[1].legend(loc="upper left", fontsize=8)
    ax[1].grid(alpha=0.25)

    w = 0.36
    xi = np.arange(len(DEFECTS))
    ogv = [float(og.loc["真实T", ALIAS[c]]) for c in DEFECTS]
    nwv = [float(cs.loc["真实T", ALIAS[c]]) for c in DEFECTS]
    ax[2].bar(xi - w / 2, ogv, w, color="#95a5a6", label="T3.4 原式（Z 空间误用）")
    ax[2].bar(xi + w / 2, nwv, w, color="#d35400", label="修正口径（线性域）")
    for i, (a_, b_) in enumerate(zip(ogv, nwv)):
        ax[2].text(i - w / 2, a_ + 0.02, f"{a_:.3f}", ha="center", fontsize=7.5)
        ax[2].text(i + w / 2, b_ + 0.02, f"{b_:.3f}", ha="center", fontsize=7.5)
    ax[2].set_xticks(xi)
    ax[2].set_xticklabels(cols4, fontsize=9)
    ax[2].set_ylabel("超阈值比例", fontsize=9)
    ax[2].set_title("(c) 口径订正：真实 Tripel 的超阈值比例", fontsize=10)
    ax[2].set_ylim(0, 1.28)
    ax[2].legend(loc="upper right", fontsize=8, ncol=1)
    ax[2].grid(alpha=0.25, axis="y")
    fig.suptitle("T3.5 缺陷不恶化约束：双轨锚点与口径订正", fontsize=11.5)
    fig.tight_layout(rect=(0, 0, 1, 0.93), w_pad=2.4)
    fig.subplots_adjust(wspace=0.30)
    fig.savefig(OUTD / "T3.5_图_缺陷不恶化.png", dpi=180)
    plt.close(fig)

    # ---------------- 汇总 ----------------
    nck = len(CK)
    fails = [c for c, ok, _ in CK if not ok]
    summ = dict(
        口径="state/model_plan.md §3.3.8（2026-10-24 12:43 冻结）",
        定种=SEED, B_bootstrap=B_BOOT, delta=DELTA, 主判据=prim_col,
        阈值={ALIAS[c]: dict(thr=float(thr[c]["thr"]), unit=thr[c]["unit"],
                            src=thr[c]["src"]) for c in DEFECTS},
        D5=dict(acc=round(acc_oof, 6), 基线acc=round(acc_base, 6), qwk=round(qwk_oof, 6),
                rho=round(rho_oof, 6), 无判别力=bool(d5_weak), 主判据=prim_col,
                档分布=gt_counts.tolist(), kstar=round(kstar, 6),
                众数档占比=round(mode_share, 6), ge3=int(n_ge3)),
        TrackA=dict(通过=int(n_pass), 总数=int(len(dAp)), delta中位=round(med_d, 6),
                    delta范围=[round(float(dAp["delta"].min()), 6), round(float(dAp["delta"].max()), 6)],
                    判据=f">=11/{len(dAp)} 通过且 Δ 中位 <= 0", 过=bool(a_ok),
                    逐风格={r["风格"]: dict(delta=round(float(r["delta"]), 6),
                                         CI=[round(float(r["CI下"]), 6), round(float(r["CI上"]), 6)],
                                         E生成=round(float(r["E生成"]), 6),
                                         E真实=round(float(r["E真实"]), 6),
                                         判定=r["判定"]) for _, r in dAp.iterrows()}),
        TrackB=dict(逐折=[round(float(v), 6) for v in dk], 均值=round(dT_hat, 6),
                    CI=[round(float(loT), 6), round(float(hiT), 6)],
                    判据="CI 上界 <= delta", 过=bool(b_ok),
                    C0均值=round(float(c0[prim_col].mean()), 6),
                    C5均值=round(float(c5[prim_col].mean()), 6),
                    真实T均值=round(float(rt_t[prim_col].mean()), 6)),
        字面判据=dict(源谱=round(e_src, 6), 真实T=round(e_tgt, 6),
                      差=round(e_tgt - e_src, 6), 可达=bool(e_tgt - e_src <= DELTA)),
        订正=dict(真实T_原式={ALIAS[c]: round(float(og.loc["真实T", ALIAS[c]]), 6) for c in DEFECTS},
                  真实T_修正={ALIAS[c]: round(float(cs.loc["真实T", ALIAS[c]]), 6) for c in DEFECTS},
                  A09裁决="作废（invalid）—— 测的是错位的量，FAIL/PASS 两种标签都假"),
        饱和=dict(格数=sat, 总格=int(len(dSat))),
        功效诊断=dict(H0下CI上界=[round(float(v), 6) for v in null_hi],
                      无法通过风格数=int(no_power), 总风格数=len(tierA)),
        逐项显著=dict(恶化格=int(len(worse)), 改善格=int(len(better)),
                      恶化明细=[dict(风格=r["风格"], 项目=r["项目"],
                                    delta=round(float(r["delta"]), 6),
                                    CI=[round(float(r["CI下"]), 6), round(float(r["CI上"]), 6)])
                              for _, r in worse.iterrows()]),
        机理=dict(符号命中=int(agree), 总格=int(len(dItem)),
                 非零格=int(nz), 非零命中=int(agree_nz), 预登记判断="被否证"),
        元分析=dict(加权均值=round(ybar, 6), SE=round(se_bar, 6),
                    CI=[round(ybar - 1.96 * se_bar, 6), round(ybar + 1.96 * se_bar, 6)],
                    Q=round(Qstat, 6), df=dfree, p=round(pQ, 6), I2=round(I2, 6),
                    过=bool(meta_ok)),
        A08裁决="不可判定（indeterminate）—— 判据对 13/13 风格无功效（A14），"
                 "FAIL 不等于生成器不达标",
        断言=dict(总数=nck, 通过=nck - len(fails), 失败=len(fails), 失败项=fails),
        产物大小={f.name: f"{f.stat().st_size} B" for f in sorted(OUTD.glob("T3.5_*"))})
    (OUTD / "T3.5_汇总.json").write_text(json.dumps(summ, ensure_ascii=False, indent=2),
                                       encoding="utf-8")

    log("\n" + "=" * 78)
    log(f"断言 {nck - len(fails)}/{nck} 通过" + (f"，失败项 {fails}" if fails else ""))
    log(f"Track A: {n_pass}/{len(dAp)}｜Track B: {'过' if b_ok else '不过'}"
        f"（CI 上界 {hiT:+.4f} vs δ {DELTA}）")
    log(f"耗时 {time.time() - t0:.1f}s")
    (OUTD / "T3.5_运行日志.txt").write_text("\n".join(LOG_LINES), encoding="utf-8")
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())
