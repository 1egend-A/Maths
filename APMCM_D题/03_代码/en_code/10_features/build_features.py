# -*- coding: utf-8 -*-
"""T04: feature matrix -> data/processed/features_v1.parquet +
features_v1.meta.json

Caliber: state/team/data_contract.md Sec. 4 (schema apmcm-d/features@1).
Input: grid_v1.parquet (only id/A/B/X) + elements_v1.csv (T03 product).
Columns = id + A_<desc> + B_<desc> + X_<desc>, with the **column order fixed
to the ASCII-ascending order of the feature names** (hard-coded in
meta.columns). Downstream stages take values by column name, never by
position.

Hard checks (a failure exits non-zero and leaves no half-written product):
  1. 18,928 rows; the id set equals grid_v1 and is unique;
  2. no NaN and no inf;
  3. A/B symmetry: for any element e, the values with A == e in the A_*
     columns equal those with B == e in the B_* columns (column by column);
  4. no label column of any kind (V/e_form/gap/vbm/cbm/mu_b/... and
     variants);
  5. the 4 atomic counts parsed from each X family name are one-to-one with
     the family (injectivity over the 7 families).

Usage:
  <workspace>/.venvs/mmenv/Scripts/python.exe code/10_features/build_features.py
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from datetime import datetime

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PROC = os.path.join(ROOT, "data", "processed")
GRID = os.path.join(PROC, "grid_v1.parquet")
ELEM = os.path.join(PROC, "elements_v1.csv")
ELEM_META = os.path.join(PROC, "elements_v1.meta.json")

OUT = os.path.join(PROC, "features_v1.parquet")
OUT_META = os.path.join(PROC, "features_v1.meta.json")

SCHEMA = "apmcm-d/features@1"
N_ROWS = 18928
LABELS = {"V", "e_form", "gap", "vbm", "cbm", "mu_b", "gap_is_direct", "v_form",
          "v_gap_low", "v_gap_high", "v_vbm", "v_cbm", "a_lat", "volume",
          "fermi_level", "fermi_width", "split"}
X_ATOMS = ["O", "N", "F", "S"]

X_SRC = {
    "X_n_O": "Formula counts: O3=3, NO2=2, FO2=2, N2O=1, N3=0, O2S=2, FNO=1",
    "X_n_N": "Formula counts: O3=0, NO2=1, FO2=0, N2O=2, N3=3, O2S=0, FNO=1",
    "X_n_F": "Formula counts: O3=0, NO2=0, FO2=1, N2O=0, N3=0, O2S=0, FNO=1",
    "X_n_S": "Formula counts: O3=0, NO2=0, FO2=0, N2O=0, N3=0, O2S=1, FNO=0",
    "X_avg_en": "Stoichiometry-weighted mean Pauling electronegativity (O 3.44 / N 3.04 / F 3.98 / S 2.58; same library and field as T03)",
    "X_en_range": "Range (max minus min) of Pauling electronegativity over the constituent atoms",
    "X_val_e": "Sum of valence electrons over the constituent atoms (O 6 / N 5 / F 7 / S 6, mendeleev nvalence())",
}


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def parse_family(fam: str) -> dict:
    """'NO2' -> {'N':1,'O':2} (two-letter element symbols are supported)."""
    out, i = {}, 0
    for m in re.finditer(r"([A-Z][a-z]?)(\d*)", fam):
        sym, cnt = m.group(1), m.group(2)
        out[sym] = out.get(sym, 0) + (int(cnt) if cnt else 1)
        i = m.end()
    assert i == len(fam), f"family-name parse left characters unconsumed: {fam}"
    return out


def main() -> int:
    grid = pd.read_parquet(GRID, columns=["id", "A", "B", "X"])
    grid = grid.sort_values("id").reset_index(drop=True)
    assert len(grid) == N_ROWS, len(grid)
    assert grid["id"].is_unique and grid["id"].min() == 0 and grid["id"].max() == N_ROWS - 1

    el = pd.read_csv(ELEM)
    assert len(el) == 52 and el["element"].is_unique
    el = el.set_index("element")
    desc_cols = sorted([c for c in el.columns])          # ASCII ascending
    assert "ea_missing" in desc_cols
    for c in desc_cols:
        el[c] = el[c].astype("float64")

    A = grid["A"].astype(str).to_numpy()
    B = grid["B"].astype(str).to_numpy()
    X = grid["X"].astype(str).to_numpy()
    assert set(np.unique(A)) == set(el.index) == set(np.unique(B))

    feats = {"id": grid["id"].to_numpy()}
    for c in desc_cols:
        vec = el[c]
        feats[f"A_{c}"] = vec.reindex(A).to_numpy(dtype="float64")
        feats[f"B_{c}"] = vec.reindex(B).to_numpy(dtype="float64")

    # ---- X side: formula counts + electronegativity / valence-electron weighting ----
    import mendeleev
    from mendeleev import element as mel

    en_ref = {a: float(mel(a).electronegativity_pauling()) for a in X_ATOMS}
    ve_ref = {a: int(mel(a).nvalence()) for a in X_ATOMS}
    fams = sorted(pd.unique(X))
    assert len(fams) == 7, fams
    comp = {f: parse_family(f) for f in fams}
    # Each X family holds 3 atoms in total (consistent with the ABX3 / CaTiO3 form of the problem)
    for f, d in comp.items():
        assert sum(d.values()) == 3, (f, d)
    # 7 families -> 4-dim count vector must be one-to-one (so that the counts
    # carry no ambiguity and can replace one-hot)
    sig = {f: tuple(comp[f].get(a, 0) for a in X_ATOMS) for f in fams}
    assert len(set(sig.values())) == 7, sig
    assert len({v for v in sig.values()}) == len(fams)

    x_avg = np.zeros(len(X))
    x_rng = np.zeros(len(X))
    x_val = np.zeros(len(X))
    x_cnt = {a: np.zeros(len(X)) for a in X_ATOMS}
    for f in fams:
        m = X == f
        d = comp[f]
        w = np.array([d.get(a, 0) for a in X_ATOMS], dtype=float)
        ens = np.array([en_ref[a] for a in X_ATOMS], dtype=float)
        ves = np.array([ve_ref[a] for a in X_ATOMS], dtype=float)
        x_avg[m] = float((w * ens).sum() / w.sum())
        x_rng[m] = float(ens[w > 0].max() - ens[w > 0].min())
        x_val[m] = float((w * ves).sum())
        for j, a in enumerate(X_ATOMS):
            x_cnt[a][m] = float(d.get(a, 0))

    for a in X_ATOMS:
        feats[f"X_n_{a}"] = x_cnt[a]

    feats["X_avg_en"] = x_avg
    feats["X_en_range"] = x_rng
    feats["X_val_e"] = x_val

    df = pd.DataFrame(feats)
    feat_cols = sorted([c for c in df.columns if c != "id"])
    df = df[["id"] + feat_cols]
    df["id"] = df["id"].astype("int32")
    for c in feat_cols:
        df[c] = df[c].astype("float64")

    # ---------------- Hard checks ----------------
    # 1 row count / id
    assert len(df) == N_ROWS, len(df)
    assert df["id"].is_unique
    assert np.array_equal(df["id"].to_numpy(dtype=np.int64), grid["id"].to_numpy()), "id mismatch with grid_v1"
    # 2 NaN / inf
    arr = df[feat_cols].to_numpy(dtype="float64")
    assert not np.isnan(arr).any(), "NaN present"
    assert not np.isinf(arr).any(), "inf present"
    assert df.isna().sum().sum() == 0
    # 3 A/B symmetry
    sym_report = {}
    for e in sorted(el.index):
        ma, mb = A == e, B == e
        assert ma.sum() > 0 and mb.sum() > 0, e
        for c in desc_cols:
            va = np.unique(df.loc[ma, f"A_{c}"].to_numpy())
            vb = np.unique(df.loc[mb, f"B_{c}"].to_numpy())
            assert len(va) == 1 and len(vb) == 1, (e, c, va, vb)
            assert abs(va[0] - vb[0]) < 1e-12, (e, c, va[0], vb[0])
            assert abs(va[0] - float(el.loc[e, c])) < 1e-12, (e, c)
        sym_report[e] = {"n_A": int(ma.sum()), "n_B": int(mb.sum())}
    # 4 Columns without labels
    for c in df.columns:
        bare = re.sub(r"^(A_|B_|X_)", "", c)
        assert bare not in LABELS, f"suspected label-leak column: {c}"
        assert not any(t in c.lower() for t in ("e_form", "vbm", "cbm", "mu_b", "v_gap", "v_form")), c
    # 5 Constant / zero-variance warnings (recorded, not fatal)
    const_cols = [c for c in feat_cols if float(df[c].std()) == 0.0]

    # ---------------- Persist ----------------
    tmp = OUT + ".tmp"
    df.to_parquet(tmp, index=False, compression="snappy")
    os.replace(tmp, OUT)

    meta = {
        "schema": SCHEMA,
        "version": "v1",
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "rows": int(len(df)),
        "n_cols": int(len(df.columns)),
        "n_feature_cols": int(len(feat_cols)),
        "columns": list(df.columns),
        "column_order_rule": "id first; remaining columns fixed by Python sorted() (ASCII order); downstream reads by name, not position",
        "dtypes": {c: str(t) for c, t in df.dtypes.items()},
        "blocks": {
            "id": ["id"],
            "A": [c for c in feat_cols if c.startswith("A_")],
            "B": [c for c in feat_cols if c.startswith("B_")],
            "X": [c for c in feat_cols if c.startswith("X_")],
        },
        "element_descriptors": desc_cols,
        "n_element_descriptors": len(desc_cols),
        "x_descriptors": X_SRC,
        "x_family_counts": {f: {a: comp[f].get(a, 0) for a in X_ATOMS} for f in fams},
        "x_reference_anions": {"electronegativity_pauling": en_ref, "n_valence": ve_ref,
                               "source": "mendeleev " + mendeleev.__version__},
        "x_onehot_excluded": "The seven X families are uniquely determined by (n_O,n_N,n_F,n_S) (injectivity asserted); one-hot is collinear with the counts and is not duplicated",
        "validation": {
            "rows_ok": True,
            "id_match_grid_v1": True,
            "id_unique": True,
            "no_nan": True,
            "no_inf": True,
            "ab_symmetry_all_52": True,
            "no_label_columns": True,
            "x_family_injective": True,
            "ab_symmetry_note": "For each element e: A_* is constant on rows with A==e, matches column-wise the constant B_* on rows with B==e, and both equal that element row in elements_v1",
            "constant_columns": const_cols,
            "symmetry_counts": {"n_elements": len(sym_report),
                                "min_rows_A": min(v["n_A"] for v in sym_report.values()),
                                "max_rows_A": max(v["n_A"] for v in sym_report.values())},
        },
        "missing": {
            "n_nan_total": int(df[feat_cols].isna().sum().sum()),
            "n_missing_indicator_cols": [c for c in feat_cols if c.endswith("_missing")],
            "per_col_nan": {c: int(df[c].isna().sum()) for c in feat_cols if df[c].isna().any()},
        },
        "inputs_sha256": {
            "data/processed/grid_v1.parquet": sha256(GRID),
            "data/processed/elements_v1.csv": sha256(ELEM),
            "data/processed/elements_v1.meta.json": sha256(ELEM_META),
        },
        "code_sha256": sha256(os.path.abspath(__file__)),
        "producer": "code/10_features/build_features.py",
        "parquet_sha256": sha256(OUT),
        "env": {"python": sys.version.split()[0], "pandas": pd.__version__,
                "numpy": np.__version__, "mendeleev": mendeleev.__version__},
        "notes": [
            "a_eq_b is excluded (derivable from the A/B columns of grid_v1; this table copies no label-side information)",
            "No label column enters this table: holdout and train/val rows are structurally identical in features",
            "All features are row-wise expansions of element descriptors; interaction terms are built downstream (T07 bilinear)",
        ],
    }
    tmp = OUT_META + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    os.replace(tmp, OUT_META)

    print(f"[T04] rows={len(df)} cols={len(df.columns)} feature_cols={len(feat_cols)}")
    print(f"[T04] A={len(meta['blocks']['A'])} B={len(meta['blocks']['B'])} X={len(meta['blocks']['X'])}")
    print(f"[T04] nan_total=0 inf=0 ab_symmetry=OK(52) labels=0 const_cols={const_cols}")
    print(f"[T04] wrote {OUT} sha256={meta['parquet_sha256'][:16]}...")
    return 0


if __name__ == "__main__":
    sys.exit(main())
