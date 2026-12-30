"""Case study: did counties built on factory piecework end up with more stimulant deaths and meth use?

Deaths: negative binomial regression in which a suppressed count enters as "somewhere from 1 to 9".
Survey use: weighted least squares on log prevalence across the 391 NSDUH regions, not counties, so nothing is counted twice.
Standard errors allow counties in one state to be related. Writes data/casestudy.json.
"""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.special import gammaln
from scipy.stats import t as tdist
from common import ROOT
from sources import incentive, industry_shares, nsduh_crosswalk, nsduh_regions, wonder_raw

L = pd.read_csv(ROOT / "data/layers.csv", dtype={"fips": str, "st": str}).set_index("fips")
PLACE = ["rural", "density", "age65", "black", "hispanic", "native"]
NOW = ["childpov", "income", "ba", "lfp", "unemp"]
SPECS = [("Unadjusted", [], False), ("+ factory jobs in 1980", ["fact80"], False), ("+ rurality, age, race and ethnicity", ["fact80"] + PLACE, False),
         ("+ comparing within states only", ["fact80"] + PLACE, True), ("+ today's poverty, income, education, jobs", ["fact80"] + PLACE + NOW, True)]
MAIN = 3
cap = lambda s: s.clip(upper=s.quantile(.99))
unit = lambda s: cap(s) / 10  # effects are per 10 points of all jobs


class NB:
    """Negative binomial with interval-censored counts, fitted by Newton's method."""
    Y = np.arange(1, 10)

    def __init__(self, y, cens, offset, alpha):
        self.y, self.c, self.o, self.a = np.where(cens, 0, y), cens, offset, alpha

    def pieces(self, eta):
        a, mu = self.a, np.exp(np.clip(eta, -30, 30)); q = 1 + a * mu
        s, h = (self.y - mu) / q, -mu * (1 + a * self.y) / q ** 2
        m = mu[self.c][:, None]; qq = 1 + a * m
        lp = gammaln(self.Y + 1 / a) - gammaln(1 / a) - gammaln(self.Y + 1) + self.Y * np.log(a * m / qq) - np.log(qq) / a
        top = lp.max(1, keepdims=True); p = np.exp(lp - top); tot = p.sum(1, keepdims=True); p /= tot
        s1 = (self.Y - m) / qq; es = (p * s1).sum(1)
        s[self.c], h[self.c] = es, (p * (-m * (1 + a * self.Y) / qq ** 2 + s1 ** 2)).sum(1) - es ** 2
        y = self.y
        ll = gammaln(y + 1 / a) - gammaln(1 / a) - gammaln(y + 1) + y * np.log(a * mu / q) - np.log(q) / a
        ll[self.c] = (top + np.log(tot))[:, 0]
        return s, h, ll.sum()

    def fit(self, X):
        b = np.zeros(X.shape[1]); b[0] = np.log(1e-4)
        s, h, ll = self.pieces(X @ b + self.o)
        for _ in range(60):
            H = (X * -np.minimum(h, -1e-9)[:, None]).T @ X
            step = np.linalg.solve(H + 1e-8 * np.eye(len(b)) * np.trace(H) / len(b), X.T @ s); f = 1.
            while True:
                s2, h2, l2 = self.pieces(X @ (b + f * step) + self.o)
                if l2 >= ll - 1e-7 or f < 1e-4:
                    break
                f /= 2
            b, s, h, d, ll = b + f * step, s2, h2, abs(l2 - ll), l2
            if d < 1e-7:
                break
        self.b, self.s, self.h, self.ll = b, s, h, ll
        return self

    def cov(self, X, g):
        return sandwich(X, self.s, -self.h, g)


def sandwich(X, s, w, g):
    A = np.linalg.pinv((X * w[:, None]).T @ X)
    U = pd.DataFrame(X * s[:, None]).groupby(g).sum().to_numpy(); G = len(U)
    return A @ (U.T @ U) @ A * G / (G - 1)


def design(d, xs, fe):
    Z = pd.DataFrame({x: d[x] if x in RAWX else (d[x] - d[x].mean()) / d[x].std() for x in xs})
    if fe:
        k = pd.get_dummies(d.st, dtype=float); Z = pd.concat([Z, k.drop(columns=k.columns[0])], axis=1)
    return np.column_stack([np.ones(len(Z)), Z.to_numpy(float)])


RAWX = {"x", "fact80"}


def frame(outcome):
    d = L.join(wonder_raw(outcome))
    d = d[(d.py > 0) & d[["piece80", "fact80"] + PLACE + NOW].notna().all(axis=1)].copy()
    d["fact80"] = d.fact80 / 10
    # single-county states have nothing to compare within, and a state fitted alone would be uninformative
    return d[d.groupby("st").st.transform("size") > 1]


def alpha_for(d, X):
    f = lambda la: -NB(d.deaths.fillna(0).to_numpy(), d.suppressed.to_numpy(), np.log(d.py.to_numpy()), np.exp(la)).fit(X).ll
    return float(np.exp(minimize_scalar(f, bounds=(-5, 1.5), method="bounded", options={"xatol": .02}).x))


def fit(d, x, xs, fe, alpha):
    d = d.assign(x=x.reindex(d.index)); d = d[d.x.notna()]
    X = design(d, ["x"] + xs, fe)
    m = NB(d.deaths.fillna(0).to_numpy(), d.suppressed.to_numpy(), np.log(d.py.to_numpy()), alpha).fit(X)
    return m, X, d


def row(b, se, G, n, **k):
    q = tdist.ppf(.975, G - 1)
    return dict(k, rr=float(np.exp(b)), lo=float(np.exp(b - q * se)), hi=float(np.exp(b + q * se)), p=float(2 * tdist.sf(abs(b / se), G - 1)), n=int(n))


def deaths(outcome, x, specs=SPECS, alpha=None, fact="fact80"):
    d = frame(outcome); d["fact80"] = L[fact].reindex(d.index) / 10; d = d[d.fact80.notna()]; out = []
    a = alpha or alpha_for(d, design(d.assign(x=x.reindex(d.index)).dropna(subset=["x"]), ["x"] + specs[-1][1], specs[-1][2]))
    for name, xs, fe in specs:
        m, X, e = fit(d, x, xs, fe, a); V = m.cov(X, e.st.to_numpy())
        r = row(m.b[1], np.sqrt(V[1, 1]), e.st.nunique(), len(e), spec=name)
        if "fact80" in xs:
            r["fact"] = row(m.b[2], np.sqrt(V[2, 2]), e.st.nunique(), len(e))
        out.append(r)
    return out, a


def regions(outcome, x):
    """Population-weighted region averages of the county measures, against the survey estimate for the region."""
    c, r = nsduh_crosswalk(), nsduh_regions(); need = ["fact80"] + PLACE + NOW
    d = c.merge(L.assign(x=x), left_on="fips", right_index=True); d = d[d[["x", "pop"] + need].notna().all(axis=1)]
    w = d["w"] * d["pop"]; g = d[["x"] + need].mul(w, axis=0).groupby(d.region).sum().div(w.groupby(d.region).sum(), axis=0)
    g["pop"], g["st"], g["y"] = w.groupby(d.region).sum(), d.groupby("region").st.first(), np.log(pd.to_numeric(r[outcome]).reindex(g.index))
    g["fact80"] /= 10; g = g[g.groupby("st").st.transform("size") > 1]; out = []
    for name, xs, fe in SPECS:
        X, W = design(g, ["x"] + xs, fe), np.sqrt(g["pop"].to_numpy()); W = W / W.mean()  # square-root weights: big regions count more, not everything
        A = (X * W[:, None]).T @ X; b = np.linalg.solve(A, X.T @ (W * g.y)); s = W * (g.y - X @ b).to_numpy()
        V = sandwich(X, s, W, g.st.to_numpy()); out.append(row(b[1], np.sqrt(V[1, 1]), g.st.nunique(), len(g), spec=name))
    return out


if __name__ == "__main__":
    R = {}
    x = unit(L.piece80)
    R["unit"] = "per 10 points of all 1980 jobs"
    R["stim"], a = deaths("stimulants", x); R["alpha"] = a
    R["fent"], af = deaths("synthetic_opioids", x)
    R["meth"], R["cocaine"], R["dud"] = regions("METAMYR", x), regions("COCYR", x), regions("UD5ILAN", x)
    main = [SPECS[MAIN]]
    R["variants"] = []
    for k, n, fact in [("piece80", "All piece-rate industries", "fact80"), ("piece80doc", "Documented industries only", "fact80"), ("sewn80", "Clothing, textiles and shoes", "fact80"),
                       ("metal80", "Steel and foundries", "fact80"), ("truck16", "Trucking, 2016", "fact16"), ("meat16", "Meat and poultry plants, 2016", "fact16")]:
        for o, on, al in [("stimulants", "stim", a), ("synthetic_opioids", "fent", af)]:
            R["variants"].append(dict(deaths(o, unit(L[k]), main, al, fact)[0][0], name=n, outcome=on))

    # dose response: counties grouped by exposure
    d = frame("stimulants"); e = L.piece80.reindex(d.index); cut = [-1, .1, 1, 3, 6, 12, 100]
    names = ["under 0.1%", "0.1-1%", "1-3%", "3-6%", "6-12%", "over 12%"]
    b = pd.cut(e, cut, labels=False); D = pd.get_dummies(b, dtype=float).drop(columns=0)
    X0 = design(d, ["fact80"] + PLACE, True); X = np.column_stack([X0[:, :1], D.to_numpy(), X0[:, 1:]])
    m = NB(d.deaths.fillna(0).to_numpy(), d.suppressed.to_numpy(), np.log(d.py.to_numpy()), a).fit(X); V = m.cov(X, d.st.to_numpy())
    R["dose"] = [{"name": names[0], "rr": 1, "lo": 1, "hi": 1, "n": int((b == 0).sum())}] + [
        dict(row(m.b[1 + i], np.sqrt(V[1 + i, 1 + i]), d.st.nunique(), (b == i + 1).sum()), name=names[i + 1]) for i in range(5)]

    # shuffle test: deal the pay table's percentages out to the wrong industries and refit
    S, t = industry_shares(1980).reindex(L.index), incentive().set_index("industry").incentive_pct / 100
    rng, z = np.random.default_rng(1982), []
    real = fit(d, x, *main[0][1:], a); treal = real[0].b[1] / np.sqrt(real[0].cov(real[1], real[2].st.to_numpy())[1, 1])
    for _ in range(int(sys.argv[1]) if len(sys.argv) > 1 else 400):
        m, X, q = fit(d, unit(S @ pd.Series(rng.permutation(t.to_numpy()), t.index)), *main[0][1:], a)
        z.append(m.b[1] / np.sqrt(m.cov(X, q.st.to_numpy())[1, 1]))
    z = np.array(z); R["shuffle"] = {"t": float(treal), "null": np.round(z, 2).tolist(), "p": float((1 + (abs(z) >= abs(treal)).sum()) / (1 + len(z)))}

    # leave one industry out
    nat = (S.mul(L["pop"], axis=0).sum() / L["pop"].sum() * t).sort_values(ascending=False); R["loo"] = []
    for k in nat.index[:8]:
        m, X, q = fit(d, unit(S.drop(columns=k) @ t.drop(k)), *main[0][1:], a)
        R["loo"].append(row(m.b[1], np.sqrt(m.cov(X, q.st.to_numpy())[1, 1]), q.st.nunique(), len(q), name=k))
    R["counts"] = {"counties": len(d), "suppressed": int(d.suppressed.sum()), "deaths_shown": int(d.deaths[d.deaths >= 10].sum()), "shown": int((d.deaths >= 10).sum())}
    (ROOT / "data/casestudy.json").write_text(json.dumps(R), encoding="utf-8")
    f = lambda r: f"{r['rr']:.2f} [{r['lo']:.2f}, {r['hi']:.2f}] p={r['p']:.3f} n={r['n']}"
    for k in ("stim", "fent", "meth", "cocaine", "dud"):
        print(k); [print("   ", r["spec"], f(r), "| factory:", f(r["fact"]) if "fact" in r else "") for r in R[k]]
    [print(r["outcome"], r["name"], f(r)) for r in R["variants"]]; [print("dose", r["name"], round(r["rr"], 2), round(r["lo"], 2), round(r["hi"], 2), r["n"]) for r in R["dose"]]
    print("shuffle", R["shuffle"]["t"], R["shuffle"]["p"], np.percentile(z, [2.5, 50, 97.5])); [print("loo", r["name"], f(r)) for r in R["loo"]]; print(R["counts"], a, af)
