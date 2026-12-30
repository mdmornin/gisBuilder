// Correlation lab: percentile ranks, optional controls and within-state comparison, intervals from resampling whole states.
const Lab = (() => {
  const CONTROLS = { fact80: ["Factory jobs 1980", ["fact80"]], place: ["Rural and density", ["rural", "density"]], age: ["Age", ["age65"]], race: ["Race and ethnicity", ["black", "hispanic", "native"]], poverty: ["Poverty and income", ["childpov", "income"]], edu: ["Education", ["ba"]] };
  let x = "piece80", y = "stimdeath", on = new Set(), within = false, pts = null, prev = null, t = 1, raf = 0, cv, g, W, H, hov = -1;
  const covs = () => [...on].flatMap(k => CONTROLS[k][1]).filter(k => k !== x && k !== y);
  function prep(cs) { // rows complete on the controls, with an orthonormal basis for them (and for state averages)
    return ids => { const rows = []; for (let i = 0; i < N; i++) if (ids.concat(cs).every(k => !isNaN(LAYER[k].x[i]))) rows.push(i); return rows; }; }
  function center(v, rows) { if (within) { const s = {}, n = {}; rows.forEach((i, j) => { const k = D.state[i]; s[k] = (s[k] || 0) + v[j]; n[k] = (n[k] || 0) + 1; }); return v.map((q, j) => q - s[D.state[rows[j]]] / n[D.state[rows[j]]]); } const m = v.reduce((a, b) => a + b, 0) / v.length; return v.map(q => q - m); }
  function ranks(id, rows) { const a = new Float64Array(N).fill(NaN); rows.forEach(i => a[i] = LAYER[id].x[i]); const r = rankOf(a); return rows.map(i => r[i]); }
  const dot = (a, b) => { let s = 0; for (let i = 0; i < a.length; i++) s += a[i] * b[i]; return s; };
  function basis(cs, rows) { const Q = []; cs.forEach(c => { let v = center(ranks(c, rows), rows); Q.forEach(q => { const d = dot(q, v); v = v.map((a, i) => a - d * q[i]); }); const n = Math.sqrt(dot(v, v)); if (n > 1e-6) Q.push(v.map(a => a / n)); }); return Q; }
  function resid(id, rows, Q) { let v = center(ranks(id, rows), rows); Q.forEach(q => { const d = dot(q, v); v = v.map((a, i) => a - d * q[i]); }); return v; }
  const corr = (a, b) => { const s = Math.sqrt(dot(a, a) * dot(b, b)); return s > 1e-9 ? dot(a, b) / s : NaN; };
  function relate(a, b, cs) { const rows = prep(cs)([a, b]), Q = basis(cs, rows), u = resid(a, rows, Q), v = resid(b, rows, Q); return { rows, u, v, r: corr(u, v) }; }
  function interval(q) { const S = {}; q.rows.forEach((i, j) => { const s = S[D.state[i]] ??= [0, 0, 0]; s[0] += q.u[j] ** 2; s[1] += q.v[j] ** 2; s[2] += q.u[j] * q.v[j]; }); const k = Object.values(S), out = []; let seed = 11; const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647;
    for (let b = 0; b < 1000; b++) { let a = 0, c = 0, d = 0; for (let j = 0; j < k.length; j++) { const s = k[Math.floor(rnd() * k.length)]; a += s[0]; c += s[1]; d += s[2]; } out.push(d / Math.sqrt(a * c)); } out.sort((a, b) => a - b); return [out[25], out[974]]; }

  const words = r => { const a = Math.abs(r); return a < .1 ? "essentially unrelated" : (a < .3 ? "weakly" : a < .5 ? "moderately" : "strongly") + (r > 0 ? " and positively related" : " and negatively related"); };
  function update() {
    const cs = covs(), q = relate(x, y, cs), ci = interval(q), X = LAYER[x], Y = LAYER[y], adj = cs.length || within;
    prev = pts; const scale = v => { if (!adj) return v.map(a => a + .5); const s = [...v].map(Math.abs).sort((a, b) => a - b)[Math.floor(v.length * .985)] || 1; return v.map(a => .5 + clamp(a / s, -1.04, 1.04) * .48); };
    const px = scale(q.u), py = scale(q.v); pts = { x: new Float32Array(N).fill(NaN), y: new Float32Array(N).fill(NaN), slope: dot(q.u, q.v) / dot(q.u, q.u), adj }; q.rows.forEach((i, j) => { pts.x[i] = px[j]; pts.y[i] = py[j]; });
    const sx = adj ? Math.max(...q.u.map(Math.abs)) : 1; pts.line = adj ? pts.slope * ([...q.u].map(Math.abs).sort((a, b) => a - b)[Math.floor(q.u.length * .985)] / [...q.v].map(Math.abs).sort((a, b) => a - b)[Math.floor(q.v.length * .985)]) : pts.slope;
    t = prev && !still ? 0 : 1; kick();
    const region = [X, Y].some(l => l.kind === "region"), wide = ci[0] < 0 && ci[1] > 0;
    $("labRead").innerHTML = `<span class="big">${sgn(q.r)}</span> rank correlation${adj ? ", adjusted" : ""} <span class="muted">(95% interval ${sgn(ci[0])} to ${sgn(ci[1])}, ${num(q.rows.length)} counties)</span><br><b>${esc(X.label)}</b> and <b>${esc(Y.label.toLowerCase())}</b> are ${words(q.r)}${adj ? " once the ticked factors are held constant" : ""}.${wide && Math.abs(q.r) >= .1 ? " The interval includes zero, so this could be chance." : ""}${region ? " NSDUH values are shared by whole regions, so there are really only 391 separate survey values." : ""}${[X, Y].every(l => l.kind === "model" || l.source === "chr") ? " Some county estimates are themselves modelled from local demographics, which can inflate links between them." : ""}`;
    rankList(cs);
  }
  function rankList(cs) {
    const Y = LAYER[y], list = D.layers.filter(l => l.group !== Y.group && l.id !== y && l.n > 1500 && !cs.includes(l.id)).map(l => ({ l, r: relate(l.id, y, cs).r })).filter(q => !isNaN(q.r)).sort((a, b) => Math.abs(b.r) - Math.abs(a.r)), top = list.slice(0, 14), me = list.findIndex(q => q.l.id === x); if (me >= 14) top.push(list[me]);
    $("rankHead").textContent = `What tracks with ${Y.label.toLowerCase()}?`;
    $("rankList").innerHTML = top.map(q => `<button class="rk" type="button" data-id="${esc(q.l.id)}" aria-pressed="${q.l.id === x}"><span>${esc(q.l.label)}</span><span class="t"><i style="left:${q.r < 0 ? 50 - Math.min(50, -q.r * 62) : 50}%;width:${Math.min(50, Math.abs(q.r) * 62)}%;background:var(${q.r < 0 ? "--neg" : "--pos"})"></i></span><span>${sgn(q.r)}</span></button>`).join("") + (me >= 14 ? `<p class="muted" style="font-size:12px;margin:6px 4px 0">${esc(LAYER[x].label)} ranks ${me + 1} of ${list.length}.</p>` : "");
    $("rankList").querySelectorAll("button").forEach(b => b.onclick = () => pick(b.dataset.id, y));
  }
  function pick(a, b, reset) { x = a; y = b; if (reset) { on.clear(); within = false; chips(); } $("labX").value = x; $("labY").value = y; update(); }
  function chips() { $("labCtl").innerHTML = Object.entries(CONTROLS).map(([k, v]) => `<button class="chipbtn" type="button" data-c="${k}" aria-pressed="${on.has(k)}">${v[0]}</button>`).join("") + `<button class="chipbtn" type="button" data-c="within" aria-pressed="${within}">Compare within states</button>`; $("labCtl").querySelectorAll("button").forEach(b => b.onclick = () => { const k = b.dataset.c; if (k === "within") within = !within; else on.has(k) ? on.delete(k) : on.add(k); b.setAttribute("aria-pressed", k === "within" ? within : on.has(k)); update(); }); }
  function kick() { if (!raf) raf = requestAnimationFrame(frame); } let last = 0;
  const L = 46, B = 44, T = 12, R = 14, sx = v => L + v * (W - L - R), sy = v => T + (1 - v) * (H - T - B);
  function at(i) { const e = ease(t), a = prev && t < 1 && !isNaN(prev.x[i]) ? prev : pts; return [a.x[i] + (pts.x[i] - a.x[i]) * e, a.y[i] + (pts.y[i] - a.y[i]) * e]; }
  function frame(now) { raf = 0; const dt = last && now - last < 200 ? (now - last) / 1000 : .016; last = now; if (t < 1) t = Math.min(1, t + dt / .9); draw(); if (t < 1) kick(); }
  function draw() {
    const q = Math.min(devicePixelRatio || 1, 2); if (cv.width !== W * q || cv.height !== H * q) { cv.width = W * q; cv.height = H * q; } g.setTransform(q, 0, 0, q, 0, 0); g.clearRect(0, 0, W, H);
    g.strokeStyle = css("--grid"); g.fillStyle = css("--muted"); g.font = "11px system-ui, sans-serif"; g.lineWidth = 1;
    [0, .25, .5, .75, 1].forEach(v => { g.beginPath(); g.moveTo(sx(v), sy(0)); g.lineTo(sx(v), sy(1)); g.moveTo(sx(0), sy(v)); g.lineTo(sx(1), sy(v)); g.stroke(); if (!pts.adj) { g.textAlign = "center"; g.fillText(v * 100, sx(v), sy(0) + 15); g.textAlign = "right"; g.fillText(v * 100, sx(0) - 7, sy(v) + 4); } });
    if (pts.adj) { g.textAlign = "left"; g.fillText("lower than expected", sx(0), sy(0) + 15); g.textAlign = "right"; g.fillText("higher than expected", sx(1), sy(0) + 15); }
    g.fillStyle = css("--ink-2"); g.font = "12px system-ui, sans-serif"; g.textAlign = "center"; const suf = pts.adj ? "" : ", percentile of counties"; const fit = (s, w) => { while (g.measureText(s).width > w && s.length > 8) s = s.slice(0, -2).trimEnd() + "…"; return s; };
    g.fillText(fit(LAYER[x].label + suf, W - L - R), (sx(0) + sx(1)) / 2, H - 8); g.save(); g.translate(13, (sy(0) + sy(1)) / 2); g.rotate(-Math.PI / 2); g.fillText(fit(LAYER[y].label + suf, H - T - B), 0, 0); g.restore();
    g.save(); g.beginPath(); g.rect(L - 4, T - 4, W - L - R + 8, H - T - B + 8); g.clip(); g.fillStyle = css("--s1"); g.globalAlpha = .38; g.beginPath(); for (let i = 0; i < N; i++) { if (isNaN(pts.x[i])) continue; const [a, b] = at(i); g.moveTo(sx(a) + 2.1, sy(b)); g.arc(sx(a), sy(b), 2.1, 0, 6.2832); } g.fill(); g.globalAlpha = 1;
    g.strokeStyle = css("--ink"); g.lineWidth = 2; const m = pts.line; g.beginPath(); g.moveTo(sx(0), sy(.5 - m / 2)); g.lineTo(sx(1), sy(.5 + m / 2)); g.stroke(); g.restore();
    if (hov >= 0) { const [a, b] = at(hov); g.fillStyle = css("--s2"); g.strokeStyle = css("--surface"); g.beginPath(); g.arc(sx(a), sy(b), 5.5, 0, 6.2832); g.fill(); g.stroke(); }
  }
  function resize() { W = cv.clientWidth; H = Math.round(clamp(W * .78, 300, 470)); cv.style.height = H + "px"; draw(); }

  // ---------- all pairs ----------
  let M = null; const mg = 170;
  function matrix() {
    const c = $("matrix"), ls = D.layers.filter(l => l.kind !== "user" && !["piece80doc"].includes(l.id)), n = ls.length, cell = Math.max(8, Math.min(12, Math.floor(($("matrixWrap").clientWidth - mg - 8) / n))), w = mg + n * cell + 4, h = 20 + n * cell + 4, q = Math.min(devicePixelRatio || 1, 2), m = c.getContext("2d");
    if (!M) { const r = ls.map(l => l.rank); M = ls.map((_, i) => ls.map((_, j) => { if (j > i) return 0; let s = 0, a = 0, b = 0, aa = 0, bb = 0, ab = 0; for (let k = 0; k < N; k++) { const u = r[i][k], v = r[j][k]; if (isNaN(u) || isNaN(v)) continue; s++; a += u; b += v; aa += u * u; bb += v * v; ab += u * v; } return (ab - a * b / s) / Math.sqrt((aa - a * a / s) * (bb - b * b / s)); })); for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) M[i][j] = M[j][i]; }
    c.width = w * q; c.height = h * q; c.style.width = w + "px"; c.style.height = h + "px"; m.setTransform(q, 0, 0, q, 0, 0); m.clearRect(0, 0, w, h); const col = [...Array(41)].map((_, i) => diverge((i - 20) / 20 / .7));
    for (let i = 0; i < n; i++) { m.fillStyle = css("--ink-2"); m.font = `${Math.min(10.5, cell + 1)}px system-ui, sans-serif`; m.textAlign = "right"; let s = ls[i].label; while (m.measureText(s).width > mg - 8) s = s.slice(0, -2).trimEnd() + "…"; m.fillText(s, mg - 5, 20 + i * cell + cell - 1.5); for (let j = 0; j < n; j++) { m.fillStyle = col[Math.round(M[i][j] * 20) + 20]; m.fillRect(mg + j * cell, 20 + i * cell, cell - .6, cell - .6); } }
    let g0 = null; m.textAlign = "left"; m.font = "600 10.5px system-ui, sans-serif"; let end = 0; ls.forEach((l, i) => { if (l.group !== g0) { g0 = l.group; const X = mg + i * cell; m.fillStyle = css("--ink"); if (X >= end) { m.fillText(g0, X, 12); end = X + m.measureText(g0).width + 8; } if (i) { m.fillStyle = css("--surface"); m.fillRect(X - 1.4, 20, 1.6, n * cell); m.fillRect(mg, 20 + i * cell - 1.4, n * cell, 1.6); } } });
    const find = e => { const r = c.getBoundingClientRect(), j = Math.floor((e.clientX - r.left - mg) / cell), i = Math.floor((e.clientY - r.top - 20) / cell); return i >= 0 && j >= 0 && i < n && j < n ? [i, j] : null; };
    c.onmousemove = e => { const f = find(e); f ? show(e.clientX, e.clientY, `<b>${esc(ls[f[0]].label)}</b><br><span class="k">and</span> <b>${esc(ls[f[1]].label)}</b><br>rank correlation ${sgn(M[f[0]][f[1]])}`) : hide(); }; c.onmouseleave = hide;
    c.onclick = e => { const f = find(e); if (f && f[0] !== f[1]) { pick(ls[f[1]].id, ls[f[0]].id, true); $("lab").scrollIntoView({ behavior: still ? "auto" : "smooth" }); } };
  }
  function menus() { options($("labX"), x); options($("labY"), y); }
  function boot() {
    cv = $("scatter"); g = cv.getContext("2d"); menus(); chips(); $("labX").onchange = e => pick(e.target.value, y); $("labY").onchange = e => pick(x, e.target.value); $("labSwap").onclick = () => pick(y, x); $("labMap").onclick = () => Atlas.go(x, y);
    W = cv.clientWidth; H = Math.round(clamp(W * .78, 300, 470)); cv.style.height = H + "px"; update(); matrix(); new ResizeObserver(() => { if (cv.clientWidth !== W) { resize(); matrix(); } }).observe(cv);
    cv.addEventListener("mousemove", e => { const r = cv.getBoundingClientRect(), a = e.clientX - r.left, b = e.clientY - r.top; let best = -1, bd = 196; for (let i = 0; i < N; i++) { if (isNaN(pts.x[i])) continue; const d = (sx(pts.x[i]) - a) ** 2 + (sy(pts.y[i]) - b) ** 2; if (d < bd) { bd = d; best = i; } } if (best !== hov) { hov = best; kick(); } best >= 0 ? show(e.clientX, e.clientY, `<b>${esc(place(best))}</b><br><span class="k">${esc(LAYER[x].label)}</span> ${withUnit(LAYER[x], LAYER[x].x[best])}<br><span class="k">${esc(LAYER[y].label)}</span> ${withUnit(LAYER[y], LAYER[y].x[best])}`) : hide(); });
    cv.addEventListener("mouseleave", () => { hov = -1; hide(); kick(); });
  }
  return { boot, menus, theme() { draw(); matrix(); }, pick, relate, interval };
})();
