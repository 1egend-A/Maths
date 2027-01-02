# B1 代码说明

```
02_代码/
├─ config/params.yaml          参数中心（冻结口径、网格、种子）+ addendum_v2/v3/v4 追加记录
├─ sim/
│  ├─ criteria.py              二项尾概率、CWC、BH、t 检验、W_eff、随机化 W_eff、AR(1) 自助（保守/mid/随机化）、块自助
│  ├─ run_sim.py               S1 精确二项 + S2 零分布 size（20,000 次 × 23 设定）
│  ├─ run_sim_s3.py            修正 size（含随机化列）+ 混合设定 FDR/TPR（K=100, π1=0.10, 1,000 次，11 判据）
│  ├─ theory.py                Proposition 1：解析零方差 vs 模拟（12 设定 + W 扫描）；fig7 数据
│  ├─ power_plan.py            功效规划（解析，精确二项）：s6_power_plan / s6_minW / s6_mde
│  ├─ run_cscv.py              CSCV/PBO 对照（7 情景 × 300 次 + A 股实证）
│  └─ pilot_v1.py              早期 pilot（仅留档）
├─ empirical/
│  ├─ fetch_data.py            top-1000：新浪列表 + 腾讯 hfq 月 K → monthly_raw.csv.gz
│  ├─ fetch_data_all.py        全 A 股：断点续抓 + 分块节流（ifzq.gtimg.cn）→ monthly_raw_all.csv.gz
│  ├─ run_empirical.py         主实证：60 因子、月频 IC、22 月块检验、汇总 JSON
│  ├─ run_empirical_all.py     稳健性：全 A 股 × W∈{12,22,36} × 前后半段 + top-1000 子集复核
│  ├─ run_gate_utility.py      v10 门槛效用：通过集重叠 + 分半样本外评估（v11 加族内分层置换）→ gate_*.csv/json
│  ├─ run_sim_s2b_rand.py      v11 补算 s2b 的 size05_arboot_rand（独立流，原列不变）
│  └─ run_sim_by.py            v11 补算 mixture 的 BY 对照行（复算 binom_bh 12/12 一致）
├─ figures/make_figures.py     7 张主图（只读 CSV；中文版 → figures/，B1_FIG_LANG=en → figures_en/）
├─ run_all.py                  一键复现（--nofetch 跳过联网抓数）
└─ requirements.txt
```
运行：`python 02_代码/run_all.py`（首次抓数约 4–8 分钟；全流程约 20–25 分钟，其中 s2/s3 占大头）。