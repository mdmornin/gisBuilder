"""Alcohol and other drugs on US death certificates, by drug, schooling, race and job. Writes data/substances.json.

Reads the same NCHS files as mortality.py, with finer causes. People are ages 25-64 and rates follow class_deaths.py.
    python gisbuilder/substances.py scan     data/interim/substances/s{year}.csv, one pass over each year's certificates
    python gisbuilder/substances.py          data/substances.json, also needs the population tables from mortality.py
"""
import collections
import csv
import json
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import pandas as pd
from class_deaths import AGES, E, JOBS, RECENT, YEARS, load, rates
from common import INTERIM, ROOT
from mortality import ALCOHOL3, ALCOHOL4, DEATH_YEARS, NCHS, OD, fetch, schooling

OUT = INTERIM / "substances"
# One letter per substance named anywhere on an overdose certificate. A death can carry several.
DRUGS = {"F": {"T404"}, "M": {"T436"}, "C": {"T405"}, "H": {"T401"}, "R": {"T402"}, "N": {"T403"}, "B": {"T424"}, "A": {"T510", "T511", "T512", "T513", "T518", "T519"},
         "G": {"T426"}, "D": {"T430", "T431", "T432"}, "P": {"T433", "T434", "T435"}}
NAMED = set().union(*DRUGS.values()) | {"T400", "T406", "T407", "T408", "T409", "T423", "T427"}


def kind(u):
    """Overdose, or which alcohol-caused death: liver disease, dependence and other drinking disorders, poisoning, or another disease."""
    if u[:3] in OD:
        return "od"
    if u[:3] == "K70":
        return "liver"
    if u[:3] == "F10":
        return "drinking"
    if u[:3] in ("X45", "X65", "Y15"):
        return "poisoning"
    return "alcother" if u[:3] in ALCOHOL3 or u in ALCOHOL4 else ""


def scan(y):
    t = collections.Counter()
    with subprocess.Popen(["unzip", "-p", str(fetch(NCHS.format(y), f"mort{y}us.zip"))], stdout=subprocess.PIPE) as p:
        for line in p.stdout:
            c = kind(line[145:149].decode("latin-1").strip())
            if not c or line[19:20] == b"4":  # 4: lived abroad
                continue
            s = line.decode("latin-1")
            if s[69] == "9" or s[70:73] == "999":
                age = "NA"
            elif s[69] != "1" or int(s[70:73]) < 15:
                continue
            else:
                age = min(int(s[70:73]) // 5 * 5, 85)
            h, r = s[483:486], s[488:490] if y >= 2018 else s[444:446]
            race = "Hisp" if h.isdigit() and 200 <= int(h) <= 299 else {"01": "White", "02": "Black", "03": "AIAN"}.get(r.strip().zfill(2), "Other")
            codes = {s[i:i + 4].strip() for i in range(343, 443, 5)}
            drugs = "".join(k for k, v in DRUGS.items() if v & codes) + ("" if c != "od" or NAMED & codes else "U")  # U: no drug named
            t[(y, age, s[68], race, schooling(s[62], s[60:62]), s[809:811] if y >= 2020 else "", c, drugs if c == "od" else "")] += 1
    with open(OUT / f"s{y}.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["year", "age", "sex", "race", "edu", "occ2", "cause", "drugs", "n"]); w.writerows([*k, v] for k, v in t.items())
    return y, sum(v for k, v in t.items() if k[6] == "od"), sum(v for k, v in t.items() if k[6] != "od")


ALCOHOL = {"alc": None, "liver": "liver", "drinking": "drinking", "poisoning": "poisoning"}


def drinking_places():
    """Survey regions in fifths by income (equal population): who drinks, and who dies of it. Ranges come from resampling states."""
    from drugs import alcohol_all
    d = pd.read_csv(ROOT / "data/layers.csv", dtype={"fips": str, "st": str}).set_index("fips"); d["death"] = alcohol_all(2018, 2024).reindex(d.index); d = d[d["pop"] > 0]
    d["reg"] = d.index.map(json.loads((ROOT / "data/reference/nsduh_region_ids.json").read_text(encoding="utf-8"))); d = d[d.reg >= 0]; cols = ["income", "alcmon", "bingens", "aud", "death"]
    mean = lambda x, c: np.average(x.loc[x[c].notna(), c], weights=x.loc[x[c].notna(), "pop"]) if x[c].notna().any() else np.nan
    g = d.groupby("reg"); R = pd.DataFrame({c: g.apply(lambda x: mean(x, c)) for c in cols}).assign(pop=g["pop"].sum(), st=g.st.first()).dropna()

    def fifths(x):
        x = x.sort_values("income"); q = np.minimum((x["pop"].cumsum() / x["pop"].sum() * 5).astype(int), 4).to_numpy(); w = np.bincount(q, x["pop"], 5); return {c: np.bincount(q, x[c] * x["pop"], 5) / w for c in cols}
    base, rng, st, boot = fifths(R), np.random.default_rng(1), {s: x for s, x in R.groupby("st")}, []; names = list(st)
    for _ in range(1000):
        t = fifths(pd.concat([st[names[i]] for i in rng.integers(0, len(names), len(names))])); boot.append([t[c][0] / t[c][4] for c in cols])
    lo, hi = np.percentile(boot, [2.5, 97.5], axis=0)
    return {"n": len(R), "fifths": {c: [round(float(v), 2) for v in base[c]] for c in cols}, "ratio": {c: [round(float(v), 2) for v in (base[c][0] / base[c][4], lo[i], hi[i])] for i, c in enumerate(cols)}}


def build():
    S = pd.concat([pd.read_csv(f, keep_default_na=False) for f in sorted(OUT.glob("s2*.csv"))]); S = S[S.age.astype(str) != "NA"].copy(); S["age"] = S.age.astype(int)
    P = load("pop"); std = P[(P.year == 2024) & P.age.isin(AGES)].groupby(["age", "sex"])["pop"].sum(); std /= std.sum(); r1 = lambda v: [round(float(x), 2) for x in v]
    al, od, lines = S[S.cause != "od"], S[S.cause == "od"], {}
    for k, d in {**{k: al if c is None else al[al.cause == c] for k, c in ALCOHOL.items()}, "od": od, **{k: od[od.drugs.str.contains(k)] for k in [*DRUGS, "U"]}}.items():
        four, two = rates(d, P, std).unstack(), rates(d, P, std, two=True).unstack(); lines[k] = {**{e: r1(four[e]) for e in E}, "no": r1(two.no), "n": int(d.n[d.year == 2025].sum())}
    race = rates(al, P, std, ["race"]); race = race[race.index.get_level_values("year").isin(RECENT)].groupby(level=["race", "edu"]).mean().unstack()
    O, Q = S[S.year.isin(RECENT) & S.age.isin(AGES)], load("popocc", dtype={"soc": str}); Q = Q[Q.year.isin(RECENT) & Q.age.isin(AGES)]; aw, occ, jobs = std.groupby(level=0).sum(), pd.to_numeric(O.occ2, errors="coerce"), []
    for soc, (code, name) in JOBS.items():
        x, p = O[occ == code], Q[Q.soc == str(soc)].groupby("age")["pop"].sum(); f = lambda z: round(float((z.groupby("age").n.sum().reindex(p.index).fillna(0) / p * 1e5 * aw).sum()), 1)
        jobs.append({"name": name, "alc": f(x[x.cause != "od"]), "od": f(x[x.cause == "od"]), "n": int(x.n[x.cause != "od"].sum())})
    a = od[od.age.isin(AGES)]; share = {k: r1(100 * a[a.drugs.str.contains(k)].groupby("year").n.sum() / a.groupby("year").n.sum()) for k in [*DRUGS, "U"]}
    return {"years": YEARS, "lines": lines, "race": {k: r1(race.loc[k, E]) for k in race.index}, "jobs": sorted(jobs, key=lambda j: -j["alc"]), "share": share, "places": drinking_places(),
            "deaths": {str(y): int(al.n[al.year == y].sum()) for y in YEARS}}


def facts(K):
    """Numbers for the {{name}} slots in report/body.html."""
    Y, L = K["years"], K["lines"]; at = lambda k, e, y: L[k][e][Y.index(y)]; gap = lambda k, y: at(k, "no", y) / at(k, "BA", y); up = lambda e: f"{100 * (at('alc', e, 2025) / at('alc', e, 2006) - 1):.0f}%"
    P, j, R = K["places"], {x["name"]: x for x in K["jobs"]}, K["race"]; iv = lambda c: f"{P['ratio'][c][0]:.2f} times (95% interval {P['ratio'][c][1]:.2f} to {P['ratio'][c][2]:.2f})"; sh = lambda k, y: f"{K['share'][k][Y.index(y)]:.0f}%"
    return {"sg06": f"{gap('alc', 2006):.1f}", "sg25": f"{gap('alc', 2025):.1f}", "so06": f"{gap('od', 2006):.1f}", "so25": f"{gap('od', 2025):.1f}", "sno06": f"{at('alc', 'no', 2006):.0f}", "sno21": f"{at('alc', 'no', 2021):.0f}", "sno25": f"{at('alc', 'no', 2025):.0f}",
            "sba06": f"{at('alc', 'BA', 2006):.0f}", "sba21": f"{at('alc', 'BA', 2021):.0f}", "sba25": f"{at('alc', 'BA', 2025):.0f}", "supno": up("no"), "supba": up("BA"), "stot25": f"{round(K['deaths']['2025'], -2):,}", "stot06": f"{round(K['deaths']['2006'], -2):,}",
            "sdr0": f"{P['fifths']['alcmon'][0]:.0f}%", "sdr4": f"{P['fifths']['alcmon'][4]:.0f}%", "sbinge": iv("bingens"), "saud": iv("aud"), "sdie": iv("death"),
            "scon": f"{j['Construction and extraction']['alc']:.0f}", "sfood": f"{j['Food preparation and serving']['alc']:.0f}", "sedu": f"{j['Education and libraries']['alc']:.0f}", "saian": f"{R['AIAN'][0]:.0f}", "saiba": f"{R['AIAN'][3]:.0f}", "swlo": f"{R['White'][0]:.0f}", "swba": f"{R['White'][3]:.0f}", "sblo": f"{R['Black'][0]:.0f}",
            "sf25": sh("F", 2025), "sf23": sh("F", 2023), "sm25": sh("M", 2025), "sc25": sh("C", 2025), "sb25": sh("B", 2025), "sa25": sh("A", 2025), "su25": sh("U", 2025), "sm15": sh("M", 2015), "sc15": sh("C", 2015)}


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    if "scan" in sys.argv:
        with ProcessPoolExecutor(4) as ex:
            for r in ex.map(scan, DEATH_YEARS):
                print(*r, flush=True)
    else:
        K = build(); (ROOT / "data/substances.json").write_text(json.dumps(K, separators=(",", ":")), encoding="utf-8"); print(json.dumps(facts(K))); print(json.dumps({k: K[k] for k in ("race", "places", "deaths")}))
