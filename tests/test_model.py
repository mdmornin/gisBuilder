"""Does the censored model recover a known answer, and do its errors match a bootstrap? Run: python -I tests/test_model.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "gisbuilder"))
import numpy as np
from casestudy import L, NB, SPECS, MAIN, design, fit, frame, unit

rng = np.random.default_rng(0)
d = frame("stimulants"); x = unit(L.piece80); a, xs, fe = .2, *SPECS[MAIN][1:]
m, X, e = fit(d, x, xs, fe, a); off = np.log(e.py.to_numpy()); g = e.st.to_numpy()

# 1. simulate deaths on the real counties with a true rate ratio of 1.20, hide 1-9 as CDC does, and refit
b = m.b.copy(); b[1] = np.log(1.2); mu = np.exp(X @ b + off); est, cover = [], []
for _ in range(60):
    y = rng.negative_binomial(1 / a, 1 / (1 + a * mu)); c = (y > 0) & (y < 10)
    f = NB(y, c, off, a).fit(X); se = np.sqrt(f.cov(X, g)[1, 1]); est.append(f.b[1]); cover.append(abs(f.b[1] - b[1]) < 2.01 * se)
print(f"true 1.200, recovered {np.exp(np.mean(est)):.3f}; 95% interval covers {np.mean(cover):.0%}; hidden {c.mean():.0%}")
assert abs(np.exp(np.mean(est)) - 1.2) < .015 and np.mean(cover) > .83

# 2. resample whole states and compare with the formula-based standard error
states = np.unique(g); idx = {s: np.flatnonzero(g == s) for s in states}; boot = []
yy, cc = e.deaths.fillna(0).to_numpy(), e.suppressed.to_numpy()
for _ in range(120):
    k = np.concatenate([idx[s] for s in rng.choice(states, len(states))]); q = e.iloc[k]
    boot.append(NB(yy[k], cc[k], off[k], a).fit(design(q, ["x"] + xs, fe)).b[1])
se = np.sqrt(m.cov(X, g)[1, 1]); print(f"standard error: formula {se:.4f}, bootstrap {np.std(boot):.4f}")
assert .7 < se / np.std(boot) < 1.4
print("ok")
