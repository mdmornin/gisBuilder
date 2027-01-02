"""Pack layers, outlines, county groups and the case study into report.html, one self-contained page.

    python gisbuilder/build_report.py          full build, needs every download
    python gisbuilder/build_report.py text     keeps the county data already in report.html and refreshes the news, Reddit, old-newspaper, class and substance results
"""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import pandas as pd
from build_layers import load_catalog
from common import RAW, ROOT
from politics import margins
from sources import incentive, industry_shares, home_values, jobs, nsduh_crosswalk, od_history, saipe, unemployment

read = lambda p: (ROOT / p).read_text(encoding="utf-8")
GRID = 20  # outline precision: 1/20 of a map unit, about 0.2 km


def outlines(ids):
    """Shared-edge outlines on a coarse grid. Each arc is [x, y, dx, dy, dx, dy, ...]; a negative arc id means reversed (~id)."""
    t = json.loads((RAW / "geo/counties-albers-10m.json").read_text(encoding="utf-8")); sx, sy = t["transform"]["scale"]; tx, ty = t["transform"]["translate"]
    use, geoms, own = {}, {}, {}
    for g in t["objects"]["counties"]["geometries"]:
        if g["id"] in ids and g.get("arcs"):
            geoms[g["id"]] = [r for p in ([g["arcs"]] if g["type"] == "Polygon" else g["arcs"]) for r in p]
    arcs = []

    def arc(i):
        k = i if i >= 0 else ~i
        if k not in use:
            x = y = 0; p = []
            for dx, dy in t["arcs"][k]:
                x += dx; y += dy; q = (round((x * sx + tx) * GRID), round((y * sy + ty) * GRID))
                if not p or q != p[-1]:
                    p.append(q)
            keep = [p[0]] + [b for a, b, c in zip(p, p[1:], p[2:]) if abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) > 2] + p[-1:] if len(p) > 2 else p
            use[k] = len(arcs); arcs.append([*keep[0]] + [v for a, b in zip(keep, keep[1:]) for v in (b[0] - a[0], b[1] - a[1])])
        return use[k] if i >= 0 else ~use[k]
    out = []
    for f in ids:
        rings = [[arc(i) for i in r] for r in geoms.get(f, [])]; out.append(rings)
        for r in rings:
            for i in r:
                own.setdefault(i if i >= 0 else ~i, set()).add(f[:2])
    n = {}
    for rings in out:
        for r in rings:
            for i in r:
                k = i if i >= 0 else ~i; n[k] = n.get(k, 0) + 1
    border = [k for k in own if len(own[k]) > 1 or n[k] == 1]
    return {"arcs": arcs, "counties": out, "border": border, "grid": GRID}


def regions(ids):
    """NSDUH survey region of each county, as a plain number. Kept in the repository because the SAMHSA file has to be saved by hand."""
    f = ROOT / "data/reference/nsduh_region_ids.json"
    if (RAW / "nsduh/2023-substate-shapefile-metadata.zip").exists():
        x = nsduh_crosswalk().sort_values("w").drop_duplicates("fips", keep="last").set_index("fips").region.reindex(ids)
        f.write_text(json.dumps(dict(zip(ids, pd.factorize(x)[0].tolist())), separators=(",", ":")), encoding="utf-8")
    return list(map(json.loads(f.read_text(encoding="utf-8")).get, ids))


def pack():
    d = pd.read_csv(ROOT / "data/layers.csv", dtype={"fips": str, "st": str}).set_index("fips"); cat = load_catalog(); layers = []
    for r in cat.itertuples():
        m = 10 ** int(r.digits); v = d[r.id]
        layers.append({"id": r.id, "label": r.label, "group": r.group, "unit": r.unit, "years": str(r.years), "kind": r.kind, "note": r.note, "digits": int(r.digits), "source": r.source,
                       "v": [None if np.isnan(x) else int(round(x * m)) for x in v]})
    (inc, _), un, zv, od = saipe(), unemployment(), home_values(), od_history()
    ints = lambda t, m, name, note, ticks: {"name": name, "note": note, "ticks": ticks, "m": m, "years": [int(y) for y in t.columns], "v": [[None if np.isnan(a) else int(round(a * m)) for a in t.reindex(d.index)[y]] for y in t.columns]}
    series = {"od": ints(od, 10, "Drug overdose deaths per 100,000, all drugs", "1999–2016 smoothed by CDC; 2019–2024 from a newer file; none for 2017–18", [0, 2, 5, 10, 15, 20, 30]),
              "un": ints(un, 10, "Unemployment rate, %", "Bureau of Labor Statistics", [2, 4, 6, 8, 10, 12, 15]),
              "inc": ints(inc / 1000, 1, "Median household income, $1000s of 2023 dollars", "Census SAIPE, after inflation", [30, 40, 50, 60, 70, 85, 110]),
              "hv": ints(zv / 1000, 1, "Typical home value, $1000s of 2023 dollars", "Zillow, after inflation", [50, 100, 150, 200, 300, 450, 800]),
              "vote": ints(margins(), 1, "Lead in the presidential vote, points", "Share of all votes. Blue: the Democrat led. Red: the Republican led. Counties as they were at the time", [-60, -40, -20, 0, 20, 40, 60]) | {"div": True}}
    ty, names = json.loads(read("data/types.json")), json.loads(read("data/reference/type_labels.json")); at = {f: i for i, f in enumerate(ty["fips"])}
    t = incentive(); j = jobs(1980)[""]; nat = (industry_shares(1980).mul(j, axis=0).sum() / 100)
    pay = [{"name": r.industry, "pct": int(r.incentive_pct), "jobs": int(nat[r.industry]), "assumed": r.basis == "assumed"} for r in t.itertuples()]
    return {"fips": d.index.tolist(), "names": d.name.tolist(), "states": sorted(d.state.unique()), "state": [sorted(d.state.unique()).index(s) for s in d.state],
            "pop": [None if np.isnan(p) else int(p) for p in d["pop"]], "layers": layers, "geo": outlines(d.index.tolist()),
            "series": series, "text": json.loads((ROOT / "data/text_state.json").read_text(encoding="utf-8")) if (ROOT / "data/text_state.json").exists() else None,
            "region": regions(d.index.tolist()),
            "types": {"names": names, "profiles": ty["profiles"], "label": [ty["label"][at[f]] if f in at else None for f in d.index], "inputs": ty["inputs"],
                      "xy": [[int(round(c * 1000)) for c in ty["xy"][at[f]]] if f in at else None for f in d.index]},
            "pay": pay, "case": json.loads(read("data/casestudy.json"))}


def text_only():
    """The data already inside report.html, with the text results replaced. Needs only the two overdose files from fetch.py."""
    s = read("report.html"); m = "const D = "; D, _ = json.JSONDecoder().raw_decode(s, s.index(m) + len(m)); D["text"] = json.loads(read("data/text_state.json")); return D


if __name__ == "__main__":
    from findings import fill
    D = text_only() if "text" in sys.argv[1:] else pack(); D["class"] = json.loads(read("data/class.json")); D["substances"] = json.loads(read("data/substances.json")); body = fill(read("report/body.html"), D)
    js = "".join(read(f"report/{n}.js") for n in ("core", "atlas", "lab", "split", "mediate", "talk", "story", "class", "substances", "game", "learn-math", "learn", "main")).replace("/*__DATA__*/null", json.dumps(D, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/"))
    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>County Atlas: Work, Drugs and Health</title>
<meta name="description" content="An interactive atlas of {len(D["layers"])} county measures, with a study of class and overdose deaths and one of factory piece-rate pay and methamphetamine.">
<style>
{read("report/report.css")}</style>
</head>
<body>
<div id="tip" role="status"></div>
<main>
{body}
</main>
<script>{js}</script>
</body>
</html>
"""
    (ROOT / "report.html").write_text(html, encoding="utf-8")
    print("wrote report.html", len(html.encode()) // 1024, "KB;", len(D["layers"]), "layers;", len(D["geo"]["arcs"]), "outline arcs")
