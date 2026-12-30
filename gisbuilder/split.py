"""Overdose death rates since 1999 for the top and bottom fifth of counties on any measure, weighted by population. Used by the findings text and the reel."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pandas as pd
from common import ROOT


def fifths(L, k):
    return pd.qcut(L[k].rank(method="first"), 5, labels=False)


def split(L, od, k):
    q, P = fifths(L, k), L["pop"]; f = lambda m: od[m].mul(P[m], axis=0).sum() / od[m].notna().mul(P[m], axis=0).sum(); return f(q == 0), f(q == 4)


def load():
    from sources import od_history
    L = pd.read_csv(ROOT / "data/layers.csv", dtype={"fips": str, "st": str}).set_index("fips"); return L, od_history().reindex(L.index)
