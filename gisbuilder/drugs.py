"""Alcohol and drug layers that need more than a column lookup. Same contract as sources.py: {field: Series indexed by county}."""
import json
import zipfile
import numpy as np
import pandas as pd
from common import RAW, decode, fips

A = RAW / "alcohol"


def people(year=2023):
    """Residents by county. The 2023 file reports Connecticut by planning region, so its counties take their 2020 figure."""
    f = lambda n, c: (lambda d: d[d.COUNTY > 0].set_axis(fips(d[d.COUNTY > 0].STATE.astype(str).str.zfill(2) + d[d.COUNTY > 0].COUNTY.astype(str).str.zfill(3)).values)[c].groupby(level=0).sum())(pd.read_csv(RAW / f"trends/{n}.csv", encoding="latin-1"))
    if year <= 2020:
        return f("pop1020", f"POPESTIMATE{year}")
    a, b = f("pop2023", f"POPESTIMATE{year}"), f("pop1020", "POPESTIMATE2020")
    a = a[a.index.str[:2] != "09"]; return pd.concat([a, b[~b.index.isin(a.index)]])


# ---------- deaths caused by alcohol ----------
def alcohol_counts(first, last):
    """County by year: deaths (NaN where hidden), whether the count is hidden (1 to 9 deaths), and population."""
    d = pd.read_csv(A / "alcohol_deaths_county.txt", sep="\t", dtype=str); d = d[d["County Code"].notna()]; y = d["Year Code"].astype(int); d = d.assign(y=y)[y.between(first, last)]
    d["f"], d["n"], d["py"] = fips(d["County Code"]).values, pd.to_numeric(d.Deaths, errors="coerce"), pd.to_numeric(d.Population, errors="coerce"); d["s"] = d.Deaths.eq("Suppressed")
    d = d[d.py.gt(0) & (d.n.notna() | d.s)]; return d.drop_duplicates(["f", "y"])


def alcohol_rate(first, last, every=False):
    """Yearly alcohol-caused deaths per 100,000 over a span of years, from CDC WONDER counts.

    WONDER hides yearly counts of 1 to 9. Averaging only the visible years would overstate small counties, so each county gets one
    underlying rate, estimated from all its years: visible counts as they are, hidden ones as "between 1 and 9". Rates are drawn toward the
    state's typical county where there is little data. Counties not certain to have had 10 deaths over the span are left out.
    Returns the rates and the expected deaths per state, for checking against WONDER's own state totals."""
    from scipy.stats import gamma, poisson
    d = alcohol_counts(first, last); trend = d.assign(n=d.n.fillna(4.5)).groupby("y")[["n", "py"]].sum(); trend = trend.n / trend.py; trend /= trend.mean()
    grid = np.exp(np.linspace(np.log(.3), np.log(400), 260)) / 1e5; mu = np.outer(d.py * d.y.map(trend), grid)
    ll = np.where(d.s.values[:, None], np.log(np.maximum(poisson.cdf(9, mu) - np.exp(-mu), 1e-300)), poisson.logpmf(d.n.fillna(0).values[:, None], mu))
    L = pd.DataFrame(ll).groupby(d.f.values).sum(); st = L.index.str[:2]; X = L.to_numpy(); top = X.max(axis=1, keepdims=True); X = np.exp(X - top)
    step = np.gradient(grid); means = np.exp(np.linspace(np.log(3), np.log(80), 70)) / 1e5
    prior = lambda k: (lambda p: p / p.sum(axis=1, keepdims=True))(np.array([gamma.pdf(grid, k, scale=m / k) * step for m in means]))
    best = None
    for k in (1.5, 2, 3, 4, 6, 8, 12, 16):
        P = prior(k); M = np.log(X @ P.T); s = pd.DataFrame(M).groupby(st).sum(); v = s.max(axis=1).sum()
        if best is None or v > best[0]:
            best = (v, P, s.to_numpy().argmax(axis=1), list(s.index))
    _, P, arg, states = best; w = X * P[[arg[states.index(s)] for s in st]]; r = pd.Series((w @ grid) / w.sum(axis=1), L.index)
    g = d.groupby("f"); sure = g.n.sum() + g.s.sum(); exp = (d.f.map(r) * d.py * d.y.map(trend)).groupby(d.f.str[:2]).sum()
    return 1e5 * r if every else (1e5 * r).where(sure >= 10), exp


def alcohol_all(first, last):
    """Estimates for every county, for averages over many counties only. Never publish these one by one."""
    return alcohol_rate(first, last, True)[0]


# ---------- roads, bars, pills, treatment ----------
def drunk_driving(first=2019, last=2024):
    """Deaths in crashes where a driver was over the limit (0.08), by county of the crash. FARS estimates missing alcohol tests ten times over; the mean is used."""
    out = 0
    for y in range(first, last + 1):
        z = zipfile.ZipFile(RAW / f"fars/{y}.zip"); part = lambda n: next(i for i in z.namelist() if i.lower().split("/")[-1] == n)
        read = lambda n: pd.read_csv(z.open(part(n)), encoding="latin-1", low_memory=False).rename(columns=lambda c: c.replace("ï»¿", "").replace("\ufeff", "").strip('"')).set_index("ST_CASE")
        a, v = read("accident.csv"), read("midrvacc.csv"); share = (v[[c for c in v if c[0] == "A" and c[1:].isdigit()]] >= 8).groupby(level=0).any().mean(axis=1)
        k = fips(a.STATE.astype(str).str.zfill(2) + a.COUNTY.astype(str).str.zfill(3)).values
        out = (a.FATALS * share.reindex(a.index).fillna(0)).groupby(k).sum().add(out, fill_value=0)
    p = people(); return (1e5 * out.reindex(p.index).fillna(0) / p / (last + 1 - first)).where(p >= 5000), out


def bars():
    """Bars and taverns (NAICS 722410) in 2016, the last year the Census published every county's count. A county without a row has none."""
    z = zipfile.ZipFile(RAW / "cbp/2016.zip"); d = pd.read_csv(z.open(z.namelist()[0]), dtype={"fipstate": str, "fipscty": str, "naics": str}, usecols=["fipstate", "fipscty", "naics", "est"])
    d = d[d.naics.eq("722410") & d.fipscty.ne("999")]; n = d.est.groupby(fips(d.fipstate + d.fipscty).values).sum(); p = people(2016); return 1e4 * n.reindex(p.index).fillna(0) / p, n


def pills():
    """Oxycodone and hydrocodone pills shipped to pharmacies and practices, per resident per year, 2006-14."""
    d, q = pd.read_csv(A / "county_annual14.csv", dtype={"countyfips": str}), pd.read_csv(A / "pop_counties_20062014.csv", dtype={"countyfips": str})
    d, q = (x[x.countyfips.notna()] for x in (d, q)); n = d.DOSAGE_UNIT.groupby(fips(d.countyfips).values).sum(); p = q.population.groupby(fips(q.countyfips).values).sum(); return (n / p).where(p > 0), n


def treatment():
    """Substance use treatment centers per 100,000 residents, and those that give buprenorphine or methadone, from SAMHSA's findtreatment.gov list."""
    from shapely import STRtree, points
    from shapely.geometry import MultiPolygon, Polygon
    rows = {}
    for f in sorted((RAW / "treatment").glob("p*.json")):
        for r in json.loads(f.read_text(encoding="utf-8"))["rows"]:
            s = {x["f2"]: x["f3"] for x in r["services"]}
            if "Substance use treatment" in s.get("TC", "") and r["longitude"]:
                rows[(r["name1"], r["name2"], r["street1"], r["zip"])] = (float(r["longitude"]), float(r["latitude"]), any(m in s.get("OM", "") for m in ("Buprenorphine used", "Methadone used")))
    t = pd.DataFrame(rows.values(), columns=["x", "y", "med"]); g = {k: MultiPolygon([Polygon(p[0], p[1:]) for p in v]) for k, v in decode(json.loads((RAW / "geo/counties-10m.json").read_text(encoding="utf-8")), "counties").items() if v}
    k = list(g); i = STRtree([g[c].buffer(0) for c in k]).query_nearest(points(t.x, t.y), max_distance=.1, all_matches=False); t.loc[i[0], "f"] = [k[j] for j in i[1]]
    n, p = t.dropna(subset="f").groupby("f").med.agg(["size", "sum"]), people(); return 1e5 * n["size"].reindex(p.index).fillna(0) / p, 1e5 * n["sum"].reindex(p.index).fillna(0) / p, t


def provisional():
    """Overdose deaths in calendar years 2023 and 2025, from CDC's provisional county counts. Counts of 1 to 9 are hidden."""
    d = pd.read_csv(RAW / "injury/provisional_od.csv", dtype={"fips": str}); d = d[d.month == 12]
    return d.assign(f=fips(d.fips).values).pivot_table(index="f", columns="year", values="provisional_drug_overdose", aggfunc="first")


def drugs(fields):
    od, p = provisional(), people(); both = od[(od[2023] >= 20) & (od[2025] >= 20)]; memo = {}
    one = lambda k, f: memo.setdefault(k, f())
    now, then = (lambda: one("now", lambda: alcohol_rate(2018, 2024))[0]), (lambda: one("then", lambda: alcohol_rate(1999, 2005))[0])
    how = {"alcdeath": now, "alcchg": lambda: now() - then(), "drunkdrive": lambda: drunk_driving()[0], "bars": lambda: bars()[0], "pills": lambda: pills()[0],
           "txcenters": lambda: one("tx", treatment)[0], "txmed": lambda: one("tx", treatment)[1], "od25": lambda: (1e5 * od[2025] / p).where(od[2025] >= 10), "odchg": lambda: 100 * (both[2025] / both[2023] - 1)}
    return {f: how[f]() for f in fields}
