"""Social determinants of health that need more than a column lookup. Same contract as sources.py: {field: Series indexed by county}."""
import html
import re
import numpy as np
import pandas as pd
from common import RAW, fips

SPLIT_AK = {"02063": "02261", "02066": "02261"}  # Valdez-Cordova was split in 2019; the map still has it whole


def towns():
    """Connecticut town code -> old county. The 2023 ACS reports Connecticut by planning region, so its counties are rebuilt from towns."""
    d = pd.read_csv(RAW / "geo/ct_towns.txt", sep="|", dtype=str)
    return dict(zip(d.COUSUBFP, d.STATEFP + d.COUNTYFP))


def acs_counts(n):
    """One ACS 2019-23 table as counts on the map's counties. Only for counts: averages and shares cannot be added up."""
    d = pd.read_csv(RAW / f"acs_towns/{n}.dat", sep="|", index_col=0)
    ct, code = towns(), d.index.str.split("US").str[1]
    keep = ~(d.index.str.startswith("0500000US09"))  # planning regions
    f = [ct.get(c[5:]) if len(c) == 10 else SPLIT_AK.get(c, c) for c in code]
    e = d[[c for c in d if "_E" in c]].rename(columns=lambda c: int(c[-3:]))
    e = e.where(e >= 0)[keep]
    f = pd.Series(f, d.index)[keep]
    return e[f.notna()].groupby(fips(f[f.notna()]).values).sum(min_count=1)


def acs_social(fields):
    """Class, housing, family and origin measures from the American Community Survey."""
    pct = lambda n, top, bottom=(1,): (lambda t: 100 * t[list(top)].sum(axis=1) / t[list(bottom)].sum(axis=1).where(lambda v: v > 0))(acs_counts(n))
    ages = (24, 31, 38, 45)  # men 25-29, 30-34, 35-44, 45-54; +5 unemployed, +6 not in the labor force
    vacant, homes = acs_counts("b25004"), acs_counts("b25002")
    how = {"capinc": lambda: pct("b19054", [2]), "professional": lambda: pct("c24010", [3, 39]), "service": lambda: pct("c24010", [19, 55]),
           "poverty": lambda: pct("c17002", [2, 3]), "deeppov": lambda: pct("c17002", [2]), "snap": lambda: pct("b22010", [2]),
           "menidle": lambda: pct("b23001", [a + k for a in ages for k in (5, 6)], ages), "nocar": lambda: pct("b25044", [3, 10]),
           "crowded": lambda: pct("b25014", [5, 6, 7, 11, 12, 13]), "mobile": lambda: pct("b25024", [10]), "oldhomes": lambda: pct("b25034", [9, 10, 11]),
           "abandoned": lambda: 100 * vacant[8] / homes[1], "moved": lambda: 100 - pct("b07003", [4]), "alone": lambda: pct("b11001", [8]),
           "divorced": lambda: pct("b12001", [7, 10, 16, 19]), "veterans": lambda: pct("b21001", [2]), "foreign": lambda: pct("b05002", [13]),
           "medicaid": lambda: pct("c27007", [7, 17], [6, 16])}
    return {f: how[f]() for f in fields}


def top5(_):
    """Share of all household income that goes to the top 5% of households. A published share, so Connecticut stays blank."""
    d = pd.read_csv(RAW / "acs_towns/b19082.dat", sep="|", index_col=0)
    d = d[d.index.str.startswith("0500000US") & ~d.index.str.startswith("0500000US09")]
    v = d["B19082_E006"]
    return pd.Series(v.where(v >= 0).values, fips(d.index.str[-5:]).values)


def mobility():
    """Opportunity Atlas: children born 1978-83 to parents at the 25th income percentile. Places with under 500 such records are left out."""
    d = pd.read_csv(RAW / "sdoh/mobility.csv")
    d = d[d.state.notna() & d.county.notna()]
    d.index = fips(d.state.astype(int).astype(str).str.zfill(2) + d.county.astype(int).astype(str).str.zfill(3)).values
    return d.where(d.pooled_pooled_count >= 500)


def life_by_income():
    """Health Inequality Project: expected age at death for 40-year-olds in the poorest and richest income quarters, 2001-14.
    Adjusted for race; the mean of the figures for women and men."""
    d = pd.read_csv(RAW / "sdoh/life_by_income.csv", encoding="latin-1")
    d.index = fips(d.cty).values
    q = lambda k: (d[f"le_raceadj_q{k}_F"] + d[f"le_raceadj_q{k}_M"]) / 2
    return q(1), q(4) - q(1)


def rx(year):
    """CDC opioid dispensing rate: prescriptions filled per 100 residents."""
    if year == 2012:  # an archived CDC page, one table row per county
        t = (RAW / "sdoh/opioid_rx_2012.html").read_text(encoding="utf-8")
        rows = [[html.unescape(c).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)] for r in re.findall(r"<tr>(.*?)</tr>", t, re.S)]
        d = pd.DataFrame([r[-2:] for r in rows if len(r) == 4], columns=["f", "v"])
    else:
        d = pd.read_csv(RAW / "sdoh/opioid_rx_2023.csv", dtype=str); d = d[d.YEAR == str(year)]
        d = pd.DataFrame({"f": d.STATE_COUNTY_FIP_U, "v": d.opioid_dispensing_rate})
    return pd.Series(pd.to_numeric(d.v, errors="coerce").values, fips(d.f).values)


def hud():
    """Homes with HUD rental help (vouchers, public housing, project-based) as a share of all homes."""
    d = pd.read_excel(RAW / "sdoh/hud_assisted_2023.xlsx", dtype=str); d = d[(d.program == "1") & d.code.str.fullmatch(r"\d{5}") & (d.code.str[:2] != "09")]
    n = pd.to_numeric(d.total_units, errors="coerce").where(lambda v: v >= 0); n.index = fips(d.code).values
    return (100 * n.groupby(level=0).sum(min_count=1) / acs_counts("b25002")[1])


def prison():
    d = pd.read_csv(RAW / "trends/jail.csv", usecols=["year", "county_fips", "total_prison_pop_rate"], dtype={"county_fips": str}); d = d[d.year.between(2015, 2019)]
    return d.assign(f=fips(d.county_fips).values).groupby("f").total_prison_pop_rate.mean()


def svi():
    d = pd.read_csv(RAW / "sdoh/svi_2022.csv", dtype={"FIPS": str}, encoding="utf-8-sig")
    return pd.Series(d.RPL_THEMES.where(d.RPL_THEMES >= 0).values, fips(d.FIPS).values)


def sdoh(fields):
    m = mobility(); le, gap = life_by_income()
    how = {"top5": lambda: top5(0), "mobility": lambda: 100 * m.kfr_pooled_pooled_p25, "poorjail": lambda: 100 * m.jail_pooled_pooled_p25.clip(lower=0), "lifepoor": lambda: le, "lifegap": lambda: gap,
           "rx12": lambda: rx(2012), "rx23": lambda: rx(2023), "hudhomes": hud, "prison": prison, "svi": svi}
    return {f: how[f]() for f in fields}
