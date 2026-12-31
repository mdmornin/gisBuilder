"""One adapter per source. Each takes the catalogue rows for its source and returns {field: Series indexed by county}."""
import io
import zipfile
import numpy as np
import pandas as pd
from common import INTERIM, RAW, REF, counties, decode, fips
from drugs import drugs
from politics import politics
from sdoh import acs_social, sdoh
import json


def chr_(fields):
    """County Health Rankings, 2025 release (row 2 of the file holds machine names)."""
    d = pd.read_csv(RAW / "chr/analytic_data2025.csv", skiprows=[1], dtype={"5-digit FIPS Code": str}, low_memory=False)
    d.index = fips(d["5-digit FIPS Code"]).values
    return {f: pd.to_numeric(d[f + " raw value"], errors="coerce") for f in fields}


def places(fields):
    """CDC PLACES. Age-adjusted, so older counties do not look sicker only because they are older."""
    d = pd.read_csv(RAW / "places/places.csv", dtype={"locationid": str})
    d = d[(d.datavaluetypeid == "AgeAdjPrv") & d.measureid.isin(fields)]
    d["f"] = fips(d.locationid).values
    p = d.pivot_table(index="f", columns="measureid", values="data_value")
    return {f: p[f] for f in fields}


def acs(fields):
    """American Community Survey 2019-23, table-based summary file."""
    def t(n):
        d = pd.read_csv(RAW / f"acs/{n}.dat", sep="|", index_col=0)
        d.index = fips(d.index.str[-5:]).values
        e = d[[c for c in d if "_E" in c]].rename(columns=lambda c: int(c[-3:]))
        return e.where(e >= 0)
    occ, edu, lab, pop = t("c24010"), t("b15003"), t("b23025"), t("b01003")
    share = lambda male: 100 * (occ[male] + occ[male + 36]) / occ[1]  # women's rows follow the men's by 36
    area = county_area()
    out = {"prod_occ": share(35), "move_occ": share(36) + share(37), "constr_occ": share(32), "notlf": 100 * lab[7] / lab[1],
           "ba": 100 * edu[[22, 23, 24, 25]].sum(axis=1) / edu[1], "density": np.log10(pop[1] / area.reindex(pop.index)), "pop": pop[1]}
    return {f: out[f] for f in fields}


def county_area():
    """Land-and-water area in square miles from the map outlines (equirectangular at each county's latitude)."""
    from shapely.geometry import Polygon
    g = decode(json.loads((RAW / "geo/counties-10m.json").read_text(encoding="utf-8")), "counties")
    a = {"51610": 2.05}  # Falls Church is too small to survive in the outline file
    for k, polys in g.items():
        if not polys:
            continue
        lat = np.mean([p[1] for p in polys[0][0]])
        a[k] = sum(Polygon(p[0], p[1:]).area for p in polys) * 69.17 * 69.17 * np.cos(np.radians(lat))
    return pd.Series(a)


def injury(fields):
    """CDC Mapping Injury, Overdose, and Violence. Mean yearly rate; CDC models it where deaths are few (rate_m is that flag) and writes -999 where it cannot."""
    d = pd.read_csv(RAW / "injury/injury.csv", dtype={"geoid": str, "period": str}, low_memory=False)
    d = d[d.period.isin([str(y) for y in range(2019, 2025)])]
    d["f"] = fips(d.geoid).values
    p = d.assign(rate=pd.to_numeric(d.rate, errors="coerce").where(lambda v: v >= 0)).groupby(["f", "intent"]).rate.mean().unstack()
    return {f: p[f] for f in fields}


def od_history():
    """Overdose death rates by county and year. 1999-2016: CDC's smoothed estimates, published in 2-point bands up to "30+".
    2019-24: yearly rates from the newer county file. CDC has no comparable county series for 2017-18."""
    o = pd.read_csv(RAW / "od_history/nchs_1999_2016.csv", dtype=str); band = next(c for c in o if c.startswith("estimated")); low = o[band].str.extract(r"(\d+)")[0].astype(float)
    o["v"], o["f"] = np.where(o[band].str.startswith("<"), 1, low + 1), fips(o.fips).values
    a = o.pivot_table(index="f", columns=o.year.astype(int), values="v")
    d = pd.read_csv(RAW / "injury/injury.csv", dtype={"geoid": str, "period": str}, low_memory=False); d = d[(d.intent == "Drug_OD") & d.period.between("2019", "2024")]
    d["f"] = fips(d.geoid).values
    return a.join(d.assign(v=pd.to_numeric(d.rate, errors="coerce").where(lambda v: v >= 0)).pivot_table(index="f", columns=d.period.astype(int), values="v"), how="outer")


def wonder_raw(name):
    d = pd.read_csv(RAW / f"wonder/{name}.csv", dtype=str, encoding="utf-8")
    d = d[d["County Code"].notna()]
    d.index = fips(d["County Code"]).values
    return pd.DataFrame({"deaths": pd.to_numeric(d.Deaths, errors="coerce"), "suppressed": d.Deaths.eq("Suppressed"),
                         "py": pd.to_numeric(d.Population, errors="coerce")})


def wonder(fields):
    """CDC WONDER multiple cause of death. Only rates from 10 or more deaths leave this function (data use terms)."""
    out = {}
    for f in fields:
        d = wonder_raw(f)
        out[f] = (1e5 * d.deaths / d.py).where(d.deaths >= 10)
    return out


def nsduh_crosswalk():
    """Share of each county's area in each NSDUH region. Most counties sit whole inside one region."""
    f = INTERIM / "nsduh_crosswalk.csv"
    if f.exists():
        return pd.read_csv(f, dtype={"fips": str})
    import shapefile
    from shapely.geometry import MultiPolygon, Polygon, shape
    from shapely import make_valid, STRtree
    z = zipfile.ZipFile(RAW / "nsduh/2023-substate-shapefile-metadata.zip")
    r = shapefile.Reader(**{e: io.BytesIO(z.read(f"SubstateRegionData212223.{e}")) for e in ("shp", "dbf", "shx")})
    reg = [make_valid(shape(s.__geo_interface__).simplify(.002)) for s in r.shapes()]
    ids = [x["REG_FIP"] for x in r.records()]
    st = [str(x["ST_FIPS"]).zfill(2) for x in r.records()]
    tree, rows = STRtree(reg), []
    for k, polys in decode(json.loads((RAW / "geo/counties-10m.json").read_text(encoding="utf-8")), "counties").items():
        if not polys:
            continue
        c = make_valid(MultiPolygon([Polygon(p[0], p[1:]) for p in polys]))
        w = {int(i): c.intersection(reg[i]).area for i in tree.query(c) if st[i] == k[:2]}
        tot = sum(w.values())
        rows += [(k, ids[i], a / tot) for i, a in w.items() if tot and a / tot > .02]
    d = pd.DataFrame(rows, columns=["fips", "region", "w"])
    d = pd.concat([d, d[d.fips == "51059"].assign(fips="51610")])  # Falls Church sits inside Fairfax County
    d["w"] /= d.groupby("fips").w.transform("sum")
    d.to_csv(f, index=False)
    return d


def nsduh_regions():
    import shapefile
    z = zipfile.ZipFile(RAW / "nsduh/2023-substate-shapefile-metadata.zip")
    r = shapefile.Reader(dbf=io.BytesIO(z.read("SubstateRegionData212223.dbf")))
    return pd.DataFrame([x.as_dict() for x in r.records()]).set_index("REG_FIP")


def nsduh(fields):
    """SAMHSA NSDUH 2021-23 small area estimates. Every county takes the value of its survey region."""
    x, r = nsduh_crosswalk(), nsduh_regions()
    out = {}
    for f in fields:
        v = pd.to_numeric(x.region.map(r[f]), errors="coerce")
        out[f] = (v * x.w).groupby(x.fips).sum(min_count=1)
    return out


# ---------- factory work ----------
SEWN = {"Cotton and manmade fiber textiles", "Wool yarn and broadwoven fabric", "Textile dyeing and finishing", "Women's hosiery",
        "Hosiery except women's", "Men's and boys' shirts and nightwear", "Men's and boys' suits and coats",
        "Men's and boys' separate trousers", "Other sewn clothing (assumed)", "Leather tanning and finishing", "Footwear"}
METAL = {"Basic iron and steel", "Grey iron foundries", "Steel foundries", "Nonferrous foundries"}


def jobs(year):
    """County x industry employment with suppressed cells imputed (Eckert, Fort, Schott and Yang). SIC in 1980, NAICS in 2016."""
    f = INTERIM / f"jobs_{year}.pkl"
    if f.exists():
        return pd.read_pickle(f)
    z = zipfile.ZipFile(RAW / f"efsy/efsy_{year}.zip")
    d = pd.read_csv(io.BytesIO(z.read(f"{year}/Final Imputed/efsy_cbp_{year}.csv")), dtype={"naics": str})
    d = d[d.fipscty != 999]
    d["f"] = fips(d.fipstate.astype(str).str.zfill(2) + d.fipscty.astype(str).str.zfill(3)).values
    d["emp"] = (d.lb + d.ub) / 2
    d["code"] = d.naics.str.replace(r"[-/]+$", "", regex=True)
    p = d.pivot_table(index="f", columns="code", values="emp", aggfunc="sum", fill_value=0)
    p.to_pickle(f)
    return p


def incentive():
    return pd.read_csv(REF / "incentive_pay.csv", dtype={"sic_1972": str, "naics_2012": str}).fillna({"sic_1972": "", "naics_2012": ""})


def industry_shares(year):
    """County x BLS industry: percent of all county jobs in each industry of the pay table."""
    j, t = jobs(year), incentive()
    col = "sic_1972" if year < 1998 else "naics_2012"
    tot = j[""] if "" in j else None
    out = {}
    for _, r in t.iterrows():
        out[r.industry] = 100 * j.reindex(columns=r[col].split(), fill_value=0).sum(axis=1) / tot
    if year >= 1998:  # motor vehicles and parts share a NAICS group; split it
        veh, parts = j.get("3361", 0), j.get("3363", 0)
        out["Motor vehicles"], out["Motor vehicle parts"] = 100 * veh / tot, 100 * parts / tot
    return pd.DataFrame(out)


def work(fields):
    t = incentive().set_index("industry").incentive_pct / 100
    s80, s16, j80, j16 = industry_shares(1980), industry_shares(2016), jobs(1980), jobs(2016)
    pct = lambda j, codes: 100 * j.reindex(columns=codes, fill_value=0).sum(axis=1) / j[""]
    fact80, fact16 = pct(j80, ["20"] if "20" in j80 else ["19"]), pct(j16, ["31"])
    out = {"piece80": s80 @ t, "sewn80": s80[sorted(SEWN)] @ t[sorted(SEWN)], "piece80doc": s80.drop(columns="Other sewn clothing (assumed)") @ t.drop("Other sewn clothing (assumed)"), "metal80": s80[sorted(METAL)] @ t[sorted(METAL)], "piece16": s16 @ t,
           "fact80": fact80, "fact16": fact16, "factloss": fact80 - fact16, "meat16": pct(j16, ["3116"]), "truck16": pct(j16, ["484"]), "mine16": pct(j16, ["21"])}
    return {f: out[f] for f in fields}


# ---------- the past 20 years ----------
def dollars():
    """Multiplier that turns each year's dollars into 2023 dollars (consumer price index, yearly average, from the World Bank)."""
    a = pd.Series({int(r["date"]): r["value"] for r in json.loads((RAW / "trends/cpi_worldbank.json").read_text(encoding="utf-8"))[1]}, dtype=float)
    return a[2023] / a


def by_year(d, f, y, v):
    d = d.assign(f=fips(d[f]).values, v=pd.to_numeric(d[v], errors="coerce"))
    return d.pivot_table(index="f", columns=y, values="v", aggfunc="mean")


def saipe():
    """Census SAIPE: real median household income (2023 dollars) and poverty rate, county by year. 2005 on, when its survey base became the ACS."""
    cpi, inc, pov = dollars(), {}, {}
    for y in range(2005, 2024):
        rows = [r for r in (RAW / f"saipe/est{y % 100:02d}.txt").read_text(encoding="latin-1").splitlines() if r[3:6].strip() not in ("", "0")]
        k = fips(pd.Series([r[:2] + r[3:6].strip().zfill(3) for r in rows])).values
        num = lambda a, b: pd.to_numeric(pd.Series([r[a:b].strip() for r in rows], k), errors="coerce").groupby(level=0).mean()
        inc[y], pov[y] = num(133, 139) * cpi[y], num(34, 38)
    return pd.DataFrame(inc), pd.DataFrame(pov)


def unemployment():
    d = pd.read_csv(RAW / "trends/unemp_income.csv", encoding="latin-1", dtype=str)
    d = d[d.Attribute.str.startswith("Unemployment_rate_") & ~d.FIPS_Code.str.zfill(5).str.endswith("000")]
    return by_year(d.assign(y=d.Attribute.str[-4:].astype(int)), "FIPS_Code", "y", "Value")


def population():
    a = pd.read_csv(RAW / "trends/pop0010.csv", encoding="latin-1"); b = pd.read_csv(RAW / "trends/pop2023.csv", encoding="latin-1")
    k = lambda d: fips(d.STATE.astype(str).str.zfill(2) + d.COUNTY.astype(str).str.zfill(3)).tolist()
    tot = lambda d, c: d[d.COUNTY > 0].set_axis(k(d[d.COUNTY > 0]))[c].groupby(level=0).sum()
    return tot(a, "POPESTIMATE2005"), tot(b, "POPESTIMATE2023")


def bea(table, line, years):
    """BEA regional accounts, one line of a county table. Virginia cities that BEA merges with a county share its value."""
    z = zipfile.ZipFile(RAW / f"trends/{table}.zip"); n = next(i for i in z.namelist() if "ALL_AREAS" in i and i.endswith(".csv"))
    d = pd.read_csv(io.BytesIO(z.read(n)), encoding="latin-1", dtype=str); d = d[d.LineCode.str.strip() == str(line)]
    k = d.GeoFIPS.str.replace(r'[" ]', "", regex=True); base = counties(); va = base[base.st == "51"]; rows = []
    v = d[[str(y) for y in years]].apply(pd.to_numeric, errors="coerce").set_axis(list(years), axis=1).to_numpy()
    for f, name, x in zip(k, d.GeoName, v):
        members = [f]
        if f == "15901":
            members = ["15009", "15005"]
        elif f[:3] == "519":
            parts = [p.strip().removesuffix(" City") for p in name.split(", VA")[0].replace("+", ",").split(",")]
            members = [va.index[(va.name == p) & ((va.index < "51500") if i == 0 else (va.index >= "51500"))] for i, p in enumerate(parts)]; members = [m[0] for m in members if len(m)]
        rows += [(m, *x) for m in members]
    o = pd.DataFrame(rows, columns=["f", *years]); o["f"] = fips(o.f).values
    return o.groupby("f").sum(min_count=1)


def home_values():
    """Zillow Home Value Index, yearly average in 2023 dollars."""
    d = pd.read_csv(RAW / "trends/zillow.csv", dtype={"StateCodeFIPS": str, "MunicipalCodeFIPS": str}); d.index = fips(d.StateCodeFIPS.str.zfill(2) + d.MunicipalCodeFIPS.str.zfill(3)).tolist()
    m = d.filter(regex=r"^\d{4}-"); y = m.T.groupby(m.columns.str[:4].astype(int)).mean().T; y = y[[c for c in y if 2000 <= c <= 2024]]; cpi = dollars()
    return (y * cpi.reindex(y.columns).fillna(cpi.min())).groupby(level=0).mean()


def household_debt():
    """Federal Reserve household debt-to-income ratio, published as ranges. The middle of the range is used, or the lower bound where it is open-ended."""
    z = zipfile.ZipFile(RAW / "trends/fed_household_debt.zip"); d = pd.read_csv(io.BytesIO(z.read("household-debt-by-county.csv")), dtype={"area_fips": str})
    lo, hi = pd.to_numeric(d.low, errors="coerce"), pd.to_numeric(d.high, errors="coerce")
    return by_year(d.assign(v=((lo + hi) / 2).fillna(lo)), "area_fips", "year", "v")


def trends(fields):
    (inc, pov), un, (p05, p23) = saipe(), unemployment(), population()
    pct = lambda a, b: 100 * (b / a - 1)
    h = by_year(pd.read_excel(RAW / "trends/hpi_county.xlsx", header=5, dtype=str).assign(Year=lambda d: d.Year.astype(int)), "FIPS code", "Year", "HPI")
    n = pd.read_excel(RAW / "trends/nsp_foreclosure.xlsx", sheet_name="County", dtype={"countycode": str}); n.index = fips(n.countycode).values
    late = pd.read_csv(RAW / "trends/late90.csv", dtype=str); late = late[late.RegionType == "County"]; late.index = fips(late.FIPSCode.str.strip("'")).values
    late = late.filter(regex=r"^\d{4}-").apply(pd.to_numeric, errors="coerce")
    e = pd.read_csv(RAW / "trends/evictions.csv", dtype=str); e["rate"] = 100 * pd.to_numeric(e.filings_estimate, errors="coerce") / pd.to_numeric(e.renting_hh, errors="coerce").where(lambda v: v > 0)
    e = by_year(e.assign(year=e.year.astype(int)), "FIPS_county", "year", "rate")
    j = pd.read_csv(RAW / "trends/jail.csv", usecols=["year", "county_fips", "total_jail_pop_rate"], dtype={"county_fips": str}); j = by_year(j[j.year.between(2015, 2019)], "county_fips", "year", "total_jail_pop_rate")
    s = pd.read_csv(RAW / "trends/social_capital.csv", dtype={"county": str}); s.index = fips(s.county).values
    gdp, pinc, ptr = bea("CAGDP1", 1, [2005, 2023]), bea("CAINC1", 1, [2005, 2022]), bea("CAINC35", 1000, [2005, 2022]); zv, debt = home_values(), household_debt()
    p = pd.read_csv(RAW / "trends/pop1020.csv", encoding="latin-1"); p = p[p.COUNTY > 0]; p.index = fips(p.STATE.astype(str).str.zfill(2) + p.COUNTY.astype(str).str.zfill(3)).tolist(); p = p.select_dtypes("number").groupby(level=0).sum()
    peak = h[[2005, 2006, 2007]].max(axis=1); real = h[2023] / dollars()[2005]
    out = {"incchg": pct(inc[2005], inc[2023]), "incshock": pct(inc[2007], inc[2012]), "inc05": inc[2005], "povchg": pov[2023] - pov[2005], "unshock": un[2010] - un[2007], "unlong": un[list(range(2004, 2024))].mean(axis=1),
           "popchg": pct(p05.where(p05 > 0), p23), "foreclose": 100 * n.estimated_foreclosure_rate.where(n.estimated_number_mortgages >= 50), "late90": late.filter(regex="^2010-").mean(axis=1),
           "hpicrash": pct(peak, h[2012]), "hpichg": pct(h[2005], real), "gdpchg": pct(gdp[2005], gdp[2023]), "transfer": 100 * ptr[2022] / pinc[2022], "transchg": 100 * (ptr[2022] / pinc[2022] - ptr[2005] / pinc[2005]), "homeval": zv[2023], "debt07": debt[2007], "debt23": debt[2023],
           "netmig": 100 * p[[f"NETMIG{y}" for y in range(2011, 2020)]].sum(axis=1) / p.POPESTIMATE2010.where(p.POPESTIMATE2010 > 0), "evict": e[list(range(2010, 2019))].mean(axis=1), "jail": j.mean(axis=1), "ec": s.ec_county, "volunteer": 100 * s.volunteering_rate_county}
    return {f: out[f] for f in fields}


def tweets(fields):
    """County Twitter word use, 2009-2015, from gisbuilder/tweets.py. Drug words per million words; mood is the average VADER score of scored words."""
    from common import INTERIM
    d = pd.read_csv(INTERIM / "tweets.csv", dtype={"Unnamed: 0": str}, index_col=0); d.index = d.index.astype(str).str.zfill(5); d = d[d.total >= 100_000]
    return pd.DataFrame({"mood": d["sum"] / d.scored, **{k: 1e6 * d[k] / d.total for k in ("meth", "adderall", "opioid", "weed", "work", "bored")}})[fields]


ADAPTERS = {"drugs": drugs, "politics": politics, "sdoh": sdoh, "acs_social": acs_social, "tweets": tweets, "trends": trends, "chr": chr_, "places": places, "acs": acs, "injury": injury, "wonder": wonder, "nsduh": nsduh, "work": work}
