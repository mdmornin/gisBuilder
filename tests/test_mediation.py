"""Mediation checks: exact split, agreement with statsmodels, and recovery of planted paths in simulated states."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "gisbuilder"))
import numpy as np
import pandas as pd
import statsmodels.api as sm
from mediation import CONTROLS, mediate, ROOT

L = pd.read_csv(ROOT / "data/layers.csv", dtype={"fips": str, "st": str}).set_index("fips")
r = mediate(L, "piece80", ["inc05", "ba"], "stimdeath", boots=50); assert abs(r["total"] - r["direct"] - sum(r["indirect"])) < 1e-9
ids = ["piece80", "inc05", "ba", "stimdeath"] + CONTROLS; d = L[ids + ["st"]].dropna(); k = d[ids].rank(pct=True) * 100; D = pd.get_dummies(d.st, dtype=float)
ols = lambda y, xs: sm.OLS(k[y], pd.concat([k[xs], D], axis=1)).fit().params
t, f, a = ols("stimdeath", ["piece80"] + CONTROLS), ols("stimdeath", ["piece80", "inc05", "ba"] + CONTROLS), ols("inc05", ["piece80"] + CONTROLS)
assert np.allclose([r["total"], r["direct"], r["indirect"][0]], [t.piece80, f.piece80, a.piece80 * f.inc05]); print("matches statsmodels with state dummies")
# planted: X -> M (.5), M -> Y (.4), X -> Y (.2), plus state shocks shared by all three
hit, est = [], []
for s in range(60):
    g = np.random.default_rng(s); st = np.repeat(np.arange(50), 40); u = g.normal(size=(50, 3))[st]; x = u[:, 0] + g.normal(size=2000); m = .5 * x + u[:, 1] + g.normal(size=2000); y = .2 * x + .4 * m + u[:, 2] + g.normal(size=2000)
    S = pd.DataFrame({"x": x, "m": m, "y": y, "st": st.astype(str)})
    big = mediate(S, "x", ["m"], "y", [], boots=300, seed=s); est.append(big["indirect"][0] / big["total"]); hit.append(big["ci"]["indirect"][0])
truth = .5 * .4 / (.2 + .5 * .4); print(f"share through M: planted {truth:.2f}, recovered {np.mean(est):.2f}"); assert abs(np.mean(est) - truth) < .05
def null_rate(seed0, sims=600, G=50):  # no path from X to M: the interval should miss zero about 5% of the time
    from scipy.stats import norm, t as tdist
    q, miss = 100 * norm.sf(tdist.ppf(.975, G - 1) * np.sqrt(G / (G - 1))), 0
    for s in range(sims):
        g = np.random.default_rng(seed0 + s); st = np.repeat(np.arange(G), 20); x, m = g.normal(size=1000), g.normal(size=1000) + g.normal(size=G)[st]; y = .3 * x + .4 * m + g.normal(size=1000)
        r = pd.DataFrame({"x": x, "m": m, "y": y}).rank(pct=True) * 100; r = (r - r.groupby(st).transform("mean")).to_numpy().reshape(G, 20, 3)
        B = np.tensordot(g.multinomial(G, np.ones(G) / G, 600), np.einsum("gni,gnj->gij", r, r), 1)  # state cross-products, resampled
        ab = B[:, 0, 1] / B[:, 0, 0] * (B[:, 0, 0] * B[:, 1, 2] - B[:, 0, 1] * B[:, 0, 2]) / (B[:, 0, 0] * B[:, 1, 1] - B[:, 0, 1] ** 2)
        miss += np.prod(np.percentile(ab, [q, 100 - q])) > 0
    return miss / sims


from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(4) as ex:
    rate = np.mean(list(ex.map(null_rate, [1000, 2000, 3000, 4000])))
print(f"false alarms with no path, 2,400 simulations: {rate:.3f}"); assert rate < .065
