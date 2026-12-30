"""Class and overdose deaths: by schooling, job, race and marriage for people, and by income for places. Writes data/class.json.

People are ages 25-64. Rates are standardised to the 2024 age and sex mix. Unknown schooling (3-6% of deaths) is spread
in proportion to known schooling within year, age, sex and race. 2020 population is the mean of 2019 and 2021, and 2025 uses 2024.
"""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import pandas as pd
from common import INTERIM, ROOT
from sources import od_history

T = INTERIM / "mortality"; E, AGES, YEARS, RECENT = ["<HS", "HS", "SC", "BA"], list(range(25, 65, 5)), list(range(2006, 2026)), range(2021, 2026)
JOBS = {11: (1, "Management"), 13: (2, "Business and finance"), 15: (3, "Computing and math"), 17: (4, "Architecture and engineering"), 19: (5, "Science"), 21: (6, "Community and social services"),
        23: (7, "Legal"), 25: (8, "Education and libraries"), 27: (9, "Arts, media and sports"), 29: (10, "Doctors, nurses, technicians"), 31: (11, "Healthcare support"), 33: (12, "Police, fire and security"),
        35: (13, "Food preparation and serving"), 37: (14, "Cleaning and grounds"), 39: (15, "Personal care"), 41: (16, "Sales"), 43: (17, "Office support"), 45: (18, "Farming and fishing"),
        47: (19, "Construction and extraction"), 49: (20, "Installation and repair"), 51: (21, "Factory production"), 53: (22, "Transport and moving")}
NAMED = {"Waiters": ["4110"], "Construction laborers": ["6260"], "Roofers": ["6515"], "House painters": ["6420", "6410"], "Carpenters": ["6230"], "Cooks": ["4020"], "Hairdressers": ["4510"], "Cashiers": ["4720"],
         "Truck and delivery drivers": ["9130"], "Registered nurses": ["3255"], "Accountants": ["0800"], "Elementary and middle school teachers": ["2310"]}


def load(name, **kw):
    d = pd.concat([pd.read_csv(f, keep_default_na=False, low_memory=False, **kw) for f in sorted(T.glob(f"{name}2*.csv"))])
    if name.startswith("pop"):
        mid = d[d.year.isin([2019, 2021])].assign(year=2020, pop=lambda x: x["pop"] / 2); return pd.concat([d, mid, d[d.year == 2024].assign(year=2025)])
    d = d[d.age.astype(str) != "NA"].copy(); d["age"] = d.age.astype(int); return d


def spread(d, keys):
    g = d.groupby([*keys, "edu"]).n.sum().unstack("edu", fill_value=0).reindex(columns=[*E, "NA"], fill_value=0); k = g[E]; s = k.sum(axis=1)
    return k.mul(1 + g["NA"] / s.where(s > 0), axis=0).fillna(0)


def rates(deaths, pop, std, by=(), two=False):
    """Standardised deaths per 100,000, indexed by year, any extra keys, and schooling."""
    keys = list(dict.fromkeys(["year", "age", "sex", "race", *by])); n = spread(deaths[deaths.age.isin(AGES)], keys).stack().rename("n").reset_index(); q = pop[pop.age.isin(AGES)]
    if two:
        n["edu"], q = np.where(n.edu == "BA", "BA", "no"), q.assign(edu=np.where(q.edu == "BA", "BA", "no"))
    k = ["year", *by, "edu", "age", "sex"]; b = q.groupby(k)["pop"].sum(); r = n.groupby(k).n.sum().reindex(b.index, fill_value=0) / b * 1e5
    w = pd.Series([std[(i[-2], i[-1])] for i in r.index], r.index); lev = list(range(len(k) - 2)); return (r * w).groupby(level=lev).sum() / w.groupby(level=lev).sum()


def places():
    """Survey regions in fifths by income (equal population): drug use beside deaths, with ranges from resampling states."""
    d = pd.read_csv(ROOT / "data/layers.csv", dtype={"fips": str, "st": str}).set_index("fips"); d = d[d["pop"] > 0]; cols = ["income", "dud", "opmisuse", "meth", "cocaine", "oddeath"]
    mean = lambda g, c: np.average(g.loc[g[c].notna(), c], weights=g.loc[g[c].notna(), "pop"]) if g[c].notna().any() else np.nan
    g = d.groupby(["st", (d.dud * 1e5 + d.meth * 1e3 + d.cocaine + d.halluc / 7).round(6).rename("r")]); reg = pd.DataFrame({c: g.apply(lambda x: mean(x, c)) for c in cols}); reg["pop"] = g["pop"].sum(); reg = reg.dropna().reset_index()

    def fifths(x):
        x = x.sort_values("income"); q = np.minimum((x["pop"].cumsum() / x["pop"].sum() * 5).astype(int), 4).to_numpy(); w = np.bincount(q, x["pop"], 5); return {c: np.bincount(q, x[c] * x["pop"], 5) / w for c in cols}
    base = fifths(reg); rng = np.random.default_rng(1); st = {s: x for s, x in reg.groupby("st")}; names, boot = list(st), []
    for _ in range(1000):
        t = fifths(pd.concat([st[names[i]] for i in rng.integers(0, len(names), len(names))])); boot.append([t["dud"][0] / t["dud"][4], t["oddeath"][0] / t["oddeath"][4]])
    lo, hi = np.percentile(boot, [2.5, 97.5], axis=0); od = od_history().reindex(d.index); inc = d.inc05.dropna().sort_values(); q = np.minimum((d["pop"][inc.index].cumsum() / d["pop"][inc.index].sum() * 5).astype(int), 4)
    line = lambda k: [round(float(np.average(od.loc[f, y], weights=d["pop"][f])), 2) for y in od for f in [[i for i in q.index[q == k] if not np.isnan(od.loc[i, y])]]]
    return {"n": len(reg), "fifths": {c: [round(float(v), 3) for v in base[c]] for c in cols}, "ratio": {c: [round(float(base[c][0] / base[c][4]), 2), round(float(lo[i]), 2), round(float(hi[i]), 2)] for i, c in enumerate(("dud", "oddeath"))},
            "years": [int(y) for y in od], "poor": line(0), "rich": line(4)}


def climb():
    """Counties sorted into thirds by income and by how far children from poor families rose, with average overdose deaths, plus the same link with controls.
    Models: log rate on county ranks, state effects, weighted by the square root of population, intervals clustered by state."""
    import statsmodels.api as sm
    d = pd.read_csv(ROOT / "data/layers.csv", dtype={"fips": str, "st": str}).set_index("fips"); d["od99"] = od_history()[1999].reindex(d.index); d = d[d["pop"] > 0]; ctl = ["rural", "density", "age65", "black", "hispanic", "native"]
    e = d.dropna(subset=["mobility", "income", "oddeath"]).copy(); cut = lambda c, k: pd.qcut(e[c].rank(), k, labels=False); e["i"], e["m"] = cut("income", 3), cut("mobility", 3)
    grid = [[[round(float(np.average(g.oddeath, weights=g["pop"])), 1), len(g)] for m in range(3) for g in [e[(e.i == i) & (e.m == m)]]] for i in range(3)]

    def fit(y, xs):
        t = d[[*dict.fromkeys([y, *xs, *ctl, "st", "pop"])]].dropna(); t = t[t[y] > 0]; r = t[[*xs, *ctl]].rank(pct=True); X = sm.add_constant(pd.concat([(r - r.mean()) / r.std(), pd.get_dummies(t.st, drop_first=True).astype(float)], axis=1))
        f = sm.WLS(np.log(t[y]), X, weights=np.sqrt(t["pop"])).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(t.st)[0]}); ci = f.conf_int(); return {"n": len(t), **{x: [round(float(np.exp(v)), 2) for v in (f.params[x], *ci.loc[x])] for x in xs}}
    five = ["mobility", "income", "ba", "ec", "oddeath"]
    return {"grid": grid, "n": len(e), "alone": {x: fit("oddeath", [x])[x] for x in five[:4]}, "together": fit("oddeath", five[:4]), "start99": fit("od99", ["mobility", "income"]), "given99": fit("oddeath", ["mobility", "income", "od99"]), "stim": fit("stimdeath", ["mobility", "income"]), "fent": fit("fentdeath", ["mobility", "income"])}


def build():
    D, P = load("d", dtype={"marital": str}), load("pop"); D = D[D.year.isin(YEARS)]; od = D[D.cause == "od"]
    std = P[(P.year == 2024) & P.age.isin(AGES)].groupby(["age", "sex"])["pop"].sum(); std /= std.sum(); r1 = lambda v: [round(float(x), 2) for x in v]
    sub = {"all": od, **{k: od[od.drugs.str.contains(k)] for k in "FMCHR"}, "suicide": D[D.cause == "suicide"], "alcohol": D[D.cause == "alcohol"], "other": D[D.cause == "other"]}
    lines = {}
    for k, d in sub.items():
        four, two = rates(d, P, std).unstack(), rates(d, P, std, two=True).unstack(); lines[k] = {**{e: r1(four[e]) for e in E}, "no": r1(two.no)}
    race = rates(od, P, std, ["race"]); race = race[race.index.get_level_values("year").isin(RECENT)].groupby(level=["race", "edu"]).mean().unstack()
    m = rates(od.assign(m=od.marital == "M"), P.assign(m=P.mar.astype(int) == 1), std, ["m"], two=True); m = m[m.index.get_level_values("year").isin(RECENT)].groupby(level=["m", "edu"]).mean()
    n, q = spread(od[od.age.isin(AGES)], ["year", "age", "sex"]), P[P.age.isin(AGES)].groupby(["year", "age", "sex", "edu"])["pop"].sum().unstack(); yr = lambda s: s.groupby(level="year").sum()
    tot, no, equal = yr(n.sum(axis=1)), yr(n[E[:3]].sum(axis=1)), yr(n.BA / q.BA * q.sum(axis=1))

    def cohort(a, b, y):  # people born in the same years, followed over time, so a changing student body cannot drive the gap
        ages = [g for g in range(25, 85, 5) if a <= y - g - 2 <= b]; x = spread(od[(od.year == y) & od.age.isin(ages)], ["age", "sex", "race"]).sum(); p = P[(P.year == y) & P.age.isin(ages)].groupby("edu")["pop"].sum()
        return {"year": y, "ratio": round(float(x[E[:3]].sum() / p[E[:3]].sum() / (x.BA / p.BA)), 2), "ba": round(float(p.BA / p.sum()), 3)}
    O, Q = load("occ", dtype={"occ": str, "occ2": str, "age": str}), load("popocc", dtype={"soc": str}); O = O[O.year.isin(RECENT) & O.age.isin(AGES)]; Q = Q[Q.year.isin(RECENT) & Q.age.isin(AGES)]
    aw = std.groupby(level=0).sum(); grp = pd.to_numeric(O.occ2, errors="coerce"); jobs = []
    for soc, (code, name) in JOBS.items():
        x, p = O[grp == code], Q[Q.soc == str(soc)]; a = x[x.cause == "od"].groupby("age").n.sum() / p.groupby("age")["pop"].sum() * 1e5
        jobs.append({"name": name, "rate": round(float((a * aw).sum()), 1), "ba": round(float(100 * p["pop"][p.edu == "BA"].sum() / p["pop"].sum()), 1), "share": round(float(100 * x.n[x.cause == "od"].sum() / x.n.sum()), 1), "deaths": int(x.n[x.cause == "od"].sum())})
    every = O.groupby(["age", "sex"]).apply(lambda x: x.n[x.cause == "od"].sum() / x.n.sum()); named = []
    for name, codes in NAMED.items():
        x = O[O.occ.isin(codes)]; o = x.n[x.cause == "od"].sum(); ex = sum(v * every[k] for k, v in x.groupby(["age", "sex"]).n.sum().items()); named.append({"name": name, "share": round(100 * o / x.n.sum(), 1), "adj": round(o / ex, 2), "deaths": int(o)})
    return {"years": YEARS, "lines": lines, "race": {k: r1(race.loc[k, E]) for k in race.index}, "marriage": {f"{'married' if a else 'single'}_{e}": round(float(v), 1) for (a, e), v in m.items()},
            "total": {"deaths": int(tot.sum()), "equal": int(equal.sum()), "noShare": r1(100 * no / tot), "popShare": r1(100 * (1 - yr(q.BA) / yr(q.sum(axis=1))))},
            "cohort": {"1960s": [cohort(1959, 1970, y) for y in (2010, 2015, 2019, 2022, 2025)], "1970s": [cohort(1969, 1980, y) for y in (2010, 2015, 2019, 2022, 2025)]},
            "jobs": sorted(jobs, key=lambda j: -j["rate"]), "named": sorted(named, key=lambda j: -j["share"]), "allShare": round(float(100 * O.n[O.cause == "od"].sum() / O.n.sum()), 1), "places": places(), "climb": climb()}


def facts(K):
    """Numbers for the {{name}} slots in report/body.html."""
    Y, L, F = K["years"], K["lines"]["all"], K["places"]; at = lambda e, y: L[e][Y.index(y)]; gap = lambda y: at("no", y) / at("BA", y); drop = lambda e: f"{100 * (1 - at(e, 2025) / at(e, 2023)):.0f}%"
    fold = lambda k: gap(2023) if k == "all" else K["lines"][k]["no"][Y.index(2023)] / K["lines"][k]["BA"][Y.index(2023)]; c = {j["name"]: j for j in K["jobs"]}; n = {j["name"]: j for j in K["named"]}; g = lambda y: (F["poor"][F["years"].index(y)], F["rich"][F["years"].index(y)])
    co = {r["year"]: r for r in K["cohort"]["1970s"]}; T, R = K["total"], K["race"]; iv = lambda k: f"{F['ratio'][k][0]:.2f} (95% interval {F['ratio'][k][1]:.2f} to {F['ratio'][k][2]:.2f})"
    G, M = K["climb"]["grid"], K["climb"]; pc = lambda v: f"{100 * (1 - v[0]):.0f}% (95% interval {100 * (1 - v[2]):.0f}% to {100 * (1 - v[1]):.0f}%)"
    return {"cmpoor": f"{G[0][2][0]:.0f}", "cmrich": f"{G[2][0][0]:.0f}", "cmn": f"{M['n']:,}", "cmalone": pc(M["alone"]["mobility"]), "cmtog": pc(M["together"]["mobility"]), "cminc": f"{M['together']['income'][0]:.2f} (95% interval {M['together']['income'][1]:.2f} to {M['together']['income'][2]:.2f})", "cm99": pc(M["given99"]["mobility"]),
            "cg06": f"{gap(2006):.1f}", "cg23": f"{gap(2023):.1f}", "cg25": f"{gap(2025):.1f}", "cno06": f"{at('no', 2006):.0f}", "cno23": f"{at('no', 2023):.0f}", "cno25": f"{at('no', 2025):.0f}", "cba06": f"{at('BA', 2006):.0f}", "cba23": f"{at('BA', 2023):.0f}", "cba25": f"{at('BA', 2025):.0f}",
            "cdno": drop("no"), "cdba": drop("BA"), "csh": f"{T['noShare'][Y.index(2023)]:.0f}%", "cpop": f"{T['popShare'][Y.index(2023)]:.0f}%", "cexc": f"{round((T['deaths'] - T['equal']) / 1000, -1):.0f},000", "ctot": f"{T['deaths'] / 1e6:.2f} million",
            "cfent": f"{fold('F'):.0f}", "cmeth": f"{fold('M'):.0f}", "csui": f"{fold('suicide'):.0f}", "calc": f"{fold('alcohol'):.0f}", "cwba": f"{R['White'][3]:.0f}", "cbba": f"{R['Black'][3]:.0f}", "cwlo": f"{R['White'][0]:.0f}", "cblo": f"{R['Black'][0]:.0f}", "cnlo": f"{R['AIAN'][0]:.0f}", "cnba": f"{R['AIAN'][3]:.0f}",
            "ccon": f"{c['Construction and extraction']['rate']:.0f}", "cedu": f"{c['Education and libraries']['rate']:.0f}", "cfood": f"{c['Food preparation and serving']['rate']:.0f}", "clab": f"{n['Construction laborers']['share']:.0f}%", "cwait": f"{n['Waiters']['share']:.0f}%", "cteach": f"{n['Elementary and middle school teachers']['share']:.0f}%", "call": f"{K['allShare']:.0f}%",
            "cmno": f"{K['marriage']['married_no']:.0f}", "csba": f"{K['marriage']['single_BA']:.0f}", "csno": f"{K['marriage']['single_no']:.0f}", "cmba": f"{K['marriage']['married_BA']:.0f}", "cdud": iv("dud"), "codr": iv("oddeath"), "codpct": f"{100 * (F['ratio']['oddeath'][0] - 1):.0f}%", "creg": F["n"],
            "cp99": f"{g(1999)[0]:.1f}", "cr99": f"{g(1999)[1]:.1f}", "cp24": f"{g(2024)[0]:.1f}", "cr24": f"{g(2024)[1]:.1f}", "cp19x": f"{100 * (g(2019)[0] / g(2019)[1] - 1):.0f}%", "cp24x": f"{100 * (g(2024)[0] / g(2024)[1] - 1):.0f}%",
            "cc10": f"{co[2010]['ratio']:.1f}", "cc22": f"{co[2022]['ratio']:.1f}", "ccb10": f"{100 * co[2010]['ba']:.0f}%", "ccb22": f"{100 * co[2022]['ba']:.0f}%"}


if __name__ == "__main__":
    K = build(); (ROOT / "data/class.json").write_text(json.dumps(K, separators=(",", ":")), encoding="utf-8"); L = K["lines"]["all"]
    print("no degree / degree:", {y: round(a / b, 2) for y, a, b in zip(K["years"], L["no"], L["BA"])}); print(json.dumps({k: K[k] for k in ("total", "race", "marriage", "cohort", "named", "allShare")})); print(K["places"]["ratio"], json.dumps(K["climb"]))
