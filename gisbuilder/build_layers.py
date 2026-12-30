"""Read catalog.csv, run the adapters, add anything in data/user, and write data/layers.csv (one row per county)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pandas as pd
from common import ROOT, USER, counties, fips
from sources import ADAPTERS, acs


def load_catalog():
    c = pd.read_csv(ROOT / "catalog.csv").fillna({"note": ""})
    for f in sorted(USER.glob("*.csv")):  # a user file: a fips column plus one column per layer
        for col in pd.read_csv(f, nrows=0).columns:
            if col.lower() != "fips":
                c.loc[len(c)] = {"id": f"{f.stem}_{col}".replace(" ", "_").lower(), "source": f"user:{f.name}", "field": col, "scale": 1, "digits": 2,
                                 "group": "My layers", "label": col, "unit": "", "years": "", "kind": "user", "note": f"From data/user/{f.name}."}
    return c


if __name__ == "__main__":
    cat, base = load_catalog(), counties()
    out = {}
    for src, rows in cat.groupby("source", sort=False):
        if src.startswith("user:"):
            d = pd.read_csv(USER / src[5:]); key = next(c for c in d if c.lower() == "fips")
            d.index = fips(d[key]).values; got = {f: pd.to_numeric(d[f], errors="coerce") for f in rows.field}
        else:
            got = ADAPTERS[src](list(rows.field))
        for _, r in rows.iterrows():
            s = got[r.field]
            out[r.id] = (s.groupby(level=0).mean().reindex(base.index) * r.scale)
    d = pd.concat([base, acs(["pop"])["pop"].reindex(base.index).rename("pop"), pd.DataFrame(out)[list(cat.id)]], axis=1)
    d.index.name = "fips"
    d.round(4).to_csv(ROOT / "data/layers.csv")
    print(f"{len(cat)} layers, {len(d)} counties")
    print(pd.DataFrame(out).describe().T[["count", "min", "50%", "max"]].round(2).to_string())
