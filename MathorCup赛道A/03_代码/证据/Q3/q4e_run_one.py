# -*- coding: utf-8 -*-
"""T4.0c 单跑器：零改动复用 `q3f_T3.4_跨风格迁移.py`，只重定向输出目录。

口径唯一来源：`state/model_plan.md` §3.4.5（2026-10-24 14:46 冻结）。

为什么单独一个文件
------------------
`q3f` 的唯一写出出口是模块级常量 `OUTD`（第 43 行定义；第 497–555 行全部经 `OUTD /`）。
因此「换目录输出」不需要动源码，只要在调用 `main()` 之前把模块的 `OUTD` 指向别处。
复制一份 q3f 再改路径会让两处逻辑漂移，本脚本刻意避免。

读入面已核过：q3f 只读 `GRPT` / `XLSX8` / `CKPT` 三个绝对路径，另用 `_load` 借 q3c、q3d 的
**函数**（这两个模块的 `OUTD` 各自指向 `证据/Q3/`，不受本脚本重定向影响）⇒ 重定向只改写出。

线程数不由本脚本决定：由调用方在子进程环境里设置
`OMP_NUM_THREADS / MKL_NUM_THREADS / OPENBLAS_NUM_THREADS / NUMEXPR_NUM_THREADS`。

AI 使用声明
----------
本脚本由 AI 编码助手（WorkBuddy，Claude 系列模型，Anthropic，2026-10-24）按 §3.4.5 冻结口径辅助编写；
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
    ap.add_argument("--outdir", required=True, help="本次跑的输出目录（不存在则创建）")
    a = ap.parse_args()

    here = Path(__file__).resolve().parent
    src = here / "q3f_T3.4_跨风格迁移.py"
    assert src.is_file(), f"找不到 q3f：{src}"
    outd = Path(a.outdir).resolve()
    outd.mkdir(parents=True, exist_ok=True)

    envs = " ".join(f"{v}={os.environ.get(v)!r}" for v in THREAD_VARS)
    print(f"[runner] 线程环境 {envs}", flush=True)
    print(f"[runner] 输出目录 {outd}", flush=True)

    spec = importlib.util.spec_from_file_location("q3f_recheck", src)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    import numpy as np
    import torch as T
    print(f"[runner] numpy {np.__version__}｜torch {T.__version__}", flush=True)

    # 唯一的改动点。断言「原本指向证据/Q3」是为了防止源码挪了目录却静默通过
    assert Path(mod.OUTD) == here, f"预期 q3f 的 OUTD 指向 {here}，实际 {mod.OUTD}"
    mod.OUTD = outd
    assert Path(mod.OUTD) == outd

    rc = mod.main()
    print(f"[runner] main() 返回 {rc}；产物 {len(list(outd.glob('T3.4_*')))} 件", flush=True)
    return int(rc)


if __name__ == "__main__":
    sys.exit(main())
