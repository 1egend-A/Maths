# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（DeepSeek-V4-Flash，深度求索（DeepSeek），2026-10-23）辅助生成；口径、判据与数值结论由参赛队复核。
"""T1.3 潜变量与树模型 + 按来源分组 lasso（M2 / M4 / M5）

任务定义（state/model_plan.md v1.3 §3.1）
----------------------------------------
输入：同 T1.2（`chem_log_noNAN.csv` 250×227、`4.csv` 50 维）
产出：`证据/Q1/M2M4M5_逐维指标.csv`、`M2M4M5_汇总.json`
      并**合并 T1.2 的 6 个配置**，给出 Q1 的最终选型：`Q1_全配置对比.csv`

配置
----
- **M2 PLS**：`n_comp ∈ {2,5,10,20}`。PLS 直接建模 X 与 y 的协方差结构，
  在 p>n 且强共线时理论上优于 Ridge。
- **M4a RF**（随机森林 300 棵，`max_features=0.3`，`min_samples_leaf=3`）
- **M4b XGB**（XGBoost，`max_depth=3`、300 棵、`colsample_bytree=0.3`）
  ※ 计划写的是 LightGBM，本机未装（`lightgbm` 缺失），改用 XGBoost；
    两者同为梯度提升树，结论含义不变，论文里须写明替换与原因。
- **M5 分组 lasso**：按附件8 `origin_paper` 的 7 个来源分组（Yeast 78 / Hops 77 /
  Spices 23 / Malt 21 / Others 21 / Wild flora 6 / Internal standard 1），
  惩罚项用组范数 Σ_g √|g|·||β_g||₂。

自实现分组 lasso 的必要性
------------------------
本机无 `group_lasso` 包。用 FISTA + 组软阈值自实现，并做**归约自检**：
把每组拆成单元素组时，分组 lasso 必须退化为普通 lasso。这条自检不过就不允许采信 M5。

★ 自检判据的演化（第一版判错了，留证）
------------------------------------
v1 判据「与 sklearn `Lasso` 的预测相关系数 > 0.999」，实测 **0.9957**，一度误判「实现有偏差」。
四格消融定位到真正错因（两因素**必须同时存在**才致错）：

| 格 | 基 | 基准截距 | 结果 |
| --- | --- | --- | --- |
| A | 标准化 | 无 | Δobj = 0、系数最大差 1e-8、非零 70=70 ⇒ 精确 |
| B | 原始 | 无 | Δobj = 1e-9、非零一致 ⇒ 精确（**基不是问题**） |
| C | 原始 | **有** | obj 1.2785 vs 0.1150、predcorr **0.9957** ⇒ 复现第一版错判 |
| D | 改坏 prox 阈值 | — | 判据判红 ⇒ 判据有效 |

机理：`sklearn.linear_model.Lasso` 默认 `fit_intercept=True`，而 `GroupLasso` 无截距。
标准化后 X 各列均值为 0、与常向量正交 ⇒ 截距只给目标函数加常数 ȳ²/2，两问题同解（A 格）；
原始 X 的列与常向量**不**正交 ⇒ 带截距与不带截距是两个不同的问题（C 格）。
v2 判据改成 **目标函数值 + KKT 违背度**，且基准必须**与被检对象同型**（同基、同截距口径）。

附带教训：**「基准」本身也是被测对象**——只测实现、不测基准，等于拿错尺子量东西。
本轮还差一点把「sklearn 没收敛」写进结论（它其实收敛得很好），是 B 格把它否掉的。
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb
from joblib import Parallel, delayed
from scipy.stats import rankdata
from sklearn.base import BaseEstimator, RegressorMixin, TransformerMixin
from sklearn.cross_decomposition import PLSRegression
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Lasso
from sklearn.model_selection import RepeatedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

N_SPLITS, N_REPEATS, SEED = 5, 5, 42
N_JOBS = 6


def _find_comp_dir() -> Path:
    here = Path(__file__).resolve()
    for up in [here, *here.parents]:
        if (up / "data" / "raw" / "附件").is_dir():
            return up
    raise SystemExit("找不到比赛目录")


COMP = _find_comp_dir()
RAW = COMP / "data" / "raw" / "附件"
Q1 = COMP / "证据" / "Q1"
OUT_CSV = Q1 / "M2M4M5_逐维指标.csv"
OUT_JSON = Q1 / "M2M4M5_汇总.json"
OUT_CMP = Q1 / "Q1_全配置对比.csv"


def spearman_fast(x, y):
    rx, ry = rankdata(x), rankdata(y)
    rx, ry = rx - rx.mean(), ry - ry.mean()
    d = np.sqrt((rx * rx).sum() * (ry * ry).sum())
    return float((rx * ry).sum() / d) if d > 0 else 0.0


# ---------------------------------------------------------------- 分组 lasso
class GroupLasso(BaseEstimator, RegressorMixin):
    """min 1/(2n)·||y−Xb||² + λ·Σ_g √|g|·||b_g||₂，FISTA 求解。

    `groups` 传长度 = n_features 的整数标签数组；同标签为一组。
    `lam` 若为 None，用内层 3 折 CV 在 λ 路径上选。
    """

    def __init__(self, groups=None, lam=None, n_lambda=8, cv=3, max_iter=1200, tol=1e-7):
        self.groups = groups
        self.lam = lam
        self.n_lambda = n_lambda
        self.cv = cv
        self.max_iter = max_iter
        self.tol = tol

    # ---------------- 内部
    @staticmethod
    def _group_index(groups):
        uniq = np.unique(groups)
        return [(g, np.where(groups == g)[0]) for g in uniq]

    def _prox(self, v, lam, gidx):
        out = v.copy()
        for g, idx in gidx:
            w = np.sqrt(len(idx))
            nrm = np.linalg.norm(v[idx])
            if nrm <= lam * w:
                out[idx] = 0.0
            else:
                out[idx] = (1.0 - lam * w / nrm) * v[idx]
        return out

    def _prox_threshold(self, step: float, lam: float) -> float:
        """prox 的阈值。**步长必须进阈值**：prox_{s·λ}(v)_g = (1 − s·λ·w/‖v_g‖)₊ v_g。

        单元素组时 w=√1=1，退化为 prox_{s·λ}(v)_j = sign(v_j)(|v_j| − s·λ)₊，
        正是 lasso 的软阈值 ⇒ 与 sklearn `Lasso` 同型。
        抽成方法是为了让阴性对照能把它改坏（见 `_BrokenGroupLasso`），
        而不是把不变量埋在调用点里。
        """
        return step * lam

    def _fista(self, X, y, lam, b0=None, gidx=None, groups=None):
        n, p = X.shape
        gidx = gidx if gidx is not None else self._group_index(groups)
        L = np.linalg.norm(X, 2) ** 2 / n          # Lipschitz 常数
        step = 1.0 / L
        thr = self._prox_threshold(step, lam)
        b = np.zeros(p) if b0 is None else b0.copy()
        z = b.copy()
        t = 1.0
        for _ in range(self.max_iter):
            grad = -(X.T @ (y - X @ z)) / n
            b_new = self._prox(z - step * grad, thr, gidx)
            t_new = (1 + np.sqrt(1 + 4 * t * t)) / 2
            z = b_new + ((t - 1) / t_new) * (b_new - b)
            if np.linalg.norm(b_new - b) <= self.tol * max(1.0, np.linalg.norm(b)):
                b = b_new
                break
            b, t = b_new, t_new
        return b

    def _lam_max(self, X, y, gidx, n):
        return max(np.linalg.norm(X[:, idx].T @ y) / (n * np.sqrt(len(idx))) for _, idx in gidx)

    # ---------------- 对外
    def fit(self, X, y):
        X = np.asarray(X, float)
        y = np.asarray(y, float)
        groups = np.asarray(self.groups)
        n = len(y)
        gidx = self._group_index(groups)
        lmax = self._lam_max(X, y, gidx, n)
        self.lam_max_ = float(lmax)   # 落盘用：λ*/λmax 是无量纲正则强度，判断"有没有在正则"
        # 3 个数量级：只给 2.2 个数量级时内层 CV 选到 λ 仍留 204/227 个非零，
        # 等于把「组稀疏」这个假设排除在搜索空间之外——那样 M5 就只是又一个 ridge。
        path = lmax * np.logspace(0, -3, self.n_lambda)

        if self.lam is not None:
            self.coef_ = self._fista(X, y, self.lam, gidx=gidx, groups=groups)
            self.intercept_ = 0.0
            self.lam_ = self.lam
            return self

        # 内层 CV 选 λ（对 λ 路径按下行热启动）
        kf = _kfold(n, self.cv, SEED)
        err = np.zeros(len(path))
        for tr, va in kf:
            b_prev = np.zeros(X.shape[1])
            for li, lam in enumerate(path):
                b_prev = self._fista(X[tr], y[tr], lam, b0=b_prev, gidx=gidx, groups=groups)
                err[li] += ((y[va] - X[va] @ b_prev) ** 2).sum()
        best = int(np.argmin(err))
        self.lam_ = float(path[best])
        self.coef_ = self._fista(X, y, self.lam_, gidx=gidx, groups=groups)
        self.intercept_ = 0.0
        return self

    def predict(self, X):
        return np.asarray(X, float) @ self.coef_


def _kfold(n, k, seed):
    rs = np.random.RandomState(seed)
    idx = rs.permutation(n)
    out = []
    for i in range(k):
        va = idx[i::k]
        tr = np.setdiff1d(idx, va)
        out.append((tr, va))
    return out


# ---------------------------------------------------------------- 配置
CONFIGS = ["M2_PLS2", "M2_PLS5", "M2_PLS10", "M2_PLS20", "M4a_RF", "M4b_XGB", "M5_GroupLasso"]


def build(name: str, groups: np.ndarray):
    if name.startswith("M2_PLS"):
        k = int(name.replace("M2_PLS", ""))
        return Pipeline([("sc", StandardScaler()), ("m", PLSRegression(n_components=k, scale=False))])
    if name == "M4a_RF":
        return RandomForestRegressor(n_estimators=300, min_samples_leaf=3, max_features=0.3,
                                     n_jobs=1, random_state=SEED)
    if name == "M4b_XGB":
        return xgb.XGBRegressor(n_estimators=300, max_depth=3, learning_rate=0.05,
                                subsample=0.8, colsample_bytree=0.3, reg_lambda=1.0,
                                n_jobs=1, tree_method="hist", random_state=SEED, verbosity=0)
    if name == "M5_GroupLasso":
        return Pipeline([("sc", StandardScaler()), ("m", GroupLasso(groups=groups))])
    raise ValueError(name)


def eval_dim(j: int, dim: str, X: np.ndarray, y: np.ndarray, splits: list, groups: np.ndarray) -> dict:
    n = len(y)
    out = {c: np.full((N_REPEATS, n), np.nan) for c in CONFIGS}
    for fi, (tr, te) in enumerate(splits):
        r = fi // N_SPLITS
        for c in CONFIGS:
            mdl = build(c, groups)
            mdl.fit(X[tr], y[tr])
            out[c][r, te] = np.asarray(mdl.predict(X[te])).ravel()
    return {"dim": dim, "data": out}


# ---------------------------------------------------------------- 自检
class _BrokenGroupLasso(GroupLasso):
    """阴性对照专用：故意把 prox 阈值写成 λ（漏乘 step）——就是本轮修掉的那个真 bug。

    存在的意义：证明下面的 KKT / 目标函数判据**能判红**。只会绿的自检等于没有自检。
    """

    def _prox_threshold(self, step, lam):
        return lam          # ← 错：阈值被放大 1/step 倍


def _objective(X, y, b, lam):
    return float(((y - X @ b) ** 2).sum() / (2 * len(y)) + lam * np.abs(b).sum())


def _kkt_violation(X, y, b, lam):
    """KKT 违背度（单元素组口径）。

    最优性条件：g = Xᵀ(y−Xb)/n 满足
      · 非零位 |g_j| = λ（等号，软阈值的固定点）
      · 零位   |g_j| ≤ λ（否则该系数该被激活）
    返回 (非零位最大偏离, 零位最大 |g|)。**两个都必须小**——只查其一都留假绿口：
    全零解会让非零位检查「空即通过」，过惩罚解会让零位检查通过而非零位全灭。
    """
    g = X.T @ (y - X @ b) / len(y)
    nz = np.abs(b) > 1e-8
    v_nz = float(np.abs(np.abs(g[nz]) - lam).max()) if nz.any() else float("nan")
    v_z = float(np.abs(g[~nz]).max()) if (~nz).any() else 0.0
    return v_nz, v_z


def _reduction_metrics(X, y, lam, base: str, ref_fit_intercept: bool):
    """在指定基、指定基准口径下跑「分组 lasso（单元素组）」与 sklearn `Lasso`。

    base : "std"（StandardScaler 后，真实 Pipeline 口径）/ "raw"（原始未标准化）
    ref_fit_intercept : 基准是否带截距。**必须与被检对象同型**——`GroupLasso` 无截距，
        所以只有 `False` 才能当判据；`True` 那一格是专门用来复现第一版错判的。
    """
    Xs = StandardScaler().fit_transform(X) if base == "std" else np.asarray(X, float)
    single = np.arange(Xs.shape[1])
    gl = GroupLasso(groups=single, lam=lam, max_iter=20000, tol=1e-10).fit(Xs, y)
    la = Lasso(alpha=lam, fit_intercept=ref_fit_intercept, max_iter=500000, tol=1e-12).fit(Xs, y)
    b_ref = np.asarray(la.coef_, float).ravel()
    c_ref = float(la.intercept_) if ref_fit_intercept else 0.0
    o_gl = _objective(Xs, y, gl.coef_, lam)
    vn_gl, vz_gl = _kkt_violation(Xs, y, gl.coef_, lam)
    vn_la, vz_la = _kkt_violation(Xs, y, b_ref, lam)
    return {
        "基": base, "基准带截距": bool(ref_fit_intercept),
        # 目标函数一律按「GL 的问题（无截距）」口径算，才是同型可比；同时给出基准含截距时的实际残差
        "obj_GL": o_gl,
        "obj_sklearn_无截距口径": _objective(Xs, y, b_ref, lam),
        "obj_sklearn_含自身截距": float(((y - Xs @ b_ref - c_ref) ** 2).sum() / (2 * len(y))
                                    + lam * np.abs(b_ref).sum()),
        "Δobj_同型口径": o_gl - _objective(Xs, y, b_ref, lam),
        "截距": c_ref,
        "KKT非零位偏离_GL": vn_gl, "KKT零位最大_GL": vz_gl,
        "KKT非零位偏离_sklearn": vn_la, "KKT零位最大_sklearn": vz_la,
        "非零个数_GL": int((np.abs(gl.coef_) > 1e-8).sum()),
        "非零个数_sklearn": int((np.abs(b_ref) > 1e-8).sum()),
        "系数最大绝对差": float(np.abs(gl.coef_ - b_ref).max()),
        "预测相关系数": float(np.corrcoef(Xs @ gl.coef_, Xs @ b_ref)[0, 1]),
    }


def selftest_group_lasso(X, y, lam=0.02):
    """归约自检：单元素组 ⇒ 分组 lasso 必须退化为 lasso。

    四格消融，每格只隔离一个因素（见模块 docstring 的演化说明）：
      A 同口径_标准化基  ← **唯一判据**
      B 同口径_原始基    ← 证明「用不用标准化」不影响归约，只是数值条件
      C 异型_原始基_带截距 ← 复现第一版的 0.9957，定位错因（不参与判定）
      D 阴性对照_坏实现   ← 证明判据能判红

    判据（只看 A）：
      ① GL 目标不劣于同型基准（Δobj ≤ 1e-9）
      ② GL 的 KKT 成立（非零位偏离 < 1e-4、零位最大 |g| ≤ λ）
      ③ 坏实现必须被判红
    """
    A = _reduction_metrics(X, y, lam, "std", False)
    B = _reduction_metrics(X, y, lam, "raw", False)
    C = _reduction_metrics(X, y, lam, "raw", True)
    D = _reduction_metrics_broken(X, y, lam)

    ok_obj = A["Δobj_同型口径"] <= 1e-9
    ok_kkt = (A["KKT非零位偏离_GL"] < 1e-4) and (A["KKT零位最大_GL"] <= lam * (1 + 1e-3))
    caught = (D["Δobj"] > 1e-9) or (D["KKT零位最大"] > lam * (1 + 1e-3))
    return {
        "A_同口径_标准化基": A,
        "B_同口径_原始基": B,
        "C_异型_原始基_带截距": C,
        "D_阴性对照_坏实现": D,
        "①目标不劣": bool(ok_obj), "②KKT成立": bool(ok_kkt), "③坏实现被判红": bool(caught),
        "通过": bool(ok_obj and ok_kkt and caught),
        "错因定位": "第一版 0.9957 = 基准带截距(fit_intercept=True) × 原始未标准化基；"
                    "两因素同时存在才致错，任一单独存在都不致错（A、B 两格均精确一致，C 格复现错判）",
    }


def _reduction_metrics_broken(X, y, lam):
    """阴性对照：用漏乘 step 的阈值的实现，看判据能否判红。"""
    Xs = StandardScaler().fit_transform(X)
    single = np.arange(Xs.shape[1])
    bad = _BrokenGroupLasso(groups=single, lam=lam, max_iter=20000, tol=1e-10).fit(Xs, y)
    vn, vz = _kkt_violation(Xs, y, bad.coef_, lam)
    la = Lasso(alpha=lam, fit_intercept=False, max_iter=500000, tol=1e-12).fit(Xs, y)
    return {"obj_坏实现": _objective(Xs, y, bad.coef_, lam), "obj_sklearn": _objective(Xs, y, la.coef_, lam),
            "Δobj": _objective(Xs, y, bad.coef_, lam) - _objective(Xs, y, la.coef_, lam),
            "KKT非零位偏离": vn, "KKT零位最大": vz,
            "非零个数": int((np.abs(bad.coef_) > 1e-8).sum())}


def main() -> int:
    t0 = time.time()
    print(f"COMP_DIR = {COMP}", flush=True)

    Xdf = pd.read_csv(COMP / "data" / "processed" / "chem_log_noNAN.csv", index_col=0)
    d4 = pd.read_csv(RAW / "4.csv", index_col=0)
    assert list(Xdf.index) == list(d4.index)
    dims = [c for c in d4.columns if c not in ("beer_id", "tasting_category_fine")]
    X = Xdf.to_numpy(float)
    feats = list(Xdf.columns)

    th = pd.read_excel(RAW / "8.xlsx", sheet_name="Sensory thresholds")
    omap = th.set_index("field_name_R")["origin_paper"].to_dict()
    missing = [c for c in feats if c not in omap or pd.isna(omap[c])]
    assert not missing, f"有特征缺 origin_paper：{missing[:5]}"
    origin = np.array([omap[c] for c in feats], dtype=object)
    glabels, uniq = pd.factorize(origin)
    vc = pd.Series(origin).value_counts().to_dict()
    print(f"X {X.shape} | origin 7 组：{vc}", flush=True)

    rkf = RepeatedKFold(n_splits=N_SPLITS, n_repeats=N_REPEATS, random_state=SEED)
    splits = list(rkf.split(X))

    # ---- 自检（先跑，不过就不采信 M5）
    print("\n[0/4] 分组 lasso 归约自检（单元素组 ⇒ 必须退化为 lasso）…", flush=True)
    st = selftest_group_lasso(X, d4[dims[0]].to_numpy(float))
    for tag in ("A_同口径_标准化基", "B_同口径_原始基", "C_异型_原始基_带截距"):
        g = st[tag]
        print(f"    {tag:<22} 截距={g['截距']:+.4f}  Δobj={g['Δobj_同型口径']:+.3e}  "
              f"非零 {g['非零个数_GL']}v{g['非零个数_sklearn']}  系数差={g['系数最大绝对差']:.2e}  "
              f"predcorr={g['预测相关系数']:.8f}", flush=True)
    d = st["D_阴性对照_坏实现"]
    print(f"    D_阴性对照_坏实现      Δobj={d['Δobj']:+.3e}  KKT零位最大={d['KKT零位最大']:.3e}  "
          f"非零={d['非零个数']}（应被判红）", flush=True)
    print(f"    A 格 KKT：非零位偏离 {st['A_同口径_标准化基']['KKT非零位偏离_GL']:.3e}、"
          f"零位最大 {st['A_同口径_标准化基']['KKT零位最大_GL']:.6f} (须 ≤ λ=0.02)", flush=True)
    assert st["①目标不劣"], f"归约自检失败（目标劣于同型基准）：Δobj={st['A_同口径_标准化基']['Δobj_同型口径']:+.3e}"
    assert st["②KKT成立"], (f"归约自检失败（KKT 不成立）：非零位 "
                          f"{st['A_同口径_标准化基']['KKT非零位偏离_GL']:.3e}、"
                          f"零位 {st['A_同口径_标准化基']['KKT零位最大_GL']:.3e}")
    assert st["③坏实现被判红"], "阴性对照未判红 ⇒ 自检判据无效（只会绿）"
    print("    ✓ ①目标不劣 ②KKT成立 ③坏实现被判红", flush=True)
    print(f"    错因定位：{st['错因定位']}", flush=True)
    (Q1 / "分组lasso归约自检.json").write_text(
        json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")
    (Q1 / "分组lasso归约自检.json").write_text(
        json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n[1/4] 跑 {len(CONFIGS)} 配置 × 50 维 × 25 折（n_jobs={N_JOBS}）…", flush=True)
    res = Parallel(n_jobs=N_JOBS, verbose=5)(
        delayed(eval_dim)(j, dims[j], X, d4[dims[j]].to_numpy(float), splits, glabels)
        for j in range(len(dims))
    )
    print(f"    完成 {time.time()-t0:.1f}s", flush=True)

    for r in res:
        for c in CONFIGS:
            P = r["data"][c]
            assert P.shape == (N_REPEATS, 250) and np.isfinite(P).all(), f"{r['dim']}/{c} 预测异常"
    print("[2/4] 断言：25 折预测齐备、无 NaN  ✓")

    # ---- 汇总
    rows = []
    for r in res:
        dim = r["dim"]
        y = d4[dim].to_numpy(float)
        for c in CONFIGS:
            P = r["data"][c]
            rhos = [spearman_fast(P[k], y) for k in range(N_REPEATS)]
            maes = [float(np.abs(y - P[k]).mean()) for k in range(N_REPEATS)]
            rows.append({
                "col_4csv": dim, "配置": c,
                "rho_中位": round(float(np.median(rhos)), 6),
                "rho_Q25": round(float(np.percentile(rhos, 25)), 6),
                "rho_Q75": round(float(np.percentile(rhos, 75)), 6),
                "mae_u": round(float(np.median(maes)), 6),
            })
    t = pd.DataFrame(rows)
    assert len(t) == 50 * len(CONFIGS)

    by_model = {}
    for c in CONFIGS:
        s = t[t["配置"] == c]["rho_中位"]
        by_model[c] = {"rho_中位": round(float(s.median()), 6),
                       "rho_Q25": round(float(s.quantile(.25)), 6),
                       "rho_Q75": round(float(s.quantile(.75)), 6),
                       "维数_rho>0.2": int((s > 0.2).sum()),
                       "维数_rho<=0": int((s <= 0).sum())}
    print("[3/4] 逐维指标表完成")

    # ---- 阴性对照：置换零模型（用最便宜的 PLS10）
    print("[对照] 置换零模型（PLS10，5 维 × 1 次重复）…", flush=True)
    rng = np.random.RandomState(0)
    pr = []
    for j in rng.choice(len(dims), size=5, replace=False):
        y = d4[dims[j]].to_numpy(float)
        yp = rng.permutation(y)
        pred = np.full(250, np.nan)
        for tr, te in splits[:N_SPLITS]:
            mdl = build("M2_PLS10", glabels)
            mdl.fit(X[tr], yp[tr])
            pred[te] = np.asarray(mdl.predict(X[te])).ravel()
        pr.append(spearman_fast(pred, yp))
    perm_max = float(np.max(np.abs(pr)))
    assert perm_max < 0.25, f"置换后 ρ 绝对值应接近 0，实得 {perm_max:.4f}"
    print(f"    置换后 ρ 绝对值最大 {perm_max:.4f} < 0.25  ✓")

    # ---- 合并 T1.2 的 6 个配置，给最终选型
    t12 = pd.read_csv(Q1 / "M1M3_逐维指标.csv", encoding="utf-8")
    comb = pd.concat([t12[["col_4csv", "配置", "rho_中位", "rho_Q25", "rho_Q75", "mae_u"]],
                      t[["col_4csv", "配置", "rho_中位", "rho_Q25", "rho_Q75", "mae_u"]]],
                     ignore_index=True)
    all_by = (comb.groupby("配置")["rho_中位"]
              .agg(中位="median", 均值="mean", Q25=lambda s: s.quantile(.25),
                   Q75=lambda s: s.quantile(.75), 最小="min", 最大="max")
              .round(6).sort_values("中位", ascending=False))
    comb.to_csv(OUT_CMP, index=False, encoding="utf-8")
    assert len(all_by) == 6 + len(CONFIGS), f"合并后应有 13 个配置，实得 {len(all_by)}"
    best = all_by.index[0]
    print(f"[4/4] 全 {len(all_by)} 配置排名（按 50 维 ρ 中位）：前 3 = {list(all_by.index[:3])}")

    summary = {
        "_meta": {"n_splits": N_SPLITS, "n_repeats": N_REPEATS, "seed": SEED,
                  "X_shape": list(X.shape), "配置": CONFIGS,
                  "origin分组": {k: int(v) for k, v in vc.items()},
                  "LightGBM替代": "本机缺 lightgbm，M4b 用 XGBoost（同为梯度提升树）"},
        "分组lasso归约自检": st,
        "按配置": by_model,
        "置换零模型": {"维数": 5, "ρ绝对值最大": round(perm_max, 6)},
        "全配置排名_按ρ中位": {k: float(v) for k, v in all_by["中位"].items()},
        "最终选型": best,
        "最终选型_ρ中位": float(all_by.loc[best, "中位"]),
    }
    OUT_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    t.to_csv(OUT_CSV, index=False, encoding="utf-8")

    print(f"\n写出 {OUT_CSV.name}、{OUT_JSON.name}、{OUT_CMP.name}")
    print("\n=== T1.3 各配置（50 维） ===")
    print(f"{'配置':<16}{'ρ中位':>9}{'ρQ25':>8}{'ρQ75':>8}{'ρ>0.2':>7}{'ρ<=0':>6}")
    for c in CONFIGS:
        v = by_model[c]
        print(f"{c:<16}{v['rho_中位']:>9.4f}{v['rho_Q25']:>8.4f}{v['rho_Q75']:>8.4f}"
              f"{v['维数_rho>0.2']:>7}{v['维数_rho<=0']:>6}")
    print("\n=== 全 13 配置排名（前 6） ===")
    print(all_by.head(6).to_string())
    print(f"\n总耗时 {time.time()-t0:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
