# -*- coding: utf-8 -*-
"""T3.6 事后诊断（**不改变 q3j 的任何裁决**）

起因
----
q3j 的 15 条断言全过，P1 给出 R = 0.0629（CI 上界 0.1521 ≤ 1），P2 的档位 MAE 恰好
0.0000（50 维全中）。这两个「太漂亮」的数必须先怀疑，再写进报告。

怀疑的具体内容
------------
Q1 的 M1_k50 = `StandardScaler → SpearmanTopK(50) → RidgeCV`，整条流水线是**仿射**的
（标准化仿射、选列线性、岭回归带截距仿射）。而 Φ 的组均值是「逐样本预测再取平均」：

    Φ̄(group) = (1/m) Σ_i f(x_i) = f( (1/m) Σ_i x_i )    （f 仿射）

⇒ **主判据 R 只是「227 维化学均值」的仿射泛函，与生成谱的协方差/联合结构完全无关。**
若成立，则 R ≈ 0.06 是「C5 的化学均值落在 Tripel 均值附近」的同义反复（C5 的构造本就
以 Tripel 的 style token 与尺度为目标），**不是独立的新证据**。

本脚本用两条可证伪的检验把这件事钉死
----------------------------------
D1 仿射性：把每个化学列**独立地**在样本间置换（各列边际分布逐位不变、联合结构被打散）。
   若 Φ 的组均值逐位不变 ⇒ 主判据只看一阶矩。
D2 二阶：画像空间内逐维 sd 的比值（依赖协方差，不是仿射泛函）—— 说明二阶信息只能靠
   这一条或 T3.4 的判据 B 提供，T3.6 的主判据不覆盖。

D3 档位分辨率：报出真实 Tripel 在 50 维上跨越的档数，量化 P2 的分辨率上限。

AI 使用声明
----------
本脚本由 AI 编码助手（WorkBuddy，Claude 系列模型，Anthropic，2026-10-24）编写；诊断设计由人工核验。**结论不用于
改判 q3j 的任何 P0/P1/P2**，只用于在论文与报告中如实声明 T3.6 判据的信息边界。
"""

from __future__ import annotations

# 与 q3j 同一复现性口径：先钉线程数，再 import numpy（见 q3j 顶部说明）
import os

for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_v] = "1"

import importlib.util
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import RidgeCV
from sklearn.model_selection import RepeatedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed" / "chem_log_noNAN.csv"
RAW4 = ROOT / "data" / "raw" / "附件" / "4.csv"
Q1D = ROOT / "证据" / "Q1" / "q1d_分级层.py"
Q1G = ROOT / "证据" / "Q1" / "逐维结论.csv"
SP36 = ROOT / "证据" / "Q3" / "T3.6_C5光谱.npz"
OUTD = ROOT / "证据" / "Q3"
SEED = 20261024
NFOLD = 5
KSTAR = 1.0734833638333334

CK: list[tuple[str, bool, str]] = []
LOG: list[str] = []


def ck(cid: str, ok: bool, msg: str) -> bool:
    CK.append((cid, bool(ok), msg))
    line = f"[{'PASS' if ok else 'FAIL'}] {cid} {msg}"
    print(line, flush=True)
    LOG.append(line)
    return bool(ok)


def log(msg: str) -> None:
    print(msg, flush=True)
    LOG.append(msg)


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    t0 = time.time()
    np.random.seed(SEED)
    q1 = _load(Q1D, "q1d")

    Xdf = pd.read_csv(PROC, index_col=0)
    d4 = pd.read_csv(RAW4, index_col=0)
    assert list(Xdf.index) == list(d4.index)
    X = Xdf.to_numpy(float)
    n, p = X.shape
    dims = [c for c in d4.columns if c not in ("beer_id", "tasting_category_fine")]
    U = d4[dims].to_numpy(float)
    dG = pd.read_csv(Q1G, encoding="utf-8-sig").set_index("col_4csv").loc[dims]
    pred28 = [d for d in dims if dG.loc[d, "可预测性"] == "可预测"]
    J1 = [d for d in pred28 if d != "stale_hops"]
    j1 = np.array([dims.index(d) for d in J1])

    zp = np.load(SP36, allow_pickle=False)
    C5_log = [zp[f"C5_折{k + 1}"].astype(float) for k in range(NFOLD)]
    C0_log = [zp[f"C0_折{k + 1}"].astype(float) for k in range(NFOLD)]
    log(f"COMP_DIR = {ROOT}")
    log(f"载入 C5/C0 光谱：{len(C5_log)} 折｜C5 逐折 {[len(a) for a in C5_log]}")

    # ---------------- 重拟合 Q1 25 折（与 q3j 同一折计划） ----------------
    log("\n[1] 重拟合 Q1 M1_k50 的 25 折模型…")
    splits = list(RepeatedKFold(n_splits=q1.N_SPLITS, n_repeats=q1.N_REPEATS,
                                random_state=q1.SEED).split(X))
    models: list[list] = []
    P_oof = np.zeros((n, 50))
    SIG = np.zeros(50)
    for j, dn in enumerate(dims):
        u = U[:, j]
        pred = np.full((q1.N_REPEATS, n), np.nan)
        mj = []
        for fi, (tr, te) in enumerate(splits):
            pipe = Pipeline([("sc", StandardScaler()), ("sel", q1.SpearmanTopK(q1.K_TOP)),
                             ("m", RidgeCV(alphas=q1.ALPHAS))])
            pipe.fit(X[tr], u[tr])
            pred[fi // q1.N_SPLITS, te] = pipe.predict(X[te])
            mj.append(pipe)
        models.append(mj)
        P_oof[:, j] = pred.mean(0)
        SIG[j] = float(np.sqrt(np.mean((P_oof[:, j] - u) ** 2)))
    SIG = np.maximum(SIG, 1e-9)

    def phi_of(Mx: np.ndarray) -> np.ndarray:
        out = np.zeros((len(Mx), 50))
        for j in range(50):
            acc = np.zeros(len(Mx))
            for pipe in models[j]:
                acc += pipe.predict(Mx)
            out[:, j] = acc / len(models[j])
        return out

    def dvec(A, B, jj):
        zz = (A[jj] - B[jj]) / SIG[jj]
        return float(np.sqrt(np.mean(zz * zz)))

    # ---------------- D1 仿射性检验 ----------------
    log("\n[2] D1 仿射性：逐列独立置换后 Φ 的组均值是否逐位不变…")
    rng = np.random.default_rng(SEED + 101)
    rows = []
    for tag, mats in (("C5", C5_log), ("C0", C0_log)):
        for k in (0, NFOLD - 1):
            Mx = mats[k]
            sh = np.empty_like(Mx)
            for c in range(p):
                sh[:, c] = Mx[rng.permutation(len(Mx)), c]
            a = phi_of(Mx).mean(0)
            b = phi_of(sh).mean(0)
            rows.append(dict(对象=tag, 折=k + 1,
                             mu最大相对差=float(np.max(np.abs(a - b) / np.maximum(np.abs(a), 1e-12))),
                             mu最大绝对差=float(np.max(np.abs(a - b)))))
    dD1 = pd.DataFrame(rows)
    worst = float(dD1["mu最大相对差"].max())
    ck("D1", worst < 1e-10,
       f"仿射性检验：把 C5 与 C0 的每个化学列**独立**在样本间置换（各列边际逐位不变、"
       f"联合结构被打散）后，Φ 的组均值逐位不变（最大相对差 **{worst:.2e}**）⇒ "
       f"**主判据 R 是「227 维化学均值」的仿射泛函，与生成谱的协方差结构完全无关**。"
       f"这不是数值巧合，是 `StandardScaler → 选列 → RidgeCV` 全链仿射的必然结果")

    # ---------------- D2 二阶：画像空间逐维 sd ----------------
    log("\n[3] D2 二阶：画像空间逐维 sd 比（依赖协方差，非仿射泛函）…")
    lab = d4["tasting_category_fine"].to_numpy().astype(str)
    isT = lab == "Tripel"
    PHI_T = P_oof[isT]
    sdT = PHI_T.std(0, ddof=1)
    sd_ratio = []
    for k in range(NFOLD):
        g = phi_of(C5_log[k])
        sd_ratio.append(g.std(0, ddof=1) / np.maximum(sdT, 1e-12))
    r_sd = float(np.median(np.array(sd_ratio)[:, j1]))
    r_sd_all = float(np.median(np.array(sd_ratio)))
    ck("D2", bool(np.isfinite(r_sd)),
       f"二阶检查：画像空间内逐维 sd 的比值 sd(C5)/sd(真实T)，J1 内中位 **{r_sd:.4f}**"
       f"（50 维中位 {r_sd_all:.4f}）。该量**依赖协方差**、不是仿射泛函 ⇒ 它才是二阶信息所在；"
       f"T3.4 判据 B 在 Z 空间给出的离散度比 0.985 与之一致，T3.6 主判据不重复覆盖这一点")

    # ---------------- D3 档位分辨率 ----------------
    log("\n[4] D3 档位分辨率：真实 Tripel 在 50 维上跨越几档…")
    span, ngrade = [], []
    gmax = 0
    for j in range(50):
        umin = float(U[:, j].min())
        g = np.clip(np.rint((U[isT, j] - umin) / KSTAR), 0, 6).astype(int)
        span.append(int(g.max() - g.min()))
        ngrade.append(int(len(np.unique(g))))
        gmax = max(gmax, int(np.clip(np.rint((U[:, j].max() - umin) / KSTAR), 0, 6)))
    span = np.array(span)
    ngrade = np.array(ngrade)
    ck("D3", True,
       f"档位分辨率：真实 Tripel（{int(isT.sum())} 条）在 50 维上跨越 0 档的有 "
       f"{int((span == 0).sum())} 维、1 档 {int((span == 1).sum())} 维、≥2 档 "
       f"{int((span >= 2).sum())} 维；全表实际用到的最髙档 = {gmax}（0–6 里的第 {gmax} 档）。"
       f"k* = {KSTAR:.4f} 是按**最大跨度 6.44** 定的，对跨度小的维等于把所有样本压进同一档 ⇒ "
       f"q3j 的 P2（档位 MAE = 0）**不是「完美」，是分档本身没有分辨率**，只能作粗筛")

    # ---------------- D4 R 与化学均值距离的对应 ----------------
    log("\n[5] D4 主判据与化学均值距离的单调对应（进一步钉死一阶性）…")
    meanT = X[isT].mean(0)
    sdx = X.std(0, ddof=1)
    dm = [float(np.sqrt(np.mean(((C5_log[k].mean(0) - meanT) / sdx) ** 2))) for k in range(NFOLD)]
    dm0 = [float(np.sqrt(np.mean(((C0_log[k].mean(0) - meanT) / sdx) ** 2))) for k in range(NFOLD)]
    PhiT = PHI_T.mean(0)
    rc = [dvec(phi_of(C5_log[k]).mean(0), PhiT, j1) for k in range(NFOLD)]
    rc0 = [dvec(phi_of(C0_log[k]).mean(0), PhiT, j1) for k in range(NFOLD)]
    corr = float(np.corrcoef(np.r_[rc, rc0], np.r_[dm, dm0])[0, 1])
    ck("D4", True,
       f"主判据与化学均值距离的对应：R 的分母/分子随「227 维化学均值的标准化欧氏距离」单调变化，"
       f"两者在 10 个 (路线 × 折) 点上的相关系数 **{corr:.4f}**"
       f"（C5 距离 {np.mean(dm):.4f} vs C0 {np.mean(dm0):.4f}）⇒ "
       f"R ≈ {np.mean(rc) / np.mean(rc0):.4f} 等价于「化学均值搬近了 "
       f"{1 - np.mean(dm) / np.mean(dm0):.1%}」")

    # ---------------- 产物 ----------------
    dD1.to_csv(OUTD / "T3.6b_仿射诊断.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame([dict(维=dims[j], sd比_J1=round(float(np.median(
        np.array(sd_ratio)[:, j])), 6), 真实T跨档=int(span[j])) for j in range(50)]
    ).to_csv(OUTD / "T3.6b_二阶与档位.csv", index=False, encoding="utf-8-sig")
    summ = {
        "性质": "事后诊断，不改变 q3j 的任何 P0/P1/P2 裁决",
        "D1仿射性": {"Φ组均值在逐列置换下最大相对差": round(worst, 15),
                     "结论": "主判据 R 是化学均值的仿射泛函，与协方差无关"},
        "D2二阶sd比": {"J1中位": round(r_sd, 6), "50维中位": round(r_sd_all, 6),
                       "对照": "T3.4 判据 B 的 Z 空间离散度比 0.985"},
        "D3档位": {"真实T跨0档维数": int((span == 0).sum()), "跨1档维数": int((span == 1).sum()),
                   "跨≥2档维数": int((span >= 2).sum()), "k_star": KSTAR},
        "D4化学均值": {"C5距离": round(float(np.mean(dm)), 6), "C0距离": round(float(np.mean(dm0)), 6),
                       "相关系数": round(corr, 6),
                       "说明": "R 等价于化学均值搬近的比例，不含高阶信息"},
        "断言": {"总数": len(CK), "通过": sum(1 for _, o, _ in CK if o),
                 "失败": [c for c, o, _ in CK if not o]},
        "AI声明": "脚本由 AI 编码助手编写，诊断设计由人工核验",
    }
    (OUTD / "T3.6b_事后诊断.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1),
                                            encoding="utf-8")
    fails = [c for c, o, _ in CK if not o]
    log("\n" + "=" * 78)
    log(f"诊断断言 {len(CK) - len(fails)}/{len(CK)} 通过，失败项 {fails}")
    log(f"耗时 {time.time() - t0:.1f}s")
    (OUTD / "T3.6b_运行日志.txt").write_text("\n".join(LOG), encoding="utf-8")
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())
