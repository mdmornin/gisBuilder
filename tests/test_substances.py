"""Alcohol and drug figures against published totals. Needs the files from fetch.py and data/interim/substances/ (see substances.py)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "gisbuilder"))
import numpy as np
import pandas as pd
from common import INTERIM, ROOT
from drugs import A, alcohol_counts, alcohol_rate, drunk_driving, provisional

# Certificates: CDC's alcohol-induced deaths (all ages). Ours leave out children under 15. The state file holds CDC WONDER's totals.
S = pd.read_csv(A / "state_1999_2024_by_gender.txt", sep="\t", dtype=str); S = S[S["State Code"].notna()]; S["n"], y = pd.to_numeric(S.Deaths, errors="coerce"), S["Year Code"].astype(int); cdc = S.groupby(y).n.sum()
mine = pd.concat([pd.read_csv(f, keep_default_na=False) for f in sorted((INTERIM / "substances").glob("s2*.csv"))]); alc, od = mine[mine.cause != "od"].groupby("year").n.sum(), mine[mine.cause == "od"]
for k in range(2006, 2024):
    assert abs(alc[k] / cdc[k] - 1) < .005, (k, alc[k], cdc[k])
assert 1 <= alc[2024] / cdc[2024] < 1.07  # the county and state file was provisional for 2024 and holds about 5% fewer deaths
# 2021 overdose deaths by drug, CDC provisional counts (data.cdc.gov xkb8-kh2a). Those include people who lived abroad, so ours are about 1% lower
for k, n in {"F": 71143, "M": 32962, "C": 24710, "H": 9263}.items():
    v = od.n[(od.year == 2021) & od.drugs.str.contains(k)].sum(); assert .98 < v / n <= 1.001, (k, v, n)
# Drunk-driving deaths in 2022, NHTSA: 13,458
v = drunk_driving(2022, 2022)[1].sum(); assert abs(v / 13458 - 1) < .005, v
# County estimates: hidden counts are modelled, so states must add up to CDC's own totals. Connecticut has no county counts after 2021.
for a, b in ((2018, 2024), (1999, 2005)):
    r, e = alcohol_rate(a, b); t = S[y.between(a, b)].groupby("State Code").n.sum(); q = (e / t).drop("09"); assert abs(e.drop("09").sum() / t.drop("09").sum() - 1) < .01 and q.between(.85, 1.15).all(), q.describe()
    d = alcohol_counts(a, b); g = d.groupby("f"); sure = g.n.sum() + g.s.sum(); assert (sure.reindex(r.dropna().index) >= 10).all()
d = pd.read_csv(ROOT / "data/layers.csv", dtype={"fips": str}).set_index("fips"); p = provisional()
low = p.index[~(p[2025] >= 10)]; assert d.od25.reindex(low).isna().all(), "a rate from fewer than 10 deaths is shown"
w = lambda k: np.average(d[k][d[k].notna() & d["pop"].notna()], weights=d["pop"][d[k].notna() & d["pop"].notna()])
for k, lo, hi in (("alcmon", 46, 50), ("bingens", 20.5, 23), ("oud", 1.8, 2.3), ("illother", 3, 3.7), ("pillmis", 2.7, 3.3), ("pills", 30, 42), ("drunkdrive", 3, 4.2), ("bars", 1, 1.6)):
    print(f"{k:11s}{w(k):6.2f}  expected {lo}-{hi}"); assert lo <= w(k) <= hi, k
print("ok")
