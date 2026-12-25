/* Background music for the TV, and for the admin's preview: no files, everything is played with WebAudio.
   Needs a global AC (an AudioContext, made after a tap). Call themeTick(theme) or calmTick() every 200 ms. */
const BG = { out: null, timer: 0, next: 0, beat: 0, level: -1 };
function bgOut() {   // the music bus: a soft low-pass and a little echo
  if (!BG.out) { BG.out = AC.createGain(); BG.out.gain.value = 0; const lp = AC.createBiquadFilter(); lp.type = "lowpass"; lp.frequency.value = 2600; const dl = AC.createDelay(); dl.delayTime.value = .42; const fb = AC.createGain(); fb.gain.value = .32; BG.out.connect(lp); lp.connect(AC.destination); lp.connect(dl); dl.connect(fb); fb.connect(dl); dl.connect(AC.destination) }
}
const NOTE = m => 440 * 2 ** ((m - 69) / 12), BEAT = .8;
const CHORDS = [[48, 55, 64], [45, 52, 60], [41, 48, 57], [43, 50, 59]];   // C, Am, F, G: calm and familiar
const BELLS = [72, 74, 76, 79, 81, 84];                                       // a pentatonic, so any note fits
function bgVoice(f, t, len, type, vol, att = .02) { const o = AC.createOscillator(), g = AC.createGain(); o.type = type; o.frequency.value = f; g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(vol, t + att); g.gain.exponentialRampToValueAtTime(.0001, t + len); o.connect(g).connect(BG.out); o.start(t); o.stop(t + len + .05) }
function calmTick() {   // the calm theme: a tanpura-like drone, warm chords and a few bells
  if (BG.next < AC.currentTime) BG.next = AC.currentTime + .1;
  while (BG.next < AC.currentTime + .7) {
    const t = BG.next, b = BG.beat++, ch = CHORDS[Math.floor(b / 16) % CHORDS.length];
    const pluck = [43, 48, 48, 36][b % 4]; bgVoice(NOTE(pluck), t, 3.2, "triangle", .05); bgVoice(NOTE(pluck) * 2.003, t, 2.4, "sine", .012);  // Pa Sa Sa Sa
    if (b % 16 === 0) for (const m of ch) { bgVoice(NOTE(m), t, 13.5, "sine", .022, 2.5); bgVoice(NOTE(m) * 1.004, t, 13.5, "sine", .012, 3) }
    if (b % 2 === 1 && Math.random() < .35) bgVoice(NOTE(BELLS[Math.floor(Math.random() * BELLS.length)]), t, 1.8, "sine", .028, .01);
    BG.next += BEAT;
  }
}
/* ---- Christmas carols (public-domain tunes) on music-box bells, with soft strings, a plucked bass and sleigh bells. */
const NN = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 }, noteNum = s => { const m = s.match(/^([A-G])([#b]?)(\d)$/); return 12 * (+m[3] + 1) + NN[m[1]] + (m[2] === "#" ? 1 : m[2] === "b" ? -1 : 0) };
const XCH = { C: [48, 52, 55], F: [48, 53, 57], G: [47, 50, 55], G7: [47, 50, 53, 55], D: [50, 54, 57], D7: [48, 50, 54, 57], Am: [48, 52, 57], E: [47, 52, 56], Dm: [50, 53, 57], A7: [49, 52, 55, 57] };
const XRT = { C: 36, F: 41, G: 43, G7: 43, D: 38, D7: 38, Am: 45, E: 40, Dm: 38, A7: 45 };
const CAROLS = [
  { spb: .4, bar: 4, pick: 0, sleigh: 2, ch: "C C C C F C D7 G C C C C F C G7 C",   // Jingle Bells
    mel: "E5:1 E5:1 E5:2 | E5:1 E5:1 E5:2 | E5:1 G5:1 C5:1.5 D5:.5 | E5:4 | F5:1 F5:1 F5:1.5 F5:.5 | F5:1 E5:1 E5:1 E5:.5 E5:.5 | E5:1 D5:1 D5:1 E5:1 | D5:2 G5:2 | E5:1 E5:1 E5:2 | E5:1 E5:1 E5:2 | E5:1 G5:1 C5:1.5 D5:.5 | E5:4 | F5:1 F5:1 F5:1.5 F5:.5 | F5:1 E5:1 E5:1 E5:.5 E5:.5 | G5:1 G5:1 F5:1 D5:1 | C5:4" },
  { spb: .42, bar: 3, pick: 1, sleigh: 0, ch: "C F D7 G Am F G7 C",                  // We Wish You a Merry Christmas
    mel: "G4:1 | C5:1 C5:.5 D5:.5 C5:.5 B4:.5 | A4:1 A4:1 A4:1 | D5:1 D5:.5 E5:.5 D5:.5 C5:.5 | B4:1 G4:1 G4:1 | E5:1 E5:.5 F5:.5 E5:.5 D5:.5 | C5:1 A4:1 G4:.5 G4:.5 | A4:1 D5:1 B4:1 | C5:2 R:1" },
  { spb: .55, bar: 3, pick: 0, sleigh: 0, ch: "C C C C G G C C F F C C F F C C G G C Am C G7 C C",   // Silent Night
    mel: "G4:1.5 A4:.5 G4:1 | E4:3 | G4:1.5 A4:.5 G4:1 | E4:3 | D5:2 D5:1 | B4:3 | C5:2 C5:1 | G4:3 | A4:2 A4:1 | C5:1.5 B4:.5 A4:1 | G4:1.5 A4:.5 G4:1 | E4:3 | A4:2 A4:1 | C5:1.5 B4:.5 A4:1 | G4:1.5 A4:.5 G4:1 | E4:3 | D5:2 D5:1 | F5:1.5 D5:.5 B4:1 | C5:3 | E5:3 | C5:1.5 G4:.5 E4:1 | G4:1.5 F4:.5 D4:1 | C4:3 | R:3" },
  { spb: .4, bar: 4, pick: 0, sleigh: 1, ch: "C C,G G7 C,G C C,G G7 C,G G C D7 G C F,C G7 C",   // Deck the Halls
    mel: "G5:1.5 F5:.5 E5:1 D5:1 | C5:1 D5:1 E5:1 C5:1 | D5:.5 E5:.5 F5:.5 D5:.5 E5:1.5 D5:.5 | C5:1 B4:1 C5:2 | G5:1.5 F5:.5 E5:1 D5:1 | C5:1 D5:1 E5:1 C5:1 | D5:.5 E5:.5 F5:.5 D5:.5 E5:1.5 D5:.5 | C5:1 B4:1 C5:2 | D5:1.5 E5:.5 F5:1 D5:1 | E5:1.5 F5:.5 G5:1 D5:1 | E5:.5 F#5:.5 G5:1 A5:.5 B5:.5 C6:1 | B5:1 A5:1 G5:2 | G5:1.5 F5:.5 E5:1 D5:1 | C5:1 D5:1 E5:1 C5:1 | A5:.5 A5:.5 A5:.5 A5:.5 G5:1.5 F5:.5 | E5:1 D5:1 C5:2" },
];
function xBell(f, t, d) { const L = Math.max(1.3, d * 1.6); bgVoice(f, t, L, "sine", .055, .005); bgVoice(f * 2, t, L * .45, "sine", .016, .005); bgVoice(f * 3, t, .35, "sine", .007, .003) }
function xGlock(f, t, d) { bgVoice(f * 2, t, 1.5, "sine", .04, .003); bgVoice(f * 5.4, t, .25, "sine", .008, .002); bgVoice(f, t, Math.max(.8, d * 1.2), "triangle", .02, .01) }
function xPad(ch, t, len) { for (const m of ch) for (const [mul, type, v] of [[1, "sine", .016], [1.003, "triangle", .006]]) { const o = AC.createOscillator(), g = AC.createGain(); o.type = type; o.frequency.value = NOTE(m) * mul; g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(v, t + .25); g.gain.setValueAtTime(v, t + len); g.gain.exponentialRampToValueAtTime(.0001, t + len + .9); o.connect(g).connect(BG.out); o.start(t); o.stop(t + len + 1) } }
function xBass(m, t, len) { bgVoice(NOTE(m), t, Math.min(1.6, len * 1.1), "triangle", .06, .01) }
function xSleigh(t, acc) {
  if (!BG.noise) { const n = AC.createBuffer(1, AC.sampleRate * .2, AC.sampleRate), a = n.getChannelData(0); for (let i = 0; i < a.length; i++) a[i] = Math.random() * 2 - 1; BG.noise = n }
  const s = AC.createBufferSource(), hp = AC.createBiquadFilter(), g = AC.createGain(); s.buffer = BG.noise; hp.type = "highpass"; hp.frequency.value = 7500;
  g.gain.setValueAtTime(.022 * acc, t); g.gain.exponentialRampToValueAtTime(.0001, t + .09); s.connect(hp).connect(g).connect(BG.out); s.start(t); s.stop(t + .12);
}
/* ---- music themes. Every tune here is original or public domain (the carols), played by instruments made in WebAudio.
   A tune: seconds per beat, beats per bar, pickup beats, one chord per bar ("S" = just the tanpura), melody as NOTE:beats. */
Object.assign(XCH, { Em: [47, 52, 55] }); Object.assign(XRT, { Em: 40 });
const FLUTE = [
  { spb: .7, bar: 4, pick: 0, ch: "S S S S S S S S", mel: "B4:1 D5:1 E5:2 | F#5:1 E5:1 D5:2 | E5:1 G5:1 A5:2 | G5:1 F#5:1 E5:2 | A5:1 B5:1 C6:2 | B5:1 A5:1 G5:2 | F#5:1 E5:1 D5:1 E5:1 | C5:4" },   // Yaman
  { spb: .7, bar: 4, pick: 0, ch: "S S S S S S S S", mel: "G4:2 A4:1 C5:1 | D5:2 E5:2 | G5:1 E5:1 D5:1 C5:1 | D5:4 | E5:2 G5:1 A5:1 | C6:2 A5:2 | G5:1 E5:1 D5:1 E5:1 | C5:4" },          // Bhupali
];
const DIWALI = [
  { spb: .36, bar: 4, pick: 0, ch: "S S S S S S S S", mel: "G5:1 A5:.5 G5:.5 E5:1 G5:1 | A5:.5 Bb5:.5 A5:.5 G5:.5 E5:2 | D5:1 E5:.5 G5:.5 A5:1 G5:1 | E5:1 D5:1 C5:2 | E5:.5 G5:.5 A5:1 C6:1 A5:1 | Bb5:.5 A5:.5 G5:1 E5:2 | D5:.5 E5:.5 G5:.5 E5:.5 D5:1 C5:1 | C5:4" },   // Khamaj
  { spb: .36, bar: 4, pick: 0, ch: "S S S S S S S S", mel: "C5:.5 D5:.5 E5:1 G5:1 E5:1 | D5:.5 E5:.5 G5:.5 A5:.5 G5:2 | A5:1 C6:1 A5:.5 G5:.5 E5:1 | G5:1 E5:.5 D5:.5 C5:2 | E5:1 G5:1 A5:1 G5:1 | C6:1 A5:.5 G5:.5 E5:2 | D5:1 E5:.5 D5:.5 C5:1 A4:1 | C5:4" },                 // Bhupali
];
const BHAJAN = [
  { spb: .55, bar: 3, pick: 0, ch: "S S S S S S S S S S S S", mel: "E5:2 F#5:1 | G5:2 E5:1 | D5:1 E5:1 D5:1 | C5:3 | E5:1 G5:1 A5:1 | B5:2 A5:1 | G5:1 F#5:1 E5:1 | D5:3 | E5:2 F#5:1 | G5:1 A5:1 G5:1 | E5:1 D5:1 E5:1 | C5:3" },
  { spb: .6, bar: 4, pick: 0, ch: "S S S S S S S S", mel: "C5:1 D5:1 E5:2 | G5:1 E5:1 D5:2 | E5:1 G5:1 A5:1 G5:1 | E5:4 | G5:1 A5:1 C6:2 | A5:1 G5:1 E5:2 | D5:1 E5:1 D5:1 C5:1 | C5:4" },
];
const FILMY = [
  { spb: .33, bar: 4, pick: 0, ch: "Am Am F G Am C Dm,E Am", mel: "E5:1 E5:.5 D5:.5 C5:1 D5:1 | E5:.5 G5:.5 E5:.5 D5:.5 C5:2 | A4:1 C5:.5 D5:.5 E5:1 F5:1 | E5:1 D5:1 D5:2 | E5:1 E5:.5 D5:.5 C5:1 D5:1 | E5:.5 G5:.5 A5:.5 G5:.5 E5:2 | F5:1 E5:.5 D5:.5 C5:1 B4:1 | A4:4" },
  { spb: .33, bar: 4, pick: 0, ch: "C G Am F C G F,G C", mel: "G4:.5 C5:.5 E5:1 E5:.5 D5:.5 C5:1 | D5:.5 E5:.5 D5:1 B4:2 | C5:.5 E5:.5 A5:1 G5:.5 E5:.5 C5:1 | F5:1 E5:1 D5:2 | G4:.5 C5:.5 E5:1 G5:1 E5:1 | D5:.5 E5:.5 G5:1 D5:2 | A5:.5 G5:.5 F5:.5 E5:.5 D5:1 G5:1 | C5:4" },
];
const CINEMA = [
  { spb: .5, bar: 4, pick: 0, ch: "Am F C G Am F E E", mel: "A4:2 C5:1 E5:1 | F5:3 E5:1 | E5:2 D5:1 C5:1 | D5:4 | A4:2 C5:1 E5:1 | A5:3 G5:1 | F5:1 E5:1 D5:1 B4:1 | E5:4" },
  { spb: .5, bar: 4, pick: 0, ch: "Dm G C Am F Dm E E", mel: "D5:2 F5:1 A5:1 | G5:3 F5:1 | E5:2 G5:1 C6:1 | A5:4 | F5:1 A5:1 C6:1 A5:1 | D5:2 F5:2 | E5:1 G#5:1 B5:1 E6:1 | E6:4" },
];
// a held note with an attack, an optional vibrato and an optional low-pass filter
function xNote(type, f, t, d, vol, att = .05, rel = .25, vib = 0, filt = 0) {
  const o = AC.createOscillator(), g = AC.createGain(); o.type = type; o.frequency.setValueAtTime(f, t); let n = o;
  if (vib) { const l = AC.createOscillator(), lg = AC.createGain(); l.frequency.value = 5.5; lg.gain.setValueAtTime(0, t); lg.gain.linearRampToValueAtTime(f * vib, t + Math.min(.45, d)); l.connect(lg).connect(o.frequency); l.start(t); l.stop(t + d + rel + .05) }
  if (filt) { const fl = AC.createBiquadFilter(); fl.type = "lowpass"; fl.frequency.value = filt; o.connect(fl); n = fl }
  g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(vol, t + att); g.gain.setValueAtTime(vol, t + Math.max(att, d - .05)); g.gain.exponentialRampToValueAtTime(.0001, t + d + rel);
  n.connect(g).connect(BG.out); o.start(t); o.stop(t + d + rel + .05);
}
const xFlute = (f, t, d) => { xNote("sine", f, t, d * .95, .06, .08, .3, .006); xNote("triangle", f * 2, t, d * .9, .007, .12, .2) };
const xShehnai = (f, t, d) => { xNote("sawtooth", f, t, d * .95, .02, .04, .15, .009, 1800); xNote("square", f, t, d * .9, .006, .05, .1, .009, 2600) };
const xHarmonium = (f, t, d) => { xNote("sawtooth", f, t, d, .013, .06, .12, 0, 1400); xNote("square", f * 1.003, t, d, .008, .06, .12, 0, 1200) };
const xHorn = (f, t, d) => xNote("sawtooth", f, t, d, .03, .14, .4, .003, 850);
const xViolin = (f, t, d) => xNote("sawtooth", f, t, d, .016, .1, .3, .006, 2400);
function xPiano(f, t, d, v = 1) { bgVoice(f, t, 1.8, "triangle", .05 * v, .004); bgVoice(f * 2, t, .7, "sine", .014 * v, .004) }
function xPluck(f, t, d, roll) {   // santoor and mandolin: long notes are played as a quick tremolo
  const hit = (at, v) => { bgVoice(f, at, 1.1, "triangle", .045 * v, .003); bgVoice(f * 2.002, at, .4, "sine", .012 * v, .003) };
  hit(t, 1); if (d > roll * 3) for (let x = roll; x < d - .05; x += roll) hit(t + x, .55);
}
const xSantoor = (f, t, d) => xPluck(f, t, d, .14), xMandolin = (f, t, d) => xPluck(f * 2, t, d, .09);
const xTanpura = (m, t) => { bgVoice(NOTE(m), t, 3, "triangle", .045); bgVoice(NOTE(m) * 2.003, t, 2.2, "sine", .011) };
function xDrum(f0, f1, t, len, vol) { const o = AC.createOscillator(), g = AC.createGain(); o.type = "sine"; o.frequency.setValueAtTime(f0, t); o.frequency.exponentialRampToValueAtTime(f1, t + len); g.gain.setValueAtTime(vol, t); g.gain.exponentialRampToValueAtTime(.0001, t + len); o.connect(g).connect(BG.out); o.start(t); o.stop(t + len + .05) }
function xHiss(t, len, vol, freq, type = "bandpass") {
  if (!BG.noise) { const n = AC.createBuffer(1, AC.sampleRate * .2, AC.sampleRate), a = n.getChannelData(0); for (let i = 0; i < a.length; i++) a[i] = Math.random() * 2 - 1; BG.noise = n }
  const s = AC.createBufferSource(), fl = AC.createBiquadFilter(), g = AC.createGain(); s.buffer = BG.noise; fl.type = type; fl.frequency.value = freq; fl.Q.value = 1.2;
  g.gain.setValueAtTime(vol, t); g.gain.exponentialRampToValueAtTime(.0001, t + len); s.connect(fl).connect(g).connect(BG.out); s.start(t); s.stop(t + Math.min(.2, len + .02));
}
const HIT = {
  D: t => { xDrum(150, 70, t, .35, .1); xDrum(420, 400, t, .12, .022) },           // tabla dha
  g: t => xDrum(120, 70, t, .25, .055),                                            // ghe
  t: t => { xDrum(760, 740, t, .09, .028); xHiss(t, .04, .02, 3500) },             // na, ti
  B: t => xDrum(95, 45, t, .45, .15),                                              // dhol / dholak boom
  k: t => xHiss(t, .06, .035, 2200),                                               // dholak tak
  m: t => { bgVoice(5200, t, .6, "sine", .006, .002); bgVoice(7700, t, .4, "sine", .004, .002) },   // manjira
  T: t => { xDrum(110, 80, t, 1.3, .11); xHiss(t, .25, .02, 400, "lowpass") },     // timpani
};
const THEMES = {
  xmas: { tunes: CAROLS, lead: [xBell, xGlock] },
  flute: { tunes: FLUTE, lead: [xFlute], drone: 1 },
  diwali: { tunes: DIWALI, lead: [xShehnai, xSantoor], drone: 1, perc: { 4: "D-gt-tD-t-gtD-t-" }, perc2: { 4: "B-------B-------" } },
  devotional: { tunes: BHAJAN, lead: [xFlute, xHarmonium], drone: 1, perc: { 3: "DgtDtt", 4: "D-gt-tD-t-gtD-t-" }, perc2: { 3: "m-m-m-", 4: "m---m---m---m---" } },
  bollywood: { tunes: FILMY, lead: [xMandolin, xViolin], perc: { 4: "B-kkB-k-B-kkB-kk" }, perc2: { 4: "--t---t---t---t-" } },
  hollywood: { tunes: CINEMA, lead: [xHorn, xPiano], arp: 1, perc: { 4: "T---------------" } },
};
function tune(th, c, pass) {   // a list of [seconds, play-function], built once per tune
  const ev = [], lead = th.lead[pass % th.lead.length]; let b = 0;
  for (const tk of c.mel.split(/\s+/)) { if (!tk || tk === "|") continue; const [n, d] = tk.split(":"), len = +d; if (n !== "R") { const f = NOTE(noteNum(n)); ev.push([b * c.spb, t => lead(f, t, len * c.spb)]) } b += len }
  const bars = c.ch.split(/\s+/);
  bars.forEach((cs, k) => { const parts = cs.split(","), seg = c.bar / parts.length; parts.forEach((nmC, j) => {
    const ch = XCH[nmC]; if (!ch) return; const at = (c.pick + k * c.bar + j * seg) * c.spb, len = seg * c.spb;
    ev.push([at, t => xPad(ch, t, len)]); ev.push([at, t => xBass(XRT[nmC], t, len)]);
    if (c.bar === 4 && seg === 4) ev.push([at + 2 * c.spb, t => xBass(XRT[nmC] + 7, t, 2 * c.spb)]);
    if (th.arp) for (let q = 0; q < seg * 2; q++) ev.push([at + q * c.spb / 2, t => xPiano(NOTE(ch[q % ch.length] + 12), t, c.spb / 2, .45)]);
  }) });
  const total = Math.max(b, c.pick + bars.length * c.bar);
  if (th.drone) for (let x = 0; x < total; x++) ev.push([x * c.spb, t => xTanpura([43, 48, 48, 36][x % 4], t)]);   // Pa Sa Sa Sa
  for (const pat of [th.perc, th.perc2]) { const p = pat && pat[c.bar]; if (!p) continue; const step = c.bar / p.length;
    for (let bar = 0; c.pick + bar * c.bar < total; bar++) [...p].forEach((h, i) => { if (HIT[h]) ev.push([(c.pick + bar * c.bar + i * step) * c.spb, HIT[h]]) }) }
  if (c.sleigh) for (let x = 0; x < total; x += c.sleigh === 2 ? .5 : 1) ev.push([x * c.spb, t => xSleigh(t, x % 1 ? .6 : 1)]);
  ev.sort((p, q) => p[0] - q[0]); return { ev, len: total * c.spb };
}
function themeTick(theme) {
  const now = AC.currentTime, id = THEMES[theme] ? theme : "xmas", th = THEMES[id];
  if (BG.th !== id) { BG.th = id; BG.x = null }   // a new theme starts at once
  if (!BG.x || now > BG.x.t0 + BG.x.len + 1.4) {   // next tune; each plays twice, the second time on the theme's other instrument
    const k = BG.x ? BG.x.k + 1 : 0, c = th.tunes[Math.floor(k / 2) % th.tunes.length], s = tune(th, c, k % 2);
    BG.x = { k, ev: s.ev, len: s.len, i: 0, t0: Math.max(now + .15, BG.x ? BG.x.t0 + BG.x.len + 1.4 : 0) };
  }
  const x = BG.x; while (x.i < x.ev.length && x.t0 + x.ev[x.i][0] < now + .7) { const t = x.t0 + x.ev[x.i][0]; if (t >= now - .05) x.ev[x.i][1](Math.max(t, now)); x.i++ }
}
