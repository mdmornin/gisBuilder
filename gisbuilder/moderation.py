"""Moderation ("does the link depend on W?") and moderated mediation ("does the route through M depend on W?"). Same method as report/mediate.js.

Everything is a county percentile rank. w = (rank of W - 50) / 50, so -0.6, 0 and +0.6 are counties ranked 20, 50 and 80 on W.
  moderation           Y ~ X + W + X*W + controls                      slope of X at w = c1 + c3 w
  moderated mediation  M ~ X + W + [X*W] + controls                    a(w) = a1 + a3 w
                       Y ~ X + M + W + [X*W] + [M*W] + controls        b(w) = b1 + b3 w;  indirect(w) = a(w) b(w)
`where` = first (Hayes model 7), second (14) or every (59). Products are formed before state averages are removed. The headline test is the
difference between high-W and low-W counties, with intervals from resampling whole states. Writes data/moderation.json.
"""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import pandas as pd
from scipy.stats import norm, t as tdist
from common import ROOT
from mediation import CONTROLS

GRID, LO, HI = np.linspace(-1, 1, 21), 4, 16  # grid[4] = -0.6, grid[16] = +0.6


def fit(G, t, p):
    return np.linalg.lstsq(G[np.ix_(p, p)], G[p, t], rcond=None)[0]


def moderated(L, x, w, y, ms=(), where="every", controls=CONTROLS, within=True, boots=2000, seed=7, curves=False):
    ms = list(ms); m = len(ms); cs = [c for c in controls if c not in (x, w, y, *ms)]; ids = [x, *ms, y, w, *cs]; d = L[ids + ["st"]].dropna(); r = d[ids].rank(pct=True) * 100; c = r - 50
    iy, iw = 1 + m, 2 + m; base = r.shape[1]; r["xw"] = c[x] * c[w] / 50
    for q in ms:
        r[q + "|w"] = c[q] * c[w] / 50
    C = [iw, *range(3 + m, base)]; ixw = base; imw = [base + 1 + j for j in range(m)]
    if curves:  # allow X and W to have bent links with Y, which can otherwise pass for an interaction
        C += [r.shape[1], r.shape[1] + 1]; r["xx"], r["ww"] = c[x] ** 2 / 50, c[w] ** 2 / 50
    if within:
        r = r - r.groupby(d.st).transform("mean")
    else:
        C.append(r.shape[1]); r["one"] = 1.0
    S = np.stack([g.to_numpy().T @ g.to_numpy() for _, g in r.groupby(d.st)])

    def curve(G):  # rows: slope or direct link, then one indirect route per mediator; columns: GRID
        if not m:
            q = fit(G, iy, [0, ixw, *C]); return (q[0] + q[1] * GRID)[None]
        f, s = where in ("first", "every"), where in ("second", "every"); px = [0, *([ixw] if f else []), *C]; py = [0, *([ixw] if where == "every" else []), *range(1, 1 + m), *(imw if s else []), *C]
        q = dict(zip(py, fit(G, iy, py))); out = [q[0] + q.get(ixw, 0) * GRID]
        for j in range(m):
            a = dict(zip(px, fit(G, 1 + j, px))); out.append((a[0] + a.get(ixw, 0) * GRID) * (q[1 + j] + q.get(imw[j], 0) * GRID))
        return np.array(out)

    est = curve(S.sum(0)); rng = np.random.default_rng(seed); g = len(S); B = np.array([curve(np.tensordot(rng.multinomial(g, np.ones(g) / g), S, 1)) for _ in range(boots)])
    if m:
        est = np.vstack([est, est[1:].sum(0)]); B = np.concatenate([B, B[:, 1:].sum(1, keepdims=True)], 1)
    q = 100 * norm.sf(tdist.ppf(.975, g - 1) * np.sqrt(g / (g - 1))); pc = lambda v: np.percentile(v, [q, 100 - q], axis=0).T.tolist()
    return {"x": x, "w": w, "y": y, "m": ms, "where": where, "n": len(d), "rows": ["slope"] if not m else ["direct", *ms, "all"], "low": est[:, LO].tolist(), "mid": est[:, 10].tolist(), "high": est[:, HI].tolist(),
            "ci": {"low": pc(B[:, :, LO]), "mid": pc(B[:, :, 10]), "high": pc(B[:, :, HI]), "diff": pc(B[:, :, HI] - B[:, :, LO])}, "diff": (est[:, HI] - est[:, LO]).tolist()}


if __name__ == "__main__":
    L = pd.read_csv(ROOT / "data/layers.csv", dtype={"fips": str, "st": str}).set_index("fips")
    runs = {"piece_meth_rural": ("piece80", "rural", "meth"), "piece_meth_income": ("piece80", "inc05", "meth"), "piece_stim_income": ("piece80", "inc05", "stimdeath"), "shock_od_income": ("unshock", "inc05", "oddeath"), "shock_od_ec": ("unshock", "ec", "oddeath"),
            "foreclose_stim_ba": ("foreclose", "ba", "stimdeath"), "factory_od_ec": ("factloss", "ec", "oddeath"), "poverty_od_ec": ("childpov", "ec", "oddeath"), "unemp_od_rural": ("unlong", "rural", "oddeath"),
            "both_piece_income_meth_rural": ("piece80", "rural", "meth", ["inc05"]), "both_piece_income_stim_rural": ("piece80", "rural", "stimdeath", ["inc05"]), "both_factory_unemp_od_ec": ("factloss", "ec", "oddeath", ["unlong"]), "both_foreclose_distress_stim_ba": ("foreclose", "ba", "stimdeath", ["distress"]),
            "both_first": ("piece80", "rural", "stimdeath", ["inc05"], "first"), "both_second": ("piece80", "rural", "stimdeath", ["inc05"], "second"), "both_two": ("piece80", "rural", "stimdeath", ["inc05", "ba"])}
    R = {k: moderated(L, *v, boots=1000) for k, v in runs.items()}
    for k, v in runs.items():
        if len(v) == 3:
            c = moderated(L, *v, boots=1000, curves=True); R[k]["curved"] = {"diff": c["diff"], "ci": c["ci"]["diff"]}
    (ROOT / "data/moderation.json").write_text(json.dumps(R), encoding="utf-8")
    p = lambda v, c: f"{v:+.3f} [{c[0]:+.3f}, {c[1]:+.3f}]"
    for k, r in R.items():
        i = len(r["rows"]) - 1; print(f"{k:33s} n {r['n']} low {p(r['low'][i], r['ci']['low'][i])} high {p(r['high'][i], r['ci']['high'][i])} DIFF {p(r['diff'][i], r['ci']['diff'][i])}", "curved " + p(r["curved"]["diff"][0], r["curved"]["ci"][0]) if "curved" in r else "")
