"""Paths, county codes and small helpers shared by every step."""
from pathlib import Path
import json
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW, INTERIM, REF, USER = (ROOT / "data" / d for d in ("raw", "interim", "reference", "user"))
INTERIM.mkdir(parents=True, exist_ok=True)

# County codes that changed, mapped to the 2017 county set used for the map.
RECODE = {"46113": "46102", "12025": "12086", "51515": "51019", "51560": "51005", "51780": "51083", "02270": "02158",
          "02201": "02198", "02280": "02195", "02231": "02105", "02232": "02105"}


def fips(s):
    """Any county code (1001, '01001', '01001.0') to a five-digit string on the map's county set."""
    s = pd.Series(s).astype(str).str.strip().str.replace(r"\.0$", "", regex=True).str.zfill(5)
    return s.replace(RECODE)


def counties():
    """fips -> (name, state fips) for the 3,142 counties on the map."""
    t = json.loads((RAW / "geo/counties-10m.json").read_text(encoding="utf-8"))
    st = {g["id"]: g["properties"]["name"] for g in t["objects"]["states"]["geometries"]}
    c = {g["id"]: (g["properties"]["name"], g["id"][:2], st[g["id"][:2]]) for g in t["objects"]["counties"]["geometries"]
         if g["id"][:2] in st and int(g["id"][:2]) <= 56}
    return pd.DataFrame.from_dict(c, orient="index", columns=["name", "st", "state"]).sort_index()


def decode(topo, name):
    """TopoJSON object -> {id: list of polygons, each a list of rings}. Enough of the format for us-atlas."""
    sx, sy = topo["transform"]["scale"]; tx, ty = topo["transform"]["translate"]
    arcs = []
    for a in topo["arcs"]:
        x = y = 0; out = []
        for dx, dy in a:
            x += dx; y += dy; out.append((x * sx + tx, y * sy + ty))
        arcs.append(out)

    def ring(ids):
        r = []
        for i in ids:
            a = arcs[i] if i >= 0 else arcs[~i][::-1]
            r += a if not r else a[1:]
        return r
    def polys(g):  # rings that collapsed to a line when the map was simplified are dropped
        p = [[q for q in map(ring, r) if len(q) > 3] for r in ([g["arcs"]] if g["type"] == "Polygon" else g["arcs"])]
        return [r for r in p if r]
    return {g["id"]: polys(g) for g in topo["objects"][name]["geometries"] if g.get("arcs")}
