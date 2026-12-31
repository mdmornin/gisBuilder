"""Checks the social-determinant layers against published US totals and known places. Needs data/layers.csv only."""
from pathlib import Path
import numpy as np
import pandas as pd
ROOT = Path(__file__).resolve().parent.parent
d = pd.read_csv(ROOT / "data/layers.csv", dtype={"fips": str, "st": str}).set_index("fips"); cat = pd.read_csv(ROOT / "catalog.csv").set_index("id")
avg = lambda k: np.average(d[k][d[k].notna() & d["pop"].notna()], weights=d["pop"][d[k].notna() & d["pop"].notna()])

assert cat.index.is_unique and list(d.columns[4:]) == list(cat.index), "layers.csv and catalog.csv disagree"
# Population-weighted county averages should land near the national figure (range allows for the weighting)
for k, lo, hi in (("poverty", 11.5, 13.5), ("snap", 10.5, 13), ("foreign", 13, 15), ("veterans", 5.5, 7.5), ("professional", 40, 44), ("service", 15.5, 18), ("alone", 26, 30),
                  ("nocar", 7, 9.5), ("mobile", 4.5, 7), ("crowded", 3, 4), ("rx12", 72, 90), ("rx23", 34, 42), ("mobility", 40, 46), ("pcp", 68, 82), ("menidle", 14, 19)):
    v = avg(k); print(f"{k:13s}{v:7.1f}  expected {lo}-{hi}"); assert lo <= v <= hi, k
for k in cat.index[cat.unit.str.startswith("%")]:
    if k in ("incchg", "incshock", "hpicrash", "hpichg", "popchg", "gdpchg", "netmig", "odchg"):
        continue
    assert d[k].min() >= 0 and d[k].max() <= 100, k
ct = d[d.st == "09"]; assert ct[["poverty", "capinc", "alone", "medicaid"]].notna().all().all() and 18 < ct.foreign["09001"] < 26, "Connecticut counties not rebuilt"
assert d.loc["02261", "poverty"] > 0  # Valdez-Cordova, rebuilt from its two successors
assert d.lifepoor.corr(d.lifeexp) > .4 and d.mobility.corr(d.ec) > .4 and d.poverty.corr(d.childpov) > .8
print("ok,", len(cat), "layers")
