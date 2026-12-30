"""Moderation checks: agreement with statsmodels, planted effects recovered, and false alarms near 5% when nothing depends on W."""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "gisbuilder"))
import numpy as np
import pandas as pd
from moderation import CONTROLS, ROOT, moderated


def sim(s, depends, G=50, n=20):
    g = np.random.default_rng(s); st = np.repeat(np.arange(G), n); N = G * n; x, w = g.normal(size=N), g.normal(size=N) + g.normal(size=G)[st]
    m = .4 * x + depends * x * w + .3 * w + g.normal(size=G)[st] + g.normal(size=N); y = .2 * x + .4 * m + .3 * w + depends * x * w + g.normal(size=N); return pd.DataFrame({"x": x, "w": w, "m": m, "y": y, "st": st.astype(str)})


def job(a):
    s, dep = a; S = sim(s, dep); one, two = moderated(S, "x", "w", "y", controls=[], boots=250, seed=s), moderated(S, "x", "w", "y", ["m"], controls=[], boots=250, seed=s)
    out = lambda c: c[0] > 0 or c[1] < 0
    return out(one["ci"]["diff"][0]), out(two["ci"]["diff"][-1]), one["diff"][0], two["diff"][-1]


if __name__ == "__main__":
    import statsmodels.api as sm
    L = pd.read_csv(ROOT / "data/layers.csv", dtype={"fips": str, "st": str}).set_index("fips"); r = moderated(L, "piece80", "rural", "stimdeath", ["inc05"], boots=5); o = moderated(L, "piece80", "rural", "stimdeath", boots=5)
    cs = [c for c in CONTROLS if c != "rural"]
    def ranks(ids):
        d = L[ids + ["st"]].dropna(); k = d[ids].rank(pct=True) * 100; k["xw"] = (k.piece80 - 50) * (k.rural - 50) / 50
        if "inc05" in ids: k["mw"] = (k.inc05 - 50) * (k.rural - 50) / 50
        return k, pd.get_dummies(d.st, dtype=float)
    ols = lambda k, D, y, xs: sm.OLS(k[y], pd.concat([k[xs], D], axis=1)).fit().params
    k, D = ranks(["piece80", "stimdeath", "rural"] + cs); q = ols(k, D, "stimdeath", ["piece80", "rural", "xw"] + cs); assert np.allclose([o["low"][0], o["high"][0]], [q.piece80 - .6 * q.xw, q.piece80 + .6 * q.xw])
    k, D = ranks(["piece80", "inc05", "stimdeath", "rural"] + cs); a, b = ols(k, D, "inc05", ["piece80", "rural", "xw"] + cs), ols(k, D, "stimdeath", ["piece80", "inc05", "rural", "xw", "mw"] + cs)
    assert np.allclose(r["high"][1], (a.piece80 + .6 * a.xw) * (b.inc05 + .6 * b.mw)) and np.allclose(r["low"][1], (a.piece80 - .6 * a.xw) * (b.inc05 - .6 * b.mw)); print("matches statsmodels with state dummies")
    with ProcessPoolExecutor(6) as ex:
        z = np.array(list(ex.map(job, [(i, 0) for i in range(1200)], chunksize=50)), float); p = np.array(list(ex.map(job, [(i, .2) for i in range(60)], chunksize=10)), float)
    print("nothing depends on W: false alarms, moderation %.3f, moderated mediation %.3f; average difference %+.4f, %+.4f" % tuple(z.mean(0))); print("planted dependence: found in %.2f and %.2f of runs; average difference %+.3f, %+.3f" % tuple(p.mean(0)))
    assert z[:, :2].mean(0).max() < .07 and p[:, :2].mean(0).min() > .9 and p[:, 2:].min() > 0
