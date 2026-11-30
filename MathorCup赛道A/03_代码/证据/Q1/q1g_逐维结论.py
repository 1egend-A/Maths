# -*- coding: utf-8 -*-
# AI 辅助声明：本脚本由 WorkBuddy（DeepSeek-V4-Flash，深度求索（DeepSeek），2026-10-23）辅助生成；口径、判据与数值结论由参赛队复核。
"""T1.6 逐维结论汇总：Q1 的可预测性分级 + 高分端不可判披露

要回答的三件事
--------------
1. **主模型定谁**：13 配置里 M4a_RF 的 ρ 中位最高（0.3966），但只比 M1_k50（0.3825）高 0.014。
   这 0.014 是真差异还是噪声？**判据事先定死**：逐维配对差 Δρ（RF − M1_k50）的 95% bootstrap
   区间若含 0，则判**并列**，取更简单、可解释、Q2 需要特征权重的 M1_k50 作主模型。
2. **哪些维不可预测**：每维 ρ 的 95% bootstrap CI（对 250 个样本重采样，且跨 5 次重复取中位，
   与点估计同一对象）与下界 0.2 比对：CI 上界 < 0.2 ⇒ 不可预测；CI 下界 > 0.2 ⇒ 可预测；
   跨越 ⇒ 不确定。**贴着 0.2 就报「不确定」，不硬判**。
3. **高分端为什么不可判**：方案 III 下 ≥4 档只占 0.23%（T1.1），逐维几乎为 0 ⇒ 明说"不可评估"。

为什么点估计与 CI 必须同源
--------------------------
`M1M3_OOF.npz` 存的是**跨重复平均**预测（`P.mean(axis=0)`），平均会把 ρ 抬高
（实测中位 +0.011、最大 +0.039）。若拿它做 bootstrap，CI 会围绕一个与表格 ρ 不同的中心。
⇒ 本脚本按主模型**重跑一次、保留逐重复预测**，点估计与 CI 都用逐重复中位，
并断言重跑结果与 `Q1_全配置对比.csv` 的 `rho_中位` 逐维相等（防两处实现漂移）。

附带的指标边界说明（T1.5 的发现）
-------------------------------
QWK 与 acc 在「档位变细」时朝**相反**方向失真（方案 I 下 QWK 0.2618 但 acc 恰等于零信息基线
0.4320）。故本脚本的可预测性判定只用 **ρ**，不用分级层指标——后者只在固定分级体系内可比。
"""

from __future__ import annotations

import importlib.util
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from scipy.stats import rankdata, wilcoxon
from sklearn.model_selection import RepeatedKFold

N_SPLITS, N_REPEATS, SEED = 5, 5, 42
N_JOBS = 6
N_BOOT = 1000
RHO_FLOOR = 0.2          # 可预测性门槛（与 T1.2/T1.3 报表口径一致）
GRADES = list(range(7))

CANDIDATES = ("M4a_RF", "M1_k50")   # 主模型的两个候选（13 配置里的前两名）


def _find_comp_dir() -> Path:
    here = Path(__file__).resolve()
    for up in [here, *here.parents]:
        if (up / "data" / "raw" / "附件").is_dir():
            return up
    raise SystemExit("找不到比赛目录")


COMP = _find_comp_dir()
RAW = COMP / "data" / "raw" / "附件"
Q1 = COMP / "证据" / "Q1"
OUT_CSV = Q1 / "逐维结论.csv"
OUT_JSON = Q1 / "逐维结论_汇总.json"


def spearman_fast(x, y):
    rx, ry = rankdata(x), rankdata(y)
    rx, ry = rx - rx.mean(), ry - ry.mean()
    d = np.sqrt((rx * rx).sum() * (ry * ry).sum())
    return float((rx * ry).sum() / d) if d > 0 else 0.0


def load_module(fname: str, alias: str):
    spec = importlib.util.spec_from_file_location(alias, Q1 / fname)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    t0 = time.time()
    print(f"COMP_DIR = {COMP}", flush=True)

    Xdf = pd.read_csv(COMP / "data" / "processed" / "chem_log_noNAN.csv", index_col=0)
    d4 = pd.read_csv(RAW / "4.csv", index_col=0)
    assert list(Xdf.index) == list(d4.index), "行索引顺序不一致"
    dims = [c for c in d4.columns if c not in ("beer_id", "tasting_category_fine")]
    X = Xdf.to_numpy(float)
    U = d4[dims].to_numpy(float)
    K = float((U.max(0) - U.min(0)).max() / 6.0)
    G3 = np.clip(np.rint((U - U.min(0)) / K), 0, 6).astype(int)   # 方案 III 权威分级

    rkf = RepeatedKFold(n_splits=N_SPLITS, n_repeats=N_REPEATS, random_state=SEED)
    splits = list(rkf.split(X))

    # ---------------- [1] 主模型定谁：逐维配对比较
    cmp_tab = pd.read_csv(Q1 / "Q1_全配置对比.csv", encoding="utf-8")
    wide = cmp_tab.pivot(index="col_4csv", columns="配置", values="rho_中位").loc[dims]
    print(f"[1/4] 13 配置名次前 2：{[c for c in wide.median().sort_values(ascending=False).index[:2]]}",
          flush=True)

    a, b = CANDIDATES
    dlt = (wide[a] - wide[b]).to_numpy(float)
    rng = np.random.RandomState(SEED)
    boot_d = np.array([np.median(dlt[rng.randint(0, len(dlt), len(dlt))]) for _ in range(N_BOOT)])
    ci_d = (float(np.percentile(boot_d, 2.5)), float(np.percentile(boot_d, 97.5)))
    n_a = int((dlt > 0).sum())
    n_b = int((dlt < 0).sum())
    w_p = float(wilcoxon(dlt).pvalue) if len(dlt) >= 10 else float("nan")
    tied = ci_d[0] <= 0 <= ci_d[1]
    MAIN = b if tied else (a if np.median(dlt) > 0 else b)
    # ★ 两个判据可能打架，必须报出来而不是挑顺手的那个用
    conflict = tied and (w_p < 0.05)
    print(f"    Δρ = {a} − {b}：中位 {np.median(dlt):+.4f}，95%CI [{ci_d[0]:+.4f}, {ci_d[1]:+.4f}]，"
          f"胜/负 {n_a}/{n_b}，Wilcoxon p={w_p:.3f}")
    if conflict:
        print(f"    ⚠ 判据冲突：bootstrap 区间含 0（判并列），但 Wilcoxon p={w_p:.3f} < 0.05（判 {a} 优）")
        print(f"      ⇒ 效应量仅 {np.median(dlt):+.4f}（相对 {np.median(dlt)/np.median(wide[b]):+.1%}）；"
              f"按事先定死的区间规则取 {MAIN}，但论文须如实记录 {a} 的微弱优势与两判据的冲突")
    else:
        print(f"    ⇒ {'区间含 0，判并列，取更简单可解释的 ' + b if tied else '区间不含 0，取 ' + MAIN}",
              flush=True)

    # ---------------- [2] 重跑主模型，保留逐重复预测
    print(f"\n[2/4] 重跑主模型 {MAIN}（50 维 × 25 折，保留逐重复预测）…", flush=True)
    if MAIN.startswith(("M1_", "M3")):
        mod = load_module("q1c_M1M3_正则回归.py", "q1c")
        res = Parallel(n_jobs=N_JOBS, verbose=0)(
            delayed(mod.eval_dim)(j, dims[j], X, U[:, j], splits) for j in range(len(dims))
        )
        PRED = [res[j]["data"][MAIN]["pred"] for j in range(len(dims))]  # 每项 (N_REPEATS, 250)
    else:
        mod = load_module("q1e_M2M4M5.py", "q1e")
        th = pd.read_excel(RAW / "8.xlsx", sheet_name="Sensory thresholds")
        omap = th.set_index("field_name_R")["origin_paper"].to_dict()
        glabels, _ = pd.factorize(np.array([omap[c] for c in Xdf.columns], dtype=object))
        res = Parallel(n_jobs=N_JOBS, verbose=0)(
            delayed(mod.eval_dim)(j, dims[j], X, U[:, j], splits, glabels) for j in range(len(dims))
        )
        PRED = [res[j]["data"][MAIN] for j in range(len(dims))]
    print(f"    完成 {time.time()-t0:.1f}s", flush=True)

    # ---------------- [3] 断言：重跑结果与已发表表格逐维相等
    rho_rep = np.zeros((len(dims), N_REPEATS))
    for j in range(len(dims)):
        P = PRED[j]
        assert P.shape == (N_REPEATS, 250) and np.isfinite(P).all(), f"{dims[j]} 预测异常"
        rho_rep[j] = [spearman_fast(P[k], U[:, j]) for k in range(N_REPEATS)]
    rho_med = np.median(rho_rep, axis=1)
    max_dev = float(np.abs(rho_med - wide[MAIN].to_numpy(float)).max())
    print(f"[3/4] 重跑 ρ 与 Q1_全配置对比.csv 的最大偏差 {max_dev:.2e}")
    assert max_dev < 1e-6, (f"重跑结果与已发表表不一致（最大偏差 {max_dev:.2e}）⇒ "
                            f"主模型定义在两处已漂移，须先对齐再出结论")

    # ---------------- [4] 逐维 bootstrap CI + 可预测性判定
    def boot_ci(j: int) -> tuple[float, float]:
        rs = np.random.RandomState(1000 + j)
        P, y = PRED[j], U[:, j]
        n = len(y)
        out = np.empty(N_BOOT)
        for t in range(N_BOOT):
            idx = rs.randint(0, n, n)
            out[t] = np.median([spearman_fast(P[k][idx], y[idx]) for k in range(N_REPEATS)])
        return float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))

    print(f"[4/4] 逐维 bootstrap（B={N_BOOT}，重采样 250 个样本 × 5 次重复取中位）…", flush=True)
    cis = Parallel(n_jobs=N_JOBS, verbose=0)(delayed(boot_ci)(j) for j in range(len(dims)))

    rows = []
    for j, dim in enumerate(dims):
        lo, hi = cis[j]
        verdict = "可预测" if lo > RHO_FLOOR else ("不可预测" if hi < RHO_FLOOR else "不确定")
        g = G3[:, j]
        rows.append({
            "col_4csv": dim,
            "rho_中位": round(float(rho_med[j]), 6),
            "rho_CI下": round(lo, 6), "rho_CI上": round(hi, 6),
            "rho_Q25": round(float(np.percentile(rho_rep[j], 25)), 6),
            "rho_Q75": round(float(np.percentile(rho_rep[j], 75)), 6),
            "可预测性": verdict,
            "真值众数档": int(np.bincount(g, minlength=7).argmax()),
            "众数档占比": round(float((g == np.bincount(g, minlength=7).argmax()).mean()), 4),
            "档≥3样本数": int((g >= 3).sum()), "档≥4样本数": int((g >= 4).sum()),
            "档≥4可评估": bool((g >= 4).sum() >= 10),
        })
    t = pd.DataFrame(rows)
    assert len(t) == 50
    assert t[["rho_中位", "rho_CI下", "rho_CI上"]].stack().between(-1, 1).all(), "ρ 越界"
    assert (t["rho_CI下"] <= t["rho_中位"] + 1e-9).all() and (t["rho_中位"] <= t["rho_CI上"] + 1e-9).all(), \
        "点估计不在自身 CI 内 ⇒ bootstrap 对象与点估计不同源"
    print("    断言：ρ∈[-1,1]、点估计落在自身 CI 内  ✓")

    cnt = t["可预测性"].value_counts().to_dict()
    hi_unassessable = int((~t["档≥4可评估"]).sum())
    # 分辨率：正态近似下 95% CI 宽度 = 3.92·SE ⇒ 由 CI 宽度反推单维 ρ 的标准误。
    # ★ 两个**独立**估计之差的标准误是 √2·SE，其 95% 阈值 = 1.96·√2·SE = CI 宽度/√2。
    #   （先前误写成 3.92·SE，那是「单个」估计的 CI 宽度，会把阈值放大 41%）
    ciw = float((t["rho_CI上"] - t["rho_CI下"]).median())
    se_rho = ciw / 3.92
    res_rho = 1.96 * np.sqrt(2.0) * se_rho
    print(f"\n=== 可预测性（门槛 ρ 下界 > {RHO_FLOOR}）===")
    print(f"  可预测 {cnt.get('可预测', 0)} 维 / 不确定 {cnt.get('不确定', 0)} 维 / "
          f"不可预测 {cnt.get('不可预测', 0)} 维")
    print(f"  档≥4 样本数不足 10 的维数：{hi_unassessable}/50（该档位在本数据上不可评估）")
    print(f"  ρ 的分辨率：CI 宽度中位 {ciw:.4f} ⇒ 单维标准误约 {se_rho:.4f}，"
          f"两维 ρ 之差需 ≳ {res_rho:.3f} 才可区分")

    summary = {
        "_meta": {
            "主模型": MAIN, "候选": list(CANDIDATES),
            "定模型规则": "逐维配对 Δρ 的 95% bootstrap 区间含 0 ⇒ 判并列，取更简单可解释者",
            "bootstrap": f"B={N_BOOT}，重采样 250 个样本、每重复算 ρ 后取中位，seed=1000+j",
            "点估计": "跨 5 次重复的 ρ 中位（与 T1.2/T1.3 报表口径一致）",
            "可预测性门槛": f"ρ CI 下界 > {RHO_FLOOR} 为可预测；上界 < {RHO_FLOOR} 为不可预测；否则不确定",
            "指标边界": "可预测性只用 ρ 判；分级层指标（acc/QWK）在档位变细时朝相反方向失真"
                        "（T1.5：方案 I 的 QWK 0.2618 但 acc 恰等于零信息基线 0.4320），不用于跨体系比较",
            "K_star": round(K, 6),
        },
        "主模型配对比较": {
            "对比": f"{a} − {b}",
            "Δρ中位": round(float(np.median(dlt)), 6),
            "Δρ_CI95": [round(ci_d[0], 6), round(ci_d[1], 6)],
            "RF更优维数": n_a, "M1_k50更优维数": n_b,
            "Wilcoxon_p": round(w_p, 6),
            "判定": "并列" if tied else f"{MAIN} 更优",
            "判据冲突": bool(conflict),
            "冲突说明": (f"bootstrap 区间含 0 判并列，但 Wilcoxon p={w_p:.3f} 判 {a} 优；"
                       f"效应量仅 {np.median(dlt):+.4f}。按**事先定死**的区间规则取 {MAIN}，"
                       f"并如实记录 {a} 的微弱优势，不用「换个检验就换个结论」的做法")
            if conflict else "无",
        },
        "重跑一致性": {"与已发表表最大偏差": max_dev},
        "可预测性分布": {k: int(v) for k, v in cnt.items()},
        "ρ_50维": {"中位": round(float(t["rho_中位"].median()), 6),
                   "Q25": round(float(t["rho_中位"].quantile(.25)), 6),
                   "Q75": round(float(t["rho_中位"].quantile(.75)), 6),
                   "最小": round(float(t["rho_中位"].min()), 6),
                   "最大": round(float(t["rho_中位"].max()), 6),
                   "CI宽度中位": round(float((t["rho_CI上"] - t["rho_CI下"]).median()), 6)},
        "单维ρ的分辨率": {
            "CI宽度中位": round(ciw, 6),
            "隐含标准误": round(se_rho, 6),
            "跨维可区分阈值": round(res_rho, 4),
            "说明": (f"n=250 下单维 ρ 的标准误约 {se_rho:.3f}（= CI 宽度 / 3.92）；"
                    f"两个**独立**估计之差的标准误为 √2 倍，故两维 ρ 之差要 ≳ {res_rho:.2f} "
                    "才谈得上「谁更好预测」。论文不得按 ρ 的小差异给维度排名——本轮最弱与次弱维"
                    "的 ρ 只差 0.0007，这个量级的排序是纯噪声。配对差分检验不受此限"
                    "（同一批样本、同一批折），但那只适用于「在固定的一批维度上比较两个模型」，"
                    "不适用于「比较两个维度」。"),
        },
        "高分端不可判": {
            "档≥4样本数不足10的维数": hi_unassessable,
            "说明": "方案 III 下全表 ≥4 档仅占 0.23%，逐维多数为 0–3 个样本 ⇒ "
                    "本数据不支持对 ≥4 档做任何判别结论，论文须显式披露而非沉默",
        },
        "不可预测维清单": t[t["可预测性"] == "不可预测"]["col_4csv"].tolist(),
        "不确定维清单": t[t["可预测性"] == "不确定"]["col_4csv"].tolist(),
    }
    OUT_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    t.to_csv(OUT_CSV, index=False, encoding="utf-8")

    print(f"\n写出 {OUT_CSV.name}、{OUT_JSON.name}")
    print(f"\n=== ρ 分布（50 维）===")
    v = summary["ρ_50维"]
    print(f"  中位 {v['中位']:.4f} [Q25 {v['Q25']:.4f}, Q75 {v['Q75']:.4f}]  "
          f"范围 [{v['最小']:.4f}, {v['最大']:.4f}]  CI 宽度中位 {v['CI宽度中位']:.4f}")
    print(f"\n=== 最弱 8 维 ===")
    print(t.nsmallest(8, "rho_中位")[["col_4csv", "rho_中位", "rho_CI下", "rho_CI上", "可预测性"]]
          .to_string(index=False))
    print(f"\n总耗时 {time.time()-t0:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
