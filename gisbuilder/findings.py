"""Fill the {{name}} slots in report/body.html with numbers from the data, so the prose cannot drift from the results."""
import json
import re
import numpy as np
from common import ROOT
import split as SP
from class_deaths import facts
from substances import facts as substance_facts


def fill(body, D):
    K, L = D["case"], {l["id"]: np.array([np.nan if v is None else v / 10 ** l["digits"] for v in l["v"]]) for l in D["layers"]}
    pop = np.array([p or 0 for p in D["pop"]], float); state = np.array(D["state"])
    rr = lambda r: f"{r['rr']:.2f} (95% interval {r['lo']:.2f} to {r['hi']:.2f})"
    var = lambda n, o: next(r for r in K["variants"] if r["name"] == n and r["outcome"] == o)

    def rank(v):
        u, inv, c = np.unique(v, return_inverse=True, return_counts=True); return (np.cumsum(c) - (c - 1) / 2)[inv]

    def rho(a, b, within=False):
        k = ~np.isnan(L[a]) & ~np.isnan(L[b]); x, y, s = rank(L[a][k]), rank(L[b][k]), state[k]
        if within:
            x, y = (v - (np.bincount(s, v) / np.maximum(np.bincount(s), 1))[s] for v in (x, y))
        return f"{np.corrcoef(x, y)[0, 1]:+.2f}".replace("-", "\u2212")
    k = ~np.isnan(L["piece80"]) & ~np.isnan(L["meth"]); hi = k & (L["meth"] >= np.nanquantile(L["meth"], .9))
    jobs = sum(p["jobs"] * p["pct"] / 100 for p in D["pay"]); z = np.array(K["shuffle"]["null"]); MED = json.loads((ROOT / "data/mediation.json").read_text(encoding="utf-8"))
    TX = json.loads((ROOT / "data/text_state.json").read_text(encoding="utf-8")) if (ROOT / "data/text_state.json").exists() else None; tot = lambda k: f"{sum(r['n'] for r in TX[k]['state'].values()):,}" if TX else "?"
    LL, OD = SP.load(); ck = lambda k, c: (lambda v: f"{v[0]:+.2f} (95% interval {v[1]:+.2f} to {v[2]:+.2f})".replace("-", "\u2212"))(TX[k]["checks"][c]) if TX else "?"; two = {"tmethn": f"{sum(r['meth'] * r['n'] for r in TX['reddit']['state'].values()) / 1000:.0f}" if TX else "?", "tnews": ck("news", "drug~oddeath"), "tmeth": ck("reddit", "meth~meth"), "ttone": ck("news", "tone~oddeath"), "newsn": tot("news"), "redditn": tot("reddit")}
    for key, pre in (("ec", "ec"), ("unshock", "un")):
        g_lo, g_hi = SP.split(LL, OD, key); two |= {f"{pre}{g}{str(y)[2:]}": f"{v[y]:.1f}" for g, v in (("l", g_lo), ("h", g_hi)) for y in (1999, 2024)}
    ci = lambda v, c: f"{v:+.2f} (95% interval {c[0]:+.2f} to {c[1]:+.2f})".replace("-", "\u2212")
    V = {
        "n": f"{len(D['fips']):,}", "layers": len(D["layers"]), "lessons": len(re.findall(r"^    \{ id: ", (ROOT / "report/learn.js").read_text(encoding="utf-8"), re.M)), "raw": f"{K['stim'][0]['rr']:.2f}", "place": rr(K["stim"][2]), "main": rr(K["stim"][3]), "now": rr(K["stim"][4]), "fent": rr(K["fent"][3]),
        "meth0": rr(K["meth"][2]), "meth": rr(K["meth"][3]), "methnow": rr(K["meth"][4]), "nreg": K["meth"][0]["n"], "nco": f"{K['counts']['counties']:,}", "supp": f"{K['counts']['suppressed']:,}",
        "beat": f"{(z >= K['shuffle']['t']).mean() * 100:.0f}%", "nshuf": f"{len(z):,}", "pshuf": f"{K['shuffle']['p']:.2f}",
        "steelf": rr(var("Steel and foundries", "fent")), "steels": rr(var("Steel and foundries", "stim")), "truck": rr(var("Trucking, 2016", "stim")), "meat": rr(var("Meat and poultry plants, 2016", "stim")), "doc": rr(var("Documented industries only", "stim")),
        "loolo": f"{min(r['rr'] for r in K['loo']):.2f}", "loohi": f"{max(r['rr'] for r in K['loo']):.2f}", "nvar": len(K["variants"]),
        "rmeth": rho("piece80", "meth"), "rlife": rho("lifeexp", "stimdeath"), "rlifew": rho("lifeexp", "stimdeath", True), "rlfp": rho("lfp", "stimdeath"), "rfood": rho("foodinsec", "stimdeath"), "rba": rho("ba", "stimdeath"), "rsmi": rho("smi", "meth"), "rpiece": rho("piece80", "stimdeath"),
        "lowpiece": f"{np.mean(L['piece80'][hi] < .1) * 100:.0f}%", "pjobs": f"{jobs / 1e6:.1f} million", "assumed": f"{next(p['jobs'] * p['pct'] / 100 for p in D['pay'] if p['assumed']) / jobs * 100:.0f}%", "nind": len(D["pay"]),
        **two, "medind": ci(MED["stim_income"]["indirect"][0], MED["stim_income"]["ci"]["indirect"][0]), "medtot": ci(MED["stim_income"]["total"], MED["stim_income"]["ci"]["total"]), "shock": ci(MED["shock_od"]["total"], MED["shock_od"]["ci"]["total"]),
        "fdis": ci(MED["foreclose_distress"]["total"], MED["foreclose_distress"]["ci"]["total"]), "wchg": rho("incchg", "stimdeath", True), "winc": rho("inc05", "stimdeath", True), "wun": rho("unlong", "stimdeath", True), "wchgod": rho("incchg", "oddeath", True), **facts(D["class"]), **substance_facts(D["substances"]),
    }
    out = re.sub(r"\{\{(\w+)\}\}", lambda m: str(V[m[1]]), body)
    unused = set(V) - set(re.findall(r"\{\{(\w+)\}\}", body))
    print("facts:", ascii(V), "| unused:", unused)
    return out
