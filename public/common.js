"use strict";
const $ = (q, el = document) => el.querySelector(q), $$ = (q, el = document) => [...el.querySelectorAll(q)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const store = { get(k) { try { return localStorage.getItem(k) } catch { return null } }, set(k, v) { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, v) } catch { } } };
let META = null, AV = {}, clockOff = 0;
const serverNow = () => Date.now() + clockOff;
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
const GAME_GROUPS = [["🧠 Quiz and knowledge", ["kbc", "puran", "whoami", "world", "order"]], ["🎬 Films and music", ["hum", "emoji", "dialogue", "antakshari"]], ["🦚 Kahevat and proverbs", ["kahevat", "muhavara", "situation", "proverb"]],
  ["😂 Funny and creative", ["bluff", "quip", "likely", "draw", "charades"]], ["🎲 Classic party games", ["tambola", "snakes"]]];
const custGames = () => META.games.filter(g => g.id !== "song");   // what customers are offered: Hum It! takes the place of Guess the Song (Apple's clips are not for paid events)
const gEn = g => g && g.en ? `<small class="gen">${esc(g.en)}</small>` : "";   // what a Hindi or Gujarati game name means, for guests who don't speak it
const HINDI = id => id === "song" || id === "hum";   // their usual mix is Hindi songs only
function gameGroups() {   // [title, games] for the home page and the catalogue; a new game shows up under "More games" until it is given a group
  const seen = GAME_GROUPS.flatMap(x => x[1]), more = custGames().filter(g => !seen.includes(g.id)).map(g => g.id);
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
/* Long polling: survives phones sleeping and Wi-Fi drops. */
function follow(query, onState, onGone) {
  let v = "", ctl = null, stop = false, slept = 0, app = "";
  document.addEventListener("visibilitychange", () => { if (document.hidden) slept = Date.now(); else if (Date.now() - slept > 3000) { v = ""; ctl && ctl.abort() } });
  (async () => {
    while (!stop) {
      ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), 30000);
      try {
        const r = await fetch(`/api/state?${query()}&v=${v}`, { signal: ctl.signal }), j = await r.json();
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
function rankOf(s) { return [...s.players].sort((a, b) => b.score - a.score) }
const teamOf = (s, p) => s.teams.find(t => t.id === p.team);
