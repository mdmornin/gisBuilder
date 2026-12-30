"""Mediation on county percentile ranks: how much of X's link with Y runs through M? Same method as report/mediate.js.

Three regressions share the same counties and controls:  Y ~ X (total),  M ~ X (path a),  Y ~ X + M (path b and the direct link).
Indirect = a x b, and total = direct + indirect exactly. Intervals resample
whole states, with percentiles widened for the small number of states. Writes data/mediation.json.
"""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import pandas as pd
from scipy.stats import norm, t as tdist
from common import ROOT

CONTROLS = ["fact80", "rural", "density", "age65", "black", "hispanic", "native"]


def effects(G, m, k):
    """G: cross-product matrix of [X, M1..Mm, Y, controls...]. Returns total, direct, a[], b[], rho[] (rho = correlation left between M and Y)."""
    y, C = 1 + m, list(range(2 + m, k)); s = [0] + C; f = list(range(1 + m)) + C
    fit = lambda t, p: np.linalg.lstsq(G[np.ix_(p, p)], G[p, t], rcond=None)[0]
    by, bf = fit(y, s), fit(y, f); a, rho = [], []
    for j in range(1, 1 + m):
        q = fit(j, s); a.append(q[0]); rho.append((G[j, y] - G[j, s] @ by) / np.sqrt((G[j, j] - G[j, s] @ q) * (G[y, y] - G[y, s] @ by)))
    return by[0], bf[0], np.array(a), bf[1:1 + m], np.array(rho)


def mediate(L, x, ms, y, controls=CONTROLS, within=True, boots=2000, seed=7):
    cs = [c for c in controls if c not in (x, y, *ms)]; ids = [x, *ms, y, *cs]; d = L[ids + ["st"]].dropna(); r = d[ids].rank(pct=True) * 100
    if within:
        r = r - r.groupby(d.st).transform("mean")
    else:
        r["one"] = 1.0
    k = r.shape[1]; S = np.stack([g.to_numpy().T @ g.to_numpy() for _, g in r.groupby(d.st)]); m = len(ms); t, dr, a, b, rho = effects(S.sum(0), m, k)
    rng = np.random.default_rng(seed); B = []
    for _ in range(boots):
        q = effects(np.tensordot(np.bincount(rng.integers(0, len(S), len(S)), minlength=len(S)), S, 1), m, k); B.append([q[0], q[1], *(q[2] * q[3]), (q[2] * q[3]).sum()])
    g = len(S); q = 100 * norm.sf(tdist.ppf(.975, g - 1) * np.sqrt(g / (g - 1)))  # 2.1 instead of 2.5 for 50 states: brings false alarms from 6% to 5%
    ci = np.percentile(B, [q, 100 - q], axis=0).T.tolist()
    return {"x": x, "m": list(ms), "y": y, "n": len(d), "total": float(t), "direct": float(dr), "a": a.tolist(), "b": b.tolist(), "indirect": (a * b).tolist(), "rho": rho.tolist(),
            "ci": {"total": ci[0], "direct": ci[1], "indirect": ci[2:2 + m], "all": ci[-1]}}


if __name__ == "__main__":
    L = pd.read_csv(ROOT / "data/layers.csv", dtype={"fips": str, "st": str}).set_index("fips")
    runs = {"meth_income": ("piece80", ["inc05"], "meth"), "stim_income": ("piece80", ["inc05"], "stimdeath"), "stim_many": ("piece80", ["inc05", "ba", "unshock"], "stimdeath"), "meth_many": ("piece80", ["inc05", "ba", "unshock"], "meth"),
            "steel_fent": ("metal80", ["inc05"], "fentdeath"), "shock_od": ("unshock", ["incchg"], "oddeath"), "foreclose_distress": ("foreclose", ["distress"], "stimdeath"), "factory_od": ("factloss", ["unlong"], "oddeath")}
    R = {k: mediate(L, *v) for k, v in runs.items()}; R["raw_income"] = mediate(L, "piece80", ["inc05"], "meth", [], False)
    (ROOT / "data/mediation.json").write_text(json.dumps(R), encoding="utf-8")
    p = lambda v, c: f"{v:+.3f} [{c[0]:+.3f}, {c[1]:+.3f}]"
    for k, r in R.items():
        print(k, r["x"], "->", r["m"], "->", r["y"], r["n"], "| total", p(r["total"], r["ci"]["total"]), "| direct", p(r["direct"], r["ci"]["direct"]), "| via", [p(v, c) for v, c in zip(r["indirect"], r["ci"]["indirect"])], "| a", np.round(r["a"], 3), "b", np.round(r["b"], 3), "rho", np.round(r["rho"], 2))
