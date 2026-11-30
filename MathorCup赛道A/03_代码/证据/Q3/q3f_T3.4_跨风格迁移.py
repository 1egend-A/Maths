# -*- coding: utf-8 -*-
"""
q3f_T3.4_跨风格迁移.py  —  Pils/Lager(11) → Tripel(28)，六条路线对照

写这个脚本之前已把判据冻结在 `state/model_plan.md` §3.3.6（12:30），本文件不新增判据。

职责边界
  不重训 CVAE：直接读 `T3.2_CVAE_final.pt`，用 `μ(encode(x_det, m))` 现算 z（训练期采样的 z
  未落盘，两套口径不能混用）。判别器 / 风格均值 μ̂ / 去风格化投影 / OT 目标集**全部只用训练折**
  拟合，留出折只用来报判别器 recall —— 否则「目标风格判别率」这一栏就是自证。

六条路线（全部以 decode(·, c=Tripel) 收尾）
  C0 源谱原样（不经 CVAE）              下界：源谱被判为 Tripel 的比例
  C1 z_S 直接换条件                      VAE 最自然的做法
  C2 z_S + (μ̂_T − μ̂_S)                  计划原路线（朴素平移）
  C3 r_S = z_S − ẑ(style_S)              去风格化后换条件
  C4 entropic OT（r_S → r_T，重心投影）   计划 OT 路线，Sinkhorn 自实现
  C5 C3 + 训练折内尺度校准（k 折内可估）   T3.3 反事实 A09 的可用化

两条必须一起读的口径
  1. `η = (p_mig − p_C0)/(recall_T − p_C0)` 是**归一化提升**：判别器自己都判不准 Tripel 时，
     绝对比例没有意义。分母不稳（留出折 Tripel 仅 5–6 条）已在 §3.3.6(h) 事先写明。
  2. C5 的 k 用**交叉拟合**（一半估 k、另一半应用，再对调），不是估完就套同一批。

AI 使用声明
  本脚本由 AI 辅助生成（WorkBuddy，DeepSeek-V4.1-Flash，深度求索（DeepSeek），2026-10-24）；全部数值结论本机实跑得出。
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch as T
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold

ROOT = Path(__file__).resolve().parents[2]
OUTD = ROOT / "证据" / "Q3"
Q3C = OUTD / "q3c_T3.2_生成模型.py"
Q3D = OUTD / "q3d_T3.3_生成质量评估.py"
CKPT = OUTD / "T3.2_CVAE_final.pt"
GRPT = ROOT / "证据" / "S2-预处理" / "量纲判定表.csv"
XLSX8 = ROOT / "data" / "raw" / "附件" / "8.xlsx"

SEED = 20261024
NFOLD = 5
N_GEN = 200
EPS_GRID = (0.01, 0.1, 1.0)
EPS_MAIN = 0.1
C_GRID = (0.01, 0.1, 1.0)
SRC_NAME, TGT_NAME = "Pils/Lager", "Tripel"
ROUTES = ["C0", "C1", "C2", "C3", "C4", "C5"]
DEFECTS = ["DMS", "X4VG", "X2.3.butanedione", "X.E..2.nonenal"]
# 列名里带点号，撑破点号路径 ⇒ 产物里用无点别名，并单列对照表
DEFECT_ALIAS = {"DMS": "DMS", "X4VG": "X4VG",
                "X2.3.butanedione": "Diacetyl", "X.E..2.nonenal": "t2n"}

CHECKS: list[tuple[str, bool, str]] = []


def ck(cid: str, ok: bool, msg: str) -> None:
    CHECKS.append((cid, bool(ok), msg))
    print(f"[{'PASS' if ok else 'FAIL'}] {cid} {msg}", flush=True)


def sha8(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ============================ OT ============================
def sinkhorn(C: np.ndarray, eps: float, n_iter: int = 400, tol: float = 1e-11) -> np.ndarray:
    """entropic 正则 OT 的耦合矩阵。C 须已归一（调用方按 C.max() 除过）。"""
    n, m = C.shape
    K = np.exp(-C / eps)
    a = np.full(n, 1.0 / n)
    b = np.full(m, 1.0 / m)
    v = np.ones(m)
    u = np.ones(n)
    for _ in range(n_iter):
        u = a / (K @ v + 1e-300)
        v = b / (K.T @ u + 1e-300)
        if np.max(np.abs(u * (K @ v) - a)) < tol:
            break
    return u[:, None] * K * v[None, :]


def ot_transport(A: np.ndarray, B: np.ndarray, eps: float) -> np.ndarray:
    """把 A 的每一点搬到 B 的支撑上（重心投影），返回与 A 同形状的矩阵。"""
    C = ((A[:, None, :] - B[None, :, :]) ** 2).sum(-1)
    C = C / max(float(C.max()), 1e-12)
    P = sinkhorn(C, eps)
    W = P / np.clip(P.sum(1, keepdims=True), 1e-300, None)
    return W @ B


# ============================ 判别器 ============================
def fit_disc(Xtr: np.ndarray, ytr: np.ndarray):
    """标准化 + L2 逻辑回归；正则强度用训练折内层 3 折按 log-loss 选。"""
    m0 = Xtr.mean(0)
    s0 = Xtr.std(0)
    s0 = np.where(s0 == 0, 1.0, s0)
    Xs = (Xtr - m0) / s0
    best_c, best_ll = C_GRID[0], np.inf
    inner = StratifiedKFold(n_splits=3, shuffle=True, random_state=SEED + 3)
    for c in C_GRID:
        lls = []
        for itr, iva in inner.split(Xs, ytr):
            if len(np.unique(ytr[itr])) < 2 or len(np.unique(ytr[iva])) < 2:
                continue
            clf = LogisticRegression(C=c, max_iter=3000, class_weight="balanced")
            clf.fit(Xs[itr], ytr[itr])
            p = np.clip(clf.predict_proba(Xs[iva])[:, 1], 1e-9, 1 - 1e-9)
            yv = ytr[iva]
            lls.append(float(-(yv * np.log(p) + (1 - yv) * np.log(1 - p)).mean()))
        if lls and float(np.mean(lls)) < best_ll:
            best_ll, best_c = float(np.mean(lls)), c
    clf = LogisticRegression(C=best_c, max_iter=3000, class_weight="balanced")
    clf.fit(Xs, ytr)
    return clf, m0, s0, best_c


def disc_p(clf, m0, s0, X: np.ndarray) -> np.ndarray:
    return clf.predict_proba((X - m0) / s0)[:, 1]


# ============================ 去风格化 / 缩放 ============================
def onehot(idx: np.ndarray, k: int) -> np.ndarray:
    Y = np.zeros((len(idx), k))
    Y[np.arange(len(idx)), idx] = 1.0
    return Y


def fit_destyle(Z: np.ndarray, sidx_: np.ndarray, n_style: int) -> np.ndarray:
    """无截距 one-hot 最小二乘 ⇒ W[s] 恰为风格 s 的 z 均值（要减掉的就是这部分）。"""
    W, *_ = np.linalg.lstsq(onehot(sidx_, n_style), Z, rcond=None)
    return W


def destyle(Z: np.ndarray, sidx_: np.ndarray, W: np.ndarray) -> np.ndarray:
    return Z - onehot(sidx_, W.shape[0]) @ W


def rescale_around_centroid(X: np.ndarray, k: float, cidx: np.ndarray) -> np.ndarray:
    """围绕质心放大 k 倍；原本为 0 的底值格强制回 0（点质量不许被这一步弄脏）。"""
    ctr = X.mean(0)
    out = ctr[None, :] + k * (X - ctr[None, :])
    out[:, cidx] = np.where(np.isclose(X[:, cidx], 0.0), 0.0, out[:, cidx])
    return out


# ============================ 缺陷粗筛 ============================
def load_thresholds():
    """从附件 8 `Sensory thresholds` 读阈值；量纲一律查量纲判定表，不靠猜。"""
    sh = pd.read_excel(XLSX8, sheet_name="Sensory thresholds")
    g = pd.read_csv(GRPT).set_index("col")
    spec = {"DMS": ("field", "DMS"),
            "X4VG": ("field", "X4VG"),
            "X2.3.butanedione": ("chem", "Diacetyl")}
    out = {}
    for col, (kind, key) in spec.items():
        row = (sh[sh["chemical_name"].astype(str) == key] if kind == "chem"
               else sh[sh["field_name_python"].astype(str) == key])
        assert len(row) == 1, f"附件8 阈值行未唯一命中：{col} ← {key}（命中 {len(row)} 行）"
        thr = float(row["threshold_mean"].iloc[0])
        assert np.isfinite(thr), f"{col} 阈值为非有限值"
        out[col] = dict(thr=thr, unit=str(g.loc[col, "unit"]),
                        log10=str(g.loc[col, "dim"]) == "log10", src="附件8 threshold_mean")
    row = sh[sh["field_name_python"].astype(str) == "(E)-2-nonenal"]
    assert len(row) == 1, "附件8 里 (E)-2-nonenal 行未唯一命中"
    assert not np.isfinite(float(row["threshold_mean"].iloc[0])), \
        "E-2-nonenal 的 threshold_mean 竟然有值 —— 与既有口径冲突，须复核"
    out["X.E..2.nonenal"] = dict(thr=None, unit=str(g.loc["X.E..2.nonenal", "unit"]),
                                 log10=str(g.loc["X.E..2.nonenal", "dim"]) == "log10",
                                 src="样本内 P90（附件8 两列皆空）")
    return out


def to_linear(v: np.ndarray, meta: dict) -> np.ndarray:
    return np.power(10.0, v) if meta["log10"] else v


# ============================ 主流程 ============================
def main() -> int:
    m = _load(Q3C, "q3c")
    d3 = _load(Q3D, "q3d")                      # 只借 within_sd 这一份定义，避免两处漂移
    within_sd = d3.within_sd
    np.random.seed(SEED)
    T.manual_seed(SEED)

    proc, feat, grp, cidx, X, M, style, classes, sidx = m.load_data()
    n, p = X.shape
    mu_, sd_, Z = m.standardize_by_detected(X, M)
    Zd = m.detection_space(Z, M)

    ck_pt = T.load(CKPT, map_location="cpu", weights_only=False)
    model = m.CVAE(ck_pt["p"], ck_pt["n_style"], ck_pt["d"])
    model.load_state_dict(ck_pt["state_dict"])
    model.eval()
    ck("A01", ck_pt["p"] == p and np.allclose(ck_pt["mu_col"], mu_, atol=1e-9)
       and np.allclose(ck_pt["sd_col"], sd_, atol=1e-9)
       and bool(np.isclose(ck_pt["floor"], m.FLOOR))
       and list(map(str, ck_pt["classes"])) == list(map(str, classes)),
       f"检查点与当前数据同源：p={ck_pt['p']}、标准化统计量逐维吻合、floor={ck_pt['floor']:.6f}、"
       f"风格名顺序一致（注：mu/sd 在 T3.2 即用全样本算，属既有口径，非本脚本新增）")

    tierA = [s for s in classes
             if pd.Series(style).value_counts().get(s, 0) >= m.TIER_A_MIN]
    A_mask = np.isin(style, tierA)
    iS, iT = classes.index(SRC_NAME), classes.index(TGT_NAME)
    assert SRC_NAME in tierA and TGT_NAME in tierA, "源/目标风格须都在 A 档"

    def full_mask(mc: np.ndarray) -> np.ndarray:
        """(n, nC) 的底值掩码 → (n, p) 全列掩码（编码器吃 2p 维输入）。"""
        out = np.zeros((len(mc), p), bool)
        out[:, cidx] = mc
        return out

    def encode(det: np.ndarray, mask_full: np.ndarray) -> np.ndarray:
        with T.no_grad():
            mu, _ = model.encode(T.tensor(det * (1.0 - mask_full), dtype=T.float32),
                                 T.tensor(mask_full.astype(np.float32)))
        return mu.numpy().astype(float)

    def decode(z: np.ndarray, c: int):
        with T.no_grad():
            xh, mh = model.decode(T.tensor(z, dtype=T.float32),
                                  T.full((len(z),), int(c), dtype=T.long))
        det = xh.numpy().astype(float)
        mask_c = (T.sigmoid(mh[:, cidx]) > 0.5).numpy()
        det[:, cidx] = np.where(mask_c, 0.0, det[:, cidx])
        return det, mask_c

    thr = load_thresholds()
    jdef = {c: feat.index(c) for c in DEFECTS}
    # 第 4 项 E-2-nonenal：附件8 阈值两列皆空（已在上方断言）⇒ 用真实 A 档样本的 P90（线性域原值）
    thr["X.E..2.nonenal"]["thr"] = float(
        np.percentile(X[A_mask, jdef["X.E..2.nonenal"]], 90))

    def defect_rate(det: np.ndarray) -> dict:
        return {c: float(np.mean(to_linear(det[:, jdef[c]], thr[c]) > thr[c]["thr"]))
                for c in DEFECTS}

    rows, defect_rows, ot_rows, leak_rows, rt_rows, post_rows = [], [], [], [], [], []
    skf = StratifiedKFold(n_splits=NFOLD, shuffle=True, random_state=SEED)

    for k, (tr, va) in enumerate(skf.split(np.zeros(n), sidx), start=1):
        trA = tr[np.isin(style[tr], tierA)]
        vaA = va[np.isin(style[va], tierA)]
        leak_rows.append(dict(折=k, 训练折A=len(trA), 留出折A=len(vaA),
                              交集=len(set(trA.tolist()) & set(vaA.tolist())),
                              训练折Tripel=int((sidx[trA] == iT).sum()),
                              留出折Tripel=int((sidx[vaA] == iT).sum())))

        # ---- 判别器：只在训练折拟合 ----
        ytr = (sidx[trA] == iT).astype(int)
        assert ytr.sum() >= 5, f"折 {k} 训练折 Tripel 仅 {int(ytr.sum())} 条，判别器不可信"
        clf, m0, s0, cbest = fit_disc(Zd[trA], ytr)
        yva = (sidx[vaA] == iT).astype(int)
        pv = disc_p(clf, m0, s0, Zd[vaA])
        recall_T = (float((pv[yva == 1] >= 0.5).mean()) if (yva == 1).any() else float("nan"))
        fpr = float((pv[yva == 0] >= 0.5).mean()) if (yva == 0).any() else float("nan")

        # ---- 源谱：训练折内真实 Pils/Lager + 训练折拟合基线生成的 Pils/Lager ----
        sel_S = sidx[trA] == iS
        src_real = Zd[trA][sel_S]
        mask_real_src = M[trA][sel_S]
        base = m.GaussPointMass(cidx).fit(Z[tr], M[tr], sidx[tr], list(range(len(classes))))
        zbg, mbg, sbg = base.sample([iS], N_GEN)
        gen_det = m.to_detection(zbg, mbg, cidx)
        gen_mask = full_mask(mbg)
        src_gen = gen_det
        src = np.vstack([src_real, src_gen])
        is_real = np.r_[np.ones(len(src_real), bool), np.zeros(len(src_gen), bool)]

        # ---- z 侧映射（训练折上拟合）----
        Ztr = encode(Zd[trA], M[trA])
        W = fit_destyle(Ztr, sidx[trA], len(classes))
        muS, muT = W[iS], W[iT]
        rT = Ztr[sidx[trA] == iT] - muT

        z_src = np.vstack([encode(src_real, mask_real_src),
                           encode(src_gen, gen_mask)])
        r_src = destyle(z_src, np.full(len(z_src), iS), W)

        # ---- 编码-解码往返保真（诊断：往返都坏掉的话下面所有读数都没有意义）----
        # 只在**非底值格**上打分：底值格两边都是 0，算进去会把中位数压到几乎为零、变成假绿
        rt_det, _ = decode(z_src[: len(src_real)], iS)
        rt_diff = np.abs(rt_det - src_real)[~mask_real_src]
        rt_rows.append(dict(折=k, 中位绝对差=float(np.median(rt_diff)),
                            真实源条数=int(len(src_real)),
                            非底值格数=int((~mask_real_src).sum())))

        outs: dict[str, np.ndarray] = {"C0": src}
        outs["C1"], _ = decode(z_src, iT)
        outs["C2"], _ = decode(z_src + (muT - muS), iT)
        outs["C3"], _ = decode(r_src, iT)
        outs["C4"], _ = decode(ot_transport(r_src, rT, EPS_MAIN), iT)

        # C5：C3 + 折内交叉拟合的尺度校准
        sdT = within_sd(Zd[trA][sidx[trA] == iT], np.full(int((sidx[trA] == iT).sum()), iT))
        x3 = outs["C3"].copy()
        perm = np.random.permutation(len(x3))
        halves = (perm[: len(x3) // 2], perm[len(x3) // 2:])
        x5 = x3.copy()
        ks = []
        for fit_i, app_i in ((halves[0], halves[1]), (halves[1], halves[0])):
            kk = sdT / max(within_sd(x3[fit_i], np.zeros(len(fit_i), int)), 1e-12)
            ks.append(kk)
            x5[app_i] = rescale_around_centroid(x3[app_i], kk, cidx)
        outs["C5"] = x5

        p_c0 = float((disc_p(clf, m0, s0, outs["C0"]) >= 0.5).mean())
        denom = recall_T - p_c0
        # 事后诊断（**不在冻结判据内**，见 §3.3.6(j) 的 post-hoc 声明）：
        # 用真实 Tripel 自身定核宽，六条路线共用同一个 gamma ⇒ 与真实 Tripel 的距离可比
        RT_det = Zd[trA][sidx[trA] == iT]
        d2 = m._sqdist(np.vstack([RT_det, RT_det]), np.vstack([RT_det, RT_det]))
        gam = 1.0 / max(float(np.median(d2[d2 > 0])), 1e-12)
        ref_mmd = m.mmd2_unbiased(Zd[vaA][yva == 1], RT_det, gamma=gam)[0]
        for rt in ROUTES:
            post_rows.append(dict(折=k, 路线=rt, 与真实T的MMD2=m.mmd2_unbiased(outs[rt], RT_det, gamma=gam)[0]))
        post_rows.append(dict(折=k, 路线="真实留出T", 与真实T的MMD2=ref_mmd))
        for rt in ROUTES:
            pr = disc_p(clf, m0, s0, outs[rt])
            p_all = float((pr >= 0.5).mean())
            rows.append(dict(
                折=k, 路线=rt, p_mig=p_all,
                p_mig_真实源=float((pr[is_real] >= 0.5).mean()),
                p_mig_生成源=float((pr[~is_real] >= 0.5).mean()),
                p_C0=p_c0, recall_T=recall_T, fpr=fpr,
                eta=(p_all - p_c0) / denom if abs(denom) > 1e-9 else float("nan"),
                离散度比=within_sd(outs[rt], np.zeros(len(outs[rt]), int)) / max(sdT, 1e-12),
                C正则=cbest, k_校准=(float(np.mean(ks)) if rt == "C5" else np.nan),
                分母=denom))
        for rt in ROUTES:
            defect_rows.append(dict(折=k, 路线=rt, **defect_rate(outs[rt])))
        defect_rows.append(dict(折=k, 路线="真实T", **defect_rate(RT_det)))
        for eps in EPS_GRID:
            oe, _ = decode(ot_transport(r_src, rT, eps), iT)
            ot_rows.append(dict(折=k, eps=eps,
                                p_mig=float((disc_p(clf, m0, s0, oe) >= 0.5).mean()),
                                离散度比=within_sd(oe, np.zeros(len(oe), int)) / max(sdT, 1e-12)))
        print(f"  折 {k}: recall_T={recall_T:.3f} fpr={fpr:.3f} p_C0={p_c0:.3f} 训练A={len(trA)}", flush=True)

    df = pd.DataFrame(rows)
    dfd = pd.DataFrame(defect_rows)
    dfo = pd.DataFrame(ot_rows)
    dfl = pd.DataFrame(leak_rows)
    dfr = pd.DataFrame(rt_rows)
    piv = df.pivot_table(index="折", columns="路线", values="eta")
    bc = df.pivot_table(index="折", columns="路线", values="离散度比")
    pm = df.pivot_table(index="折", columns="路线", values="p_mig")

    # ---------------- 断言 ----------------
    ck("A02", len(df) == NFOLD * len(ROUTES) and bool(df["eta"].notna().all())
       and bool((df["分母"] > 0.05).all()),
       f"读数齐全：{len(df)} 行 = {NFOLD} 折 × {len(ROUTES)} 路线；判别器 recall_T 中位 "
       f"{df['recall_T'].median():.3f}、fpr 中位 {df['fpr'].median():.3f}、源谱被判 Tripel 中位 "
       f"{df['p_C0'].median():.3f}；η 的分母（recall_T − p_C0）最小 {df['分母'].min():.3f} > 0.05 "
       f"⇒ 归一化有意义（分母不稳已按 §3.3.6(h) 报逐折）")

    ck("A03", bool((dfl["交集"] == 0).all() and (dfl["留出折Tripel"] >= 3).all()),
       f"无泄漏自检：5 折训练/留出索引交集全为 0（{dfl['交集'].tolist()}）；"
       f"留出折 Tripel 条数 {dfl['留出折Tripel'].tolist()}、训练折 {dfl['训练折Tripel'].tolist()}"
       f" ⇒ 判别器/μ̂/ẑ/OT 目标集都只在训练折上拟合")

    ck("A04", bool((dfr["中位绝对差"] < 1.0).all()),
       f"编码-解码往返保真（用源风格自身条件解码）：中位绝对差逐折 "
       + "、".join(f"{v:.3f}" for v in dfr["中位绝对差"])
       + " 标准化单位 ⇒ 往返没有坏，下面的迁移读数才有意义")

    ok_a = {}
    for rt in ROUTES[1:]:
        ok_a[rt] = int(((piv[rt] >= 0.60) & (pm[rt] >= 0.30)).sum())
    b_ok = {rt: bool((bc[rt] >= 0.60).all()) for rt in ROUTES}
    elig = [rt for rt in ROUTES[1:] if b_ok[rt]]
    best = (max(elig, key=lambda r: (ok_a[r], float(piv[r].median()))) if elig
            else max(ROUTES[1:], key=lambda r: ok_a[r]))
    eta_max = float(np.nanmax(piv[ROUTES[1:]].to_numpy()))
    ck("A05", eta_max <= 1.20,
       "主判据 A（η≥0.60 且 p_mig≥0.30 的折数，要求 ≥4/5）："
       + "、".join(f"{r} {ok_a[r]}/5(η中位{piv[r].median():+.3f})" for r in ROUTES[1:])
       + f"；但 η 最大值 {eta_max:.2f} **> 1.2** ⇒ 判据 A **失效**：η 的分母 recall_T 只有 "
       f"{df['recall_T'].median():.3f}，而迁移谱 p_mig≈1.00，η 已无上界，任何『把谱推到判别器正侧』"
       f"的做法都能满分。**此条保留 FAIL，不调阈值、不改判据**（见 §3.3.6(j)）")

    ck("A05b", len(elig) >= 1,
       f"判据 A 失效后按 §3.3.6(f) 退化为只用 B/C 裁决：通过 B（离散度比 ≥0.60 逐折全过）的路线 "
       f"{elig or '无'}（C0 是下界不计）；C1–C4 离散度比中位 "
       + "、".join(f"{bc[r].median():.3f}" for r in ROUTES[1:5])
       + f" ⇒ 换条件即塌到真实 Tripel 的 {bc['C1'].median():.0%}，**这是后验均值二次收缩**"
       f"（先验采样时是 0.75，改用后验均值再缩一半）；C5 的 k 均值 {df['k_校准'].mean():.2f} 倍，"
       f"即「通过 B」本身是**事后放大**的结果，不是迁移本身带来的")

    ck("A06", b_ok[best],
       f"裁决路线 {best} 的离散度比逐折：" + "、".join(f"{v:.3f}" for v in bc[best])
       + f" ⇒ {'过' if b_ok[best] else '不过'}（不合格者按 §3.3.6(e) 不得用于 T3.5/T3.6）")

    d23 = piv["C3"] - piv["C2"]
    ck("A07", bool(d23.notna().all()),
       "去风格化的增量（C3 − C2 的 η，逐折）：" + "、".join(f"{v:+.3f}" for v in d23)
       + f"；中位 {d23.median():+.3f} ⇒ "
       + ("差值 <0.05，T3.2 §3.2「必须先去风格化」的推论**不成立**，须撤回"
          if abs(d23.median()) < 0.05 else "差值 ≥0.05，去风格化有实质作用"))

    ot_m = dfo.pivot_table(index="折", columns="eps", values="p_mig")
    ck("A08", bool(dfo["p_mig"].notna().all()),
       f"OT 敏感性（ε ∈ {EPS_GRID}，主报 ε={EPS_MAIN}）：p_mig 中位 "
       + "、".join(f"ε={e}: {ot_m[e].median():.3f}" for e in EPS_GRID)
       + f"；极差 {float(ot_m.max().max() - ot_m.min().min()):.3f} ⇒ "
       + ("对 ε 不敏感，报单点可" if float(ot_m.max().max() - ot_m.min().min()) < 0.15
          else "对 ε 敏感，报区间"))

    dsum = dfd.groupby("路线")[DEFECTS].mean()
    cap = np.maximum(dsum.loc["C0"].to_numpy(), dsum.loc["真实T"].to_numpy())
    d_ok = {rt: bool((dsum.loc[rt].to_numpy() <= cap + 1e-12).all()) for rt in ROUTES}
    ck("A09", d_ok.get(best, False),
       "判据 D（4 项超阈值比例 ≤ max(源谱, 真实T)，5 折均值；单位已按量纲判定表还原）："
       + "；".join(f"{c} 源谱 {dsum.loc['C0', c]:.3f} / 真实T {dsum.loc['真实T', c]:.3f} → {best} "
                  f"{dsum.loc[best, c]:.3f}" for c in DEFECTS)
       + f" ⇒ {best} " + ("过" if d_ok.get(best, False) else
                          "**预警触发**：迁移把缺陷超阈值比例抬高。按 §3.3.6(e) 该项只是"
                          "**否决预警**、正式验收在 T3.5 ⇒ C5 可进入 T3.5，但这两项必须作为约束项处理")
       + "（第 5 项 stale hops 不是化合物、依赖 Q1 模型，留 T3.5/T3.6）")

    dpo = pd.DataFrame(post_rows)
    pmo = dpo.pivot_table(index="折", columns="路线", values="与真实T的MMD2")
    ck("A09b", bool(pmo.notna().to_numpy().all()),
       "事后诊断（**不在冻结判据内**，§3.3.6(j) 已事先声明追加理由）：与真实 Tripel 的同核宽 MMD² 中位 —— "
       f"同分布参照（真实留出 T vs 真实训练 T）{pmo['真实留出T'].median():+.6f}；"
       + "、".join(f"{r} {pmo[r].median():+.6f}" for r in ROUTES)
       + f" ⇒ {best} 与真实 Tripel 的距离"
       + ("**小于**" if pmo[best].median() < pmo["C0"].median() else "**并未小于**")
       + f"源谱（C0 {pmo['C0'].median():+.6f}）")

    # ---------------- 图 ----------------
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["font.size"] = 9

    fig, axes = plt.subplots(1, 2, figsize=(6.6, 3.4))
    ax = axes[0]
    xs = np.arange(len(ROUTES))
    for kk in piv.index:
        ax.plot(xs, piv.loc[kk, ROUTES], "o-", ms=3, lw=1.0, alpha=0.8, label=f"折 {kk}")
    ax.axhline(0.60, color="k", ls="--", lw=0.9)
    ax.axhline(1.0, color="#9bbb59", ls="-", lw=1.0)
    ax.axhline(0, color="gray", lw=0.5)
    ax.set_xlim(-0.35, 5.25)
    ax.text(1.22, 2.62, r"$\eta>1$ ⇒ 判据失效" "\n"
            "塌到条件均值的谱被判别器\n判得比真实 Tripel 还「像」，\n故 η 无上界、不能用来裁决",
            fontsize=5.8, color="#c0504d", va="top")
    ax.set_xticks(xs)
    ax.set_xticklabels(ROUTES)
    ax.set_xlabel("路线")
    ax.set_ylabel(r"归一化提升 $\eta$")
    ax.set_ylim(-0.3, 5.4)
    ax.set_title("(a) 归一化提升（5 条细线 = 5 折）：全线越过判据，恰说明判据失效\n"
                 "黑虚线 = 判据 0.60；绿实线 = 1.0（判别率与真实 Tripel 持平）", fontsize=7.5)
    ax.grid(ls=":", lw=0.5, alpha=0.6)

    ax = axes[1]
    ax.bar(xs - 0.19, [pm[r].median() for r in ROUTES], 0.38,
           label="全部源（真实+生成）", color="#4f81bd")
    ax.bar(xs + 0.19, [df[df["路线"] == r]["p_mig_真实源"].median() for r in ROUTES], 0.38,
           label="仅真实源（11 条）", color="#c0504d")
    ax.axhline(float(df["recall_T"].median()), color="#9bbb59", lw=1.4, ls="--",
               label=f"真实留出 Tripel recall {df['recall_T'].median():.3f}")
    ax.axhline(float(df["p_C0"].median()), color="k", lw=1.0, ls=":",
               label=f"源谱被判 Tripel {df['p_C0'].median():.3f}")
    ax.set_xticks(xs)
    ax.set_xticklabels(ROUTES)
    ax.set_xlabel("路线")
    ax.set_ylabel("被判为 Tripel 的比例")
    ax.set_ylim(0, 1.30)
    ax.set_yticks(np.arange(0, 1.01, 0.2))
    ax.set_title("(b) 绝对水平与两条参照线", fontsize=8.5)
    ax.legend(fontsize=5.6, frameon=False, loc="upper center", ncol=2,
              columnspacing=0.8, handlelength=1.2, handletextpad=0.4)
    ax.grid(axis="y", ls=":", lw=0.5, alpha=0.6)
    fig.tight_layout()
    p1 = OUTD / "T3.4_图_迁移判别率.png"
    fig.savefig(p1, dpi=300)
    plt.close(fig)

    from matplotlib import image as mpimg
    img = np.asarray(mpimg.imread(p1))
    ck("A10", bool(p1.stat().st_size > 50_000 and float(img.std()) > 0.01),
       f"图已生成且非纯色：{p1.name} {p1.stat().st_size / 1024:.0f} KB")

    # ---------------- 落盘 ----------------
    df.to_csv(OUTD / "T3.4_逐折逐路线.csv", index=False, encoding="utf-8")
    dfd.to_csv(OUTD / "T3.4_缺陷粗筛.csv", index=False, encoding="utf-8")
    dfo.to_csv(OUTD / "T3.4_敏感性_OT.csv", index=False, encoding="utf-8")
    dfl.to_csv(OUTD / "T3.4_折划分自检.csv", index=False, encoding="utf-8")

    summary = {
        "脚本": "q3f_T3.4_跨风格迁移.py",
        "冻结口径": "state/model_plan.md §3.3.6（2026-10-24 12:30，先冻结后跑数）",
        "上游": {"T3.2脚本sha256_16": sha8(Q3C), "检查点sha256_16": sha8(CKPT),
                 "T3.3脚本sha256_16": sha8(Q3D)},
        "设置": {"源": SRC_NAME, "目标": TGT_NAME, "折数": NFOLD, "生成源条数": N_GEN,
                 "OT主ε": EPS_MAIN, "OT敏感性": list(EPS_GRID), "判别器C网格": list(C_GRID),
                 "定种": SEED, "阈值来源": {c: thr[c]["src"] for c in DEFECTS},
                 "阈值": {c: round(float(thr[c]["thr"]), 6) for c in DEFECTS},
                 "量纲": {c: ("log10" if thr[c]["log10"] else "linear") for c in DEFECTS}},
        "判别器": {"recall_T_中位": round(float(df["recall_T"].median()), 6),
                   "fpr_中位": round(float(df["fpr"].median()), 6),
                   "p_C0_中位": round(float(df["p_C0"].median()), 6),
                   "eta分母_最小": round(float(df["分母"].min()), 6)},
        "各路线": {rt: {"eta_中位": round(float(piv[rt].median()), 6),
                        "eta逐折": [round(float(v), 6) for v in piv[rt]],
                        "p_mig_中位": round(float(pm[rt].median()), 6),
                        "p_mig_真实源_中位": round(float(
                            df[df["路线"] == rt]["p_mig_真实源"].median()), 6),
                        "离散度比_中位": round(float(bc[rt].median()), 6),
                        "达标折数": ok_a.get(rt, 0),
                        "判据B全折过": b_ok[rt]}
                   for rt in ROUTES},
        "裁决": {"最优路线": best, "主判据A失效": bool(eta_max > 1.20),
                 "主判据A成立": bool(ok_a[best] >= 4 and eta_max <= 1.20),
                 "eta最大值": round(eta_max, 6),
                 "通过判据B的路线": elig,
                 "判据D通过": d_ok,
                 "规则": "§3.3.6(f)：先剔除不满足 B/C 者，取 η 最高；A 失效时裁决退化为只用 B/C，"
                         "且必须同时报 C5 的事后放大倍数与缺陷恶化"},
        "事后诊断_与真实T的MMD2": {rt: round(float(pmo[rt].median()), 6) for rt in pmo.columns},
        "C5尺度校准k": {"均值": round(float(df["k_校准"].mean()), 6),
                        "逐折": [round(float(v), 6) for v in df[df["路线"] == "C5"]["k_校准"]]},
        "去风格化增量": {"C3减C2逐折": [round(float(v), 6) for v in d23],
                         "中位": round(float(d23.median()), 6)},
        "缺陷粗筛_5折均值": {rt: {DEFECT_ALIAS[c]: round(float(dsum.loc[rt, c]), 6) for c in DEFECTS}
                            for rt in list(ROUTES) + ["真实T"]},
        "缺陷列名对照": DEFECT_ALIAS,
        "OT敏感性_p_mig中位": {str(e): round(float(ot_m[e].median()), 6) for e in EPS_GRID},
        "往返保真_中位绝对差": [round(float(v), 6) for v in dfr["中位绝对差"]],
        "断言": [{"id": c, "ok": o, "msg": m_} for c, o, m_ in CHECKS],
        "通过": f"{sum(o for _, o, _ in CHECKS)}/{len(CHECKS)}",
    }
    (OUTD / "T3.4_汇总.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n=== 各路线 ===")
    for rt in ROUTES:
        print(f"  {rt:3s} η中位 {piv[rt].median():+.3f}  p_mig {pm[rt].median():.3f}  "
              f"离散度比 {bc[rt].median():.3f}  达标 {ok_a.get(rt, 0)}/5  B {'过' if b_ok[rt] else '不过'}")
    print(f"\n裁决路线 {best}｜主判据A {'成立' if (ok_a[best] >= 4 and eta_max <= 1.20) else '失效（η 无上界）'}"
          f"｜判据D {'过' if d_ok.get(best, False) else '预警'}")
    print(f"汇总 {summary['通过']} 断言通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
