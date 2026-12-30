// Alcohol and other drugs: who dies, by schooling, job and place.
const Subst = (() => {
  const K = D.substances, Y = K.years, n = Y.length - 1, E = ["<HS", "HS", "SC", "BA"], NAME = { "<HS": "No high school diploma", HS: "High school", SC: "Some college", BA: "College degree" }, COL = { "<HS": "--s2", HS: "--s4", SC: "--s3", BA: "--s1" };
  const WHAT = { alc: "All deaths caused by alcohol", liver: "Alcoholic liver disease", drinking: "Alcohol dependence and heavy drinking", poisoning: "Alcohol poisoning", od: "All drug overdoses", F: "Fentanyl-type opioids", M: "Meth-type stimulants", C: "Cocaine", H: "Heroin", R: "Prescription-type opioids, such as oxycodone", N: "Methadone", B: "Benzodiazepines, such as Xanax", A: "Alcohol together with drugs", G: "Gabapentin and similar sedatives", D: "Antidepressants", P: "Antipsychotics", U: "No drug named" };
  let k = "alc";
  const f1 = v => v < 10 ? v.toFixed(1) : num(Math.round(v)), step = m => [.1, .2, .5, 1, 2, 5, 10, 20, 25, 50].find(q => m / q <= 6) || 100;
  function plot(id, set, top, base, label, pre, ends) { // set: [{v, c, name}]
    const W = Math.max(300, $(id).clientWidth), wide = W >= 560, H = 320, R = wide ? ends : 48, s = svgIn(id, W, H, label), px = i => 40 + i / n * (W - 40 - R), py = v => H - 30 - (v - base) / (top - base) * (H - 44), d = step(top - base);
    for (let v = base; v < top; v += d) { el("line", { x1: 40, x2: W - R, y1: py(v), y2: py(v), stroke: css(v > base ? "--grid" : "--axis") }, s); text(s, 34, py(v) + 4, pre(v), { "text-anchor": "end" }); }
    [2006, 2010, 2015, 2020, 2025].forEach(y => text(s, px(y - 2006), H - 10, y, { "text-anchor": "middle" }));
    const at = set.map(q => ({ q, y: py(q.v[n]) })).sort((a, b) => a.y - b.y); for (let i = 1; i < at.length; i++) at[i].y = Math.max(at[i].y, at[i - 1].y + 17); const m = at.length - 1, over = at[m].y - (H - 34); if (over > 0) { at[m].y -= over; for (let i = m - 1; i >= 0; i--) at[i].y = Math.min(at[i].y, at[i + 1].y - 17); }
    set.forEach(q => { el("path", { d: "M" + q.v.map((v, i) => `${px(i)},${py(v)}`).join("L"), fill: "none", stroke: `var(${q.c})`, "stroke-width": 2.6, "stroke-linejoin": "round", "stroke-linecap": "round" }, s); el("circle", { cx: px(n), cy: py(q.v[n]), r: 4.5, fill: `var(${q.c})`, stroke: css("--surface"), "stroke-width": 2 }, s); });
    at.forEach(({ q, y }) => text(s, px(n) + 10, y + 4, pre(q.v[n]) + (wide ? "  " + q.name : ""), { class: "ink", "font-size": 12.5 }));
    const w = (W - 40 - R) / n; Y.forEach((y, i) => hover(el("rect", { x: px(i) - w / 2, y: 0, width: w, height: H - 26, fill: "transparent" }, s), `<b>${y}</b><br>${set.map(q => `<i class="sw" style="background:var(${q.c})"></i>${q.name} ${pre(q.v[i])}`).join("<br>")}`));
  }
  const legend = set => `<span class="legend" style="margin-bottom:6px">${set.map(q => `<span><i style="background:var(${q.c})"></i>${q.name}</span>`).join("")}</span>`;
  function lines() {
    const L = K.lines[k], set = E.map(e => ({ v: L[e], c: COL[e], name: NAME[e] })); plot("sbLines", set, Math.max(...E.flatMap(e => L[e])) * 1.06, 0, WHAT[k] + " per 100,000 by schooling, 2006 to 2025", v => v ? f1(v) : "0", 190);
    const r = i => L.BA[i] >= .05 ? `${(L.no[i] / L.BA[i]).toFixed(1)} times` : "", first = r(0);
    $("sbRead").innerHTML = legend(set) + `<b>${WHAT[k]}:</b> without a degree, the rate was ${f1(L.no[0])} per 100,000 in 2006 and ${f1(L.no[n])} in 2025. ${first ? `That was ${first} the graduate rate in 2006 and ${r(n)} in 2025.` : `In 2025 that was ${r(n)} the graduate rate.`} <span class="muted">${num(L.n)} deaths at ages 15 and up in 2025.</span>`;
  }
  function gap() {
    const g = x => K.lines[x].no.map((v, i) => v / K.lines[x].BA[i]), set = [{ v: g("od"), c: "--s2", name: "Drug overdose" }, { v: g("alc"), c: "--s1", name: "Alcohol" }];
    plot("sbGap", set, 9, 1, "How many times the graduate death rate people without a degree have, for drugs and for alcohol", v => (v === 1 ? "1" : Number.isInteger(v) ? v : v.toFixed(1)) + "×", 140); $("sbGapLeg").innerHTML = legend(set);
  }
  function jobs() {
    const W = Math.max(520, $("sbJobs").clientWidth), l = 196, rh = 25, H = K.jobs.length * rh + 42, s = svgIn("sbJobs", W, H, "Alcohol and overdose deaths by usual job"), X = v => l + v / 170 * (W - l - 16);
    for (let v = 0; v <= 160; v += 40) { el("line", { x1: X(v), x2: X(v), y1: 0, y2: H - 36, stroke: css(v ? "--grid" : "--axis") }, s); text(s, X(v), H - 20, v, { "text-anchor": "middle" }); } text(s, (l + W) / 2, H - 4, "deaths per 100,000 a year", { "text-anchor": "middle", class: "ink2" });
    K.jobs.forEach((j, i) => { const y = i * rh + rh / 2; text(s, l - 12, y + 4, j.name, { "text-anchor": "end", class: "ink", "font-size": 12 }); el("line", { x1: X(j.alc), x2: X(j.od), y1: y, y2: y, stroke: css("--axis"), "stroke-width": 3 }, s); [["od", "--s2"], ["alc", "--s1"]].forEach(([q, c]) => el("circle", { cx: X(j[q]), cy: y, r: 6, fill: `var(${c})`, stroke: css("--surface"), "stroke-width": 2 }, s)); hover(el("rect", { x: 0, y: y - rh / 2, width: W, height: rh, fill: "transparent" }, s), `<b>${esc(j.name)}</b><br>Alcohol ${f1(j.alc)}<br>Drug overdose ${f1(j.od)}<br><span class="k">${num(j.n)} deaths from alcohol, 2021–25</span>`); });
    $("sbJobsLeg").innerHTML = legend([{ c: "--s1", name: "Alcohol" }, { c: "--s2", name: "Drug overdose" }]);
  }
  function mix() {
    const rows = ["F", "M", "C", "A", "B", "R", "G", "D", "N", "P", "H", "U"].map(q => ({ q, a: K.share[q][Y.indexOf(2015)], b: K.share[q][n] })).sort((x, y) => y.b - x.b), W = Math.max(480, $("sbMix").clientWidth), l = 250, rh = 27, H = rows.length * rh + 42, s = svgIn("sbMix", W, H, "Share of overdose deaths naming each drug, 2015 and 2025"), X = v => l + v / 64 * (W - l - 16);
    for (let v = 0; v <= 60; v += 20) { el("line", { x1: X(v), x2: X(v), y1: 0, y2: H - 36, stroke: css(v ? "--grid" : "--axis") }, s); text(s, X(v), H - 20, v + "%", { "text-anchor": "middle" }); } text(s, (l + W) / 2, H - 4, "of overdose deaths", { "text-anchor": "middle", class: "ink2" });
    rows.forEach((r, i) => { const y = i * rh + rh / 2; text(s, l - 12, y + 4, WHAT[r.q], { "text-anchor": "end", class: "ink", "font-size": 12 }); el("line", { x1: X(r.a), x2: X(r.b), y1: y, y2: y, stroke: css("--axis"), "stroke-width": 3 }, s); el("circle", { cx: X(r.a), cy: y, r: 5, fill: css("--surface"), stroke: "var(--s1)", "stroke-width": 2 }, s); el("circle", { cx: X(r.b), cy: y, r: 6, fill: "var(--s1)", stroke: css("--surface"), "stroke-width": 2 }, s); hover(el("rect", { x: 0, y: y - rh / 2, width: W, height: rh, fill: "transparent" }, s), `<b>${WHAT[r.q]}</b><br>2015: ${r.a.toFixed(1)}%<br>2025: ${r.b.toFixed(1)}%`); });
    $("sbMixLeg").innerHTML = `<span class="legend"><span><i style="background:transparent;border:2px solid var(--s1);box-sizing:border-box"></i>2015</span><span><i style="background:var(--s1)"></i>2025</span></span>`;
  }
  function cols(id, v, top, label) {
    const W = Math.max(260, $(id).clientWidth), H = 210, s = svgIn(id, W, H, label), w = (W - 8) / 5, b = Math.min(56, w - 12), py = q => H - 40 - q / top * (H - 66); el("line", { x1: 0, x2: W, y1: H - 40, y2: H - 40, stroke: css("--axis") }, s);
    v.forEach((q, i) => { const c = 4 + w * (i + .5), t = `$${Math.round(K.places.fifths.income[i])}k`; el("path", { d: `M${c - b / 2},${H - 40}V${py(q) + 4}q0,-4 4,-4h${b - 8}q4,0 4,4V${H - 40}z`, fill: "var(--s1)" }, s); text(s, c, py(q) - 7, q.toFixed(q < 30 ? 1 : 0), { "text-anchor": "middle", class: "ink", "font-size": 12.5 }); text(s, c, H - 24, t, { "text-anchor": "middle", class: "ink2" }); hover(el("rect", { x: c - w / 2, y: 0, width: w, height: H, fill: "transparent" }, s), `<b>Income fifth ${i + 1} of 5</b><br>Average household income ${t}<br>${label}: ${q.toFixed(1)}`); }); text(s, W / 2, H - 6, "average household income in the group", { "text-anchor": "middle" });
  }
  function table() { $("sbTable").innerHTML = `<table><tr><th>Deaths per 100,000 without a degree, ages 25–64</th>${[2006, 2015, 2023, 2025].map(y => `<th>${y}</th>`).join("")}<th>Times the graduate rate, 2025</th></tr>${Object.keys(WHAT).map(q => `<tr><td>${WHAT[q]}</td>${[0, 9, 17, 19].map(i => `<td>${K.lines[q].no[i].toFixed(1)}</td>`).join("")}<td>${(K.lines[q].no[n] / K.lines[q].BA[n]).toFixed(1)}</td></tr>`).join("")}</table>`; }
  function draw() { lines(); gap(); jobs(); mix(); cols("sbDrink", K.places.fifths.alcmon, 62, "Drank in the past month, %"); cols("sbDie", K.places.fifths.death, 18, "Deaths caused by alcohol per 100,000"); }
  function boot() { const o = q => `<option value="${q}">${WHAT[q]}</option>`, all = Object.keys(WHAT); $("sbKey").innerHTML = `<optgroup label="Alcohol">${all.slice(0, 4).map(o).join("")}</optgroup><optgroup label="Overdoses involving">${all.slice(4).map(o).join("")}</optgroup>`; $("sbKey").onchange = e => { k = e.target.value; lines(); }; table(); let w = 0; new ResizeObserver(() => { const q = $("sbLines").clientWidth; if (q && q !== w) { w = q; draw(); } }).observe($("sbLines")); }
  return { boot, theme: draw };
})();
