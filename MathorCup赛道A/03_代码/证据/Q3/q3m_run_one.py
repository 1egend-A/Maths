# -*- coding: utf-8 -*-
"""T3.5b 单跑器：零改动复用 q3h，只重定向输出目录。

口径唯一来源：`state/model_plan.md` §3.3.11（2026-10-24 13:44 冻结）。

为什么单独一个文件
------------------
`q3h_T3.5_缺陷不恶化约束.py` 的唯一写出出口是模块级常量 `OUTD`
（第 56 行定义；第 612–755 行全部经 `OUTD /`，第 746 行用 `OUTD.glob` 统计产物）。
因此「重定向输出」不需要动源码，只要在调用 `main()` 之前把模块的 `OUTD` 指向别处。
复制一份 q3h 再改路径会让两处逻辑漂移，本脚本刻意避免。

线程数**不由本脚本决定**：由调用方在子进程环境里设置
`OMP_NUM_THREADS / MKL_NUM_THREADS / OPENBLAS_NUM_THREADS / NUMEXPR_NUM_THREADS`。
这样 R0（默认线程）与 R1（单线程）跑的是同一份代码、同一个入口。

AI 使用声明
----------
本脚本由 AI 编码助手（WorkBuddy，Claude 系列模型，Anthropic，2026-10-24）按 §3.3.11 冻结口径辅助编写；
口径与解读规则由人工核验。AI 未参与任何阈值、判据或断言的事后调整。
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import sys
from pathlib import Path

THREAD_VARS = ("OMP_NUM_THREADS", "MKL_NUM_THREADS",
               "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", required=True, help="本次跑的输出目录（须已存在的父目录）")
    a = ap.parse_args()

    here = Path(__file__).resolve().parent
    src = here / "q3h_T3.5_缺陷不恶化约束.py"
    assert src.is_file(), f"找不到 q3h：{src}"
    outd = Path(a.outdir).resolve()
    outd.mkdir(parents=True, exist_ok=True)

    # 先报线程环境：这些值在 numpy import 之前就定了，事后改无效
    envs = " ".join(f"{v}={os.environ.get(v)!r}" for v in THREAD_VARS)
    print(f"[runner] 线程环境 {envs}", flush=True)
    print(f"[runner] 输出目录 {outd}", flush=True)

    spec = importlib.util.spec_from_file_location("q3h_recheck", src)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    import numpy as np
    import torch as T
    print(f"[runner] numpy {np.__version__}｜torch {T.__version__}", flush=True)

    # 重定向：唯一的改动点
    assert Path(mod.OUTD) == here, f"预期 q3h 的 OUTD 指向 {here}，实际 {mod.OUTD}"
    mod.OUTD = outd
    assert Path(mod.OUTD) == outd

    rc = mod.main()
    print(f"[runner] main() 返回 {rc}；产物 {len(list(outd.glob('T3.5_*')))} 件", flush=True)
    return int(rc)


if __name__ == "__main__":
    sys.exit(main())
