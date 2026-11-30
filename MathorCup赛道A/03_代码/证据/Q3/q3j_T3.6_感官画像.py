# -*- coding: utf-8 -*-
"""T3.6 感官画像（生成谱 → Q1 模型 → 0–6 档）

口径唯一来源：`state/model_plan.md` §3.3.9（2026-10-24 13:10 冻结）。
本脚本只按该节执行；**不得在看到结果后改 J1 的构成、改 σ_j 的定义、改 R 的判据、
改功效门槛、或把 J3（不确定维）拉进主判据**。

一句话说清本节要回答什么
----------------------
把 C5 迁移谱喂给 Q1 模型，得到的 50 维感官画像，**是否比源谱（C0）更接近真实
Tripel 的画像**；以及这个问题的**判据本身有没有功效**。

为什么必须先做功效门槛（P0）
--------------------------
Q1 的 50 维 ρ 中位只有 0.382。若它在「Pils/Lager vs Tripel」这个具体对比上根本没
有分辨率，那么 R ≈ 1 既可能是「迁移完美」也可能是「模型分不出」，两种解释无法区分。
T3.4 的 A05 与 T3.5 的 A14 都是同一个教训：**判据失效时 FAIL 和 PASS 都是假的**。

为什么 J3 不作判据
----------------
22 个「不确定」维上 Q1 本身没有分辨力（T1.6 的 ρ CI 下界 ≤ 0.2）。把它们的偏差算进
「像不像」，等于把**模型的无能**记账成**生成器的失败**。T3.5 已实证 `stale_hops` 的
OOF acc（0.7712）低于零信息基线（0.7840）—— 它是纯噪声维。

AI 使用声明
----------
本脚本由 AI 编码助手（WorkBuddy，Claude 系列模型，Anthropic，2026-10-24）按上述冻结口径辅助编写；口径选择、断言设计、
结果解读由人工核验。AI 未参与任何判据的事后调整。
"""

from __future__ import annotations

# ============================ 复现性：先钉线程数，再 import numpy ============================
# 实测（2026-10-24 13:26）：默认线程下 R = 0.062873，单线程下 R = 0.061973，相对差 1.4%。
# 差异只出现在**依赖 torch 重建 C5 谱**的量上（D(C5,T)、R、R_abs、J2/J3 的 R）；
# 纯真实数据的量（D_obs、置换零分布、D_half、13 风格 R_s）逐位不变。
# 成因：BLAS/OpenMP 归约顺序 → CVAE 编解码末位差 → C5 谱微变。
# 另：默认线程下本脚本在 bootstrap 段有约 40% 概率 SIGSEGV（faulthandler 定位到
# numpy `_methods.py:132 _mean`），单线程下 5/5 稳定通过。故此处**强制**单线程。
import os

for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_v] = "1"

import importlib.util
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch as T
from sklearn.linear_model import RidgeCV
from sklearn.model_selection import RepeatedKFold, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

# ============================ 常量（冻结） ============================
ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed" / "chem_log_noNAN.csv"
RAW4 = ROOT / "data" / "raw" / "附件" / "4.csv"
Q1D = ROOT / "证据" / "Q1" / "q1d_分级层.py"
Q1G = ROOT / "证据" / "Q1" / "逐维结论.csv"
Q1T = ROOT / "证据" / "Q1" / "维度对齐表.csv"
OOF_NPZ = ROOT / "证据" / "Q1" / "M1M3_OOF.npz"
Q3C = ROOT / "证据" / "Q3" / "q3c_T3.2_生成模型.py"
Q3D = ROOT / "证据" / "Q3" / "q3d_T3.3_生成质量评估.py"
Q3F = ROOT / "证据" / "Q3" / "q3f_T3.4_跨风格迁移.py"
Q3H = ROOT / "证据" / "Q3" / "q3h_T3.5_缺陷不恶化约束.py"
GEN33 = ROOT / "证据" / "Q3" / "T3.3_基线生成样本.csv"
TB35 = ROOT / "证据" / "Q3" / "T3.5_TrackB_逐折.csv"
CKPT = ROOT / "证据" / "Q3" / "T3.2_CVAE_final.pt"
OUTD = ROOT / "证据" / "Q3"

SEED = 20261024
B_BOOT = 2000          # §3.3.9(D) bootstrap 重复
B_PERM = 1000          # §3.3.9(E) 置换次数
N_HALF = 50            # §3.3.9(F)/(G) 半数重抽次数
SRC_NAME, TGT_NAME = "Pils/Lager", "Tripel"
NFOLD = 5              # 与 T3.4 / T3.5 一致
D5 = "stale_hops"
D5_ACC, D5_BASE = 0.7712, 0.7840   # 引自 T3.5 A06，**不重算**
KSTAR_FROZEN = 1.0734833638333334

CK: list[tuple[str, bool, str]] = []
LOG_LINES: list[str] = []


def ck(cid: str, ok: bool, msg: str) -> bool:
    CK.append((cid, bool(ok), msg))
    line = f"[{'PASS' if ok else 'FAIL'}] {cid} {msg}"
    print(line, flush=True)
    LOG_LINES.append(line)
    return bool(ok)


def log(msg: str) -> None:
    print(msg, flush=True)
    LOG_LINES.append(msg)


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def dvec(A: np.ndarray, B: np.ndarray, jj: np.ndarray, sig: np.ndarray) -> float:
    """§3.3.9(C)：D_J(A,B) = sqrt( mean_j ((A_j - B_j)/sigma_j)^2 )。A/B 为 50 维向量。"""
    zz = (A[jj] - B[jj]) / sig[jj]
    return float(np.sqrt(np.mean(zz * zz)))


def main() -> int:
    t0 = time.time()
    np.random.seed(SEED)
    T.manual_seed(SEED)

    m = _load(Q3C, "q3c")
    d3 = _load(Q3D, "q3d")
    f4 = _load(Q3F, "q3f")
    q1 = _load(Q1D, "q1d")
    q3h = _load(Q3H, "q3h")
    within_sd = d3.within_sd

    log(f"COMP_DIR = {ROOT}")
    log(f"冻结口径：§3.3.9｜B_boot = {B_BOOT}｜B_perm = {B_PERM}｜半数重抽 {N_HALF}｜SEED = {SEED}")

    proc, feat, grp, cidx, X, M, style, classes, sidx = m.load_data()
    n, p = X.shape
    mu_, sd_, Z = m.standardize_by_detected(X, M)
    Zd = m.detection_space(Z, M)
    vc = pd.Series(style).value_counts()
    tierA = [s for s in classes if vc.get(s, 0) >= m.TIER_A_MIN]
    Am = np.isin(style, tierA)
    iS, iT = classes.index(SRC_NAME), classes.index(TGT_NAME)
    log(f"数据 {n}×{p}｜A 档 {len(tierA)} 风格 / {int(Am.sum())} 样本")

    # ---------------- 载入 50 维感官真值 ----------------
    d4 = pd.read_csv(RAW4, index_col=0)
    Xdf = pd.read_csv(PROC, index_col=0)
    assert list(Xdf.index) == list(d4.index), "4.csv 与化学表行序不一致"
    dims = [c for c in d4.columns if c not in ("beer_id", "tasting_category_fine")]
    assert len(dims) == 50, f"维度应为 50，实得 {len(dims)}"
    U = d4[dims].to_numpy(float)
    assert np.isfinite(U).all(), "感官真值存在非有限值"
    kstar = float((U.max(0) - U.min(0)).max() / 6.0)

    # ---------------- A13 尺度断言：4.csv 不是 0–6 整数 ----------------
    uu = np.unique(U)
    frac_off = float(np.mean(np.abs(U - np.rint(U)) > 0.05))
    ck("A13", len(uu) > 1000,
       f"感官真值尺度：`4.csv` 50 维共 {len(uu)} 个不同取值，量程 [{U.min():.4f}, {U.max():.4f}]，"
       f"|u − rint(u)| > 0.05 的格占 {frac_off:.2%} ⇒ **不是整数 0–6**。故「→ 0–6」只能是 "
       f"`clip(rint((u − u_min)/k*), 0, 6)`（k* = {kstar:.10f}），按整数四舍五入会毁掉全表结构")

    # ---------------- 分级来源唯一：逐维结论.csv ----------------
    dG = pd.read_csv(Q1G, encoding="utf-8-sig").set_index("col_4csv").loc[dims]
    blk = pd.read_csv(Q1T, encoding="utf-8-sig").set_index("col_4csv")["块"].to_dict()
    pred28 = [d for d in dims if dG.loc[d, "可预测性"] == "可预测"]
    unc22 = [d for d in dims if dG.loc[d, "可预测性"] == "不确定"]
    assert len(pred28) == 28 and len(unc22) == 22, f"分级应为 28/22，实得 {len(pred28)}/{len(unc22)}"
    J1 = [d for d in pred28 if d != D5]
    J3 = [d for d in dims if d not in J1]
    j1 = np.array([dims.index(d) for d in J1])
    j3 = np.array([dims.index(d) for d in J3])
    jall = np.arange(50)
    set1 = set(j1.tolist())
    ck("A05", len(j1) + len(j3) == 50 and len(np.intersect1d(j1, j3)) == 0 and len(j1) >= 20,
       f"维度子集：J1（可预测 {len(pred28)} 维 − stale_hops）= **{len(j1)} 维**，"
       f"J3（不确定 {len(unc22)} 维 + stale_hops）= {len(j3)} 维，两者互补且不交、合计 50")
    ck("A06", D5_ACC < D5_BASE and D5 in J3 and D5 not in J1,
       f"`stale_hops` 处置（引自 T3.5 A06，不重算）：Q1 OOF acc {D5_ACC:.4f} < 零信息基线 "
       f"{D5_BASE:.4f} ⇒ 无判别力 ⇒ **只在 J3，绝不进主判据**")

    # ---------------- Q1 折模型 + OOF（A01/A02/A03 同源锚定） ----------------
    log("\n[1] 拟合 Q1 M1_k50 的 25 个折模型（50 维），并做同源锚定…")
    splits = list(RepeatedKFold(n_splits=q1.N_SPLITS, n_repeats=q1.N_REPEATS,
                                random_state=q1.SEED).split(X))
    assert len(splits) == 25, f"折数应为 25，实得 {len(splits)}"
    P_oof = np.zeros((n, 50))
    SIG = np.zeros(50)
    RHO = np.zeros(50)
    models: list[list] = []          # models[j][fi] = 拟合好的 pipeline
    for j, dname in enumerate(dims):
        u = U[:, j]
        pred = np.full((q1.N_REPEATS, n), np.nan)
        mj = []
        for fi, (tr, te) in enumerate(splits):
            pipe = Pipeline([("sc", StandardScaler()), ("sel", q1.SpearmanTopK(q1.K_TOP)),
                             ("m", RidgeCV(alphas=q1.ALPHAS))])
            pipe.fit(X[tr], u[tr])
            pred[fi // q1.N_SPLITS, te] = pipe.predict(X[te])
            mj.append(pipe)
        assert np.isfinite(pred).all(), f"{dname} 有样本未被预测"
        models.append(mj)
        P_oof[:, j] = pred.mean(axis=0)
        SIG[j] = float(np.sqrt(np.mean((P_oof[:, j] - u) ** 2)))
        RHO[j] = float(np.median([q1.spearman_fast(pred[r], u) for r in range(q1.N_REPEATS)]))
    SIG = np.maximum(SIG, 1e-9)

    z = np.load(OOF_NPZ)
    err_oof = max(float(np.max(np.abs(P_oof[:, j] - z[f"{dims[j]}|M1_k50"]))) for j in range(50))
    ck("A01", err_oof < 1e-9,
       f"同源锚定（接口）：用真实样本重跑 Q1 的 25 折，OOF 预测逐位复现 `M1M3_OOF.npz` 的 "
       f"`dim|M1_k50`（50 维 × {n}，最大绝对误差 **{err_oof:.2e}**）⇒ Φ 的输入域"
       f"（`chem_log_noNAN` 227 列）与 Q1 完全一致，不是 Z 也不是 det 空间")

    gt_all = np.stack([np.clip(np.rint((U[:, j] - U[:, j].min()) / kstar), 0, 6).astype(int)
                       for j in range(50)], axis=1)
    mode_gt = np.array([np.bincount(gt_all[:, j], minlength=7).argmax() for j in range(50)])
    ge3 = np.array([int((gt_all[:, j] >= 3).sum()) for j in range(50)])
    dev_mode = int(np.max(np.abs(mode_gt - dG["真值众数档"].to_numpy(int))))
    dev_ge3 = int(np.max(np.abs(ge3 - dG["档≥3样本数"].to_numpy(int))))
    ck("A02", dev_mode == 0 and dev_ge3 == 0 and abs(kstar - KSTAR_FROZEN) < 1e-10,
       f"同源锚定（档位反解）：k* = {kstar:.10f}（冻结值 1.0734833638）；反解出的 `真值众数档` "
       f"与 `档≥3样本数` 逐维复现 `逐维结论.csv`（最大偏差 {dev_mode} 档 / {dev_ge3} 条）⇒ "
       f"「0–6」的落地口径确认是线性反解而非四舍五入整数")

    dev_rho = float(np.max(np.abs(RHO - dG["rho_中位"].to_numpy(float))))
    ck("A03", dev_rho < 1e-6,
       f"同源锚定（逐维 ρ）：本脚本 50 维 `rho_中位` 与 `逐维结论.csv` 逐维一致（最大偏差 "
       f"{dev_rho:.2e}，该表保留 6 位小数）⇒ 不重算 bootstrap CI，分级直接继承 T1.6 冻结结论")
    log(f"    σ_j（OOF RMSE）中位 {np.median(SIG):.4f}｜ρ 中位 {np.median(RHO):.4f}")

    # ---------------- 重建 T3.4 的 C5 / C0 逐折光谱 ----------------
    log("\n[2] 复刻 T3.4 五折流程，重建 C5 迁移谱与 C0 源谱（每折各一套）…")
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

    def decode(z_, c: int):
        with T.no_grad():
            xh, mh = model.decode(T.tensor(z_, dtype=T.float32),
                                  T.full((len(z_),), int(c), dtype=T.long))
        det = xh.numpy().astype(float)
        mc = (T.sigmoid(mh[:, cidx]) > 0.5).numpy()
        det[:, cidx] = np.where(mc, 0.0, det[:, cidx])
        return det, mc

    def det_to_log(det, mc_c):
        """det(Z) 空间 → chem_log 域；mc_c 是 (n, nC) 的 C 组底值掩码。"""
        out = det * sd_[None, :] + mu_[None, :]
        out[:, cidx] = np.where(mc_c, m.FLOOR, out[:, cidx])
        return out

    # A10 用的 4 项阈值（与 T3.5 同口径）
    thr = q3h.load_thresholds()
    jdef = {c: feat.index(c) for c in q3h.DEFECTS}
    p90 = float(np.percentile(X[Am, jdef["X.E..2.nonenal"]], 90))
    thr["X.E..2.nonenal"]["thr"] = float(np.power(10.0, p90))
    dTB35 = pd.read_csv(TB35).set_index("折")

    skf = StratifiedKFold(n_splits=NFOLD, shuffle=True, random_state=SEED)
    C5_log: list[np.ndarray] = []
    C0_log: list[np.ndarray] = []
    n_src_fold: list[int] = []
    rows35 = []
    for k, (tr, va) in enumerate(skf.split(np.zeros(n), sidx), start=1):
        trA = tr[np.isin(style[tr], tierA)]
        ytr = (sidx[trA] == iT).astype(int)
        _clf, _m0, _s0, _ = f4.fit_disc(Zd[trA], ytr)

        sel_S = sidx[trA] == iS
        src_real = Zd[trA][sel_S]
        mask_real_src = M[trA][sel_S]
        base_g = m.GaussPointMass(cidx).fit(Z[tr], M[tr], sidx[tr], list(range(len(classes))))
        zbg, mbg, _sbg = base_g.sample([iS], m.N_GEN)
        gen_det = m.to_detection(zbg, mbg, cidx)
        gen_mask = full_mask(mbg)
        src = np.vstack([src_real, gen_det])
        mask_src = np.vstack([mask_real_src[:, cidx], mbg])

        Ztr = encode(Zd[trA], M[trA])
        W = f4.fit_destyle(Ztr, sidx[trA], len(classes))
        rT = Ztr[sidx[trA] == iT] - W[iT]
        z_src = np.vstack([encode(src_real, mask_real_src), encode(gen_det, gen_mask)])
        r_src = f4.destyle(z_src, np.full(len(z_src), iS), W)

        x3, _mc3 = decode(r_src, iT)
        sdT = within_sd(Zd[trA][sidx[trA] == iT], np.full(int((sidx[trA] == iT).sum()), iT))
        perm = np.random.permutation(len(x3))
        halves = (perm[: len(x3) // 2], perm[len(x3) // 2:])
        x5 = x3.copy()
        for fit_i, app_i in ((halves[0], halves[1]), (halves[1], halves[0])):
            kk = sdT / max(within_sd(x3[fit_i], np.zeros(len(fit_i), int)), 1e-12)
            x5[app_i] = f4.rescale_around_centroid(x3[app_i], kk, cidx)
        mc5 = x5[:, cidx] == 0.0

        L5 = det_to_log(x5, mc5)
        L0 = det_to_log(src, mask_src)
        C5_log.append(L5)
        C0_log.append(L0)
        n_src_fold.append(int(sel_S.sum()))

        # A10：与 T3.5 的 Track B 逐折表比对（结构精确 + 数值同量级）
        P5 = np.power(10.0, L5)
        n4 = np.zeros(len(P5))
        for c in q3h.DEFECTS:
            n4 += (P5[:, jdef[c]] > thr[c]["thr"]).astype(float)
        rows35.append(dict(折=k, n_C5=len(L5),
                           n_真实T=int((sidx[trA] == iT).sum()), n_defect4=float(n4.mean())))
        log(f"   折 {k}: C5 {len(L5)} 条（真实源 {int(sel_S.sum())} + 基线生成 {m.N_GEN}）"
            f"｜训练内真实 Tripel {int((sidx[trA] == iT).sum())} 条")

    d35 = pd.DataFrame(rows35).set_index("折")
    struct_ok = (list(d35["n_C5"].astype(int)) == list(dTB35["n_C5"].astype(int))
                 and list(d35["n_真实T"].astype(int)) == list(dTB35["n_真实T"].astype(int)))
    dev35 = (d35["n_defect4"] - dTB35["C5"]).abs()
    ck("A10", struct_ok and float(dev35.max()) < 0.15,
       f"C5 重建忠实性：逐折样本数与 `T3.5_TrackB_逐折.csv` 完全一致（{list(d35['n_C5'].astype(int))} vs "
       f"{list(dTB35['n_C5'].astype(int))}）；`n_defect4` 逐折最大偏差 **{dev35.max():.4f}**"
       f"（重建含 CVAE 采样与半数重抽，非逐位可复现；n≈209 时单次标准误约 0.062，"
       f"门限 0.15 ≈ 1.7 SE）⇒ 重建忠实，T3.5 的裁决不依赖这一点")

    # A04 生成谱域
    nfl = sum(int(np.isclose(L[:, cidx], m.FLOOR, atol=1e-6).sum()) for L in C5_log + C0_log)
    nz = sum(int((L[:, cidx] == 0.0).sum()) for L in C5_log + C0_log)
    tot = sum(L[:, cidx].size for L in C5_log + C0_log)
    ck("A04", nfl > 0.10 * tot and nz == 0,
       f"合成谱产物域：C 组 {tot} 格里等于 FLOOR({m.FLOOR}) 的有 {nfl} 格（{nfl / tot:.2%}）、"
       f"等于 0 的有 {nz} 格 ⇒ 在 chem_log 域（底值编码 FLOOR），不是 det 空间")

    # ---------------- Φ：合成侧的折模型集成 ----------------
    log("\n[3] 计算画像 Φ（合成侧 = 25 折模型集成）…")

    def phi_of(Mx: np.ndarray) -> np.ndarray:
        out = np.zeros((len(Mx), 50))
        for j in range(50):
            acc = np.zeros(len(Mx))
            for pipe in models[j]:
                acc += pipe.predict(Mx)
            out[:, j] = acc / len(models[j])
        return out

    stacked = np.vstack(C5_log + C0_log)
    PHI_st = phi_of(stacked)
    lens = [len(x) for x in C5_log]
    PHI_C5 = [PHI_st[sum(lens[:i]): sum(lens[:i + 1])] for i in range(NFOLD)]
    off = sum(lens)
    PHI_C0 = [PHI_st[off + sum(lens[:i]): off + sum(lens[:i + 1])] for i in range(NFOLD)]
    PHI_C0gen = [PHI_C0[k][n_src_fold[k]:] for k in range(NFOLD)]   # 只留 200 条基线生成

    S_rows = np.where(style == SRC_NAME)[0]
    T_rows = np.where(style == TGT_NAME)[0]
    PHI_S = P_oof[S_rows]          # 11 条真实 Pils/Lager（OOF）
    PHI_T = P_oof[T_rows]          # 28 条真实 Tripel（OOF）
    PhiT = PHI_T.mean(0)
    PhiS = PHI_S.mean(0)

    # ---------------- A07 功效门槛 P0 ----------------
    log("\n[4] 功效门槛 P0：Q1 在 J1 上能不能分开 Pils/Lager 与 Tripel？")
    D_obs = dvec(PhiS, PhiT, j1, SIG)
    pool = np.vstack([PHI_S, PHI_T])
    ns_, nt_ = len(PHI_S), len(PHI_T)
    rng = np.random.default_rng(SEED + 7)
    null = np.empty(B_PERM)
    for b in range(B_PERM):
        idx = rng.permutation(len(pool))
        null[b] = dvec(pool[idx[:ns_]].mean(0), pool[idx[ns_:]].mean(0), j1, SIG)
    q95 = float(np.percentile(null, 95))
    p_perm = float((null >= D_obs).mean())
    D_C0T = float(np.mean([dvec(PHI_C0[k].mean(0), PhiT, j1, SIG) for k in range(NFOLD)]))
    p0_ok = bool(D_obs > q95 and p_perm < 0.05)
    ck("A07", p0_ok,
       f"P0 功效：真实 Pils/Lager({ns_}) vs 真实 Tripel({nt_}) 在 J1 上的画像距离 "
       f"D_obs = **{D_obs:.4f}**（σ 单位）；置换零分布（{B_PERM} 次，11/28 随机重分）"
       f"中位 {np.median(null):.4f}、95 分位 **{q95:.4f}**、p = {p_perm:.4f}；"
       f"对照：C0 vs 真实T 的 D = {D_C0T:.4f} ⇒ "
       + ("Q1 在该对比上有分辨率，P1 可判" if p0_ok
          else "**Q1 在该对比上无分辨率 ⇒ P1 记「不可判定」，不得记 FAIL**"))

    # ---------------- A08 主判据 P1 ----------------
    log("\n[5] 主判据 P1：画像接近度比 R = D(C5,T) / D(C0,T)…")
    dc5 = np.array([dvec(PHI_C5[k].mean(0), PhiT, j1, SIG) for k in range(NFOLD)])
    dc0 = np.array([dvec(PHI_C0[k].mean(0), PhiT, j1, SIG) for k in range(NFOLD)])
    R = float((dc5 / dc0).mean())

    brng = np.random.default_rng(SEED + 11)
    rboot = np.empty(B_BOOT)
    nT = len(PHI_T)
    for b in range(B_BOOT):
        tsel = brng.integers(0, nT, nT)
        Pt = PHI_T[tsel].mean(0)
        kk = brng.integers(0, NFOLD, NFOLD)
        vals = np.empty(len(kk))
        for j, k in enumerate(kk):
            a5 = PHI_C5[k]
            a0 = PHI_C0[k]
            i5 = brng.integers(0, len(a5), len(a5))
            i0 = brng.integers(0, len(a0), len(a0))
            vals[j] = dvec(a5[i5].mean(0), Pt, j1, SIG) / dvec(a0[i0].mean(0), Pt, j1, SIG)
        rboot[b] = float(vals.mean())
    rlo, rhi = float(np.percentile(rboot, 2.5)), float(np.percentile(rboot, 97.5))
    p1_pass = bool(R <= 1.0 and rhi <= 1.0)
    p1_verdict = ("过" if p1_pass else "FAIL") if p0_ok else "不可判定"
    ck("A08", p1_pass,
       f"P1 主判据（J1 = {len(j1)} 维）：D(C5,真实T) = {dc5.mean():.4f}、"
       f"D(C0,真实T) = {dc0.mean():.4f} ⇒ **R = {R:.4f}**，bootstrap 95% CI "
       f"[{rlo:.4f}, {rhi:.4f}]（B = {B_BOOT}，两级：折为簇 + 折内重采样）；"
       f"判据「R ≤ 1 且 CI 上界 ≤ 1」⇒ **{p1_verdict}**"
       + ("" if p0_ok else "（P0 未过 ⇒ 按 §3.3.9(I) 第 1 条，该 FAIL 不得解读为生成器不达标）"))
    ck("A09", (rhi - rlo) > 1e-6,
       f"bootstrap CI 合理性：宽度 {rhi - rlo:.4f} > 0（宽度为 0 一定是 bug，不是完美）")

    # A11 阴性对照：统计量本身不能偏向 R<1
    R_src = float(dvec(PhiS, PhiT, j1, SIG) / dc0.mean())
    ck("A11", R_src > 0.8,
       f"阴性对照：把 C5 换成**真实 Pils/Lager 的画像**（同源、未迁移），R_src = {R_src:.4f}。"
       f"若统计量本身偏向 R < 1，这里会明显小于 1；实测 "
       + ("≥ 0.8 ⇒ 无向下偏置，R 反映的是谱的差异而不是定义域的偏置" if R_src > 0.8
          else "**< 0.8 ⇒ 统计量存在向下偏置，R 的判据力被质疑**"))

    # ---------------- P1b 绝对标定（n 匹配） ----------------
    log("\n[6] P1b 绝对标定：与「真实 Tripel 自身两个半数」同口径比较…")
    hrng = np.random.default_rng(SEED + 23)
    nh = nT // 2
    floor_list, gen_list = [], []
    for _rep in range(N_HALF):
        idx = hrng.permutation(nT)
        A = PHI_T[idx[:nh]].mean(0)
        B = PHI_T[idx[nh:]].mean(0)
        fl = dvec(A, B, j1, SIG)
        floor_list.append(fl)
        for k in range(NFOLD):
            a5 = PHI_C5[k]
            sub = hrng.integers(0, len(a5), nh)
            gen_list.append(dvec(a5[sub].mean(0), B, j1, SIG) / fl)
    d_floor = float(np.median(floor_list))
    R_abs = float(np.median(gen_list))
    ck("A12", bool(np.isfinite(R_abs)) and d_floor > 0,
       f"P1b 绝对标定（n 匹配）：把 C5 抽到 {nh} 条与真实 Tripel 的一个半数比，"
       f"分母是真实 T 两个半数之间的距离（中位 {d_floor:.4f}）⇒ **R_abs = {R_abs:.4f}**"
       f"（{N_HALF} 次 × {NFOLD} 折的中位）；R_abs ≈ 1 即「与真实自身两半之间一样近」，"
       f"**该基准偏宽松**（14 条均值的抽样噪声被算进分母）")

    # ---------------- J2 / J3 敏感性与 C0 只取生成的变体 ----------------
    dJ2_c5 = float(np.mean([dvec(PHI_C5[k].mean(0), PhiT, jall, SIG) for k in range(NFOLD)]))
    dJ2_c0 = float(np.mean([dvec(PHI_C0[k].mean(0), PhiT, jall, SIG) for k in range(NFOLD)]))
    dJ3_c5 = float(np.mean([dvec(PHI_C5[k].mean(0), PhiT, j3, SIG) for k in range(NFOLD)]))
    dJ3_c0 = float(np.mean([dvec(PHI_C0[k].mean(0), PhiT, j3, SIG) for k in range(NFOLD)]))
    R_J2, R_J3 = dJ2_c5 / dJ2_c0, dJ3_c5 / dJ3_c0
    dC0g = float(np.mean([dvec(PHI_C0gen[k].mean(0), PhiT, j1, SIG) for k in range(NFOLD)]))
    R_C0gen = float((dc5 / dC0g).mean())
    log(f"   敏感性：J2(50 维) R = {R_J2:.4f}｜J3({len(j3)} 维，只披露) R = {R_J3:.4f}"
        f"｜C0 只取 200 条生成 R = {R_C0gen:.4f}")

    # ---------------- 逐维画像表 ----------------
    log("\n[7] 逐维画像表与 13 风格画像保真度…")
    PhiC5 = np.mean([PHI_C5[k].mean(0) for k in range(NFOLD)], axis=0)
    PhiC0 = np.mean([PHI_C0[k].mean(0) for k in range(NFOLD)], axis=0)
    rows = []
    for j, dn in enumerate(dims):
        umin = float(U[:, j].min())

        def gd(v, umin=umin):
            return int(np.clip(np.rint((v - umin) / kstar), 0, 6))

        rows.append(dict(维=dn, 块=str(blk.get(dn, "")), 子集="J1" if j in set1 else "J3",
                         rho=round(float(RHO[j]), 6),
                         可预测性=str(dG.loc[dn, "可预测性"]),
                         真实T_u=round(float(PhiT[j]), 4), 真实T_档=gd(PhiT[j]),
                         C0_u=round(float(PhiC0[j]), 4), C0_档=gd(PhiC0[j]),
                         C5_u=round(float(PhiC5[j]), 4), C5_档=gd(PhiC5[j]),
                         sigma_j=round(float(SIG[j]), 4),
                         d档_C5=gd(PhiC5[j]) - gd(PhiT[j]),
                         d档_C0=gd(PhiC0[j]) - gd(PhiT[j])))
    dPro = pd.DataFrame(rows)
    mae5 = float(dPro["d档_C5"].abs().mean())
    mae0 = float(dPro["d档_C0"].abs().mean())
    j1mask = dPro["子集"] == "J1"
    mae5_J1 = float(dPro.loc[j1mask, "d档_C5"].abs().mean())
    mae0_J1 = float(dPro.loc[j1mask, "d档_C0"].abs().mean())
    big = dPro[(dPro["d档_C5"].abs() >= 2) & j1mask]
    log(f"   档位 MAE（50 维）：C5 {mae5:.4f} vs C0 {mae0:.4f}；"
        f"J1 内 C5 {mae5_J1:.4f} vs C0 {mae0_J1:.4f}；|Δ档|≥2 的 J1 维 {len(big)} 个")

    # 13 风格画像保真度（P1b 同口径）
    gen33 = pd.read_csv(GEN33, encoding="utf-8-sig")
    gcols = [c for c in gen33.columns if c not in ("beer", "style")]
    assert set(gcols) == set(Xdf.columns), "基线生成样本列与化学表不一致"
    PHI_gen33 = phi_of(gen33[list(Xdf.columns)].to_numpy(float))
    gstyle = gen33["style"].to_numpy().astype(str)
    rows2 = []
    for s in tierA:
        n_s = int((style == s).sum())
        n_hs = max(3, n_s // 2)
        pr = P_oof[style == s]
        g = PHI_gen33[gstyle == s]
        fl_s, gn_s = [], []
        for _rep in range(N_HALF):
            idx = hrng.permutation(n_s)
            A = pr[idx[:n_hs]].mean(0)
            B = pr[idx[n_hs:]].mean(0)
            fl = dvec(A, B, j1, SIG)
            fl_s.append(fl)
            sub = hrng.integers(0, len(g), n_hs)
            gn_s.append(dvec(g[sub].mean(0), B, j1, SIG) / fl)
        rows2.append(dict(风格=s, n_real=n_s,
                          D_gen=round(dvec(g.mean(0), pr.mean(0), j1, SIG), 4),
                          D_half=round(float(np.median(fl_s)), 4),
                          R_s=round(float(np.median(gn_s)), 4)))
    dPn = pd.DataFrame(rows2)
    log(f"   13 风格 R_s：中位 {dPn['R_s'].median():.4f}、范围 "
        f"{dPn['R_s'].min():.4f}~{dPn['R_s'].max():.4f}")

    # 最近风格（P3，描述性）
    means22 = {s: P_oof[style == s].mean(0) for s in classes if (style == s).sum() > 0}

    def nearest(v):
        return min(means22.items(), key=lambda kv: dvec(v, kv[1], j1, SIG))[0]

    nC5, nC0 = nearest(PhiC5), nearest(PhiC0)
    ck("A14", nC5 == TGT_NAME and nC0 == SRC_NAME,
       f"画像空间最近风格（描述性 P3）：Φ(C5) 的最近邻是 **{nC5}**（目标 = {TGT_NAME}），"
       f"Φ(C0) 的最近邻是 {nC0}（源 = {SRC_NAME}）")

    # ---------------- 产物 ----------------
    dPro.to_csv(OUTD / "T3.6_画像_逐维.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame([
        dict(判据="P0 功效", 量="D_obs", 值=round(D_obs, 6), 参照=round(q95, 6), 备注=f"p={p_perm:.4f}"),
        dict(判据="P1 主判据", 量="R", 值=round(R, 6), 参照=1.0, 备注=f"CI [{rlo:.4f},{rhi:.4f}] ⇒ {p1_verdict}"),
        dict(判据="P1b 绝对", 量="R_abs", 值=round(R_abs, 6), 参照=1.0, 备注=f"D_half={d_floor:.4f}"),
        dict(判据="P2 档位MAE", 量="C5", 值=round(mae5, 6), 参照=round(mae0, 6), 备注="参照列为 C0"),
        dict(判据="J2 敏感性", 量="R", 值=round(R_J2, 6), 参照=1.0, 备注="50 维"),
        dict(判据="J3 只披露", 量="R", 值=round(R_J3, 6), 参照=1.0, 备注="不确定维，不作判据"),
        dict(判据="C0 变体", 量="R", 值=round(R_C0gen, 6), 参照=1.0, 备注="C0 只取 200 条基线生成"),
    ]).to_csv(OUTD / "T3.6_距离与判据.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame([dict(置换序号=i + 1, D=round(float(v), 8)) for i, v in enumerate(null)]
                 ).to_csv(OUTD / "T3.6_功效置换.csv", index=False, encoding="utf-8-sig")
    dPn.to_csv(OUTD / "T3.6_13风格画像保真.csv", index=False, encoding="utf-8-sig")
    np.savez_compressed(OUTD / "T3.6_C5光谱.npz",
                        **{f"C5_折{k + 1}": C5_log[k].astype(np.float32) for k in range(NFOLD)},
                        **{f"C0_折{k + 1}": C0_log[k].astype(np.float32) for k in range(NFOLD)},
                        columns=np.array(list(Xdf.columns)))

    # ---------------- 图 ----------------
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
    plt.rcParams["axes.unicode_minus"] = False
    fig, ax = plt.subplots(1, 3, figsize=(15.6, 4.8))

    order = np.r_[j1, j3]
    xx = np.arange(50)
    du5 = np.abs(dPro["C5_u"].to_numpy() - dPro["真实T_u"].to_numpy())[order] / kstar
    du0 = np.abs(dPro["C0_u"].to_numpy() - dPro["真实T_u"].to_numpy())[order] / kstar
    rms5 = float(np.sqrt(np.mean(du5 ** 2)))
    rms0 = float(np.sqrt(np.mean(du0 ** 2)))
    ax[0].semilogy(xx, np.maximum(du0, 2e-4), "s--", ms=2.9, lw=0.9, color="#7f7f7f",
                   label=f"C0 源谱（RMS {rms0:.3f} 档）")
    ax[0].semilogy(xx, np.maximum(du5, 2e-4), "^--", ms=2.9, lw=1.0, color="#d62728",
                   label=f"C5 迁移谱（RMS {rms5:.3f} 档）")
    ax[0].axhline(1.0, color="k", lw=1.2, ls=":", label="差 1 档 = 分档分辨率")
    ax[0].axvline(len(j1) - 0.5, color="k", lw=0.9, ls=":")
    ax[0].text(len(j1) / 2, 300, f"J1 可预测 {len(j1)} 维（主判据）", ha="center", fontsize=8.5)
    ax[0].text(len(j1) + len(j3) / 2, 300, f"J3 不确定 {len(j3)} 维（只披露）",
               ha="center", fontsize=8.5)
    ax[0].set_ylim(1.5e-4, 1200)
    ax[0].set_xlim(-1, 50)
    ax[0].set_xlabel("50 个感官维（按 J1 / J3 分组）", fontsize=9)
    ax[0].set_ylabel("画像差 $|\\Phi_{C5}-\\Phi_T|$（单位：1 档）", fontsize=9)
    ax[0].set_title("(a) 逐维画像差：C5 比 C0 低一个量级、远在 1 档之下", fontsize=10)
    ax[0].legend(loc="lower left", fontsize=8)

    ax[1].hist(null, bins=40, color="#b0b0b0", edgecolor="white", lw=0.4,
               label="置换零分布（H0：两风格无差别）")
    ax[1].axvline(q95, color="#ff7f0e", lw=1.6, ls="--", label=f"零分布 95 分位 {q95:.3f}")
    ax[1].axvline(D_obs, color="#2ca02c", lw=2.0, label=f"实测 D(真实S, 真实T) {D_obs:.3f}")
    ax[1].axvline(D_C0T, color="#d62728", lw=2.0, ls="-.", label=f"D(C0, 真实T) {D_C0T:.3f}")
    ax[1].set_xlabel("J1 上的画像距离 D（σ 单位）", fontsize=9)
    ax[1].set_ylabel("频数", fontsize=9)
    ax[1].set_title(f"(b) 功效门槛 P0：p = {p_perm:.4f}", fontsize=10)
    ax[1].legend(loc="upper right", fontsize=7.5)

    ys = dPn["R_s"].to_numpy(float)
    xs3 = np.arange(len(dPn))
    ax[2].scatter(xs3, ys, s=34, color="#1f77b4", zorder=3, label="13 风格基线生成谱 $R_s$")
    iTp = list(dPn["风格"]).index(TGT_NAME)
    ax[2].scatter([iTp], [ys[iTp]], s=90, facecolors="none", edgecolors="#2ca02c", lw=1.8,
                  zorder=4, label=f"同一风格的基线谱（{TGT_NAME}）")
    ax[2].axhline(1.0, color="k", lw=1.0, ls=":", label="R = 1（与真实自身两半同距）")
    ax[2].axhline(float(np.median(ys)), color="#ff7f0e", lw=1.4, ls="--",
                  label=f"13 风格中位 {np.median(ys):.3f}")
    ax[2].axhline(R_abs, color="#d62728", lw=2.0, label=f"C5 → Tripel：$R_{{abs}}$ {R_abs:.3f}")
    ax[2].set_xticks(xs3)
    ax[2].set_xticklabels(dPn["风格"], rotation=45, ha="right", fontsize=7.5)
    ax[2].set_ylim(min(float(ys.min()), R_abs) - 0.05, 1.06)
    ax[2].set_ylabel("R（生成谱画像距离 / 真实半数基准）", fontsize=9)
    ax[2].set_title("(c) 绝对标定：C5 与 13 风格同口径并置", fontsize=10)
    ax[2].legend(loc="lower right", fontsize=7.2)

    fig.suptitle("T3.6 感官画像：迁移谱的画像是否更接近目标风格（附判据功效门槛）", fontsize=11.5)
    fig.subplots_adjust(wspace=0.30, bottom=0.21, top=0.86)
    fig.savefig(OUTD / "T3.6_图_感官画像.png", dpi=180)
    plt.close(fig)
    fsz = (OUTD / "T3.6_图_感官画像.png").stat().st_size
    ck("A15", fsz > 20000 and len(dPro) == 50 and len(dPn) == len(tierA),
       f"产物：图 {fsz / 1024:.1f} KB（> 20 KB）、逐维表 {len(dPro)} 行、风格表 {len(dPn)} 行；"
       f"AI 使用声明在脚本 docstring；未引入任何外部数据")

    # ---------------- 汇总 JSON ----------------
    summ = {
        "口径": "state/model_plan.md §3.3.9（2026-10-24 13:10 冻结）",
        "AI声明": "脚本由 AI 编码助手按冻结口径辅助编写；判据与解读由人工核验",
        "定种": SEED, "B_boot": B_BOOT, "B_perm": B_PERM, "N_half": N_HALF,
        "尺度": {"k_star": kstar, "u_min": float(U.min()), "u_max": float(U.max()),
                 "unique值数": int(len(uu)),
                 "说明": "4.csv 是连续实数、非整数 0–6；「→0–6」= clip(rint((u−u_min)/k*),0,6)"},
        "维度子集": {"J1_主判据": J1, "J1维数": len(j1), "J3_只披露": J3, "J3维数": len(j3)},
        "分级来源": {"文件": "证据/Q1/逐维结论.csv", "可预测": len(pred28), "不确定": len(unc22),
                     "不可预测": 0, "rho中位": round(float(np.median(RHO)), 6)},
        "P0功效": {"D_obs": round(D_obs, 6), "零分布95分位": round(q95, 6),
                   "零分布中位": round(float(np.median(null)), 6), "p": round(p_perm, 6),
                   "过": p0_ok, "D_C0_真实T": round(D_C0T, 6)},
        "P1主判据": {"R": round(R, 6), "CI下": round(rlo, 6), "CI上": round(rhi, 6),
                     "判据": "R<=1 且 CI上<=1", "过": p1_pass, "裁决": p1_verdict,
                     "D_C5_真实T": round(float(dc5.mean()), 6),
                     "D_C0_真实T": round(float(dc0.mean()), 6)},
        "P1b绝对标定": {"R_abs": round(R_abs, 6), "D_half": round(d_floor, 6), "n_half": nh,
                        "说明": "分母偏宽松（14 条均值的抽样噪声计入分母）"},
        "P2档位MAE": {"C5_50维": round(mae5, 6), "C0_50维": round(mae0, 6),
                      "C5_J1": round(mae5_J1, 6), "C0_J1": round(mae0_J1, 6),
                      "J1内档差≥2的维数": int(len(big))},
        "敏感性": {"J2_R": round(R_J2, 6), "J3_R": round(R_J3, 6), "C0只取生成_R": round(R_C0gen, 6),
                   "J3说明": "不确定维上 Q1 无分辨力，R_J3 不作判据，仅披露"},
        "P3最近风格": {"Φ_C5": nC5, "Φ_C0": nC0},
        "13风格R_s": {"中位": round(float(dPn["R_s"].median()), 6),
                      "最小": round(float(dPn["R_s"].min()), 6),
                      "最大": round(float(dPn["R_s"].max()), 6)},
        "断言": {"总数": len(CK), "通过": sum(1 for _, o, _ in CK if o),
                 "失败": [c for c, o, _ in CK if not o]},
        "运行环境": {"OMP_NUM_THREADS": os.environ.get("OMP_NUM_THREADS"),
                     "MKL_NUM_THREADS": os.environ.get("MKL_NUM_THREADS"),
                     "OPENBLAS_NUM_THREADS": os.environ.get("OPENBLAS_NUM_THREADS"),
                     "numpy": np.__version__, "torch": T.__version__,
                     "复现性说明": "线程数影响 CVAE 编解码末位 ⇒ 依赖 C5 谱的量有约 1% 抖动；"
                                   "纯真实数据的量逐位不变。默认线程下 bootstrap 段有 SIGSEGV 风险，"
                                   "故强制单线程"},
        "重跑一致性": {"C5重建n_defect4最大偏差": round(float(dev35.max()), 6),
                       "逐折n_C5": list(d35["n_C5"].astype(int))},
    }
    (OUTD / "T3.6_汇总.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1),
                                        encoding="utf-8")

    # ---------------- 收尾 ----------------
    fails = [c for c, o, _ in CK if not o]
    log("\n" + "=" * 78)
    log(f"断言 {len(CK) - len(fails)}/{len(CK)} 通过，失败项 {fails}")
    log(f"P0 功效 {'过' if p0_ok else '未过'}（p = {p_perm:.4f}）｜"
        f"P1 R = {R:.4f} CI [{rlo:.4f}, {rhi:.4f}] ⇒ {p1_verdict}")
    log(f"P1b R_abs = {R_abs:.4f}｜13 风格 R_s 中位 {dPn['R_s'].median():.4f}｜"
        f"档位 MAE C5 {mae5:.4f} / C0 {mae0:.4f}")
    log(f"耗时 {time.time() - t0:.1f}s")
    (OUTD / "T3.6_运行日志.txt").write_text("\n".join(LOG_LINES), encoding="utf-8")
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())
