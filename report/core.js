// Shared helpers and data access.
const D = /*__DATA__*/null, N = D.fips.length, NS = "http://www.w3.org/2000/svg", $ = id => document.getElementById(id);
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const still = matchMedia("(prefers-reduced-motion: reduce)").matches, clamp = (v, a, b) => Math.max(a, Math.min(b, v)), ease = t => t < .5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2;
const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const num = v => v.toLocaleString("en-US"), sgn = (v, p = 2) => (v >= 0 ? "+" : "\u2212") + Math.abs(v).toFixed(p);
function el(t, a = {}, p) { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); if (p) p.appendChild(e); return e; }
function text(p, x, y, s, a = {}) { const t = el("text", { x, y, ...a }, p); t.textContent = s; return t; }
const svgIn = (id, w, h, label) => { $(id).innerHTML = ""; return el("svg", { width: w, height: h, viewBox: `0 0 ${w} ${h}`, role: "img", "aria-label": label }, $(id)); };
const tip = $("tip"), hide = () => tip.style.opacity = 0;
function show(x0, y0, html) { tip.innerHTML = html; tip.style.opacity = 1; const r = tip.getBoundingClientRect(); let x = x0 + 14, y = y0 + 14; if (x + r.width > innerWidth - 8) x = x0 - r.width - 14; if (y + r.height > innerHeight - 8) y = y0 - r.height - 14; tip.style.left = Math.max(4, x) + "px"; tip.style.top = Math.max(4, y) + "px"; }
function hover(n, html) { n.addEventListener("mousemove", e => show(e.clientX, e.clientY, html)); n.addEventListener("mouseleave", hide); }
const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)), lerp = (A, B, t) => A.map((v, i) => v + (B[i] - v) * t), str = c => `rgb(${c.map(Math.round).join(",")})`;
const ramp = t => t < .5 ? lerp(rgb(css("--seq-lo")), rgb(css("--seq-mid")), t * 2) : lerp(rgb(css("--seq-mid")), rgb(css("--seq-hi")), t * 2 - 1);
const divergeRGB = v => { const t = clamp(v, -1, 1); return lerp(rgb(css("--mid")), rgb(css(t >= 0 ? "--pos" : "--neg")), Math.abs(t)); }, diverge = v => str(divergeRGB(v));
const lead = v => v > 0 ? "R+" : v < 0 ? "D+" : ""; // a margin between the parties: which one it favors

// ---------- layers ----------
const LAYER = {};
function addLayer(l) {
  const m = 10 ** l.digits; l.x = Float64Array.from(l.v, v => v === null ? NaN : v / m); l.n = l.x.reduce((s, v) => s + !isNaN(v), 0);
  const s = Array.from(l.x).filter(v => !isNaN(v)).sort((a, b) => a - b); l.sorted = s; l.min = s[0]; l.max = s[s.length - 1];
  l.q = p => s[clamp(Math.floor(p * s.length), 0, s.length - 1)];
  l.div = /^pres(\d|ch)/.test(l.id) && (l.id.startsWith("presch") ? 10 : 15); // party margins: colors split at zero, in steps this wide
  l.rank = rankOf(l.x); delete l.v; LAYER[l.id] = l;
}
function rankOf(x) { // percentile ranks with ties averaged, NaN stays NaN
  const o = []; for (let i = 0; i < x.length; i++) if (!isNaN(x[i])) o.push(i); o.sort((a, b) => x[a] - x[b]); const r = new Float64Array(x.length).fill(NaN);
  for (let i = 0; i < o.length;) { let j = i; while (j + 1 < o.length && x[o[j + 1]] === x[o[i]]) j++; for (let k = i; k <= j; k++) r[o[k]] = (i + j + 1) / 2 / o.length; i = j + 1; } return r;
}
D.layers.forEach(addLayer);
const fmtv = (l, v) => l.div && !isNaN(v) ? lead(v) + Math.abs(v).toFixed(l.digits) : isNaN(v) ? (l.source === "wonder" || l.id === "od25" ? "fewer than 10 deaths" : l.id === "alcdeath" ? "too few deaths" : "no data") : v.toLocaleString("en-US", { minimumFractionDigits: l.digits, maximumFractionDigits: l.digits });
const withUnit = (l, v) => fmtv(l, v) + (isNaN(v) ? "" : (l.unit.startsWith("%") ? "" : " ") + l.unit);
const place = i => D.names[i] === D.states[D.state[i]] ? D.names[i] : `${D.names[i]}, ${D.states[D.state[i]]}`;
const TYPE = ["--t0", "--t1", "--t2", "--t3", "--t4"];
function options(sel, value, none) { // grouped <select>
  const g = {}; D.layers.forEach(l => (g[l.group] ??= []).push(l));
  sel.innerHTML = (none ? `<option value="">${none}</option>` : "") + Object.entries(g).map(([k, ls]) => `<optgroup label="${esc(k)}">${ls.map(l => `<option value="${esc(l.id)}">${esc(l.label)}</option>`).join("")}</optgroup>`).join(""); sel.value = value ?? "";
}
