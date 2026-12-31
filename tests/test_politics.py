"""County votes against published national and state results, and the survey layers against the vote. Needs only files kept in the repository."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "gisbuilder"))
import pandas as pd
from common import REF, ROOT
from politics import LIMIT, OUT, margins

d = pd.read_csv(OUT, dtype={"fips": str}); L = pd.read_csv(ROOT / "data/layers.csv", dtype={"fips": str}).set_index("fips"); m = margins()
assert sorted(d.year.unique()) == list(range(1868, 2025, 4)) and not d.duplicated(["fips", "year"]).any() and (d.D + d.R <= d["T"] + 1).all() and (d["T"] > 0).all()
# National margin, Republican minus Democrat, in points of all votes
t = d.groupby("year")[["D", "R", "T"]].sum(); nat = 100 * (t.R - t.D) / t["T"]
for y, v in {1932: -17.8, 1936: -24.3, 1952: 10.9, 1964: -22.6, 1972: 23.2, 1984: 18.2, 1996: -8.5, 2000: -0.5, 2008: -7.3, 2012: -3.9, 2016: -2.1, 2020: -4.5, 2024: 1.5}.items():
    print(y, round(nat[y], 2), "published", v); assert abs(nat[y] - v) < .6, y
# Every state and year kept is within LIMIT points of the published statewide result
s = d.assign(st=d.fips.str[:2]).groupby(["year", "st"])[["D", "R", "T"]].sum(); ref = pd.read_csv(REF / "president_states.csv", dtype={"st": str}).set_index(["year", "st"]).margin
gap = (100 * (s.R - s.D) / s["T"] - ref).dropna().abs(); print(len(gap), "state results compared, median gap", round(gap.median(), 3), "largest", round(gap.max(), 1)); assert gap.max() <= LIMIT + .5 and gap.median() < .05 and gap[gap.index.get_level_values(0) >= 1972].quantile(.99) < 3
assert m.loc["48427", 2012] < -70 and m.loc["48427", 2024] > 10  # Starr County, Texas
assert d[(d.fips == "11001") & (d.year == 2024)]["T"].item() > 300_000  # Washington, D.C., added up from its wards
assert L.pres24[L.index.str[:2] == "09"].notna().all() and L.pres24[L.index.str[:2] == "02"].notna().all()  # Connecticut's old counties, Alaska
assert ((L.presch00 - (L.pres24 - L.pres00)).abs().dropna() < 1e-3).all() and L.repwins.max() == 14
for k in ("repid", "repid12", "repid18", "repid24", "conserv"):
    assert L[k].dropna().between(0, 100).all() and L[k].corr(L.pres12) > .6, k
print("ok")
