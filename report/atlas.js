// The map: one canvas, three arrangements (map, population bubbles, similarity map), crossfading colours and a year player.
const Atlas = (() => {
  const G = D.geo, W0 = 1030, H0 = 610, OX = 62, cv = $("map"), g = cv.getContext("2d"), X = new Float32Array(N), Y = new Float32Array(N), box = [];
  const shapes = new Array(N); let borders = null, W = 0, H = 0, S = 1, dpr = 1, raf = 0;
  let A = "piece80", B = "", mode = "map", colorBy = "layer", sel = -1, hov = -1, cam = { x: W0 / 2, y: H0 / 2, k: 1 }, fly = null;
  const cur = new Float32Array(3 * N), from = new Float32Array(3 * N), to = new Float32Array(3 * N); let fade = 1, morph = null, play = null, tour = null;
  const here = { px: new Float32Array(N), py: new Float32Array(N), r: new Float32Array(N), solid: 1 }; let bubbles = null; // solid: 1 = polygons, 0 = dots

  (function build() {
    const pts = G.arcs.map(a => { const p = [a[0], a[1]]; for (let i = 2; i < a.length; i += 2) p.push(p[p.length - 2] + a[i], p[p.length - 2 + 1] + a[i + 1]); for (let i = 0; i < p.length; i++) p[i] = p[i] / G.grid + (i % 2 ? 0 : OX); return p; });
    const line = (path, id, first) => { const p = pts[id < 0 ? ~id : id], n = p.length / 2; for (let j = 0; j < n; j++) { const q = id < 0 ? n - 1 - j : j; j || !first ? path.lineTo(p[2 * q], p[2 * q + 1]) : path.moveTo(p[2 * q], p[2 * q + 1]); } };
    G.counties.forEach((rings, i) => {
      const path = new Path2D(); let best = 0, b = [1e9, 1e9, -1e9, -1e9];
      rings.forEach(r => { r.forEach((id, j) => line(path, id, !j)); path.closePath();
        const q = r.flatMap(id => { const p = pts[id < 0 ? ~id : id], o = []; for (let j = 0; j < p.length; j += 2) o.push([p[j], p[j + 1]]); return id < 0 ? o.reverse() : o; }); let a = 0, cx = 0, cy = 0;
        for (let j = 0; j < q.length; j++) { const [x0, y0] = q[j], [x1, y1] = q[(j + 1) % q.length], c = x0 * y1 - x1 * y0; a += c; cx += (x0 + x1) * c; cy += (y0 + y1) * c; b = [Math.min(b[0], x0), Math.min(b[1], y0), Math.max(b[2], x0), Math.max(b[3], y0)]; }
        if (Math.abs(a) > best) { best = Math.abs(a); X[i] = cx / 3 / a; Y[i] = cy / 3 / a; } });
      if (!best) { X[i] = (b[0] + b[2]) / 2; Y[i] = (b[1] + b[3]) / 2; } shapes[i] = path; box[i] = b; });
    borders = new Path2D(); G.border.forEach(id => { const p = pts[id]; borders.moveTo(p[0], p[1]); for (let j = 2; j < p.length; j += 2) borders.lineTo(p[j], p[j + 1]); });
  })();
  const popR = (i, k) => Math.max(.7, Math.sqrt((D.pop[i] || 2e4) / 1e6) * k);
  function layoutBubbles() { // push overlapping circles apart, starting from true positions
    if (bubbles) return bubbles; const x = X.slice(), y = Y.slice(), r = new Float32Array(N).map((_, i) => popR(i, 9.5));
    for (let it = 0; it < 70; it++) { const cell = 12, grid = new Map(), key = (a, b) => a * 1000 + b;
      for (let i = 0; i < N; i++) { const k = key(Math.floor(x[i] / cell), Math.floor(y[i] / cell)); (grid.get(k) || grid.set(k, []).get(k)).push(i); }
      for (let i = 0; i < N; i++) { const R = Math.ceil((r[i] + 6) / cell), a0 = Math.floor(x[i] / cell), b0 = Math.floor(y[i] / cell);
        for (let a = a0 - R; a <= a0 + R; a++) for (let b = b0 - R; b <= b0 + R; b++) for (const j of grid.get(key(a, b)) || []) { if (j <= i && r[j] <= 18) continue; if (j === i) continue; const dx = x[j] - x[i], dy = y[j] - y[i], d = Math.hypot(dx, dy) || .01, o = r[i] + r[j] + .25 - d; if (o <= 0) continue; const m = r[i] ** 2 + r[j] ** 2, u = o / d * .5; x[i] -= dx * u * r[j] ** 2 / m; y[i] -= dy * u * r[j] ** 2 / m; x[j] += dx * u * r[i] ** 2 / m; y[j] += dy * u * r[i] ** 2 / m; } }
      for (let i = 0; i < N; i++) { x[i] += (X[i] - x[i]) * .03; y[i] += (Y[i] - y[i]) * .03; } }
    return bubbles = { px: x, py: y, r, solid: 0 };
  }
  function target(m) {
    if (m === "map") return { px: X, py: Y, r: new Float32Array(N).fill(1.6), solid: 1 };
    if (m === "bubbles") return layoutBubbles();
    const px = new Float32Array(N), py = new Float32Array(N), r = new Float32Array(N); D.types.xy.forEach((p, i) => { px[i] = p ? 60 + p[0] / 1000 * (W0 - 120) : X[i]; py[i] = p ? 30 + (1 - p[1] / 1000) * (H0 - 60) : -40; r[i] = p ? clamp(popR(i, 4), 2, 13) : 0; }); return { px, py, r, solid: 0 };
  }

  // ---------- colour ----------
  function breaks(l) { if (l.div) return [-3, -2, -1, 0, 1, 2, 3].map(i => i * l.div); const b = []; for (let i = 1; i < 7; i++) { const v = l.q(i / 7); if (v > (b.length ? b[b.length - 1] : l.min)) b.push(v); } return b; }
  const shade = (l, b, i) => l.div ? divergeRGB(Math.sign(i - 3.5) * (.22 + .26 * (Math.abs(i - 3.5) - .5))) : ramp(b.length ? i / b.length : .5);
  const cls = (b, v) => { let i = 0; while (i < b.length && v >= b[i]) i++; return i; };
  function bi(a, b) { const c = ["--bi0", "--biA", "--biB", "--biAB"].map(k => rgb(css(k))); return lerp(lerp(c[0], c[1], a / 2), lerp(c[2], c[3], a / 2), b / 2); }
  const third = (l, v) => v < l.q(1 / 3) ? 0 : v < l.q(2 / 3) ? 1 : 2, SE = () => D.series[$("selYear").value], OD = y => SE().v[clamp(y, 0, SE().v.length - 1)], odt = v => { const k = SE().ticks; let i = 0; while (i < k.length - 1 && v >= k[i + 1]) i++; const hi = k[i + 1] ?? k[i] * 1.0001; return clamp((i + clamp((v - k[i]) / (hi - k[i]), 0, 1) * (i < k.length - 1)) / (k.length - 1), 0, 1); };
  const yearRamp = t => SE().div ? divergeRGB(2 * t - 1) : ramp(t), tick = v => SE().div ? (v ? lead(v) + Math.abs(v) : "even") : v;
  function colors(out) {
    const none = rgb(css("--none")), put = (i, c) => { out[3 * i] = c[0]; out[3 * i + 1] = c[1]; out[3 * i + 2] = c[2]; };
    if (colorBy === "types") { const c = TYPE.map(t => rgb(css(t))); for (let i = 0; i < N; i++) put(i, D.types.label[i] === null ? none : c[D.types.label[i]]); }
    else if (play) { const y = Math.floor(play.y), f = play.y - y, a = OD(y), b = OD(y + 1), lut = [...Array(65)].map((_, i) => yearRamp(i / 64)); for (let i = 0; i < N; i++) put(i, a[i] === null || b[i] === null ? none : lut[Math.round(odt((a[i] + (b[i] - a[i]) * f) / SE().m) * 64)]); }
    else if (B) { const a = LAYER[A], b = LAYER[B], pal = [0, 1, 2].map(q => [0, 1, 2].map(p => bi(p, q))); for (let i = 0; i < N; i++) put(i, isNaN(a.x[i]) || isNaN(b.x[i]) ? none : pal[third(b, b.x[i])][third(a, a.x[i])]); }
    else { const l = LAYER[A], b = breaks(l), pal = [...Array(b.length + 1)].map((_, i) => shade(l, b, i)); for (let i = 0; i < N; i++) put(i, isNaN(l.x[i]) ? none : pal[cls(b, l.x[i])]); }
  }
  function paint(jump) { from.set(cur); colors(to); fade = jump || still ? 1 : 0; if (fade) cur.set(to); legend(); kick(); }

  // ---------- drawing ----------
  const px = x => (x - cam.x) * cam.k * S + W / 2, py = y => (y - cam.y) * cam.k * S + H / 2, ux = p => (p - W / 2) / (cam.k * S) + cam.x, uy = p => (p - H / 2) / (cam.k * S) + cam.y;
  function draw() {
    const z = cam.k * S; g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H); g.setTransform(z * dpr, 0, 0, z * dpr, (W / 2 - cam.x * z) * dpr, (H / 2 - cam.y * z) * dpr);
    const s = here.solid, col = i => `rgb(${cur[3 * i] | 0},${cur[3 * i + 1] | 0},${cur[3 * i + 2] | 0})`, surf = css("--surface");
    const x0 = ux(0), x1 = ux(W), y0 = uy(0), y1 = uy(H);
    if (s >= 1) {
      g.lineWidth = .6 / z; g.lineJoin = "round";
      for (let i = 0; i < N; i++) { const b = box[i]; if (b[2] < x0 || b[0] > x1 || b[3] < y0 || b[1] > y1) continue; g.fillStyle = col(i); g.fill(shapes[i]); g.strokeStyle = cam.k > 2.2 ? surf : g.fillStyle; g.stroke(shapes[i]); }
      g.strokeStyle = surf; g.lineWidth = 1.1 / z; g.stroke(borders);
    } else {
      const base = g.getTransform();
      if (s > .02) for (let i = 0; i < N; i++) { g.setTransform(base); g.translate(here.px[i], here.py[i]); g.scale(s, s); g.translate(-X[i], -Y[i]); g.fillStyle = col(i); g.fill(shapes[i]); }
      g.setTransform(base); g.lineWidth = .8 / z; g.strokeStyle = surf;
      for (let i = 0; i < N; i++) { const r = here.r[i] * (1 - s) / (mode === "types" ? cam.k ** .45 : 1); if (r < .05) continue; g.fillStyle = col(i); g.beginPath(); g.arc(here.px[i], here.py[i], r, 0, 6.2832); g.fill(); if (r * z > 3) g.stroke(); }
    }
    for (const [i, w] of [[hov, 1.6], [sel, 2.6]]) if (i >= 0) { g.strokeStyle = css("--ink"); g.lineWidth = w / z; if (s >= 1) g.stroke(shapes[i]); else { g.beginPath(); g.arc(here.px[i], here.py[i], here.r[i] / (mode === "types" ? cam.k ** .45 : 1) + 1.5 / z, 0, 6.2832); g.stroke(); } }
    if (mode === "types" && !morph) names();
  }
  function names() { g.setTransform(dpr, 0, 0, dpr, 0, 0); g.textAlign = "center"; g.lineJoin = "round"; g.font = `700 ${W < 600 ? 11 : 14}px system-ui, sans-serif`;
    D.types.names.forEach((t, k) => { let x = 0, y = 0, n = 0; D.types.label.forEach((l, i) => { if (l === k) { x += here.px[i]; y += here.py[i]; n++; } }); const w = g.measureText(t.name).width / 2 + 6, sx = clamp(px(x / n), w, W - w), sy = py(y / n); g.lineWidth = 5; g.strokeStyle = css("--surface"); g.strokeText(t.name, sx, sy); g.fillStyle = css("--ink"); g.fillText(t.name, sx, sy); }); }
  function kick() { if (!raf) raf = requestAnimationFrame(frame); }
  let last = 0;
  function frame(now) {
    raf = 0; const dt = Math.min(.05, last && now - last < 200 ? (now - last) / 1000 : .016); last = now; let live = false;
    if (fade < 1) { fade = Math.min(1, fade + dt / .6); const e = ease(fade); for (let i = 0; i < 3 * N; i++) cur[i] = from[i] + (to[i] - from[i]) * e; live = true; }
    if (morph) { morph.t = Math.min(1, morph.t + dt / 2.2); const { a, b, t } = morph, shrink = ease(clamp(a.solid ? t / .4 : (t - .6) / .4, 0, 1));
      for (let i = 0; i < N; i++) { const lag = a.solid || b.solid ? (a.solid ? .3 : 0) : .1, e = ease(clamp((t - lag - .25 * morph.d[i]) / .45, 0, 1)), dx = b.px[i] - a.px[i], dy = b.py[i] - a.py[i], q = Math.sin(Math.PI * e) * (morph.d[i] - .5) * .35; here.px[i] = a.px[i] + dx * e - dy * q; here.py[i] = a.py[i] + dy * e + dx * q; here.r[i] = a.r[i] + (b.r[i] - a.r[i]) * e; }
      here.solid = a.solid && b.solid ? 1 : a.solid ? 1 - shrink : b.solid ? shrink : 0; if (morph.t >= 1) { here.px.set(b.px); here.py.set(b.py); here.r.set(b.r); here.solid = b.solid; morph = null; } live = true; }
    if (fly) { fly.t = Math.min(1, fly.t + dt / 1.1); const e = ease(fly.t); cam = { x: fly.a.x + (fly.b.x - fly.a.x) * e, y: fly.a.y + (fly.b.y - fly.a.y) * e, k: fly.a.k * (fly.b.k / fly.a.k) ** e }; if (fly.t >= 1) fly = null; live = true; }
    if (play && play.on) { play.y += dt * 1.6; if (play.y >= SE().years.length - 1) { play.y = SE().years.length - 1; play.on = false; buttons(); } colors(cur); to.set(cur); year(); live = play.on; }
    draw(); if (live) kick();
  }
  const seed = Array.from({ length: N }, (_, i) => (Math.sin(i * 12.9898) * 43758.5453 % 1 + 1) % 1);
  function arrange(m) { if (m === mode && !morph) return; mode = m; cam = fly ? fly.b : cam; const b = target(m); flyTo({ x: W0 / 2, y: H0 / 2, k: 1 });
    if (still) { here.px.set(b.px); here.py.set(b.py); here.r.set(b.r); here.solid = b.solid; } else morph = { t: 0, a: { px: here.px.slice(), py: here.py.slice(), r: here.r.slice(), solid: here.solid }, b, d: seed }; hov = -1; buttons(); kick(); }
  function flyTo(b) { b.k = clamp(b.k, 1, 14); const mx = W0 / 2 / b.k, my = H0 / 2 / b.k; b.x = clamp(b.x, mx, W0 - mx); b.y = clamp(b.y, my, H0 - my); cv.style.touchAction = b.k > 1.01 ? "none" : "pan-y"; if (still) { cam = b; fly = null; } else fly = { a: { ...cam }, b, t: 0 }; kick(); }
  function resize() { W = cv.clientWidth; S = W / W0; H = Math.round(W * H0 / W0); dpr = Math.min(devicePixelRatio || 1, 2); cv.style.height = H + "px"; cv.width = W * dpr; cv.height = H * dpr; draw(); }

  // ---------- legend, buttons, profile ----------
  const missing = (...l) => l.some(q => q && q.n < N) ? `<span><i class="sw" style="background:var(--none)"></i>${l.some(q => q && q.source === "wonder") ? "Fewer than 10 deaths, or no data" : "No data"}</span>` : "";
  const missingAny = () => `<span><i class="sw" style="background:var(--none)"></i>No data</span>`;
  function legend() {
    const L = $("mapLegend"), a = LAYER[A], b = LAYER[B];
    if (colorBy === "types") L.innerHTML = D.types.names.map((t, i) => `<span><i class="sw" style="background:var(${TYPE[i]})"></i>${esc(t.name)}</span>`).join("");
    else if (play) { const q = SE(); L.innerHTML = `<b>${esc(q.name)}</b><span class="ramp">${q.ticks.map((v, i) => `<span><i style="background:${str(yearRamp(odt(v)))}"></i>${tick(v)}${!q.div && i === q.ticks.length - 1 ? "+" : ""}</span>`).join("")}</span><span>${esc(q.note)}</span>${missingAny()}`; }
    else if (B) L.innerHTML = `<span class="bisq" aria-hidden="true">${[2, 1, 0].map(q => [0, 1, 2].map(p => `<i style="background:${str(bi(p, q))}"></i>`).join("")).join("")}</span><span><b>→ ${esc(a.label)}</b><br><b>↑ ${esc(b.label)}</b><br>Each split into lowest, middle and highest third of counties</span><span><i class="sw" style="background:var(--biAB)"></i>High on both</span>${missing(a, b)}`;
    else { const k = breaks(a); L.innerHTML = `<b>${esc(a.label)}</b><span class="ramp">${[a.min, ...k].map((v, i) => `<span><i style="background:${str(shade(a, k, i))}"></i>${a.div ? (v ? lead(v) + Math.abs(v).toFixed(0) : "even") : fmtv(a, v)}</span>`).join("")}</span><span>${esc(a.unit)}, ${esc(a.years)}. Each step starts at the value shown.</span>${missing(a)}`; }
    $("layerNote").textContent = play || colorBy === "types" ? "" : [a, b].filter(Boolean).map(l => `${l.label}: ${l.note || "County Health Rankings 2025."}${l.kind === "region" ? " Survey estimate for a region of several counties, so neighbours often share a value." : l.kind === "model" ? " Modelled, not counted." : ""}`).join(" ");
  }
  function year() { $("yearBig").hidden = !play; if (play) { $("yearBig").textContent = SE().years[Math.round(play.y)]; $("yearRange").value = play.y; } }
  function buttons() { document.querySelectorAll("[data-arr]").forEach(b => b.setAttribute("aria-pressed", b.dataset.arr === mode)); $("btnTypes").setAttribute("aria-pressed", colorBy === "types"); $("btnPlay").textContent = play && play.on ? "❚❚ Pause" : "▶ Play the years"; $("yearRange").hidden = !play; if (play) $("yearRange").max = SE().years.length - 1; year(); }
  function set(a, b, keep) { if (a !== undefined) A = a; if (b !== undefined) B = b; if (!keep) { colorBy = "layer"; play = null; } $("selA").value = A; $("selB").value = B; paint(); buttons(); if (sel >= 0) profile(sel); save(); }
  function save() { try { history.replaceState(null, "", "#a=" + A + (B ? "&b=" + B : "")); } catch { } }
  const PROFILE = ["piece80", "fact80", "fact16", "meth", "stimdeath", "oddeath", "alcdeath", "pres24", "childpov", "income", "ba", "uninsured", "disability", "depress", "diabetes", "lifeexp"];
  function profile(i) { sel = i; const t = D.types.label[i], ids = [...new Set([A, B, ...PROFILE])].filter(k => LAYER[k]);
    $("profile").innerHTML = `<h3 style="font-size:17px">${esc(place(i))}</h3><p class="muted">${D.pop[i] ? num(D.pop[i]) + " people" : ""}${t === null ? "" : ` · <i class="sw" style="background:var(${TYPE[t]})"></i>${esc(D.types.names[t].name)}`}</p><div class="pct">${ids.map(k => { const l = LAYER[k], r = l.rank[i]; return `<span>${esc(l.label)}</span><span class="track" title="${isNaN(r) ? "" : "Higher than " + Math.round(r * 100) + "% of counties"}">${isNaN(r) ? "" : `<i style="left:calc(${(r * 100).toFixed(1)}% - 2px)"></i>`}</span><span>${isNaN(r) ? fmtv(l, NaN) : withUnit(l, l.x[i]).replace(/ of .*| a year|per 100,000|per 1,000/g, "")}</span>`; }).join("")}</div><p class="muted" style="font-size:12px;margin:10px 0 0">The marker shows where this county falls among all counties, from lowest (left) to highest (right).</p>`; kick(); }
  function hit(e) { const r = cv.getBoundingClientRect(), x = ux(e.clientX - r.left), y = uy(e.clientY - r.top);
    if (here.solid >= 1) { g.setTransform(1, 0, 0, 1, 0, 0); for (let i = 0; i < N; i++) { const b = box[i]; if (x >= b[0] && x <= b[2] && y >= b[1] && y <= b[3] && g.isPointInPath(shapes[i], x, y)) return i; } return -1; }
    let best = -1, bd = 14 / (cam.k * S); for (let i = 0; i < N; i++) { const d = Math.hypot(here.px[i] - x, here.py[i] - y) - here.r[i]; if (d < bd && here.r[i]) { bd = d; best = i; } } return best; }
  function tipFor(i) { const row = l => `<br><span class="k">${esc(l.label)}</span> <b>${withUnit(l, l.x[i])}</b>`, t = D.types.label[i];
    return `<b>${esc(place(i))}</b>` + (colorBy === "types" ? `<br>${t === null ? "not grouped" : esc(D.types.names[t].name)}` : play ? `<br><span class="k">${esc(SE().name)}, ${SE().years[Math.round(play.y)]}</span> <b>${(v => v == null ? "no data" : SE().div ? tick(v) + (v ? " points" : "") : (SE() === D.series.od && SE().years[Math.round(play.y)] < 2017 ? (v / SE().m >= 30 ? "over 30" : "about " + num(v / SE().m)) : num(v / SE().m)))(OD(Math.round(play.y))[i])}</b>` : row(LAYER[A]) + (B ? row(LAYER[B]) : "")); }

  let drag = null, moved = false;
  cv.addEventListener("pointerdown", e => { drag = { x: e.clientX, y: e.clientY, cx: cam.x, cy: cam.y }; moved = false; });
  addEventListener("pointerup", () => drag = null);
  cv.addEventListener("pointermove", e => { if (drag && cam.k > 1.01) { const dx = e.clientX - drag.x, dy = e.clientY - drag.y; if (Math.hypot(dx, dy) > 4) moved = true; if (moved) { cv.setPointerCapture(e.pointerId); const z = cam.k * S, mx = W0 / 2 / cam.k, my = H0 / 2 / cam.k; fly = null; cam.x = clamp(drag.cx - dx / z, mx, W0 - mx); cam.y = clamp(drag.cy - dy / z, my, H0 - my); hide(); return kick(); } } if (morph) return; const i = hit(e); if (i !== hov) { hov = i; kick(); } i >= 0 ? show(e.clientX, e.clientY, tipFor(i)) : hide(); });
  cv.addEventListener("pointerleave", () => { hov = -1; hide(); kick(); });
  cv.addEventListener("click", e => { if (moved || morph) return; const i = hit(e); if (i >= 0) profile(i); });
  cv.addEventListener("dblclick", e => { const r = cv.getBoundingClientRect(); flyTo({ x: ux(e.clientX - r.left), y: uy(e.clientY - r.top), k: cam.k * 2.2 }); });
  cv.addEventListener("wheel", e => { if (!e.ctrlKey && !e.metaKey) return; e.preventDefault(); const r = cv.getBoundingClientRect(), x = ux(e.clientX - r.left), y = uy(e.clientY - r.top), k = clamp(cam.k * Math.exp(-e.deltaY / 300), 1, 14), q = cam.k / k, mx = W0 / 2 / k, my = H0 / 2 / k; fly = null; cam = { k, x: clamp(x + (cam.x - x) * q, mx, W0 - mx), y: clamp(y + (cam.y - y) * q, my, H0 - my) }; kick(); }, { passive: false });
  cv.addEventListener("keydown", e => { const s = 60 / cam.k, m = { ArrowLeft: [-s, 0], ArrowRight: [s, 0], ArrowUp: [0, -s], ArrowDown: [0, s] }[e.key]; if (m && cam.k > 1.01) { e.preventDefault(); flyTo({ x: cam.x + m[0], y: cam.y + m[1], k: cam.k }); } if (e.key === "+" || e.key === "=") flyTo({ ...cam, k: cam.k * 1.6 }); if (e.key === "-") flyTo({ ...cam, k: cam.k / 1.6 }); });
  document.querySelectorAll("[data-z]").forEach(b => b.onclick = () => flyTo(b.dataset.z === "0" ? { x: W0 / 2, y: H0 / 2, k: 1 } : { ...cam, k: cam.k * (b.dataset.z === "+" ? 1.8 : 1 / 1.8) }));
  document.querySelectorAll("[data-arr]").forEach(b => b.onclick = () => { stop(); if (b.dataset.arr === "types" && !play) { colorBy = "types"; paint(); } arrange(b.dataset.arr); });
  $("btnTypes").onclick = () => { stop(); play = null; colorBy = colorBy === "types" ? "layer" : "types"; paint(); buttons(); };
  $("btnPlay").onclick = () => { stop(); colorBy = "layer"; if (!play) play = { y: 0, on: true }; else if (play.on) play.on = false; else { if (play.y >= SE().years.length - 1) play.y = 0; play.on = true; } if (still && play.on) { play.on = false; play.y = SE().years.length - 1; } paint(true); buttons(); };
  $("selYear").onchange = () => { stop(); colorBy = "layer"; play = { y: still ? SE().years.length - 1 : 0, on: !still }; paint(true); buttons(); };
  $("yearRange").max = SE().years.length - 1; $("yearRange").oninput = e => { play = { y: +e.target.value, on: false }; paint(true); buttons(); };
  $("selA").onchange = e => { stop(); set(e.target.value); }; $("selB").onchange = e => { stop(); set(undefined, e.target.value); }; $("btnSwap").onclick = () => { if (B) set(B, A); };
  const idx = {}; for (let i = 0; i < N; i++) idx[place(i).toLowerCase()] = i;
  $("counties").innerHTML = D.names.map((_, i) => `<option value="${esc(place(i))}">`).join("");
  $("find").onchange = e => { const i = idx[e.target.value.toLowerCase()]; if (i === undefined) return; stop(); if (mode !== "map") arrange("map"); profile(i); setTimeout(() => flyTo({ x: X[i], y: Y[i], k: 6 }), morph ? 2300 : 0); };

  // ---------- guided tour ----------
  const STOPS = [
    ["Where factory piecework was", "Darker counties had more of their 1980 jobs in piece-rate industries. The band across the South is sewing plants. Around Pittsburgh and the Indiana shore of Lake Michigan it is mostly steel.", () => { arrange("map"); set("piece80", ""); }],
    ["Where people say they use meth", "Survey estimates for 2021–23. West Virginia, Nevada, New Mexico, Kentucky and Arkansas are highest. Four in ten of the highest-use counties had almost no piece-rate industry in 1980.", () => { arrange("map"); set("meth", ""); }],
    ["Both at once", "Counties in the darkest shade (palest in dark mode) are in the top third of both. They cluster in Tennessee, Kentucky and Missouri, which can make the idea look right. Across all counties the two maps are unrelated.", () => { arrange("map"); set("piece80", "meth"); }],
    ["Every person counts the same", "Here each county is a bubble sized by population. The empty-looking West shrinks and the cities take over.", () => { set("stimdeath", ""); arrange("bubbles"); }],
    ["Counties that resemble each other", "Now geography is dropped. Counties sit near others with similar work, income, schooling and population. No drug or health data was used to place them.", () => { colorBy = "types"; play = null; paint(); arrange("types"); }],
    ["A quarter century of overdoses", "New Mexico, Nevada and West Virginia darken first. By 2021 a third of all counties are above 30 deaths per 100,000, where the color scale stops.", () => { arrange("map"); colorBy = "layer"; $("selYear").value = "od"; play = { y: 0, on: !still }; if (still) play.y = SE().years.length - 1; paint(true); buttons(); }]];
  function step(i) { if (i >= STOPS.length) return stop(); tour = i; $("story").hidden = false; $("storyText").innerHTML = `<b>${STOPS[i][0]}</b><br>${STOPS[i][1]}`; $("storyNext").textContent = i === STOPS.length - 1 ? "Done" : `Next (${i + 1} of ${STOPS.length})`; STOPS[i][2](); }
  function stop() { tour = null; $("story").hidden = true; }
  $("btnTour").onclick = () => step(0); $("storyNext").onclick = () => step(tour + 1); $("storyStop").onclick = stop;

  { const b = target("map"); here.px.set(b.px); here.py.set(b.py); here.r.set(b.r); }
  const h = Object.fromEntries(new URLSearchParams(location.hash.slice(1))); if (LAYER[h.a]) A = h.a; if (LAYER[h.b]) B = h.b;
  function menus() { options($("selA"), A); options($("selB"), B, "None"); }
  // small static map used by the guessing game
  function mini(canvas, id) { const c = canvas.getContext("2d"), w = canvas.clientWidth, z = w / W0, q = Math.min(devicePixelRatio || 1, 2), l = LAYER[id], b = breaks(l); canvas.width = w * q; canvas.height = w * H0 / W0 * q; canvas.style.height = w * H0 / W0 + "px"; c.setTransform(z * q, 0, 0, z * q, 0, 0); const pal = [...Array(b.length + 1)].map((_, i) => str(shade(l, b, i))); c.lineWidth = .6 / z; for (let i = 0; i < N; i++) { c.fillStyle = c.strokeStyle = isNaN(l.x[i]) ? css("--none") : pal[cls(b, l.x[i])]; c.fill(shapes[i]); c.stroke(shapes[i]); } c.strokeStyle = css("--surface"); c.lineWidth = 1 / z; c.stroke(borders); }
  return { boot() { menus(); resize(); paint(true); buttons(); new ResizeObserver(() => { if (cv.clientWidth !== W) resize(); }).observe(cv); profile(D.fips.indexOf("21135")); }, theme() { paint(true); }, menus, set, mini, go(a, b) { stop(); if (mode !== "map") arrange("map"); set(a, b ?? ""); $("atlas").scrollIntoView({ behavior: still ? "auto" : "smooth" }); }, state: () => ({ mode, A, B, colorBy, solid: here.solid, cam, morph: !!morph, play: play && play.y }) };
})();
