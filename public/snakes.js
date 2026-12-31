"use strict";
/* ---- snakes and ladders: the server says where every star goes, this walks them there ----
   Shared by the TV and the phones. The page that shows it has SLH: root() finds the box, face(id) draws a star, side() fills the panel,
   snd holds its noises (none on a phone), me is the star that belongs to this phone: big, on top, the others smaller. */
const slXY = n => { const r = Math.floor((n - 1) / 10), c = (n - 1) % 10; return [(r % 2 ? 9 - c : c) * 10 + 5, 95 - r * 10] };
const SNC = [["#1f9d55", "#0c5a2e"], ["#d6336c", "#7a0f3c"], ["#7048e8", "#3b1f99"], ["#e8590c", "#8f3306"], ["#1c7ed6", "#0b4680"]];
const slSnake = (a, b, i) => { const C = SNC[i % 5]; return `<g class="snk" data-a="${a}" data-b="${b}" data-i="${i}"><g fill="none" stroke-linecap="round" stroke-linejoin="round"><path stroke="${C[1]}" stroke-width="2.5"/><path stroke="${C[0]}" stroke-width="1.8"/><path stroke="#ffffff88" stroke-width=".5" stroke-dasharray=".2 2.2"/></g><circle class="lump" r="3.5" fill="${C[0]}" stroke="${C[1]}" stroke-width=".5" opacity="0"/></g>` };
const slHead = i => { const C = SNC[i % 5]; return `<g class="hd"><path class="tg" d="M1.5 0H5.6L7.4-1.3M5.6 0L7.4 1.3" fill="none" stroke="#e0102f" stroke-width=".75" stroke-linecap="round" stroke-linejoin="round"/><ellipse rx="2.9" ry="2.35" fill="${C[0]}" stroke="${C[1]}" stroke-width=".4"/><g class="mo"><ellipse cx="1.5" rx="1.6" ry="1.75" fill="#5c0015"/><path d="M1.2-1.65l.5 1 .55-.85zM1.2 1.65l.5-1 .55.85z" fill="#fff"/></g><circle cx="-.3" cy="-1.25" r=".85" fill="#fff"/><circle cx="-.3" cy="1.25" r=".85" fill="#fff"/><circle cx="0" cy="-1.25" r=".42" fill="#111"/><circle cx="0" cy="1.25" r=".42" fill="#111"/></g>` };
/* The snakes are alive, and every move has a reason. While people roll, a snake hunts: its head stretches over one of its two red squares,
   the tongue tastes it, then it goes to the other one; now and then it snaps at a star sitting too close. In a fight it chews. Then it swallows the star. */
function slSnakes(t, still) {
  const g = S && S.game, on = g && g.pos;
  for (const n of SL.sn) {
    const { a, b, i } = n, [x1, y1] = slXY(a), [x2, y2] = slXY(b), L = Math.hypot(x2 - x1, y2 - y1), ux = (x2 - x1) / L, uy = (y2 - y1) / L, far = ([x, y]) => [x, y, Math.hypot(x - x1, y - y1)];
    let star = null, bd = 40, bite = null;
    if (on) for (const id in SL.tok) {
      const f = g.stp === "fight" && g.fight && g.fight[id], p = far(slXY(SL.at[id] || 1));
      if (f && !f[0] && f[1] === a && !g.done.includes(id)) bite = p; if (p[2] < bd && p[2] > 1 && (SL.at[id] || 1) < 100) { bd = p[2]; star = p }
    }
    const w = on && !g.paused && ((g.watch || []).find(z => z[0] === a) || []).slice(1) || [], beat = t / 2.4 + i * .43, turn = Math.floor(beat), ph = beat - turn, eq = n.eat ? t - n.eat.t0 : 9;
    let to = star, lean = 1.2, open = 0, tongue = (t * .45 + i * .31) % 1 < .3 ? Math.abs(Math.sin(t * 11)) : 0, speed = .12, big = 1, own = false;
    if (eq < .7) { to = far(n.eat.at); own = to[2] < 1; lean = own ? (eq < .3 ? -6 : -1) : to[2] - (eq < .3 ? 5 : .5); open = eq < .55 ? 1 : 0; tongue = 0; speed = .4; big = 1.55 }   // grab it and close the mouth
    else if (n.eat && eq < 2) { lean = .5; tongue = 0; big = 1.1 }
    else if (bite) { to = bite; own = bite[2] < 1; const c = Math.abs(Math.sin(t * 7)); lean = own ? -7.5 + 2.5 * c : Math.max(0, bite[2] - 8) + 3 * c; open = .35 + .65 * c; tongue = 0; speed = .5; big = 1.4 }
    else if (star && star[2] < 15 && turn % 3 === 2) { const hit = ph > .45 && ph < .65; lean = hit ? star[2] - 6 : ph < .45 ? -1.5 : 1; open = hit ? 1 : ph > .3 && ph < .7 ? .4 : 0; tongue = ph < .3 ? Math.abs(Math.sin(t * 14)) : 0; speed = hit ? .55 : .2; big = 1.2 }   // draws back, then snaps
    else if (w.length) { to = far(slXY(w[turn % w.length])); const there = ph > .12 && ph < .85; lean = there ? to[2] - 5.2 + .8 * Math.sin(t * 5) : 1.5; tongue = there ? Math.abs(Math.sin(t * 12)) : 0; big = 1.15 }   // over a red square, tasting it
    const wantA = own ? (y1 < 10 ? 0 : Math.atan2(uy, ux)) : to ? Math.atan2(to[1] - y1, to[0] - x1) : Math.atan2(-uy, -ux), da = Math.atan2(Math.sin(wantA - n.r), Math.cos(wantA - n.r));
    n.r += still ? da : da * Math.max(.16, speed); n.l += still ? lean - n.l : (lean - n.l) * speed; n.g = still ? big : n.g + (big - n.g) * .25;
    const hx = Math.cos(n.r) * n.l, hy = Math.sin(n.r) * n.l, k = Math.max(2, Math.round(L / 11)), N = k * 5, p = [];
    for (let j = 0; j <= N; j++) { const q = j / N, wv = Math.sin(q * Math.PI * k + t * 1.6 + i) * 2.1 * Math.min(1, q * 5, (1 - q) * 5), e = (1 - q) ** 4; p.push([x1 + ux * L * q - uy * wv + hx * e, y1 + uy * L * q + ux * wv + hy * e]) }
    let d = `M${p[0][0].toFixed(2)} ${p[0][1].toFixed(2)}`; for (let j = 1; j < N; j++) d += `Q${p[j][0].toFixed(2)} ${p[j][1].toFixed(2)} ${((p[j][0] + p[j + 1][0]) / 2).toFixed(2)} ${((p[j][1] + p[j + 1][1]) / 2).toFixed(2)}`; d += `L${p[N][0].toFixed(2)} ${p[N][1].toFixed(2)}`;
    n.p.forEach(e => e.setAttribute("d", d)); n.h.setAttribute("transform", `translate(${p[0][0].toFixed(2)} ${p[0][1].toFixed(2)}) rotate(${(n.r * 57.2958).toFixed(1)}) scale(${n.g.toFixed(2)})`);
    n.m.style.opacity = open > .1 ? 1 : 0; n.m.setAttribute("transform", `scale(1 ${Math.max(.3, open).toFixed(2)})`); n.t.setAttribute("transform", `scale(${(.3 + .7 * tongue).toFixed(2)} 1)`); n.t.style.opacity = tongue > .08 ? 1 : 0;
    const lq = (eq - .7) / 1.15, on2 = n.eat && lq > 0 && lq < 1, at = p[Math.min(N, Math.max(0, Math.round(lq * N)))] || p[0]; n.u.setAttribute("opacity", on2 ? 1 : 0); if (on2) { n.u.setAttribute("cx", at[0].toFixed(2)); n.u.setAttribute("cy", at[1].toFixed(2)) }   // the swallowed star on its way down
  }
}
let snT = 0;
function snLoop(t) { if (!SL.uid || !SL.sn.length) { SL.run = false; return } requestAnimationFrame(snLoop); if (t - snT < 32 || document.hidden) return; snT = t; slSnakes(t / 1000, false) }   // up to 30 pictures a second: kind to slow TV sticks
function slWake(root) { const H = root.querySelectorAll(".hd"); SL.sn = [...root.querySelectorAll(".snk")].map((e, j) => ({ a: +e.dataset.a, b: +e.dataset.b, i: +e.dataset.i, p: e.querySelectorAll("g:first-child > path"), h: H[j], m: H[j].querySelector(".mo"), t: H[j].querySelector(".tg"), u: e.querySelector(".lump"), eat: null, r: 0, l: 1, g: 1 })); slSnakes(0, true); if (!SL.run) { SL.run = true; requestAnimationFrame(snLoop) } }
function slLadder(a, b) {
  const [x1, y1] = slXY(a), [x2, y2] = slXY(b), L = Math.hypot(x2 - x1, y2 - y1), px = -(y2 - y1) / L * 1.7, py = (x2 - x1) / L * 1.7, n = Math.max(3, Math.round(L / 3.4)); let d = "";
  for (let k = 1; k < n; k++) { const x = x1 + (x2 - x1) * k / n, y = y1 + (y2 - y1) * k / n; d += `M${(x - px).toFixed(2)} ${(y - py).toFixed(2)}L${(x + px).toFixed(2)} ${(y + py).toFixed(2)}` }
  const r = `M${x1 - px} ${y1 - py}L${x2 - px} ${y2 - py}M${x1 + px} ${y1 + py}L${x2 + px} ${y2 + py}`;
  return `<g stroke-linecap="round" fill="none"><path d="${r}${d}" stroke="#5b3208" stroke-width="1.5"/><path d="${d}" stroke="#ffc65c" stroke-width=".8"/><path d="${r}" stroke="#e89a2b" stroke-width=".9"/></g>`;
}
const slBoard = (J, G) => `<svg viewBox="0 0 100 100" aria-hidden="true">${Array.from({ length: 100 }, (_, i) => { const n = i + 1, [x, y] = slXY(n), r = Math.floor(i / 10); return `<rect x="${x - 5}" y="${y - 5}" width="10.05" height="10.05" fill="${n === 100 ? "#ffb41f" : ["#fff1cf", "#ffd98a", "#ffc9d6", "#c9efe4"][(i + (r % 2) * 2) % 4]}"/><text x="${x - 4.4}" y="${y - 2.4}">${n}</text>${(G || []).includes(n) ? `<text x="${x - 2.2}" y="${y + 3}" style="font-size:4.4px;opacity:.9">🎁</text>` : ""}` }).join("")}<text x="${slXY(100)[0] - 2.6}" y="${slXY(100)[1] + 3.4}" style="font-size:5px;opacity:1">🏠</text><g class="wts"></g>${(J || []).filter(j => j[1] > j[0]).map(j => slLadder(j[0], j[1])).join("")}${(J || []).filter(j => j[1] < j[0]).map((j, i) => slSnake(j[0], j[1], i)).join("")}${(J || []).filter(j => j[1] < j[0]).map((j, i) => slHead(i)).join("")}</svg>`;
const SL = { uid: "", key: "", at: {}, T: [], tok: {}, sn: [] };
const slSnd = (k, x) => SLH.snd[k] && SLH.snd[k](x);
const slLater = (f, ms) => SL.T.push(setTimeout(f, ms));
function slPut(id, x, y, w) { const e = SL.tok[id]; if (!e) return; if (id === SLH.me && w > 2) w = 14; const b = e.parentNode.clientWidth / 100; e.style.setProperty("--k", w * b + "px"); e.style.transform = `translate(${(Math.max(0, Math.min(100 - w, x - w / 2)) * b).toFixed(1)}px,${(Math.max(0, Math.min(100 - w, y - w / 2)) * b).toFixed(1)}px)` }
function slLay(skip) {   // stars sharing a square sit side by side and get smaller
  const cell = {}; for (const id in SL.tok) if (!skip || !skip.has(id)) { if (id === SLH.me) slPut(id, ...slXY(SL.at[id]), 14); else (cell[SL.at[id]] ||= []).push(id) }
  for (const n in cell) {
    const ids = cell[n].sort(), k = ids.length, [cx, cy] = slXY(+n), m = Math.ceil(Math.sqrt(k)), rows = Math.ceil(k / m), box = k > 9 ? 13 : 9.4, w = k === 1 ? 8 : Math.max(3.6, box / m * .98), gap = m > 1 ? (box - w) / (m - 1) : 0;
    ids.forEach((id, i) => { const r = Math.floor(i / m), inRow = r === rows - 1 ? k - r * m : m; slPut(id, cx + (i % m - (inRow - 1) / 2) * gap, cy + (r - (rows - 1) / 2) * gap, w) });
  }
}
function slWalk(s, g) {
  const late = serverNow() - g.mv0, mv = Object.entries(g.move || {}).filter(([id]) => SL.tok[id]);
  if (late > 1500) { for (const id in SL.tok) SL.at[id] = g.pos[id]; slLay(); return SLH.side(s, g, true) }   // this TV came back halfway: show where everyone is
  for (const [id, m] of mv) SL.at[id] = m[0];
  const going = new Set(mv.filter(([, m]) => m[1] !== m[0]).map(([id]) => id)); let last = 0;
  for (const id of going) {
    const [a, b] = g.move[id], e = SL.tok[id], ox = id === SLH.me ? 0 : (parseInt(id.slice(-2), 36) % 5 - 2) * .9; e.classList.add("mvg");
    for (let n = a + 1; n <= b; n++) slLater(() => { const [x, y] = slXY(n); SL.at[id] = n; slPut(id, x + ox, y, 6); e.classList.remove("hp"); void e.offsetWidth; e.classList.add("hp") }, 200 + (n - a - 1) * g.hop);
    const end = 200 + (b - a) * g.hop; last = Math.max(last, end);
    slLater(() => { SL.at[id] = b; e.classList.remove("mvg", "hp"); going.delete(id); slLay(going); if (b === 100) { slSnd("home", id) } }, end + 60);
  }
  const most = Math.max(0, ...mv.map(([, m]) => m[1] - m[0])); for (let i = 0; i < most; i++) slLater(() => slSnd("hop", i), 200 + i * g.hop);
  slLay(going); slLater(() => SLH.side(S, S.game, true), last + 80);
}
function slSlide(s, g) {   // up the ladders and down the snakes, all together; stars that slide together share one noise
  const mv = Object.entries(g.slid || {}).filter(([id]) => SL.tok[id]), going = new Set(mv.map(([id]) => id)); for (const id in SL.tok) SL.at[id] = g.pos[id];
  for (const [id, m] of mv) SL.at[id] = m[0]; slLay();
  const up = mv.filter(([, m]) => m[1] > m[0]), dn = mv.filter(([, m]) => m[1] < m[0]);
  if (up.length) slLater(() => { slSnd("slide", true); for (const [id, m] of up) { const [x, y] = slXY(m[1]); SL.tok[id].classList.add("up"); slPut(id, x, y, 6) } }, 100);
  if (dn.length) {   // eaten: into the mouth, down the body as a lump, out at the tail
    const t0 = performance.now() / 1000; for (const [, m] of dn) { const n = SL.sn.find(n => n.a === m[2]); if (n) n.eat = { t0, at: slXY(m[0]) } }
    slLater(() => { slSnd("gulp"); for (const [id, m] of dn) { const [x, y] = slXY(m[0]); slPut(id, x, y, 1.2) } }, 330);
    slLater(() => { slSnd("slide", false); for (const [id, m] of dn) { const [x, y] = slXY(m[1]); SL.tok[id].classList.add("gulp"); slPut(id, x, y, 1.2) } }, 640);
    slLater(() => { slSnd("burp"); for (const [id, m] of dn) { const [x, y] = slXY(m[1]); SL.tok[id].classList.remove("gulp"); slPut(id, x, y, 8) } }, 1850);
  }
  slLater(() => { for (const [id, m] of mv) { SL.at[id] = m[1]; SL.tok[id].classList.remove("up", "dn", "gulp") } slLay(); SLH.side(S, S.game, true) }, mv.length ? 2250 : 150);
}
function slDraw(s) {
  const g = s.game, root = SLH.root(), on = !!root && !!g && g.kind === "snakes" && !!g.pos;
  if (!on) { SL.T.forEach(clearTimeout); SL.T = []; SL.uid = SL.key = ""; SL.news = ""; SL.sn = []; return }
  if (SL.uid !== g.uid || SL.root !== root) { SL.T.forEach(clearTimeout); Object.assign(SL, { uid: g.uid, root, key: "", at: {}, T: [], tok: {}, news: "", w: root.querySelector(".slt").clientWidth }); slWake(root); slSize.disconnect(); slSize.observe(root.querySelector(".slt")) }
  const box = $(".slt", root); let fresh = false;
  for (const p of s.players) {
    if (g.pos[p.id] == null) continue;
    if (!SL.tok[p.id]) { const e = SL.tok[p.id] = document.createElement("div"); e.className = "tok" + (p.id === SLH.me ? " me" : ""); box.append(e); SL.at[p.id] = g.pos[p.id]; fresh = true }
    zone(SL.tok[p.id], SLH.face(p.id)); const ft = g.stp === "fight" && g.fight && g.fight[p.id]; SL.tok[p.id].classList.toggle("ft", !!ft); SL.tok[p.id].classList.toggle("lad", !!ft && ft[0]); SL.tok[p.id].classList.toggle("wn", !!ft && g.done.includes(p.id)); SL.tok[p.id].classList.toggle("off", !p.on);
  }
  for (const id in SL.tok) if (!s.players.some(p => p.id === id)) { SL.tok[id].remove(); delete SL.tok[id]; fresh = true }
  const key = g.turn + g.stp;
  if (key !== SL.key) {
    const first = !SL.key; SL.key = key; SL.T.forEach(clearTimeout); SL.T = []; for (const id in SL.tok) SL.tok[id].classList.remove("mvg", "hp", "up", "dn", "gulp"); SL.sn.forEach(n => n.eat = null);
    if (g.stp === "move") slWalk(s, g); else if (g.stp === "slide" && serverNow() - g.mv0 < 1500) slSlide(s, g);
    else { for (const id in SL.tok) SL.at[id] = g.pos[id]; slLay(); if (g.stp === "cards" || g.stp === "slide") SLH.side(s, g, true); if (!first) { slSnd(g.stp === "cards" ? "cards" : g.stp === "fight" ? "hiss" : "turn") } }
  } else if (fresh && g.stp !== "move" && g.stp !== "slide") slLay();
  zone($(".wts", root), (g.watch || []).flatMap(w => w.slice(1)).map(n => { const [x, y] = slXY(n); return `<rect x="${x - 4.5}" y="${y - 4.5}" width="9" height="9" rx="1.4"/>` }).join(""));
  SLH.side(s, g);
}
/* The stars are placed in pixels, so they are placed again whenever the board gets another size */
const slSize = new ResizeObserver(() => {
  const w = SL.root ? SL.root.querySelector(".slt").clientWidth : 0; if (!w || w === SL.w) return; const first = !SL.w; SL.w = w; if (first || !SL.uid || !S || !S.game || !S.game.pos) return;
  SL.T.forEach(clearTimeout); SL.T = []; for (const id in SL.tok) { SL.at[id] = S.game.pos[id]; SL.tok[id].classList.remove("mvg", "hp", "up", "dn", "gulp") } SL.sn.forEach(n => n.eat = null); slLay(); SLH.side(S, S.game, true);
});
