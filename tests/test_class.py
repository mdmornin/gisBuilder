"""Death tables against published counts. Needs data/interim/mortality/ (see mortality.py)."""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "gisbuilder"))
from class_deaths import load
from common import ROOT

d = load("d", dtype={"marital": str}); od = d[d.cause == "od"]
got = od[(od.age >= 25) & od.year.between(2018, 2021)].groupby("edu").n.sum()
# Powell, JAMA Health Forum 2023: overdose deaths at ages 25+, 2018-21, by schooling
for k, n in {"<HS": 58319, "HS": 153603, "SC": 64682, "BA": 24953}.items():
    assert got[k] == n, (k, got[k], n)
# CDC national totals for all ages. Ours leave out children under 15, so they should be slightly lower.
for y, n in {2019: 70630, 2020: 91799, 2021: 106699, 2022: 107941, 2023: 105007}.items():
    ours = od[od.year == y].n.sum(); assert .995 < ours / n <= 1, (y, ours, n)
# The place-of-death tables count the same overdoses.
p = load("place", dtype={"marital": str, "place": str}); assert (p.groupby("year").n.sum() == od.groupby("year").n.sum()).all()
# Moving graduates back can only narrow the gap, and must change nothing in the first year.
K = json.loads((ROOT / "data/class.json").read_text(encoding="utf-8")); gap = [a / b for a, b in zip(K["lines"]["all"]["no"], K["lines"]["all"]["BA"])]
assert all(f <= g + .02 for f, g in zip(K["leftbehind"]["floor"], gap)) and abs(K["leftbehind"]["floor"][0] - gap[0]) < .02
assert abs(sum(v for _, v, *_ in K["why"]["parts"]) - 100) < .5  # shares add up
print("death counts match")
