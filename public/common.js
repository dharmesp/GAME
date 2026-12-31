"use strict";
const $ = (q, el = document) => el.querySelector(q), $$ = (q, el = document) => [...el.querySelectorAll(q)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const store = { get(k) { try { return localStorage.getItem(k) } catch { return null } }, set(k, v) { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, v) } catch { } } };
let META = null, AV = {}, clockOff = 0;
const serverNow = () => Date.now() + clockOff;
/* The break between two games: every .rt on the page counts down to the next one */
const restLeft = s => { const r = s && s.rest; return r ? Math.max(0, Math.ceil((r.left ?? r.ends - serverNow()) / 1000)) : 0 };
const restText = s => { const n = restLeft(s); return (s.rest.left != null ? "⏸ " : "") + Math.floor(n / 60) + ":" + String(n % 60).padStart(2, "0") };
function restDraw(s) { if (s && s.rest) { const t = restText(s); for (const e of document.querySelectorAll(".rt")) if (e.textContent !== t) e.textContent = t } }
async function api(path, body) {
  const r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  const j = await r.json().catch(() => ({ error: "No answer from the server." }));
  if (!r.ok) throw Object.assign(new Error(j.error || "Error"), { status: r.status, gone: j.gone });
  return j;
}
async function loadMeta() {
  while (!META) try { META = await api("/api/meta") } catch { net(true); await sleep(1500) }
  net(false); for (const a of META.avatars) AV[a.id] = a;
}
const GAME_GROUPS = [["🧠 Quiz and knowledge", ["kbc", "puran", "whoami", "world", "order"]], ["🎬 Films and music", ["song", "hum", "emoji", "dialogue", "antakshari"]], ["🦚 Kahevat and proverbs", ["kahevat", "muhavara", "situation", "proverb"]],
  ["😂 Funny and creative", ["bluff", "quip", "likely", "draw", "charades"]], ["🎲 Classic party games", ["tambola", "snakes"]]];
const custGames = () => META.games.filter(g => g.id !== "song");   // a customer room where the owner switched Gaana Pehchano off
const gEn = g => g && g.en ? `<small class="gen">${esc(g.en)}</small>` : "";   // what a Hindi or Gujarati game name means, for guests who don't speak it
const HINDI = id => id === "song" || id === "hum";   // their usual mix is Hindi songs only
function gameGroups() {   // [title, games] for the home page and the catalogue; a new game shows up under "More games" until it is given a group
  const seen = GAME_GROUPS.flatMap(x => x[1]), more = META.games.filter(g => !seen.includes(g.id)).map(g => g.id);
  return [...GAME_GROUPS, ["✨ More games", more]].map(([t, ids]) => [t, ids.map(id => META.games.find(g => g.id === id)).filter(Boolean)]).filter(x => x[1].length);
}
function leftOf(s, id, pack) {   // questions left for a line-up entry; "A + B" is several categories together (packs_of on the server)
  const L = s.qleft && s.qleft[id]; if (!L) return null;
  if (pack && L.packs[pack] != null) return L.packs[pack];
  const ks = pack ? pack.split(" + ") : []; if (ks.length > 1 && ks.every(k => L.packs[k] != null)) return ks.reduce((t, k) => t + L.packs[k], 0);
  return L.mix != null ? L.mix : L.left;
}
async function goRoom(to, code) {   // open a room's page ("j" to play, "tv", "cast") if there is such a room; gives back what is wrong otherwise
  code = code.trim().toUpperCase(); if (!/^[A-Z]{4}$/.test(code)) return "Type the four letters shown on the TV.";
  try { const r = await fetch(`/api/state?room=${code}&role=tv&v=`); if (r.status === 429) return "Too many wrong codes. Please wait a minute."; if (r.status === 404 || r.status === 400) return `No room called ${code}. Check the letters.` } catch { return "No connection. Please try again." }
  store.set("lastroom", code); location.href = `/${to}/${code}`;
}
const sleep = ms => new Promise(r => setTimeout(r, ms));
function net(bad) { let n = $("#net"); if (!n) { n = document.createElement("div"); n.id = "net"; n.textContent = "Reconnecting…"; document.body.append(n) } n.hidden = !bad }
const avOf = id => AV[id] || { name: "Mystery star", emoji: "⭐" };
function face(av, size, color, cls = "") {
  const a = avOf(av);
  const hue = a.pic ? 0 : [...a.name].reduce((h, c) => (h * 31 + c.charCodeAt(0)) % 360, 7);   // each drawn character has its own colour
  return `<span class="face ${a.pic ? "" : "em"} ${cls}" style="${a.pic ? "" : `--h:${hue};`}${size ? `--s:${size};` : ""}${color ? `--tc:${esc(color)}` : ""}">${a.pic ? `<img src="${esc(a.pic)}" alt="${esc(a.name)}">` : esc(a.emoji)}</span>`;
}
/* Only touch the page when something changed, so typing is never interrupted. */
function zone(el, html) { if (el._h === html) return false; el._h = html; el.innerHTML = html; return true }
/* Drawing (Chitrakaar): the phone and the TV draw the same list of pieces in the same way. The paper is see-through, 1000 x 750. */
const PAPER = [255, 250, 240];
function inkDraw(x, o) {
  const p = o.p, X = i => p[i] * 1000, Y = i => p[i + 1] * 750; if (o.k === "fill") return inkFill(x, Math.round(X(0)), Math.round(Y(0)), o.c);
  x.strokeStyle = o.c; x.lineWidth = o.w; x.lineCap = x.lineJoin = "round"; x.beginPath();
  if (o.k === "rect") x.rect(X(0), Y(0), X(2) - X(0), Y(2) - Y(0));
  else if (o.k === "oval") x.ellipse((X(0) + X(2)) / 2, (Y(0) + Y(2)) / 2, Math.abs(X(2) - X(0)) / 2, Math.abs(Y(2) - Y(0)) / 2, 0, 0, 7);
  else { x.moveTo(X(0), Y(0)); for (let i = 2; i < p.length; i += 2) x.lineTo(X(i) + .1, Y(i)) }
  x.stroke();
}
function inkFill(x, sx, sy, c) {   // the paint bucket: colours everything joined to this spot, and one dot under the edge of the lines
  const W = 1000, H = 750; if (sx < 0 || sy < 0 || sx >= W || sy >= H) return;
  const im = x.getImageData(0, 0, W, H), d = im.data, N = [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16)), at = i => { const a = d[i + 3] / 255; return [0, 1, 2].map(k => d[i + k] * a + PAPER[k] * (1 - a)) };
  const T = at((sy * W + sx) * 4), seen = new Uint8Array(W * H), st = [sy * W + sx], ok = q => { const v = at(q * 4); return Math.abs(v[0] - T[0]) + Math.abs(v[1] - T[1]) + Math.abs(v[2] - T[2]) < 110 };
  const done = []; seen[st[0]] = 1;
  while (st.length) {
    const q = st.pop(), qx = q % W; done.push(q);
    for (const n of [qx ? q - 1 : -1, qx < W - 1 ? q + 1 : -1, q - W, q + W]) if (n >= 0 && n < W * H && !seen[n]) { seen[n] = 1; ok(n) ? st.push(n) : done.push(n) }
  }
  for (const q of done) { const i = q * 4; d[i] = N[0]; d[i + 1] = N[1]; d[i + 2] = N[2]; d[i + 3] = 255 }
  x.putImageData(im, 0, 0);
}
function inkAll(c, list) { const x = c.getContext("2d", { willReadFrequently: true }); x.clearRect(0, 0, 1000, 750); for (const o of list) inkDraw(x, o) }
/* Long polling: survives phones sleeping and Wi-Fi drops. */
function follow(query, onState, onGone) {
  let v = "", ctl = null, stop = false, slept = 0, app = "";
  document.addEventListener("visibilitychange", () => { if (document.hidden) slept = Date.now(); else if (Date.now() - slept > 3000) { v = ""; ctl && ctl.abort() } });
  (async () => {
    while (!stop) {
      ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), 30000);
      try {
        const r = await fetch(`/api/state?${query()}&v=${v}`, { signal: ctl.signal }), j = await r.json();
        if (j.blocked) { stop = true; location.reload(); break }   // the owner blocked this connection: the page itself says so
        if (!r.ok) { if (j.gone || r.status === 400) { stop = true; onGone(j.error); break } throw 0 }
        net(false); clockOff = j.now ? j.now - Date.now() : clockOff;
        if (j.left) { stop = true; onGone("left"); break }
        if (app && j.app && j.app !== app) { stop = true; location.reload(); break } app = j.app || app;   // the site was updated while this page was open
        v = j.v; try { onState(j) } catch (e) { console.error(e) }
      } catch (e) { if (!(e && e.name === "AbortError")) { net(true); await sleep(1200) } }
      clearTimeout(t);
    }
  })();
  return () => { stop = true; ctl && ctl.abort() };
}
/* The room's name as a watermark: once, straight, in the centre of the screen (the owner's wish), faint and behind everything (z-index -1), so it never covers a question or a button. The size fits the name and the screen. */
let wmk = null;
function roomMark(name) {
  if (!wmk) {
    if (!name) return; wmk = document.createElement("div"); wmk.id = "wmk"; wmk.setAttribute("aria-hidden", "true"); wmk.append(document.createElement("span")); document.body.prepend(wmk);
    addEventListener("resize", roomMarkFit); document.fonts && document.fonts.addEventListener("loadingdone", roomMarkFit);
  }
  wmk.hidden = !name; if (name && wmk.firstChild.textContent !== name) { wmk.firstChild.textContent = name; roomMarkFit() }
}
function roomMarkFit() {   // the largest letters with which it still fits, on up to three lines
  const t = wmk.firstChild, w = innerWidth * .92, h = innerHeight * .6; let lo = 12, hi = Math.max(14, Math.min(w * .32, h * .6)); t.style.width = w + "px";
  for (let i = 0; i < 9; i++) { const m = (lo + hi) / 2; t.style.fontSize = m + "px"; if (t.scrollWidth <= w + 1 && t.scrollHeight <= Math.min(h, m * 3.6)) lo = m; else hi = m }
  t.style.fontSize = lo + "px";
}
/* one line of text as big as it fits */
function fitLine(el, max, min) { let k = max; el.style.fontSize = k + "px"; if (el.scrollWidth > el.clientWidth) { k = Math.max(min, Math.floor(k * el.clientWidth / el.scrollWidth * 10) / 10); el.style.fontSize = k + "px" } while (el.scrollWidth > el.clientWidth && k > min) el.style.fontSize = (k -= .5) + "px" }
const kNum = n => n < 1000 ? String(n) : (n < 1e5 ? Math.floor(n / 100) / 10 : Math.floor(n / 1000)) + "K";   // 1150 is 1.1K: short scores for small places, never rounded up
function rankOf(s) { return [...s.players].sort((a, b) => b.score - a.score) }
const teamOf = (s, p) => s.teams.find(t => t.id === p.team);
