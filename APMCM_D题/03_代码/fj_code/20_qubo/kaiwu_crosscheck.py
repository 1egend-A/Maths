"""kaiwu_crosscheck.py - validate this project's Q matrix against the modelling
API of the official Kaiwu SDK (T05)

Why a separate script
---------------------
The official SDK's **solver** needs a licence (unavailable here), but the
modelling path of ``kw.core`` does not. So the Q built by our builder can be
compared entry by entry with the Q built by the official ``QuboModel`` -
hard evidence for interface compatibility instead of an assertion.

Measured verdict (Python 3.12 + kaiwu 1.4.4, 2026-11-26)
--------------------------------------------------------
* the official ``QuboModel.get_matrix()`` returns an **upper-triangular** Q
  (the same convention as ``qubo_to_upper()``);
* on the 104-variable instance ``np.triu(mine) - np.triu(official)`` has
  max|diff| = 0.0 (bit for bit identical);
* the official ``get_offset()`` returns 0.0 (it drops the constant term)
  while our offset is c + 2*lambda, so
  ``E_official(x) = E_mine(x) - (c + 2*lambda)``, which does not affect the
  argmin.

How to run
----------
    python code/20_qubo/kaiwu_crosscheck.py
Requires:
  * the project environment (3.13) to run this script;
  * a 3.12 interpreter with ``kaiwu`` installed, its path given by the
    environment variable ``KAIWU_PY312``, defaulting to
    ``%TEMP%/kwenv312/Scripts/python.exe``. When it is missing the script
    degrades to ``status="skipped(no 3.12 interpreter)"``: it does not fail
    and it does not fabricate a result.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone, timedelta

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qubo_core as qc          # noqa: E402
import bench_qubo as bb         # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
QDIR = os.path.join(ROOT, "state", "team", "qubo")
TZ = timezone(timedelta(hours=8))

DEFAULT_PY312 = os.path.join(tempfile.gettempdir(), "kwenv312", "Scripts", "python.exe")

OFFICIAL_SCRIPT = r'''
import json, sys
import numpy as np
try:
    import kaiwu as kw
except Exception as e:
    print(json.dumps({"ok": False, "err": f"import failed: {e}"})); raise SystemExit(0)
d = json.load(open(sys.argv[1], encoding="utf-8"))
W = np.array(d["W"]); u = np.array(d["u"]); v = np.array(d["v"]); lam = d["lam"]
N = 52
x = kw.core.ndarray((2 * N,), "x", kw.core.Binary)
a = [x[i] for i in range(N)]
b = [x[N + j] for j in range(N)]
obj = kw.core.quicksum([W[i, j] * a[i] * b[j] for i in range(N) for j in range(N)]
                       + [u[i] * a[i] for i in range(N)]
                       + [v[j] * b[j] for j in range(N)])
m = kw.core.QuboModel()
m.set_objective(obj)
m.add_constraint(kw.core.quicksum(a[i] for i in range(N)) == 1, "one_hot_a", penalty=lam)
m.add_constraint(kw.core.quicksum(b[j] for j in range(N)) == 1, "one_hot_b", penalty=lam)
Q = np.asarray(m.get_matrix(), dtype=float)
np.save(sys.argv[2], Q)
print(json.dumps({"ok": True, "shape": list(Q.shape), "offset": float(m.get_offset()),
                  "version": __import__("importlib.metadata", fromlist=["version"]).version("kaiwu")}))
'''


def main() -> int:
    os.makedirs(QDIR, exist_ok=True)
    py312 = os.environ.get("KAIWU_PY312", DEFAULT_PY312)
    out = {
        "schema": "apmcm-d/kaiwu-crosscheck@1",
        "created_at": datetime.now(TZ).isoformat(timespec="seconds"),
        "purpose": "Cross-check our Q matrix against the official Kaiwu modelling API (not a solve; solving needs a license)",
        "py312": py312,
        "status": None,
        "official": {},
        "compare": {},
        "note": None,
    }

    if not os.path.exists(py312):
        out["status"] = "skipped(no 3.12 interpreter)"
        out["note"] = ("No 3.12 interpreter with kaiwu installed; this step is skipped. Reproduce with "
                       "py -3.12 -m venv <dir> && <dir>/Scripts/pip install kaiwu, then re-run with "
                       "KAIWU_PY312=<dir>/Scripts/python.exe.")
        bb.write_json(os.path.join(QDIR, "kaiwu_crosscheck_v1.json"), out)
        print(out["status"])
        return 0

    # 1) Build the instance and our own upper-triangular Q
    inst = bb.make_instance(2026)
    q2 = inst["q2"]
    lb = qc.penalty_bounds_q2(q2["W"], q2["u"], q2["v"], q2["c"])
    lam = float(lb["lam_crit"] * 1.1)
    b = qc.build_qubo_q2(q2["W"], q2["u"], q2["v"], q2["c"], lam)
    mine_upper = qc.qubo_to_upper(b["Q"])

    tmpd = tempfile.mkdtemp(prefix="kwchk_")
    inst_path = os.path.join(tmpd, "inst.json")
    with open(inst_path, "w", encoding="utf-8") as f:
        json.dump({"W": q2["W"].tolist(), "u": q2["u"].tolist(),
                   "v": q2["v"].tolist(), "c": q2["c"], "lam": lam}, f)
    script_path = os.path.join(tmpd, "official.py")
    with open(script_path, "w", encoding="utf-8") as f:
        f.write(OFFICIAL_SCRIPT)
    kwq_path = os.path.join(tmpd, "kw_q.npy")

    t0 = time.perf_counter()
    proc = subprocess.run([py312, script_path, inst_path, kwq_path],
                          capture_output=True, text=True, timeout=300)
    out["elapsed_s"] = round(time.perf_counter() - t0, 2)
    out["official"]["cmd"] = [os.path.basename(py312), "official.py", "inst.json", "kw_q.npy"]
    out["official"]["stdout"] = proc.stdout.strip()[-2000:]
    out["official"]["stderr"] = proc.stderr.strip()[-2000:]
    out["official"]["rc"] = proc.returncode

    if proc.returncode != 0 or not os.path.exists(kwq_path):
        out["status"] = "failed(official build)"
        out["note"] = "the official modelling script failed; see official.stderr"
        bb.write_json(os.path.join(QDIR, "kaiwu_crosscheck_v1.json"), out)
        print(out["status"])
        return 0

    info = {}
    try:
        info = json.loads(proc.stdout.strip().splitlines()[-1])
    except Exception:
        info = {}
    official = np.load(kwq_path)
    out["official"].update({"kaiwu_version": info.get("version"),
                            "shape": info.get("shape"),
                            "offset": info.get("offset")})

    du = np.abs(np.triu(mine_upper) - np.triu(official))
    out["compare"] = {
        "n_vars": int(official.shape[0]),
        "upper_tri_equal_exactly": bool(np.array_equal(np.triu(mine_upper),
                                                      np.triu(official))),
        "max_abs_diff": float(du.max()),
        "n_mismatch_gt_1e-9": int(np.sum(du > 1e-9)),
        "official_lower_is_zero": bool(np.allclose(np.tril(official, -1), 0.0)),
        "offset_mine": float(b["offset"]),
        "offset_official": float(info.get("offset", float("nan"))),
        "offset_relation": "E_official(x) = E_mine(x) - (c + 2λ); the official build drops the constant term",
        "offset_expected_diff": float(q2["c"] + 2.0 * lam),
    }
    ok = out["compare"]["upper_tri_equal_exactly"]
    out["status"] = "modeling_api_verified" if ok else "mismatch"
    out["note"] = ("The modelling path (kw.core) needs no license and works as measured; the "
                   "solving path (kw.classical / kw.cim) demands user_id/sdk_code on the first solve(), "
                   "see kaiwu_adapter.KAIMU_EVIDENCE.")
    bb.write_json(os.path.join(QDIR, "kaiwu_crosscheck_v1.json"), out)
    print(json.dumps({k: out[k] for k in ("status", "compare")},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
