"""County presidential results since 1868 and party leaning from a large yearly survey. Same contract as sources.py: {field: Series indexed by county}.

python gisbuilder/politics.py   rebuilds data/reference/president_counties.csv.gz from the two downloaded spreadsheets

Main source: Algara and Amlani's county returns (Harvard Dataverse, public domain) from a public spreadsheet, with 2024 from Tony McGovern's collection.
Each state and year is checked against the published statewide result (data/reference/president_states.csv). Known faults are repaired, and a state
still more than LIMIT points off is left out for that year. Alaska has no counties and reports by district, so it appears only in 2024, as an estimate.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import pandas as pd
from common import RAW, REF, counties, fips

P, OUT, LIMIT = RAW / "politics", REF / "president_counties.csv.gz", 4
num = lambda s: pd.to_numeric(s, errors="coerce")


def sheet(book, name):
    from python_calamine import CalamineWorkbook
    return CalamineWorkbook.from_path(str(P / book)).get_sheet_by_name(name).to_python()


def main_source():
    r = sheet("president_1868_2024.xlsx", "RawData"); d = pd.DataFrame(r[1:], columns=r[0])
    d = pd.DataFrame({"year": num(d.election_year), "fips": num(d.fips), "D": num(d.democratic_raw_votes), "R": num(d.republican_raw_votes), "T": num(d.raw_county_vote_totals)}).dropna().astype({"year": int, "fips": int})
    d["fips"] = d.fips.astype(str).str.zfill(5); d = d.drop_duplicates(["year", "fips"]).set_index(["year", "fips"])
    g = pd.read_csv(P / "president_2024.csv", dtype={"county_fips": str})[["county_fips", "votes_dem", "votes_gop", "total_votes"]].set_axis(["fips", "D", "R", "T"], axis=1)  # final counts; the spreadsheet holds early ones
    g["fips"] = g.fips.where(g.fips.str[:2] != "11", "11001")  # Washington, D.C. is listed by ward
    d = pd.concat([d.drop(index=2024, level=0), g.assign(year=2024).groupby(["year", "fips"]).sum()]).astype(float)
    d.loc[d["T"] == 2 * (d.D + d.R), "T"] /= 2  # St. Louis County, counted twice in some years
    city, county = d.xs("24510", level=1), d.xs("24005", level=1)
    for y in city.index.intersection(county.index):  # the city of Baltimore is also counted in Baltimore County until 1948
        if 1912 <= y <= 1948 and (county.loc[y] > city.loc[y]).all():
            d.loc[(y, "24005")] = (county.loc[y] - city.loc[y]).values
    return d[d.D + d.R <= d["T"] + 1].reset_index()


def second_source():
    """The County Project, compiled by hand from state records. Complete for some states only; used to check and repair the main source."""
    c = counties(); key = lambda s: s.astype(str).str.lower().str.replace(r"[^a-z]", "", regex=True); names = pd.DataFrame({"fips": c.index, "k": (key(c.state) + "|" + key(c.name)).values}).drop_duplicates("k", keep=False).set_index("k").fips; out = []
    for tab in ("1870s-1890s", "1900s-1920s", "1930s-1950s", "1960s-1980s"):
        r = sheet("county_project.xlsx", tab); h = [str(x).strip() for x in r[0]]; d = pd.DataFrame(r[1:]); st, co = h.index("State"), h.index("County"); prev, f = co, (key(d[st]) + "|" + key(d[co])).map(names)
        for y in [i for i, x in enumerate(h) if x == "Year"]:
            at = {n: prev + 1 + i for i, n in reversed(list(enumerate(h[prev + 1:y])))}; prev = y
            if "Democrat" in at and "Republican" in at:
                out.append(pd.DataFrame({"year": int(num(d[y]).max()), "fips": f, "D": num(d[at.get("Total Bryan", at["Democrat"])]), "R": num(d[at["Republican"]]), "T": num(d[at["Total"]])}))
    d = pd.concat(out).dropna(); return d[(d["T"] > 0) & (d.D + d.R <= d["T"] + 1)].drop_duplicates(["year", "fips"])


def build():
    a, b = main_source(), second_source(); ref = pd.read_csv(REF / "president_states.csv", dtype={"st": str}).set_index(["year", "st"]).margin; by = lambda d: d.assign(st=d.fips.str[:2]).groupby(["year", "st"])
    margin = lambda d: 100 * (d.R.sum() - d.D.sum()) / d["T"].sum(); B, out, log = {k: g for k, g in by(b)}, [], []
    for k, g in by(a):
        g = g.drop(columns="st"); true = ref.get(k, np.nan); off = abs(margin(g) - true)
        if off > 1.5:  # try the other source, then the minor-party line that carried the same candidate
            tries = [("second source", B[k].drop(columns="st"))] if k in B and len(B[k]) >= .85 * len(g) else []
            tries += [("other line to Democrat", g.assign(D=g["T"] - g.R)), ("other line to Republican", g.assign(R=g["T"] - g.D))]
            how, h = min(tries, key=lambda t: abs(margin(t[1]) - true)); e = abs(margin(h) - true)
            if e <= 1:
                log.append((*k, "repaired: " + how, round(off, 1), round(e, 1))); g = h
            elif off > LIMIT:
                log.append((*k, "left out", round(off, 1), None)); continue
        out.append(g)
    d = pd.concat([d for d in out]); d = d[~((d.year == 2024) & d.fips.str[:2].isin(["09", "02"]))]
    d = pd.concat([d, pd.read_csv(REF / "president_2024_ct_ak.csv", dtype={"fips": str})]); d["fips"] = fips(d.fips).values
    d = d.groupby(["year", "fips"])[["D", "R", "T"]].sum().round().astype(int).reset_index(); d = d[d.fips.isin(counties().index)]
    # A vote count far out of line with both neighbouring elections, given its state, is a copying error (about 40 in all): leave it out
    v = np.log(d.pivot(index="fips", columns="year", values="T").where(lambda x: x > 0)); v -= v.groupby(v.index.str[:2]).transform("median"); a, b = v.shift(1, axis=1), v.shift(-1, axis=1)
    odd = ((v - (a + b) / 2).abs() > 1) & ((a - b).abs() < .5); odd = odd.stack(); odd = odd[odd].index; print(len(odd), "county results left out as copying errors"); d = d[~pd.MultiIndex.from_frame(d[["fips", "year"]]).isin(odd)]
    d.to_csv(OUT, index=False, compression={"method": "gzip", "mtime": 0}); pd.DataFrame(log, columns=["year", "st", "action", "points_off", "points_off_after"]).to_csv(REF / "president_repairs.csv", index=False); return d, log


def margins():
    """Republican minus Democratic share of all votes, in points. Counties by year; needs no download."""
    d = pd.read_csv(OUT, dtype={"fips": str}); return (100 * (d.R - d.D) / d["T"]).set_axis(pd.MultiIndex.from_frame(d[["fips", "year"]])).unstack()


def survey(least=100):
    """Cooperative Election Study, 2006-24: weighted answers of the people interviewed in each county. Counties with fewer than `least` interviews in the span are left out."""
    d = pd.read_csv(P / "ces.csv", dtype=str); d["fips"], d["year"], d["w"] = fips(d.county_fips).values, d.year.astype(int), d.weight_cumulative.astype(float); out = {}
    for name, col, ok, yes, span in (("repid", "pid3_leaner", "1238", "2", (2006, 2024)), ("repid12", "pid3_leaner", "1238", "2", (2006, 2012)), ("repid18", "pid3_leaner", "1238", "2", (2013, 2018)), ("repid24", "pid3_leaner", "1238", "2", (2019, 2024)), ("conserv", "ideo5", "123456", "45", (2006, 2024))):
        g = d[d.year.between(*span) & d[col].isin(list(ok))]; g = g.assign(y=g.w * g[col].isin(list(yes))).groupby("fips").agg(n=("w", "size"), w=("w", "sum"), y=("y", "sum")); out[name] = (100 * g.y / g.w).where(g.n >= least)
    return out


def politics(fields):
    m = margins(); last = m[range(1972, 2025, 4)]; out = {f"pres{y % 100:02d}": m[y] for y in (1932, 1976, 2000, 2012, 2024)}
    out |= {"presch00": m[2024] - m[2000], "presch12": m[2024] - m[2012], "repwins": (last > 0).sum(axis=1).where(last.notna().all(axis=1))}
    if set(fields) - set(out):
        out |= survey()
    return {f: out[f] for f in fields}


if __name__ == "__main__":
    d, log = build(); print(d.groupby("year").agg(n=("fips", "size"), D=("D", "sum"), R=("R", "sum"), T=("T", "sum")).to_string()); print(*log, sep="\n")
