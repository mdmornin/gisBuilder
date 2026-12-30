"""Death tables against published counts. Needs data/interim/mortality/ (see mortality.py)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "gisbuilder"))
from class_deaths import load

d = load("d", dtype={"marital": str}); od = d[d.cause == "od"]
got = od[(od.age >= 25) & od.year.between(2018, 2021)].groupby("edu").n.sum()
# Powell, JAMA Health Forum 2023: overdose deaths at ages 25+, 2018-21, by schooling
for k, n in {"<HS": 58319, "HS": 153603, "SC": 64682, "BA": 24953}.items():
    assert got[k] == n, (k, got[k], n)
# CDC national totals for all ages. Ours leave out children under 15, so they should be slightly lower.
for y, n in {2019: 70630, 2020: 91799, 2021: 106699, 2022: 107941, 2023: 105007}.items():
    ours = od[od.year == y].n.sum(); assert .995 < ours / n <= 1, (y, ours, n)
print("death counts match")
