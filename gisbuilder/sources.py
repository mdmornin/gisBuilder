"""One adapter per source. Each takes the catalogue rows for its source and returns {field: Series indexed by county}."""
import io
import zipfile
import numpy as np
import pandas as pd
from common import INTERIM, RAW, REF, counties, decode, fips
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


ADAPTERS = {"chr": chr_, "places": places, "acs": acs, "injury": injury, "wonder": wonder, "nsduh": nsduh, "work": work}
