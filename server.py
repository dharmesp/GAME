"""Dhabadhabi: family game night server. Needs only Python 3.9+, nothing to install.
   python server.py            then open the admin page it prints.
Env: PORT, PUBLIC_URL (when hosted online), ADMIN_PIN, NO_BROWSER=1"""
import collections, difflib, hashlib, hmac, io, json, mimetypes, os, random, re, secrets, socket, sys, threading, time, unicodedata, ipaddress
import html, urllib.error, urllib.parse, urllib.request, webbrowser
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "vendor"))
import segno
import ai, usage, geo, bgm, mailer
import load
CONTENT, PUBLIC, SONGS = ROOT / "content", ROOT / "public", ROOT / "songs"
MUSIC = ROOT / "music"   # your own background music: music/<theme>/*.mp3 plays instead of the built-in tunes
THEMES = ("xmas", "flute", "diwali", "devotional", "bollywood", "hollywood", "calm")
for _t in THEMES: (MUSIC / _t).mkdir(parents=True, exist_ok=True)
def tracks(theme):
    d = MUSIC / theme
    return sorted(f.name for f in d.iterdir() if f.is_file() and f.suffix.lower() in (".mp3", ".m4a", ".ogg", ".wav")) if d.is_dir() else []
DATA = Path(os.environ.get("DATA_DIR", ROOT / "data"))
for d in (DATA, SONGS): d.mkdir(exist_ok=True)
bgm.start(DATA)
def music_urls(th): return bgm.urls(th) if th.startswith("u_") else [f"/music/{th}/{urllib.parse.quote(n)}" for n in tracks(th)]
if os.environ.get("SEED_DATA"):   # hosted (Fly.io): a new, empty data volume starts with the song videos already found, so songs play straight away
    for f in (ROOT / "seed").glob("*.json"):
        if not (DATA / f.name).exists(): (DATA / f.name).write_bytes(f.read_bytes())
PORT = int(os.environ.get("PORT", 8000))
SITE = "dhabadhabi.fun"   # the site's own address; www.… sends people here
AUDIO = {".mp3", ".m4a", ".ogg", ".wav"}
now = lambda: int(time.time() * 1000)
ALLIN_WAIT = 2000  # everyone has answered: the answer shows this soon
COUNTDOWN = 3000  # autopilot: after the answer shows, the TV counts down this long, then moves on
def reveal_ms(k): return (14000 if k == "write" else 5000) + COUNTDOWN

# ---------------------------------------------------------------- games
GAMES = [
 dict(id="kbc", en="King of the Quiz", icon="💰", name="Quiz Ka Maharaja", tag="Climb the quiz ladder to the top", kind="choice", file="kbc", secs=20, n=10, ladder=True,
      rules="Everyone answers. The fastest right answer wins the full prize, everyone else who is right gets half. One 50:50 each."),
 dict(id="kahevat", en="Sayings with a Twist", pts=100, icon="🦚", name="Kahevat Ka Tadka", tag="Finish the kahevat, Gujarati and English", kind="choice", file="kahevat_mcq", secs=22, n=12,
      rules="Pick the real ending of the kahevat, in Gujarati (with English) or English. Three of the four are nonsense. Speed counts."),
 dict(id="song", en="Guess the Song", pts=150, icon="🎵", name="Gaana Pehchano", tag="Hear a clip, name the film", kind="type", mcq=True, file="songs", secs=30, n=8, audio=True,
      rules="A song clip plays. Which film is it from? Pick the film on your phone. The faster you pick, the more you get."),
 dict(id="hum", pts=120, icon="🎶", name="Hum It!", tag="One hums a song, the others name the film", kind="perform", file="songs", secs=60, n=6, min=2,
      rules="One phone gets a secret song. Hum it or sing la-la-la, but no words! Everyone else picks its film from four choices, and faster is better. (The hummer's secret will be out.)"),
 dict(id="muhavara", en="Finish the Hindi Saying", pts=120, icon="🗣️", name="Finish the Muhavara", tag="Pick the real ending (not the funny one!)", kind="choice", file="muhavara", secs=25, n=10,
      rules="The first half shows up. Pick the real ending on your phone, and don't fall for the funny ones! The meaning comes after every answer."),
 dict(id="proverb", pts=120, icon="📚", name="Finish the Proverb", tag="English proverbs: pick the real ending", kind="choice", file="proverb", secs=25, n=10,
      rules="The first half of an English proverb shows up. Pick the real ending on your phone, and don't fall for the silly ones! After each answer you learn what it means."),
 dict(id="situation", en="Which Saying Fits?", pts=150, icon="🎯", name="Which Kahevat Fits?", tag="Pick the kahevat that fits", kind="choice", file="situation", secs=30, n=8,
      rules="Read the situation and pick the kahevat an elder would say."),
 dict(id="emoji", pts=120, icon="🤯", name="Emoji Cinema", tag="Decode the emojis, pick the film", kind="type", mcq=True, file="emoji", secs=30, n=10,
      rules="Decode the film from the emojis and pick it from four choices. Faster means more points."),
 dict(id="puran", en="Indian Epics Quiz", pts=120, icon="🕉️", name="Puran Pandit", tag="Mahabharat, Ramayan & Shiv Puran", kind="choice", file="puran", secs=25, n=10,
      rules="Questions from the Mahabharat, Ramayan, Shiv Puran and Indian culture. Pick the right answer. Speed counts."),
 dict(id="whoami", en="Characters of the Indian Epics", pts=120, icon="🕵️", name="Who Am I?", tag="Guess the epic character from clues", kind="choice", file="whoami", secs=25, n=10,
      rules="A character from the Mahabharat or Ramayan describes themselves. Guess who it is! Speed counts."),
 dict(id="world", pts=100, icon="🌍", name="World Tour", tag="Flags, capitals, food & funny facts", kind="choice", file="world", secs=20, n=10,
      rules="A trip around the world for kids: guess the flag, the capital, the language, the wonder and the yummy food. A funny fact after every answer!"),
 dict(id="dialogue", en="Famous Movie Lines", pts=100, icon="🎬", name="Filmy Dialogue", tag="Which film is this line from?", kind="choice", file="dialogue", secs=20, n=10,
      rules="Which film is the line from? Do the voice out loud for respect."),
 dict(id="order", pts=120, icon="🔢", name="Put in Order", tag="Tap them in the right order, fast!", kind="order", file="order", secs=35, n=8,
      rules="Four things pop up. Tap them on your phone in the right order: oldest first, smallest first, whatever the TV asks. All right and fast wins the most!"),
 dict(id="bluff", en="Fool Your Friends", pts=100, icon="🤥", name="Jhooth Bole Kauwa Kaate", tag="Write a fake answer, fool everyone", kind="write", file="bluff", secs=70, n=5, min=3,
      rules="Invent a fake answer that sounds true. Then find the real one. You score for every person you fool."),
 dict(id="quip", en="Funniest Answer Wins", pts=100, icon="😂", name="Comedy Darbar", tag="Funniest answer wins the votes", kind="write", file="quip", secs=80, n=5, min=3,
      rules="Write the funniest answer. Then everybody votes, with nobody knowing who wrote what."),
 dict(id="likely", pts=50, icon="👀", name="Who Is Most Likely To", tag="Vote: who in the family would…", kind="likely", file="likely", secs=25, n=8, min=3,
      rules="Vote for a person in the room. You score if you agree with the majority."),
 dict(id="draw", en="Draw and Guess", pts=120, icon="🎨", name="Chitrakaar", tag="Draw it, the others guess", kind="perform", file="draw", secs=80, n=6, ink=True, min=2,
      rules="One secret artist draws on their phone and it shows on the TV. Everyone else types guesses."),
 dict(id="charades", pts=120, icon="🎭", name="Dumb Charades", tag="Act out films, animals & more", kind="perform", file="charades", secs=90, n=6, min=2,
      rules="One phone gets a film. Stand up and act it out, no talking! Everyone else types guesses. (The actor's secret will be out.)"),
 dict(id="antakshari", en="Sing from the Letter", pts=100, icon="🎤", name="Antakshari Buzzer", tag="Buzz in, sing from the letter", kind="buzz", file=None, secs=30, n=10,
      rules="A letter appears. Buzz first, then sing a song that starts with it. The admin judges."),
 dict(id="tambola", en="Bingo", icon="🎱", name="Tambola", tag="Housie, numbers called aloud", kind="tambola", file=None, secs=7, n=1,
      rules="Your ticket is on your phone. Tap numbers as they are called and claim your prizes before anyone else."),
 dict(id="snakes", icon="🐍", name="Snakes and Ladders", tag="Shake, climb, dodge the snakes", kind="snakes", file=None, secs=7, n=1,
      rules="Shake your phone and the dice move your star. Ladders take you up, snakes take you down, and a snake is waiting on every red square! Presents play by themselves. Land exactly on 100."),
]
G = {g["id"]: g for g in GAMES}
SONG_EN = ["English Party Hits", "Hollywood Movie Songs"]
ENGLISH = {   # the "English" party: which categories suit guests who don't know India ([] = the whole game); games not here are left out
 "kbc": ["World Trivia", "Movies, Music & TV", "Funny But True 🤯"], "song": SONG_EN, "hum": SONG_EN, "proverb": [], "world": [], "snakes": [], "tambola": [],
 "emoji": ["Hollywood in Emoji", "More Hollywood in Emoji", "Hollywood Animated"], "dialogue": ["Hollywood & Cartoons", "Famous Hollywood Lines"],
 "order": ["Films, Music & Apps: Oldest First", "Science & Space", "Kids: Big & Small", "Kids: What Comes Next?"], "likely": ["Who Is Most Likely To", "Cheeky & Giggly"],
 "bluff": ["Strange but True", "Animal Weirdness", "Funny Animal Facts", "Body & History Oops", "Accidental Inventions", "Weird Rules Around the World"], "quip": ["Party Comedy"],
 "draw": ["Everyday Words", "Fun & Silly"], "charades": ["Hollywood Films", "Hollywood Films: More Hits", "Kids: Animals", "Kids: Actions", "Kids: Sports"]}
def eng_pack(g):
    """The line-up category for an English party: "A + B", "" for the whole game, or None when the game doesn't suit (or its categories were renamed)."""
    L = ENGLISH.get(g["id"]); return None if L is None else "" if not L else " + ".join(k for k in L if k in packs_cached(g)) or None
SONGY = ("song", "hum")   # both use songs.txt, and Hindi songs unless a category is chosen
def cust_game(r, gid):
    """Gaana Pehchano is on in every room (the owner's decision). Where the owner switched it off for a customer room, Hum It! takes its place."""
    return "hum" if gid == "song" and not clips_on(r) else gid
def clips_on(r): return not r.get("cust") or bool(r.get("clips", True))
def acting(g): return G[g["id"]]["kind"] == "perform"   # one player draws, acts or hums; in Hum It! the others pick from four films
def cust_line(r):
    """A saved customer room: the same swap in its line-up and in what it has played."""
    for x in r.get("queue", []) + r.get("played", []): x["id"] = cust_game(r, x["id"])
    if not clips_on(r) and r.get("game") and r["game"]["id"] == "song": r["game"] = None
TEAM_COLORS = ["#ff8a00", "#1fb6a6", "#e83f6f", "#8c6cff", "#4aa8ff", "#a4c639", "#ffd23f", "#ff6f91"]

def slug(n): return re.sub(r"[^a-z0-9]+", "-", n.lower()).strip("-")

def parse_line(line, kind):
    f = [x.strip() for x in line.split("|")]
    it, fin = {}, [x for x in f if x.startswith("finale:")]
    pts = [x for x in f if x.startswith("points:")]; img = [x for x in f if x.startswith("img:")]
    en = [x for x in f if x.startswith("en:")]
    f = [x for x in f if not x.startswith(("finale:", "points:", "img:", "en:"))]
    if img: it["img"] = img[0][4:].strip()
    if pts:
        try: it["pts"] = max(10, min(1000, int(pts[0][7:].strip())))
        except ValueError: pass
    if fin: it["finale"] = fin[0][7:].strip()
    if kind == "choice" and len(f) >= 3: it.update(kind="choice", q=f[0], a=f[1], wrong=f[2:5], note=f[5] if len(f) > 5 else "")
    elif kind == "order":
        if len(f) < 5 or not all(f[1:5]): return None
        it.update(q=f[0], seq=f[1:5], a=" → ".join(f[1:5]), note=f[5] if len(f) > 5 else "")
    elif kind == "songs":
        alts = [x.strip() for x in f[0].split(";")]
        it.update(q="Name that song", a=alts[0], alt=alts[1:], artist=f[1] if len(f) > 1 else "", film=f[2] if len(f) > 2 else "", note=" • ".join(f[1:3]))
    elif kind == "single":
        alts = [x.strip() for x in f[0].split(";")]
        it.update(q=alts[0], a=alts[0], alt=alts[1:], note="")
    else:
        if len(f) < 2 or not f[1]: return None
        alts = [x.strip() for x in f[1].split(";")]
        it.update(q=f[0], a=alts[0], alt=alts[1:], note=f[2] if len(f) > 2 else "")
    if en and it.get("wrong"): it["en"] = {t: e.strip() for t, e in zip(f[:5], en[0][3:].split(";")) if e.strip()}   # English of the question and each option
    return it

def ckind(g): return {"songs": "songs", "quip": "single", "likely": "single", "draw": "single", "charades": "single"}.get(g["file"], "choice" if g["kind"] == "choice" else "order" if g["kind"] == "order" else "qa")

# ---------------------------------------------------------------- question editor (admin)
# Hosted, content/ is replaced by every update. So edits are saved next to the rooms, in DATA_DIR/content: x.txt is the
# edited file and x.base.txt the shipped file it started from. At home (no DATA_DIR) edits go straight into content/.
EDITS = DATA / "content" if os.environ.get("DATA_DIR") else None
if EDITS: EDITS.mkdir(exist_ok=True)
def qfile(name):
    """The questions in use: the admin's edited copy if there is one, else the shipped file."""
    f = EDITS and EDITS / (name + ".txt")
    return f if f and f.exists() else CONTENT / (name + ".txt")

def write_text(f, text):
    tmp = f.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh: fh.write(text)
    tmp.replace(f)

def raw_text(packs): return "\n\n".join("\n".join([f"# {p['name']}", *[f"# {n}" for n in p["notes"]], *p["lines"]]) for p in packs if p["lines"]) + "\n"

def backup(name):
    bak = DATA / "backup"; bak.mkdir(exist_ok=True)
    (bak / f'{name}-{time.strftime("%Y%m%d-%H%M%S")}.txt').write_bytes(qfile(name).read_bytes())
    for old in sorted(bak.glob(name + "-*.txt"))[:-20]: old.unlink()  # keep the last 20 versions

def merge_packs(base, ship, mine):
    """An update changed a file the admin had edited: take the update's new, corrected and removed lines, keep every edit.
    Where both touched the same question, the admin's version (or deletion) wins."""
    every = lambda packs: [l for p in packs for l in p["lines"]]
    def head(l):
        f = [x.strip() for x in l.split("|")]
        return (f[0].casefold(), *[x for x in f if x.startswith("img:")])
    n = [collections.Counter(map(head, every(p))) for p in (base, ship, mine)]
    key = lambda l: head(l) if all(c[head(l)] < 2 for c in n) else l   # several questions may share their wording
    b, s, had = set(every(base)), set(every(ship)), {key(l) for l in every(base)}
    fresh = {key(l): l for l in every(ship) if l not in b}
    out = [dict(p, lines=[fresh.get(key(l)) if l in b and l not in s else l for l in p["lines"]]) for p in mine]
    for p in out: p["lines"] = [l for l in p["lines"] if l]
    have = {key(l) for l in every(out)}
    for p in ship:
        new = [l for l in p["lines"] if l not in b and key(l) not in have and key(l) not in had]
        if not new: continue
        to = next((q for q in out if q["name"].lower() == p["name"].lower()), None)
        was = next((q for q in base if q["name"].lower() == p["name"].lower()), None)
        if not to and was:   # the admin renamed this pack (it still holds its questions) or deleted it
            to = max(zip(mine, out), key=lambda q: len(set(q[0]["lines"]) & set(was["lines"])), default=(None, None))
            if not to[0] or not set(to[0]["lines"]) & set(was["lines"]): continue
            to = to[1]
        if to: to["lines"] += new
        else: out.append(dict(p, lines=new))
    return out

def merge_edits():
    """At start: bring edited question files up to date with the questions shipped in this version."""
    for name in {g["file"] for g in GAMES if g["file"]} if EDITS else ():
        mine, base, ship = EDITS / (name + ".txt"), EDITS / (name + ".base.txt"), CONTENT / (name + ".txt")
        try:
            if not mine.exists() or not base.exists() or not ship.exists(): continue
            new = ship.read_text("utf-8-sig")
            if new == base.read_text("utf-8-sig"): continue
            out = merge_packs(raw_packs(base), raw_packs(ship), raw_packs(mine))
            if any(p["lines"] for p in out): backup(name); write_text(mine, raw_text(out))
            write_text(base, new)
        except Exception as e: print(f"Could not update the edited questions in {name}: {e!r}. Your edited version stays.")

def read_raw(g): return raw_packs(qfile(g["file"]))

def raw_packs(f):
    """The file as packs: a '# name' line starts a pack, '#' lines right after it are notes kept as they are."""
    packs, cur = [], None
    for line in f.read_text("utf-8-sig").splitlines():
        line = line.strip()
        if not line: continue
        if line.startswith("#"):
            if cur is None or cur["lines"]: cur = dict(name=line[1:].strip(), notes=[], lines=[]); packs.append(cur)
            else: cur["notes"].append(line[1:].strip())
            continue
        if cur is None: cur = dict(name="Questions", notes=[], lines=[]); packs.append(cur)
        cur["lines"].append(line)
    return packs

def line_err(l, kind):
    """What is wrong with a question line, in words for the admin (None: nothing)."""
    it = None if l.startswith("#") else parse_line(l, kind)
    if not it or not it.get("a"): return "Fill in the question and the answer."
    if kind == "order" and len({x.casefold() for x in it["seq"]}) < 4: return "The 4 items must all be different."
    if kind == "choice" and (len(it["wrong"]) < 3 or not all(it["wrong"])): return "Needs the right answer and 3 wrong ones."
    if kind == "choice" and len({it["a"].lower(), *[w.lower() for w in it["wrong"]]}) < 4: return "The 4 options must all be different."

def save_raw(g, packs):
    if not isinstance(packs, list): raise Oops("Bad request")
    kind, out, names, errs, total = ckind(g), [], set(), [], 0
    for pi, pk in enumerate(packs):
        if not isinstance(pk, dict): raise Oops("Bad request")
        name = " ".join(str(pk.get("name", "")).split())[:60]
        lines = [" ".join(str(x).split()) for x in pk.get("lines", []) if isinstance(x, str)]
        lines = [x for x in lines if x]
        if not lines: continue  # an empty pack would swallow the next pack's name
        if not name: errs.append(dict(pack=pi, row=-1, msg="Every pack needs a name.")); continue
        if name.lower() in names: errs.append(dict(pack=pi, row=-1, msg=f'Two packs are called "{name}".'))
        names.add(name.lower())
        for ri, l in enumerate(lines):
            msg = line_err(l, kind)
            if msg: errs.append(dict(pack=pi, row=ri, msg=msg))
        total += len(lines)
        notes = [" ".join(str(x).split()) for x in pk.get("notes", []) if isinstance(x, str) and str(x).strip()]
        out.append(dict(name=name, notes=notes, lines=lines))
    if errs: return {"errors": errs[:50]}
    if not total: raise Oops("Keep at least one question.")
    ship = CONTENT / (g["file"] + ".txt"); backup(g["file"])
    if EDITS and not (EDITS / ship.name).exists(): write_text(EDITS / (g["file"] + ".base.txt"), ship.read_text("utf-8-sig"))
    write_text((EDITS or CONTENT) / ship.name, raw_text(out))
    return {"ok": 1, "count": total}

def music_view(changed):
    """The owner's playlists, and which rooms use them. A room whose playlist changed tells its TV; one whose playlist is gone goes back to built-in music."""
    with CV:
        for r in ROOMS.values():
            i = r.get("music", "").split("/")[0]
            if i in changed:
                if not bgm.pick(r["music"]): r["music"] = i if bgm.get(i) else "bollywood"   # its one song was deleted: the rest of that playlist
                touch(r)
        use = {x["id"]: [r["name"] for r in ROOMS.values() if r.get("music", "").split("/")[0] == x["id"]] for x in bgm.L}
    return dict(bgm.view(), use=use)
def voice_api(b):
    do = b.get("do")
    if do == "pin": set_pin(b.get("new")); return {"ok": 1}
    if do == "save":
        if isinstance(b.get("google_key"), str) and b["google_key"].strip(): SET["google_key"] = b["google_key"].strip()
        if b.get("clear_key"): SET["google_key"] = ""
        for k in ("tts", "native"):
            if k in b: SET[k] = bool(b[k])
        for k in ("voice_gu", "voice_hi", "voice_en"):
            if isinstance(b.get(k), str): SET[k] = b[k][:80]
        for k in ("wifi_ssid", "wifi_pass"):   # guest Wi-Fi shown on the TV lobby
            if isinstance(b.get(k), str): SET[k] = b[k].strip()[:63]
        if "wifi_ssid" in b:
            with CV:
                for r in ROOMS.values(): touch(r)
        if isinstance(b.get("rate"), (int, float)): SET["rate"] = max(.6, min(1.3, round(float(b["rate"]), 2)))
        save_settings()
    if do == "voices":
        if not gkey(): raise Oops("Add the Google API key first.")
        try: return {"voices": {l: sorted([dict(name=v["name"], g=v.get("ssmlGender", "")[:1]) for v in gcall(f"https://texttospeech.googleapis.com/v1/voices?languageCode={LANG[l][0]}").get("voices", []) if LANG[l][0] in v["languageCodes"]], key=lambda v: v["name"]) for l in LANG}}
        except GErr as e: raise Oops(f"Google says {e}")
    if do == "sample":
        l = b.get("lang") if b.get("lang") in LANG else "gu"
        text = {"gu": "નમસ્તે! ધબાધબીમાં તમારું સ્વાગત છે. ચાલો રમીએ!", "hi": "नमस्ते! धबाधबी में आपका स्वागत है।", "en": "Welcome to Dhabadhabi! Here is your first question."}[l]
        try: return {"url": f"/voice/{synth(text, l)}.mp3"}
        except GErr as e: raise Oops(f"Google says {e}")
    if do == "prepare":
        if not gkey(): raise Oops("Add the Google API key first.")
        if not start_job(all_tasks(), numbers=True, full=True): raise Oops("Already preparing.")
    k = gkey()
    return dict(key_set=bool(k), key_hint=("…" + k[-4:]) if k else "", key_env=bool(ENV_KEY), tts=SET["tts"], native=SET["native"], rate=SET["rate"],
                voice_gu=SET["voice_gu"], voice_hi=SET["voice_hi"], voice_en=SET["voice_en"], job=dict(JOB), clips=len(VC["ms"]), numbers=bool(VC["num"]),
                script=sum(len(v) for v in VC["tr"].values()), wifi_ssid=SET["wifi_ssid"], wifi_pass=SET["wifi_pass"])

def wifi_text():
    """The text a phone camera reads as "join this network"."""
    e = lambda t: "".join("\\" + c if c in '\\;,:"' else c for c in t)
    return f'WIFI:T:{"WPA" if SET["wifi_pass"] else "nopass"};S:{e(SET["wifi_ssid"])};' + (f'P:{e(SET["wifi_pass"])};' if SET["wifi_pass"] else "") + ";"

def content_api(b):
    g = G.get(b.get("game"))
    if not g or not g["file"]: raise Oops("This game has no question file.")
    if b.get("do") in ("clips", "clipretry") and g["id"] == "song": return clips_api(b)
    if "packs" in b:
        had = {song_k(x) for x in all_songs()} if g["id"] == "song" else ()
        out = save_raw(g, b["packs"])
        if out.get("ok") and g["id"] == "song":   # new songs go to the front of the clip queue
            CLIPS["first"] += [song_k(x) for x in all_songs() if song_k(x) not in had]
            if not itunes_off(): CLIPS["wake"].set()
        if out.get("ok") and SET["tts"] and gkey() and g["id"] in READ_GAMES:
            tasks = [(t, g["id"], pk) for pk, items in load_packs(g).items() for it in items for t in item_texts(g["id"], it)]
            out["voice"] = "started" if start_job(tasks) else "busy"
        return out
    return {"game": g["id"], "kind": ckind(g), "packs": read_raw(g), "guide": dict(rules=g["rules"], about=ai.GUIDE[g["id"]]["about"], ex=ai.GUIDE[g["id"]]["ex"])}

# ---------------------------------------------------------------- ✨ Ask AI (owner only; ai.py talks to Claude)
AIJ, AIL = {}, threading.Lock()   # the last request and its suggestions; one at a time. Nothing is saved until the owner ticks it.
def ckey(): return os.environ.get("ANTHROPIC_API_KEY", "") or SET["claude_key"]
def ai_flags(g): return sorted(f.stem for f in (PUBLIC / "flags").glob("*.svg")) if g["id"] == "world" else []
def ai_changes(g, raw):
    """Turn the suggestions into lines, with the same checks as the editor. Returns (good ones, how many were left out and why)."""
    kind, packs, flags = ckind(g), read_raw(g), ai_flags(g); good, bad = [], collections.Counter(); touched = set()
    def ident(l): it = parse_line(l, kind); return (it["q"].casefold(), it["a"].casefold(), it.get("img"))
    have = {ident(l) for p in packs for l in p["lines"] if not line_err(l, kind)}
    for c in raw[:60]:
        if not isinstance(c, dict): continue
        op, was, cat = c.get("op"), "", " ".join(str(c.get("category") or "").split()).lstrip("# ")[:60]
        if op in ("change", "remove"):
            m = re.fullmatch(r"(\d+)\.(\d+)", str(c.get("id") or "").strip()); i, j = (int(m[1]) - 1, int(m[2]) - 1) if m else (-1, -1)
            if not (0 <= i < len(packs) and 0 <= j < len(packs[i]["lines"])) or (i, j) in touched: bad["pointed at a question that isn't there"] += 1; continue
            touched.add((i, j)); was, cat = packs[i]["lines"][j], packs[i]["name"]
        elif op != "add": continue
        line = "" if op == "remove" else ai.to_line(g["id"], c, was)
        if op != "remove":
            why = line_err(line, kind)
            img = (parse_line(line, kind) or {}).get("img", "")
            if not why and op == "add" and img and img[5:] not in flags: why = "no picture of that flag"
            if not why and g["id"] == "kahevat" and GU_RE.search(line) and len([x for x in line.split("en:")[-1].split("|")[0].split(";") if x.strip()]) < 5: why = "English missing"
            if not why and line == was: why = "nothing changed"
            if not why and op == "add" and ident(line) in have: why = "already in the game"
            if not why and op == "add" and not cat: why = "no category"
            if why: bad[why.rstrip(".").lower()] += 1; continue
            have.add(ident(line))
        cat = next((p["name"] for p in packs if p["name"].lower() == cat.lower()), cat)
        good.append(dict(op=op, pack=cat, new=not any(p["name"] == cat for p in packs), line=line, was=was))
    return good, [f"{n} left out: {w}" for w, n in bad.items()]
def ai_run(g, text, before):
    job = AIJ
    try:
        out, cost = ai.suggest(ckey(), g, read_raw(g), text, before, ai_flags(g), lambda n: job.update(n=n))
        good, left = ai_changes(g, out["changes"])
        done = dict(state="done", reply=str(out.get("reply") or "")[:600], changes=good, left=left, raw=out["changes"][:60], cost=cost)
    except ai.AIErr as e: done = dict(state="error", error=str(e), cost=getattr(e, "cost", 0))
    except Exception as e: print("Ask AI:", repr(e), flush=True); done = dict(state="error", error="Something went wrong. Try again.", cost=0)
    with AIL:
        job.update(done)
def ai_api(b):
    global AIJ
    do = b.get("do")
    if do == "key":
        k = str(b.get("key") or "").strip()
        if not k.startswith("sk-ant-") or k.startswith("sk-ant-admin"): raise Oops("That doesn't look like a Claude API key. It starts with sk-ant-api.")
        try: ai.check_key(k)
        except ai.AIErr as e: raise Oops(str(e))
        SET["claude_key"] = k; save_settings()
    elif do == "clearkey": SET["claude_key"] = ""; save_settings()
    elif do == "ask":
        g = G.get(b.get("game")); text = str(b.get("text") or "").strip()[:2000]
        if not g or g["id"] not in ai.GUIDE: raise Oops("This game has no questions to add to.")
        if not ckey(): raise Oops("Add your Claude API key first.")
        if not text: raise Oops("Type what you would like, or tap an example.")
        with AIL:
            if AIJ.get("state") == "running": raise Oops("The AI is still working on your last request.")
            before = dict(text=AIJ["text"], raw=AIJ["raw"]) if b.get("again") and AIJ.get("state") == "done" and AIJ["game"] == g["id"] else None
            AIJ = dict(id=secrets.token_hex(4), game=g["id"], text=text, state="running", n=0)
            threading.Thread(target=ai_run, args=(g, text, before), daemon=True).start()
    elif do in ("save", "undo", "drop"):
        with AIL:
            if AIJ.get("id") != b.get("id") or AIJ.get("state") == "running": raise Oops("These suggestions are gone. Ask again.")
            g = G[AIJ["game"]]
            if do == "drop": AIJ = {}
            elif do == "undo":
                if not AIJ.get("undo") or qfile(g["file"]).read_text("utf-8-sig") != AIJ["after"]: raise Oops("The questions have been changed since, so this can't be undone here.")
                content_api({"game": g["id"], "packs": AIJ["undo"]}); AIJ = {}
            elif AIJ["state"] == "done":
                pick = {i for i in b.get("pick") or [] if isinstance(i, int)}; packs = read_raw(g); undo = json.loads(json.dumps(packs)); n = 0
                for i, c in enumerate(AIJ["changes"]):
                    if i not in pick: continue
                    p = next((p for p in packs if p["name"] == c["pack"] and (c["op"] == "add" or c["was"] in p["lines"])), None)
                    if c["op"] == "add":
                        if not p: p = dict(name=c["pack"], notes=[], lines=[]); packs.append(p)
                        p["lines"].append(c["line"])
                    elif not p: continue   # edited or deleted by hand in the meantime
                    elif c["op"] == "remove": p["lines"].remove(c["was"])
                    else: p["lines"][p["lines"].index(c["was"])] = c["line"]
                    n += 1
                if not n: raise Oops("Tick at least one suggestion.")
                out = content_api({"game": g["id"], "packs": packs})
                if out.get("errors"): raise Oops("These could not be saved: " + out["errors"][0]["msg"])
                AIJ = dict(id=AIJ["id"], game=g["id"], text=AIJ["text"], state="saved", saved=n, undo=undo, after=qfile(g["file"]).read_text("utf-8-sig"))
            else: raise Oops("These suggestions are gone. Ask again.")
    k = ckey()
    return dict(key_set=bool(k), key_hint="…" + k[-4:] if k else "", key_env=bool(os.environ.get("ANTHROPIC_API_KEY")), spend=round(usage.claude_month(), 2),
                job={x: AIJ[x] for x in ("id", "game", "text", "state", "n", "reply", "changes", "left", "cost", "error", "saved") if x in AIJ} or None)

def load_packs(g):
    """Read content files fresh each time, so edits show up without a restart."""
    kind = ckind(g); packs, cur = {}, None
    if not g["file"]: return packs
    for line in qfile(g["file"]).read_text("utf-8-sig").splitlines():
        line = line.strip()
        if not line: continue
        if line.startswith("#"):
            t = line[1:].strip()
            if cur is None or packs[cur]: cur = t; packs[cur] = []
            continue
        if cur is None: cur = "Questions"; packs[cur] = []
        it = parse_line(line, kind)
        if it: it["key"] = it["a"] if kind == "songs" else it["q"] + (" #" + it["img"] if it.get("img") else "") + (" #" + it["a"] if it.get("seq") else ""); it["pack"] = cur; packs[cur].append(it)
    if g["id"] == "song":
        mine = []
        for f in sorted(SONGS.iterdir()):
            if f.suffix.lower() in AUDIO:
                p = f.stem.split(" - ")
                mine.append(dict(q="Name that song", a=p[0].strip(), alt=[], note=" - ".join(p[1:]), file=f.name, key=f.name))
        if mine: packs["My songs folder"] = mine
    return {k: v for k, v in packs.items() if v}

def load_avatars():
    out, grp = [], ""
    for line in (CONTENT / "avatars.txt").read_text("utf-8-sig").splitlines():
        line = line.strip()
        if line.startswith("# Format") or not line: continue
        if line.startswith("#"): grp = line[1:].strip(); continue
        f = [x.strip() for x in line.split("|")]; s = slug(f[0])
        pic = next((f"/avatars/{s}{e}" for e in (".jpg", ".png", ".webp") if (PUBLIC / "avatars" / (s + e)).exists()), None)
        out.append(dict(id=s, name=f[0], emoji=f[1] if len(f) > 1 else "⭐", group=grp, pic=pic))
    return out

def fix_stars(r):
    """A saved room may hold stars that are no longer offered: those players get a free one."""
    ids = [x["id"] for x in load_avatars()]; ps = list(r.get("players", {}).values()); free = [i for i in ids if i not in {p["av"] for p in ps}]; random.shuffle(free)
    for p in ps:
        if p["av"] not in ids and free: p["av"] = free.pop()

# ---------------------------------------------------------------- forgiving answer matching
_DEV = dict(zip("कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसहळ", "k kh g gh n ch chh j jh n t th d dh n t th d dh n p f b bh m y r l v sh sh s h l".split()))
_VOW = dict(zip("अआइईउऊऋएऐऑओऔऍ", "a a i i u u ri e e o o o e".split()))
_SGN = dict(zip("ािीुूृेैॉोौॅ", "a i i u u ri e e o o o e".split()))
def translit(s):
    s = unicodedata.normalize("NFC", s)
    s = "".join(chr(ord(c) - 0x180) if 0x0A80 <= ord(c) <= 0x0AFF else c for c in s)
    out = []
    for i, c in enumerate(s):
        if c in _DEV:
            nx = s[i + 1] if i + 1 < len(s) else " "
            if nx == "़": nx = s[i + 2] if i + 2 < len(s) else " "
            out.append(_DEV[c] + ("" if nx in _SGN or nx == "्" or not (nx in _DEV or nx in "ंँ") else "a"))
        elif c in _VOW: out.append(_VOW[c])
        elif c in _SGN: out.append(_SGN[c])
        elif c in "ंँ": out.append("n")
        elif c in "़्": pass
        else: out.append(c)
    return "".join(out)
_NUM = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5"}
def phon(s):
    s = unicodedata.normalize("NFKD", translit(s).lower().replace("&", " and "))
    s = "".join(c for c in s if not unicodedata.combining(c)); s = re.sub(r"['’.]", "", s)
    w = [_NUM.get(x, x) for x in re.findall(r"[a-z0-9]+", s)]
    if len(w) > 1 and w[0] in ("the", "a", "an"): w = w[1:]
    s = "".join(w)
    for a, b in (("ee", "i"), ("oo", "u"), ("ph", "f"), ("w", "v"), ("z", "j"), ("q", "k"), ("x", "ks"), ("ck", "k"), ("y", "i")): s = s.replace(a, b)
    s = re.sub(r"(?<=[bcdgjkpst])h", "", s)
    return re.sub(r"(.)\1+", r"\1", s)
def variants(a):
    m = re.match(r"^(.*?)\s*\(([^)]*)\)\s*$", a)
    return [a, m[1], m[2]] if m and m[1] else [a]  # the whole answer as written also counts
def judge(guess, it):
    """2 = right, 1 = close, 0 = wrong"""
    g = phon(guess); best = 0
    if not g: return 0
    for a in [v for x in [it["a"], *it.get("alt", [])] for v in variants(x)]:
        t = phon(a)
        if not t: continue
        if g == t: return 2
        if re.sub(r"\D", "", g) != re.sub(r"\D", "", t): continue
        if len(t) <= 3: continue
        r = difflib.SequenceMatcher(None, g, t).ratio()
        sk = lambda s: re.sub(r"[aeiou]", "", s)
        if r >= (.8 if len(t) > 5 else .86) or (len(sk(t)) >= 4 and sk(g) == sk(t)): return 2
        if len(t) >= 5 and t in g and len(g) <= len(t) * 2.2: return 2
        if r >= .7 or (len(g) >= 4 and g in t): best = 1
    return best

# ---------------------------------------------------------------- song previews (Apple's public search)
_cache_f = DATA / "songs_cache.json"
try: SONG_CACHE = json.loads(_cache_f.read_text("utf8"))
except Exception: SONG_CACHE = {}
ITUNES = {"err": 0, "wait": 0, "why": "", "n": 0}   # when Apple last refused or failed, how long to leave it alone, and how many searches were made
CLIPS = {"now": "", "first": [], "wake": threading.Event()}   # the clip queue: the song being looked up, the ones just saved (they go first)
def itunes_off(): return max(0, ITUNES["err"] + ITUNES["wait"] - time.time())
def song_k(it): return it["a"] + "|" + it.get("artist", "")
def song_state(it):
    """ready: has a clip. miss: Apple has none (asked again after a week, or when the line is corrected). wait: still in the queue."""
    if it.get("file"): return "ready"
    hit = SONG_CACHE.get(song_k(it)); return "wait" if not hit else "ready" if hit[0] else "miss"
def song_ok(it):
    """May this song be picked for a game? One still in the queue may, as its clip is fetched at the start, but not while Apple is refusing."""
    s = song_state(it); return s == "ready" or s == "wait" and not itunes_off()
def save_songs():
    try: _cache_f.write_text(json.dumps(dict(SONG_CACHE)), "utf8")
    except OSError: pass
def link_ok(u):
    """True: the clip is still there. False: it is gone. None: can't tell right now."""
    try: urllib.request.urlopen(urllib.request.Request(u, method="HEAD", headers={"User-Agent": "Mozilla/5.0"}), timeout=8).close(); return True
    except urllib.error.HTTPError as e: return False if e.code in (403, 404, 410) else None
    except Exception: return None
def find_preview(it):
    k = song_k(it); hit = SONG_CACHE.get(k)
    if hit and time.time() - hit[1] < (5 if hit[0] else 7) * 86400: return hit[0] or None
    if hit and hit[0]:
        ok = link_ok(hit[0])
        if ok: SONG_CACHE[k] = [hit[0], time.time()]
        if ok is not False: return hit[0]
    words = [w for w in re.findall(r"\w+", it.get("artist", "")) if len(w) > 2 or w.isupper()]; film = song_film(it)
    for country, extra in [("IN", it.get("artist", "")), ("US", it.get("artist", ""))] + ([("IN", film)] if film else []):
        q = urllib.parse.urlencode(dict(term=f'{it["a"]} {extra}', entity="song", country=country, limit=12)); ITUNES["n"] += 1
        try: res = json.load(urllib.request.urlopen(urllib.request.Request("https://itunes.apple.com/search?" + q, headers={"User-Agent": "Mozilla/5.0"}), timeout=8))["results"]
        except Exception as e:   # the daily or per-minute limit, or no internet: leave Apple alone for 1, 2, 4… up to 15 minutes; the song stays in the queue
            if not itunes_off(): ITUNES.update(err=time.time(), wait=min(900, max(60, ITUNES["wait"] * 2)), why="busy" if isinstance(e, urllib.error.HTTPError) else "offline")
            return None
        ITUNES["wait"] = 0
        for t in res:
            name = t.get("trackName", ""); low = name.lower(); album = t.get("collectionName", "")
            if not t.get("previewUrl") or re.search(r"karaoke|instrumental|remix|lofi|lo-fi|cover|tribute|unplugged|reprise|slowed|mashup|ringtone", low + album.lower()): continue
            title = re.split(r"[(\[]| - |\|", name)[0]
            if judge(title, it) == 2 and (any(phon(w) in phon(t.get("artistName", "")) for w in words) or film and phon(film) and phon(re.split(r"[(\[]| - ", album)[0]) == phon(film)):
                SONG_CACHE[k] = [t["previewUrl"], time.time()]; return t["previewUrl"]
    SONG_CACHE[k] = ["", time.time()]; return None   # Apple answered every time and has no such song
def all_songs(): return [x for v in packs_cached(G["song"]).values() for x in v]
def clip_step():
    """One song from the queue. Returns how many seconds to wait before the next (Apple allows about 20 searches a minute)."""
    songs = all_songs(); wait = [x for x in songs if song_state(x) == "wait"]
    if wait:
        if itunes_off(): return itunes_off() + 1
        x = min(wait, key=lambda x: song_k(x) not in CLIPS["first"]); CLIPS["now"] = song_k(x); n = ITUNES["n"]
        try: find_preview(x)
        finally: CLIPS["now"] = ""
        save_songs()
        if len(wait) == 1 or len(wait) % 10 == 0:
            with CV:
                for r in ROOMS.values(): touch(r)   # the game cards show the new count
        return itunes_off() + 1 if itunes_off() else max(3, 3.2 * (ITUNES["n"] - n))
    CLIPS["first"] = []
    old = next((x for x in songs if not x.get("file") and time.time() - SONG_CACHE[song_k(x)][1] > (4 if SONG_CACHE[song_k(x)][0] else 7) * 86400), None)
    if not old or itunes_off(): save_songs(); return 900
    hit = SONG_CACHE[song_k(old)]
    if hit[0]:   # check the link again before anyone needs it
        ok = link_ok(hit[0])
        if ok is None: return 600
        if ok: SONG_CACHE[song_k(old)] = [hit[0], time.time()]; return 1
    SONG_CACHE.pop(song_k(old), None); return 1
def warm_songs():
    """Works through the clip queue in the background, all the time."""
    time.sleep(10)
    while True:
        try: s = clip_step()
        except Exception as e: print("song clips:", repr(e), flush=True); s = 60
        CLIPS["wake"].wait(s); CLIPS["wake"].clear()
def clips_api(b):
    """The song clip queue, for the owner's question editor."""
    songs = all_songs()
    if b.get("do") == "clipretry":
        for x in songs:
            if song_state(x) == "miss": SONG_CACHE.pop(song_k(x), None); CLIPS["first"].append(song_k(x))
        if not itunes_off(): CLIPS["wake"].set()
    by = {s: [x for x in songs if song_state(x) == s] for s in ("ready", "wait", "miss")}; off = itunes_off()
    by["wait"].sort(key=lambda x: (song_k(x) != CLIPS["now"], song_k(x) not in CLIPS["first"])); small = lambda x: dict(a=x["a"], s=x.get("artist", ""), p=x.get("pack", ""))
    return dict(ready=len(by["ready"]), wait=len(by["wait"]), miss=len(by["miss"]), next=[small(x) for x in by["wait"][:8]], none=[small(x) for x in by["miss"][:60]],
                off=int(off), why=ITUNES["why"], secs=int(len(by["wait"]) * 4 + off))
def song_label(x):
    """What an option says: the song and its own film (or the singer, when the line has no film)."""
    film = x.get("film", ""); tag = film if film and not re.fullmatch(r"\d{4}|holiday hit", film, re.I) else (x.get("artist") or x.get("note", ""))
    return f'{x["a"]} — {tag}' if tag else x["a"]

NOTFILM = re.compile(r"\d{4}|.*\bhits?|devotional|kids|.*\bfolk|.*\bclassic|traditional|single|album", re.I)
def song_film(x):
    """The song's film, or "" when the line names no real film (a year, "Punjabi hit", "Devotional"…)."""
    f = (x.get("film") or "").strip(); return "" if not f or NOTFILM.fullmatch(f) else f
def song_choices(got, pool):
    """Four options per song. Songs from a film: four film names (players name the film, the song title is not shown).
    Songs with no film (carols, English hits): the song and its singer, as before. Wrong options come from the same category first."""
    for it in got:
        film = song_film(it)
        if film:
            for src in ([y for y in pool if y.get("pack") == it.get("pack")], pool):
                others = list({song_film(y).casefold(): song_film(y) for y in src if song_film(y) and song_film(y).casefold() != film.casefold()}.values())
                if len(others) >= 3:
                    it.update(kind="choice", q="🎬 Which film is this song from?", a=film, label=film, wrong=random.sample(others, 3), note=" • ".join(x for x in ("🎵 " + it["a"], it.get("artist", "")) if x.strip("🎵 ")))
                    break
            if it.get("kind") == "choice": continue
        it["label"] = song_label(it)
        for src in ([y for y in pool if y.get("pack") == it.get("pack")], pool):
            others = list({song_label(y).casefold(): song_label(y) for y in src if song_label(y).casefold() != it["label"].casefold()}.values())
            if len(others) >= 3: it.update(kind="choice", q="🎵 Name that song!", a=it["label"], wrong=random.sample(others, 3)); break

# ---------------------------------------------------------------- song dedications (in the lobby, between games)
DMISS = {}   # song key -> when Apple had no recording of it
_sed_f = DATA / "song_edits.json"   # the owner's changes to the dedication songs, laid over content/dedicate.txt so new songs in an update still arrive
SED = {"songs": {}, "packs": {}, "ok": False}   # song key -> what changed (a, film, pack, hide, del); category -> name, hide; ok: guests' songs wait for the owner
try: SED.update({k: v for k, v in json.loads(_sed_f.read_text("utf8")).items() if k in SED and type(v) is type(SED[k])})
except Exception: pass
def pk_name(p): return SED["packs"].get(p, {}).get("name") or p
def pk_hid(p): return bool(SED["packs"].get(p, {}).get("hide"))
def ded_songs():
    """The dedication songs guests may pick from: the library and the owner's mp3s, without hidden or removed ones."""
    return [x for x in ded_all() if not (x.get("hide") or x.get("del") or pk_hid(x["pb"]))]
def ded_all():
    """The dedication library (content/dedicate.txt) plus the admin's own mp3s in songs/, with the owner's changes. pb: the category's first name, pack: its name now."""
    out, cur = [], "Songs"
    for line in (CONTENT / "dedicate.txt").read_text("utf-8-sig").splitlines():
        line = line.strip()
        if not line: continue
        if line.startswith("#"):
            if not line.startswith("# Format"): cur = line[1:].strip()
            continue
        f = [x.strip() for x in line.split("|")]; names = [x.strip() for x in f[0].split(";") if x.strip()]
        if not names: continue
        it = dict(a=names[0], alt=names[1:], artist=f[1] if len(f) > 1 else "", film=f[2] if len(f) > 2 else "", pack=cur)
        it["k"] = hashlib.sha1((it["a"] + "|" + it["artist"]).encode()).hexdigest()[:10]; out.append(it)
    for f in sorted(SONGS.iterdir()) if SONGS.is_dir() else []:
        if f.suffix.lower() in AUDIO:
            n = f.stem.split(" - ")
            out.append(dict(a=n[0].strip(), alt=[], artist=" - ".join(n[1:]).strip(), film="", pack="My songs folder", file=f.name, k="f" + hashlib.sha1(f.name.encode()).hexdigest()[:9]))
    for x in out: x.update(SED["songs"].get(x["k"], {})); x["pb"] = x["pack"]; x["pack"] = pk_name(x["pb"])
    return out
def ded_ok(it): m = DMISS.get(it["k"]); return bool(it.get("file")) or not m or time.time() - m > 6 * 3600
DED_MAX = 5          # songs one player may have waiting at once
DED_CAP = 8 * 60000  # a full song never runs longer than this, even if no TV says it ended
_yt_f = DATA / "youtube_cache.json"
try: YT = json.loads(_yt_f.read_text("utf8"))
except Exception: YT = {}
YTS = {"off": 0, "why": "", "wait": 0}
def yt_reset():
    """Seconds until Google's daily YouTube limit starts again (midnight in California, 08:00 UTC), plus a minute."""
    t = time.time(); return int((8 * 3600 - t) % 86400) + 60
def yt_live(): return bool(gkey()) and time.time() - YTS["off"] >= YTS["wait"]
def ded_full(x): return bool(x.get("file")) or bool(YT.get(x["k"]))   # plays the whole song: own mp3, or its YouTube video is already found   # when YouTube search last said no (not switched on, or out of quota)
_yta_f, _ytb_f = DATA / "youtube_alts.json", DATA / "youtube_blocked.json"
try: YTALT = json.loads(_yta_f.read_text("utf8"))   # song -> other uploads to try if its video won't play
except Exception: YTALT = {}
try: YTBAD = set(json.loads(_ytb_f.read_text("utf8")))   # videos whose owner blocks playing them on other sites (YouTube error 150)
except Exception: YTBAD = set()
YTFULL = {   # songs whose saved video was only a short clip: that clip, then full versions to use instead
    "1a16f08a00": ["4PVgP0nQ4es", "mQiiw7uRngk", "WMAYDl6uWEs"], "61a452645b": ["JaSQZx1EjBc", "8v-TWxPWIWc", "jIqRbFQl-ds"], "1deece353d": ["o-McLipSQOM", "bjfKyIAlsZs"],
    "2775ace68e": ["zY3f51OiAC0", "ln3meCI0LFM", "hM_cLcRsdc8"],
    "98c4565e9e": ["", "vUHWmOkYk_I"]}   # "": it had none
for _k, (_o, _n, *_a) in YTFULL.items():
    if (YT.get(_k) or "") == _o and _n not in YTBAD: YT[_k] = _n; YTALT[_k] = _a
def yt_save():
    for f, v in ((_yt_f, dict(YT)), (_yta_f, dict(YTALT)), (_ytb_f, sorted(YTBAD))):
        try: f.write_text(json.dumps(v), "utf8")
        except Exception: pass
def yt_next(k):
    """The song's next upload to try, after its video turned out to be blocked."""
    alts = [v for v in YTALT.get(k, []) if v not in YTBAD]
    YT[k] = alts[0] if alts else ""; YTALT[k] = alts[1:]
    if not alts: YT.pop(k, None)   # nothing left: search again next time (YouTube may have other uploads)
    yt_save(); return alts[0] if alts else None
def yt_find(it, fresh=False):
    """A full song: the best embeddable YouTube video for it, through the YouTube Data API on the admin's Google key.
    The other good results are kept, to try in turn if a label blocks its video from playing outside YouTube."""
    k = it["k"]
    if k in YT and not fresh: return YT[k] or None
    if not gkey() or time.time() - YTS["off"] < YTS["wait"]: return None
    q = urllib.parse.urlencode(dict(part="snippet", q=f'{it["a"]} {it.get("film", "")} {it.get("artist", "")} song', type="video", maxResults=10, videoEmbeddable="true", key=gkey()))
    try: res = json.load(urllib.request.urlopen("https://www.googleapis.com/youtube/v3/search?" + q, timeout=8))["items"]; usage.hit("yt")
    except urllib.error.HTTPError as e:
        usage.hit("yt", ok=False)
        try: msg = json.load(e)["error"]["message"]
        except Exception: msg = str(e.code)
        q_ = "quota" in msg.lower(); YTS.update(off=time.time(), why="quota" if q_ else "off", wait=yt_reset() if q_ else 120); return None
    except Exception: usage.hit("yt", ok=False); return None
    bad = re.compile(r"karaoke|instrumental|cover|lofi|lo-fi|slowed|reverb|8d|remix|mashup|reaction|status|ringtone|whatsapp|shorts\b|teaser|trailer|promo", re.I)
    ids = [x["id"].get("videoId") for x in res if not bad.search(x["snippet"]["title"])] + [x["id"].get("videoId") for x in res if bad.search(x["snippet"]["title"])][:1]
    ids = [v for v in dict.fromkeys(ids) if v and v not in YTBAD]
    YT[k] = ids[0] if ids else ""; YTALT[k] = ids[1:8]
    yt_save()
    return YT[k] or None
_ytk_f = DATA / "youtube_players.json"
try: YTKEEP = [x for x in json.loads(_ytk_f.read_text("utf8")) if str(x.get("k", "")).startswith("y")]   # YouTube songs players dedicated (pasted links and searches), newest first
except Exception: YTKEEP = []
def yt_keep(it):
    """Remember a YouTube song a player dedicated, so it shows in everyone's list from now on."""
    global YTKEEP
    old = next((x for x in YTKEEP if x["k"] == it["k"]), None)   # the owner's changes to it stay
    L = [old or dict(k=it["k"], a=it["a"], film=it.get("film", ""), **({"wait": 1} if SED["ok"] else {}))] + [x for x in YTKEEP if x["k"] != it["k"]]
    loose = [x["k"] for x in L if not (x.get("own") or x.get("pack") or x.get("hide"))][300:]   # only guests' songs the owner never touched are dropped
    YTKEEP = [x for x in L if x["k"] not in loose]
    if not old: songs_new()
    ytk_save()
def ytk_save():
    try: _ytk_f.write_text(json.dumps(YTKEEP, ensure_ascii=False), "utf8")
    except Exception: pass
def songs_new():
    """The song list changed: every phone, in every room, fetches it again."""
    YTKV[0] += 1; PLMAP["t"] = 0
    for r in ROOMS.values(): touch(r)
def yt_mine():
    """YouTube songs from guests and the owner that everyone may pick."""
    return [dict(k=x["k"], a=x["a"], film=x["film"], pb=x.get("pack") or PL_MINE, pack=pk_name(x.get("pack") or PL_MINE)) for x in YTKEEP
            if x["k"][1:] not in YTBAD and not (x.get("hide") or x.get("wait") or pk_hid(x.get("pack") or PL_MINE))]
def yt_off(k): return any(x["k"] == k and x.get("hide") for x in YTKEEP)   # hidden by the owner: not even a pasted link plays it
YTKV = [int(time.time())]   # changes whenever the list changes, so phones fetch it again
YTV = {x["k"]: x for x in YTKEEP}   # videos phones may dedicate: ones offered in a search or pasted, plus saved ones
YTQ = {}   # recent searches, so the same words don't spend the key's daily searches twice
def yt_call(params):
    """One YouTube search. Raises Oops with a friendly message when Google says no."""
    if not gkey(): raise Oops("YouTube search isn't set up. Pick a song from the list!")
    if time.time() - YTS["off"] < YTS["wait"]:
        raise Oops("YouTube search is resting until midnight. Paste a YouTube link instead: YouTube app → Share → Copy link." if YTS["why"] == "quota" else "YouTube search isn't working right now. Pick a song from the list!")
    q = urllib.parse.urlencode(dict(part="snippet", type="video", videoEmbeddable="true", key=gkey(), **params))
    try: res = json.load(urllib.request.urlopen("https://www.googleapis.com/youtube/v3/search?" + q, timeout=8))["items"]; usage.hit("yt"); return res
    except urllib.error.HTTPError as e:
        usage.hit("yt", ok=False)
        try: msg = json.load(e)["error"]["message"]
        except Exception: msg = str(e.code)
        q_ = "quota" in msg.lower(); YTS.update(off=time.time(), why="quota" if q_ else "off", wait=yt_reset() if q_ else 120)
        raise Oops("YouTube search is resting until midnight. Paste a YouTube link instead: YouTube app → Share → Copy link." if q_ else "YouTube search isn't working right now. Pick a song from the list!")
    except Exception: usage.hit("yt", ok=False); raise Oops("Couldn't reach YouTube. Try again.")
def yt_clean(t):
    t = html.unescape(str(t or "")); t = re.split(r"\s+[|｜]\s+", t)[0]
    return re.sub(r"\s+", " ", t).strip()[:70]
YT_LAST = {}
def yt_search(b):
    """A player searches YouTube for any song: family-safe music videos only, a few results."""
    words = re.sub(r"\s+", " ", str(b.get("q", ""))).strip()[:60]
    if len(words) < 2: raise Oops("Type a song name to search.")
    with CV:
        r, p = ded_who(b.get("room"), b.get("token"))
        if not r.get("ded_on", True): raise Oops("Song dedications are switched off.")
        if r["game"] and r["game"]["phase"] != "end": raise Oops("Wait for this game to finish!")
        key = words.lower(); hit = YTQ.get(key)
        if not hit and time.time() - YT_LAST.get(p["id"], 0) < 6: raise Oops("One moment… try again in a few seconds.")
        if not hit: YT_LAST[p["id"]] = time.time()
    if not hit:
        items = yt_call(dict(q=words + " song", maxResults=8, safeSearch="strict", videoCategoryId="10"))
        bad = re.compile(r"karaoke|instrumental|lofi|lo-fi|slowed|reverb|8d audio|reaction|ringtone|whatsapp status|#shorts", re.I)
        hit = []
        for x in items:
            vid, sn = x["id"].get("videoId"), x["snippet"]
            if not vid or vid in YTBAD or yt_off("y" + vid) or bad.search(sn.get("title", "")) or sn.get("liveBroadcastContent", "none") != "none": continue
            hit.append(dict(k="y" + vid, a=yt_clean(sn["title"]), film=yt_clean(sn.get("channelTitle", "")).removesuffix(" - Topic"), img=f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg"))
        hit = hit[:6]; YTQ[key] = hit
        if len(YTQ) > 300: YTQ.pop(next(iter(YTQ)))
    for x in hit: YTV[x["k"]] = x
    return {"items": [x for x in hit if not yt_off(x["k"])]}
YT_ID = re.compile(r"(?:youtu\.be/|[?&]v=|/shorts/|/embed/|/live/|/v/)([A-Za-z0-9_-]{11})")
def yt_vid(t):
    t = str(t or "").strip()[:300]; m = YT_ID.search(t) or re.fullmatch(r"([A-Za-z0-9_-]{11})", t)
    if not m or (not re.fullmatch(r"[A-Za-z0-9_-]{11}", t) and "youtu" not in t.lower()): raise Oops("That isn't a YouTube link. In the YouTube app tap Share → Copy link, then paste it here.")
    return m.group(1)
def yt_look(vid):
    """The video's title and channel from YouTube's public link preview, or why it can't be used."""
    u = "https://www.youtube.com/oembed?" + urllib.parse.urlencode(dict(format="json", url="https://www.youtube.com/watch?v=" + vid))
    try: j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=8))
    except urllib.error.HTTPError as e:
        raise Oops("That video's owner doesn't let it play outside YouTube. Try another upload of the song." if e.code in (401, 403) else "That video wasn't found. Check the link.")
    except Exception: raise Oops("Couldn't reach YouTube. Try again.")
    return dict(k="y" + vid, a=yt_clean(j.get("title")) or "YouTube video", film=yt_clean(j.get("author_name", "")).removesuffix(" - Topic"), img=f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg")
def yt_link(b):
    """A player pastes a YouTube link (YouTube app → Share → Copy link). Checked with YouTube's public link preview (oEmbed):
    no key and no daily limit, and it refuses videos whose owner doesn't allow playing them on other sites."""
    vid = yt_vid(b.get("url"))
    with CV:
        r, p = ded_who(b.get("room"), b.get("token"))
        if not r.get("ded_on", True): raise Oops("Song dedications are switched off.")
        hit = YTQ.get("link:" + vid)
        if not hit and time.time() - YT_LAST.get(p["id"], 0) < 2: raise Oops("One moment… try again in a few seconds.")
        if not hit: YT_LAST[p["id"]] = time.time()
    if yt_off("y" + vid): raise Oops("That song is switched off here. Please pick another one!")
    if vid in YTBAD: raise Oops("That video won't play on the TV. Try another upload of the song.")
    if not hit:
        hit = yt_look(vid)
        YTQ["link:" + vid] = hit
        if len(YTQ) > 300: YTQ.pop(next(iter(YTQ)))
    YTV[hit["k"]] = hit
    return {"item": hit}
def ded_audio(it):
    """(kind, source): the whole song (own mp3, or YouTube), or (None, None)."""
    if it.get("file"): return "file", "/dsong/" + urllib.parse.quote(it["file"])
    if it["k"].startswith("y"): return "yt", it["k"][1:]   # picked from a YouTube search: that very video
    v = yt_find(it)
    return ("yt", v) if v else (None, None)   # whole songs only: no 30-second previews for dedications
def ded_who(code, tok):
    r = ROOMS.get(str(code or "").upper())
    if not r: raise Oops("This room is closed.")
    if expired(r): raise Oops(EXPIRED)
    p = by_token(r, tok)
    if not p: raise Oops("Please join again.")
    return r, p
def dlog(r, msg):
    """One line in the server window about song dedications, so a song that didn't play can be explained."""
    try: print(time.strftime("%H:%M:%S"), "💌", r["code"] if r else "-", msg, flush=True)
    except Exception: pass
def ded_check(r, p, it):
    if not r.get("ded_on", True): raise Oops("Song dedications are switched off in this room.")
    if r["game"] and r["game"]["phase"] != "end": raise Oops("A game is on! Dedicate a song once it ends.")
    dn = r.get("dnow") or r.get("dhold")
    if (dn and dn["k"] == it["k"] and not dn.get("pl")) or any(d["k"] == it["k"] for d in r.get("ded", [])): raise Oops("That song is already in the queue. Choose another!")
    if sum(d["pid"] == p["id"] for d in r.get("ded", [])) >= DED_MAX: raise Oops(f"You already have {DED_MAX} songs waiting. Send more once one has played!")
def dedicate(b):
    """Players may send several songs (up to DED_MAX waiting). First come, first served: songs play in the order they were sent."""
    if b.get("do") == "remove":
        with CV:
            r, p = ded_who(b.get("room"), b.get("token")); r["ded"] = [d for d in r.get("ded", []) if not (d["pid"] == p["id"] and d["k"] == b.get("song"))]; touch(r)
        return {"ok": 1, "msg": "Removed from the queue."}
    to = re.sub(r"\s+", " ", str(b.get("to", ""))).strip()[:24]
    sk = str(b.get("song", ""))
    it = (None if yt_off(sk) else next((x for x in YTKEEP if x["k"] == sk), None) or YTV.get(sk)) if sk.startswith("y") else next((x for x in ded_songs() if x["k"] == sk), None)
    if not it: raise Oops("Pick a song first.")
    if not to: raise Oops("Who is this song for? Type a name.")
    with CV:
        r, p = ded_who(b.get("room"), b.get("token"))
        try: ded_check(r, p, it)
        except Oops as e: dlog(r, f'refused "{it["a"]}": {e}'); raise
    kind_, src = ded_audio(it)
    if not src or kind_ == "clip": dlog(r, f'refused "{it["a"]}": no full song found (YouTube: {YTS["why"] or "ok"})')   # may take a few seconds: never while holding the lock
    if not src: raise Oops("Sorry, that song can't play in full right now. Please pick another one from the list!")
    if kind_ == "clip": raise Oops("That song can't play in full right now. Please pick another one from the list!")   # dedications are always the whole song, never a 30-second clip
    with CV:
        r, p = ded_who(b.get("room"), b.get("token")); ded_check(r, p, it)
        q = r.setdefault("ded", []); e = dict(k=it["k"], a=it["a"], film=it.get("film") or it.get("artist", ""), to=to, pid=p["id"], kind=kind_, src=src)
        q.append(e); i = len(q) - 1; dlog(r, f'queued "{e["a"]}" ({kind_} {src})')
        if it["k"].startswith("y"): yt_keep(it)
        touch(r)
        return {"ok": 1, "msg": "💌 Sent! " + ("It plays next." if i == 0 and not r.get("dnow") else f"It's #{i + 1 + bool(r.get('dnow'))} in the queue.")}
DED_MO = 7500   # ms the dedication message has the TV to itself
def ded_bare(d): return {k: v for k, v in d.items() if k not in ("t0", "ends", "p0", "fail", "real", "mo", "tvs", "tries", "seen")}
def ded_go(r):
    """The song is over: start the next one in the same breath, so no TV ever shows the plain lobby in between."""
    if not r.get("dnow"): ded_tick(r)
def ded_move(r, way):
    """A swipe on the TV: the next song, or the one before (then this one again). Nothing before it: this one from the start."""
    if way < 0:
        h = r.setdefault("dhist", []); back = [h.pop() for _ in range(min(2, len(h)))][::-1]
        r["dfwd"] = [{**d, "again": 1} for d in back] + r.get("dfwd", [])
    dlog(r, "TV swipe: " + ("the song before" if way < 0 else "next song")); r["dnow"] = None; touch(r); ded_go(r)
def ded_tick(r):
    """Play the queue only between games. A game starting pauses the song; once the game is over it carries on from where it stopped."""
    g, dn = r["game"], r.get("dnow")
    if g and g["phase"] != "end":
        if dn:
            h = {k: v for k, v in dn.items() if k not in ("t0", "ends", "p0", "fail", "real", "mo", "tvs")}
            if dn.get("real") and now() > dn["p0"]: h.update(pos=now() - dn["p0"], dur=dn["ends"] - dn["p0"])   # how far the TV got, and how long the song is
            if not h.get("pos") or h["pos"] < h["dur"] - 8000: r["dhold"] = h; dlog(r, f'paused "{dn["a"]}" for the game')
            r["dnow"] = None; touch(r)
        return
    if dn:
        f = dn.get("fail")
        if f and not dn.get("real") and now() >= f["at"]:   # no TV could play it: try another upload of the song
            r["dnow"] = None; touch(r)
            if f["err"] in ("100", "101", "150") and dn.get("kind") == "yt": ded_retry(r, dn, by_ip=f["ip"])
            return
        if now() >= dn["ends"]: r["dnow"] = None; touch(r)
        return
    if not r.get("ded_on", True) or not (r.get("ded") or r.get("pl") or r.get("dhold") or r.get("dfwd")): return
    if g and (now() - g.get("t_end", 0) < 12000 or g.get("ends")): return   # let the podium have its moment; no song if the next game is about to start
    if r.get("rest") and rest_left(r) < 15000: return   # the break is nearly over: too late for a new song
    if r.get("dhold"):   # the song a game paused comes back first, from where it stopped
        e = r.pop("dhold"); pos, dur = e.pop("pos", 0), e.pop("dur", 0)
        if pos:
            e.update(t0=now() + 2500, real=True); e["p0"] = e["t0"] - pos; e["ends"] = e["p0"] + dur; r["dnow"] = e; touch(r)
            dlog(r, f'resumed "{e["a"]}" at {pos // 1000}s'); return
    elif r.get("dfwd"): e = r["dfwd"].pop(0)   # swiped back: that song, then the one it interrupted
    elif r.get("ded"): e = r["ded"].pop(0)   # players' dedications always come before the admin's playlist
    else:
        e = pl_next(r)
        if not e: return
    e.setdefault("kind", "clip"); e.setdefault("src", e.get("audio"))
    if e["kind"] == "clip": touch(r); return   # an old 30-second clip left in a saved queue: skip it, whole songs only
    if e.get("to") and not e.get("pl") and not e.get("tries") and not e.get("again"): e["mo"] = 1   # "For Mummy, with love from..." fills the TV first; the song waits for it
    h = r.setdefault("dhist", [])   # what has played, this one last
    if h and h[-1]["k"] == e["k"]: h.pop()
    h.append(ded_bare(e)); del h[:-20]
    e["t0"] = now() + (DED_MO if e.get("mo") else 2500); e["ends"] = e["t0"] + (31000 if e["kind"] == "clip" else DED_CAP); r["dnow"] = e; touch(r); dlog(r, f'now playing "{e["a"]}"')
PL_ALL, PL_MINE = "🔀 Mix of everything", "▶️ Added by players"
def pl_songs():
    """Songs a playlist can use: only ones that play in full without a YouTube search (saved videos and own mp3s)."""
    out = [dict(k=x["k"], a=x["a"], film=x["film"] or x["artist"], pack=x["pack"], file=x.get("file")) for x in ded_songs() if ded_full(x)]
    return out + yt_mine()
def pl_options():
    c = {}
    for x in pl_songs(): c[x["pack"]] = c.get(x["pack"], 0) + 1
    return [[PL_ALL, sum(c.values())]] + [[k, n] for k, n in c.items()] if c else []
PLMAP = {"t": 0, "by": {}}
def pl_upcoming(r, n=12):
    """The playlist's next few songs, for the TV's "Up next" list (after players' dedications)."""
    pl = r.get("pl")
    if not pl or not pl["keys"]: return []
    if time.time() - PLMAP["t"] > 30: PLMAP.update(t=time.time(), by={x["k"]: x for x in pl_songs()})
    out, by, L = [], PLMAP["by"], len(pl["keys"])
    for j in range(min(L, n * 2)):
        x = by.get(pl["keys"][(pl["i"] + j) % L])
        if x and (not r.get("dnow") or r["dnow"]["k"] != x["k"]) and all(o["k"] != x["k"] for o in out): out.append(dict(k=x["k"], a=x["a"], film=x["film"]))
        if len(out) >= n: break
    return out
def pl_next(r):
    """The playlist's next song, going round again at the end."""
    pl = r["pl"]; by = {x["k"]: x for x in pl_songs()}
    for _ in range(len(pl["keys"])):
        k = pl["keys"][pl["i"] % len(pl["keys"])]; pl["i"] += 1; x = by.get(k)
        if not x: continue
        src = ("file", "/dsong/" + urllib.parse.quote(x["file"])) if x.get("file") else ("yt", k[1:]) if k.startswith("y") else ("yt", YT.get(k))
        if not src[1] or src[1] in YTBAD: continue
        return dict(k=k, a=x["a"], film=x["film"], to="", pid=None, kind=src[0], src=src[1], pl=1)
    return None
def songs_api(b):
    """The owner's song table (admin home page): every dedication song, with where it plays from; add, change, hide, move, remove, and OK guests' songs."""
    global YTKEEP
    do, txt = b.get("do"), lambda k, n=70: re.sub(r"\s+", " ", str(b.get(k) or "")).strip()[:n]
    if do == "look": x = yt_look(yt_vid(b.get("url"))); return dict(a=x["a"], film=x["film"])
    vid = yt_vid(b["url"]) if do in ("add", "edit") and b.get("url") else None
    got = yt_look(vid) if vid else None   # asks YouTube: never while holding the lock
    with CV:
        lib = {x["k"]: x for x in ded_all()}; mine = {x["k"]: x for x in YTKEEP}
        def packs(): return list(dict.fromkeys([PL_MINE] + [x["pb"] for x in ded_all()] + [x["pack"] for x in YTKEEP if x.get("pack")]))
        def base(n): return next((p for p in packs() if pk_name(p) == n), n)   # a new name makes a new category
        def put(x):
            for k, v in (("a", txt("a")), ("film", txt("film"))):
                if k in b and (v or k == "film"): x[k] = v
            if txt("pack", 40): x["pack"] = base(txt("pack", 40))
            return x
        def use(v):
            YTBAD.discard(v); YTFAIL.pop(v, None)   # the owner chose it: give it a fresh chance
        if do == "add":
            if not vid: raise Oops("Paste the song's YouTube link.")
            if got["k"] in mine: raise Oops(f'That video is in the list already: "{mine[got["k"]]["a"]}".')
            use(vid); x = put(dict(k=got["k"], a=got["a"], film=got["film"], own=1)); YTKEEP = [x] + YTKEEP; YTV[x["k"]] = x
        elif do == "edit":
            k = b.get("k")
            if k in mine:
                x = put(dict(mine[k]))
                if vid and got["k"] != k:
                    if got["k"] in mine: raise Oops(f'That video is in the list already: "{mine[got["k"]]["a"]}".')
                    use(vid); x["k"] = got["k"]
                YTKEEP = [x if y["k"] == k else y for y in YTKEEP]; YTV.pop(k, None); YTV[x["k"]] = x
            elif k in lib:
                e = put(dict(SED["songs"].get(k, {}))); SED["songs"][k] = e
                if vid and not lib[k].get("file"): use(vid); e["v"] = vid; YT[k] = vid; YTALT[k] = [v for v in YTALT.get(k, []) if v != vid]
            else: raise Oops("That song is gone.")
        elif do == "set":
            ks = {k for k in b.get("ks") if isinstance(k, str)} if isinstance(b.get("ks"), list) else set(); w = b.get("w")
            if w not in ("hide", "show", "del", "back", "ok", "pack"): raise Oops("Unknown change")
            p = base(txt("pack", 40)) if w == "pack" else ""
            if w == "pack" and not p: raise Oops("Type a category name.")
            def ch(x):
                if w == "hide": x["hide"] = 1
                elif w == "show": x.pop("hide", None)
                elif w == "del": x["del"] = 1
                elif w == "back": x.pop("del", None)
                elif w == "pack": x["pack"] = p
                if w in ("ok", "show"): x.pop("wait", None)
                return x
            for k in ks & set(lib): SED["songs"][k] = ch(dict(SED["songs"].get(k, {})))
            YTKEEP = [ch(dict(x)) if x["k"] in ks else x for x in YTKEEP if not (w == "del" and x["k"] in ks)]   # a removed guest song is really gone; one from the library can come back
            for k in ks & set(mine): YTV.pop(k, None)
            YTV.update({x["k"]: x for x in YTKEEP if x["k"] in ks})
        elif do == "pack":
            p, n = b.get("p"), txt("name", 40)
            if p not in packs(): raise Oops("That category is gone.")
            e = SED["packs"].setdefault(p, {})
            if n and n != pk_name(p):
                if n in map(pk_name, packs()): raise Oops("There is a category with that name already.")
                e["name"] = n
            if "hide" in b: e["hide"] = bool(b["hide"])
        elif do == "guests": SED["ok"] = bool(b.get("ok"))
        elif do: raise Oops("Unknown change")
        if do:
            SED["songs"] = {k: v for k, v in SED["songs"].items() if v}
            try: _sed_f.write_text(json.dumps(SED, ensure_ascii=False), "utf8")
            except OSError: raise Oops("Couldn't save. Is the disk full?")
            ytk_save(); yt_save(); songs_new()
        def row(x, v, by): return dict(k=x["k"], a=x["a"], film=x.get("film") or x.get("artist", ""), pack=pk_name(x.get("pb") or x.get("pack") or PL_MINE), v=v, by=by, bad=v in YTBAD, **{f: 1 for f in ("hide", "del", "wait") if x.get(f)})
        return dict(songs=[row(x, x["k"][1:], "own" if x.get("own") else "guest") for x in YTKEEP] + [row(x, "" if x.get("file") else YT.get(x["k"], ""), "file" if x.get("file") else "list") for x in ded_all()],
                    packs=[[p, pk_name(p), pk_hid(p)] for p in packs()], ok=SED["ok"], key=bool(gkey()))
YTFAIL = {}   # video -> times a TV opened by name could not play it; twice means its owner really blocks it
def ded_retry(r, dn, by_ip=False):
    """Its video would not play (blocked outside YouTube, or gone): try another upload of the same song, straight away, at the front of the queue.
    A video is only remembered as blocked after failing twice on a TV opened by name: a TV opened by a bare number address
    is refused by many labels whatever the video, and one odd failure should not drop a good song."""
    if dn.get("pl"): dlog(r, f'playlist: skipped "{dn["a"]}", it would not play'); return   # a playlist just moves on to its next song
    k, src = dn["k"], dn["src"]; tries = dn.get("tries", 0) + 1; seen = dn.get("seen", []) + [src]
    def again(v):
        e = {x: w for x, w in dn.items() if x not in ("t0", "ends", "real", "p0", "fail", "mo", "tvs")}; e.update(src=v, tries=tries, seen=seen)
        r.setdefault("ded", []).insert(0, e); touch(r); dlog(r, f'trying another upload of "{e["a"]}" ({v})')
    if not by_ip:
        YTFAIL[src] = YTFAIL.get(src, 0) + 1
        if YTFAIL[src] >= 2 and src not in YTBAD:
            YTBAD.add(src)
            if YT.get(k) == src: yt_next(k)
            else: yt_save()
    if k.startswith("y") or tries > 8: dlog(r, f'gave up on "{dn["a"]}"'); return
    nxt = next((v for v in [YT.get(k)] + YTALT.get(k, []) if v and v not in seen and v not in YTBAD), None)
    if nxt: return again(nxt)
    if by_ip: dlog(r, f'gave up on "{dn["a"]}": this TV is opened by a number address, which many labels block. Open the TV by the computer\'s name.'); return
    it = next((x for x in ded_songs() if x["k"] == k), None)
    if not it: return
    def look():   # every saved upload failed: one fresh search (outside the lock: it takes a moment)
        old = YT.get(k); v = yt_find(it, fresh=True)
        if old and not YT.get(k): YT[k] = old   # the search found nothing (or the daily limit is used up): keep the song as it was
        with CV:
            if v and v not in seen and ROOMS.get(r["code"]) is r: again(v)
            else: dlog(r, f'gave up on "{dn["a"]}" for now: no other upload played')
    threading.Thread(target=look, daemon=True).start()
def ded_short(r, dn):
    """The video ended within a minute or so: a clip, not the song. Never use it again, and play a full version straight away if there is one."""
    k, src = dn["k"], dn["src"]; YTBAD.add(src); v = yt_next(k) if YT.get(k) == src else YT.get(k); yt_save()
    dlog(r, f'"{dn["a"]}" was only a short clip ({src}): ' + (f"using {v} from now on" if v else "no other video for it"))
    if v and v not in YTBAD: r.setdefault("ded", []).insert(0, {**{x: w for x, w in dn.items() if x not in ("t0", "ends", "real", "p0", "fail", "mo", "tvs")}, "src": v, "tries": dn.get("tries", 0) + 1})
def ded_report(b):
    """The TV says how long the song really is, or that it has ended (or could not play)."""
    with CV:
        r = ROOMS.get(str(b.get("room", "")).upper()); dn = r and r.get("dnow")
        if not dn or dn["k"] != b.get("k") or dn["t0"] != b.get("t0"): return {}
        tv = str(b.get("tv") or "")[:12]; tvs = dn.setdefault("tvs", [])   # the TVs playing this song
        if b.get("done"):
            err = str(b.get("err") or "")
            dlog(r, f'TV ({b.get("_from", "?")}) says "{dn["a"]}" ' + (f'could not play (YouTube error {err})' if err else "ended"))
            if b.get("move") in (1, -1): ded_move(r, b["move"]); return {}
            if not err:
                r["dnow"] = None; touch(r)
                if b.get("short") and dn.get("kind") == "yt" and not dn["k"].startswith("y") and SED["songs"].get(dn["k"], {}).get("v") != dn["src"]: ded_short(r, dn)   # not a video the owner or a guest chose
            elif dn.get("real"):   # it was playing: only stop it when no other TV has it
                if tv in tvs: tvs.remove(tv)
                if tv and not tvs: dlog(r, "no other TV is playing it: next song"); r["dnow"] = None; touch(r)
                else: dlog(r, "another TV is playing it, so it carries on")
            elif not dn.get("fail"):   # wait a moment: another TV (opened by name) may still play it
                dn["fail"] = dict(at=now() + 5000, err=err, ip=bool(b.get("ip")))
        elif isinstance(b.get("dur"), (int, float)) and 20 < b["dur"] < 900:
            if tv and tv not in tvs and len(tvs) < 20: tvs.append(tv)
            at = b.get("at") if isinstance(b.get("at"), (int, float)) else 0
            at = min(max(0, at), b["dur"])   # how far into the song the TV was when it really started playing
            if dn.get("real"):
                p0 = now() - int(at * 1000)
                if tvs == [tv] and abs(p0 - dn["p0"]) > 1500: dn["p0"] = p0; dn["ends"] = p0 + int(b["dur"] * 1000) + 1500; touch(r)   # the only TV had to wait for the internet: don't cut the song's end off
                return {}
            dlog(r, f'TV ({b.get("_from", "?")}) is playing "{dn["a"]}" ({int(b["dur"])} s)'); dn["real"] = True; dn["p0"] = now() - int(at * 1000); dn["ends"] = dn["p0"] + int(b["dur"] * 1000) + 1500; touch(r)
    return {}
def ded_view(r, role):
    def pub(d):
        o = {k: d[k] for k in ("k", "a", "film", "to", "pid")}
        if d.get("pl"): o["pl"] = 1
        if d.get("mo"): o["mo"] = 1
        if "t0" in d: o.update(t0=d["t0"], p0=d.get("p0", d["t0"]), ends=d["ends"], real=d.get("real", d.get("kind", "clip") == "clip"))
        if role == "tv": o.update(kind=d.get("kind", "clip"), src=d.get("src", d.get("audio")))
        return o
    o = dict(kv=YTKV[0], hold=pub(r["dhold"]) if r.get("dhold") else None, plist=(r.get("pl") or {}).get("name"), on=r.get("ded_on", True), now=pub(r["dnow"]) if r.get("dnow") else None, q=[pub(d) for d in r.get("ded", [])], max=DED_MAX)
    if role == "admin":
        try: L = [x for x in ded_songs() if not x["k"] in YT or YT[x["k"]] or x.get("file")]; o["ready"] = [sum(map(ded_full, L)), len(L)]
        except Exception: pass
    if role == "tv":
        try: o["pnext"] = pl_upcoming(r)
        except Exception: o["pnext"] = []
    if role == "admin":
        try: o["plo"] = pl_options()
        except Exception: o["plo"] = []
    if role == "admin": o["full"] = "own" if not gkey() else YTS["why"] if time.time() - YTS["off"] < max(YTS["wait"], 600) else "yt"
    return o
def warm_yt():
    """Find every dedication song's YouTube video ahead of time, one every few seconds.
    A free key allows about 100 searches a day: when it runs out, wait and carry on after the reset."""
    time.sleep(15)
    while True:
        try: todo = [x for x in ded_songs() if not x.get("file") and x["k"] not in YT]
        except Exception: todo = []
        if not todo: time.sleep(3600); continue
        if not gkey() or time.time() - YTS["off"] < YTS["wait"]:
            time.sleep(3600 if YTS["why"] == "quota" else 300); continue
        if usage.today("yt") >= 20: time.sleep(1800); continue   # most songs are found already: keep the day's searches for players' own YouTube searches
        yt_find(todo[0]); time.sleep(3 if todo[0]["k"] in YT else 120)

def load_songs(r, g, cand, pool=()):
    def one(it):
        if it.get("file"): return {**it, "audio": "local"}
        u = find_preview(it); return {**it, "audio": u} if u else None
    with ThreadPoolExecutor(4) as ex: got = [x for x in ex.map(one, cand) if x][:g["want"]]
    song_choices(got, list(pool) or cand); save_songs()
    with CV:
        if r.get("game") is not g: return
        if got: g.update(items=got, n=len(got), phase="intro"); set_intro_timer(r, g)
        else: g.update(phase="error", error="Couldn't load any songs. Check the internet connection, or add mp3 files to the songs folder.")
        touch(r)


# ---------------------------------------------------------------- voice + Gujarati script (Google)
"""Questions read aloud with Google Text-to-Speech, and Gujarati/Hindi typed in English letters shown in its own script.
   Everything is fetched once by the admin's "Prepare" button and kept in data/voice/, so the game never waits on the internet."""
VOICE = DATA / "voice"; VOICE.mkdir(exist_ok=True)
_set_f, _vc_f = DATA / "settings.json", VOICE / "index.json"
SET = dict(google_key="", tts=True, native=True, voice_gu="", voice_hi="", voice_en="", rate=0.9, wifi_ssid="", wifi_pass="", claude_key="", ai_spend={}, mail_addr="", mail_key="")
try: SET.update({k: v for k, v in json.loads(_set_f.read_text("utf8")).items() if k in SET})
except Exception: pass
ENV_KEY = os.environ.get("GOOGLE_API_KEY", "")
usage.start(DATA, SET["ai_spend"])   # ai_spend: Claude's cost before usage.json existed, no longer written to
def gkey(): return ENV_KEY or SET["google_key"]
def save_settings(): _set_f.write_text(json.dumps(SET, ensure_ascii=False, indent=1), "utf8")
try: VC = json.loads(_vc_f.read_text("utf8"))
except Exception: VC = {}
for _k in ("tr", "det", "ms", "num"): VC.setdefault(_k, {})
VC["tr"].setdefault("gu", {}); VC["tr"].setdefault("hi", {})
VLOCK = threading.RLock()
def save_vc():
    with VLOCK: data = json.dumps(VC, ensure_ascii=False)
    tmp = _vc_f.with_suffix(".tmp"); tmp.write_text(data, "utf8"); tmp.replace(_vc_f)

READ_GAMES = {"puran", "whoami", "world", "kbc", "kahevat", "situation", "dialogue", "muhavara", "proverb", "likely", "bluff", "quip", "emoji", "antakshari"}
EMOJI_SAY = "Which film is this? Decode the emojis!"
LANG = dict(gu=("gu-IN", "gu-t-i0-und"), hi=("hi-IN", "hi-t-i0-und"), en=("en-IN", None))
GU_RE, HI_RE = re.compile(r"[\u0A80-\u0AFF]"), re.compile(r"[\u0900-\u097F]")
EN_WORDS = set("""a an the is are was were be been of to in on at by for with from into about and or but not no if so as than then that this these those
it its he she they them their his her him we our us you your my me who what which when where why how many much most more every all any some one
someone anyone everyone nobody something own gets got has had do does did can could will would should likely called named after before
there here first last best worst never always without within through over under again still even only very just also too out down off back
new old big small good bad until while during because whole people""".split())

def lang_hint(gid, pack):
    if gid in ("kbc", "puran", "whoami", "world", "likely", "quip", "bluff"): return "en"
    p = (pack or "").lower()
    if re.search(r"gujarat|kahevat|garba", p): return "gu"
    if re.search(r"english|hollywood|christmas", p): return "en"
    if re.search(r"hindi|bollywood|filmy|muhavar", p): return "hi"
    return {"kahevat": "gu", "situation": "gu", "dialogue": "hi", "muhavara": "hi"}.get(gid, "en")

def lang_of(text, hint):
    if GU_RE.search(text): return "gu"
    if HI_RE.search(text): return "hi"
    if hint == "en": return "en"
    w = re.findall(r"[a-z]+", text.lower())
    if w and sum(x in EN_WORDS for x in w) >= max(2, len(w) / 5): return "en"
    d = VC["det"].get(text)
    if d and d[0] == "en" and d[1] >= .9: return "en"
    return hint

def native_of(text, lang):
    """The text in its own script, when it was typed in English letters (else "")."""
    if lang not in ("gu", "hi") or GU_RE.search(text) or HI_RE.search(text): return ""
    return VC["tr"][lang].get(text, "")

def speak_text(text, lang):
    t = text
    if GU_RE.search(t) or HI_RE.search(t): t = re.sub(r"\([^)]*[A-Za-z][^)]*\)", "", t)   # "ચોરની દાઢીમાં... (Chor ni dadhi ma)": say the Gujarati part
    elif lang in ("gu", "hi"): t = native_of(text, lang) or t
    t = re.sub(r"_{2,}", " ... ", t).replace("|", " ")
    return " ".join(t.split())

def voice_name(lang): return SET.get("voice_" + lang) or ""
def clip_key(say, lang): return hashlib.sha1(f'{lang}|{voice_name(lang)}|{SET["rate"]}|{say}'.encode()).hexdigest()

def mp3_ms(b):
    """How long an MP3 plays, from its first frame's bitrate (Google sends constant bitrate)."""
    i = 10 + ((b[6] & 127) << 21 | (b[7] & 127) << 14 | (b[8] & 127) << 7 | (b[9] & 127)) if b[:3] == b"ID3" else 0
    while i < len(b) - 4 and not (b[i] == 0xFF and b[i + 1] & 0xE0 == 0xE0): i += 1
    if i >= len(b) - 4: return max(800, len(b) * 8 // 32)
    tab = [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320] if (b[i + 1] >> 3) & 3 == 3 else [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160]
    kbps = tab[b[i + 2] >> 4] if 0 < b[i + 2] >> 4 < 15 else 32
    return int((len(b) - i) * 8 / kbps)

class GErr(Exception): pass
def gcall(url, body=None):
    q = urllib.request.Request(url + ("&" if "?" in url else "?") + "key=" + urllib.parse.quote(gkey()), json.dumps(body).encode() if body is not None else None,
                               {"Content-Type": "application/json; charset=utf-8"})
    try: return json.load(urllib.request.urlopen(q, timeout=20))
    except urllib.error.HTTPError as e:
        try: msg = json.load(e)["error"]["message"]
        except Exception: msg = f"HTTP {e.code}"
        raise GErr(f"{e.code}: {msg}")
    except (OSError, ValueError) as e: raise GErr(f"No connection to Google ({e.__class__.__name__}).")

def synth(say, lang):
    """Make (or reuse) the MP3 for this text. Returns the clip id."""
    k = clip_key(say, lang); f = VOICE / (k + ".mp3")
    if f.exists() and k in VC["ms"]: return k
    v = dict(languageCode=LANG[lang][0]); name = voice_name(lang)
    if name: v["name"] = name
    try: r = gcall("https://texttospeech.googleapis.com/v1/text:synthesize", dict(input=dict(text=say), voice=v, audioConfig=dict(audioEncoding="MP3", speakingRate=SET["rate"])))
    except GErr: usage.hit(usage.voice_kind(name), ok=False); raise
    usage.hit(usage.voice_kind(name), len(say))
    import base64; b = base64.b64decode(r["audioContent"]); f.write_bytes(b)
    with VLOCK: VC["ms"][k] = mp3_ms(b)
    return k

def transliterate(text, lang):
    u = "https://inputtools.google.com/request?" + urllib.parse.urlencode(dict(text=text, itc=LANG[lang][1], num=1, cp=0, cs=1, ie="utf-8", oe="utf-8"))
    try: r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=10))
    except Exception: usage.hit("script", ok=False); raise
    usage.hit("script")
    if r[0] != "SUCCESS": raise GErr("Transliteration failed")
    return " ".join(seg[1][0] for seg in r[1] if seg[1])

def item_texts(gid, it):
    """What gets read aloud for a question: the question, then the options."""
    if gid not in READ_GAMES: return []
    if gid == "emoji": return [EMOJI_SAY, it["a"], *it.get("wrong", [])]   # the emojis are for the eyes; then the film names
    if gid == "antakshari": return [f'{it["q"]} પરથી ગીત ગાઓ!']   # "sing a song starting with A"
    k = it.get("kind") or G[gid]["kind"]
    if k not in ("choice", "type", "likely", "write", "buzz"): return []   # buzz: typed games in buzzer mode
    out = [it["q"]] if it.get("q") and it["q"] != "Name that song" else []
    if k == "choice": out += [it["a"], *it.get("wrong", [])]
    return out

def num_say(n):
    g = str(n).translate(str.maketrans("0123456789", "૦૧૨૩૪૫૬૭૮૯"))
    return f"{' '.join(g)}, {g}" if n > 9 else f"એકલો નંબર {g}"

JOB = dict(running=False, done=0, total=0, errors=0, msg="", last="", step="")
def prepare(tasks, numbers=False, full=False):
    """tasks: [(text, gid, pack)]. Detect language, write native script, make the voice clips."""
    if not gkey(): JOB.update(msg="Add the Google API key first."); return
    errs = []
    def bump(e=None):
        with VLOCK:
            JOB["done"] += 1
            if e: JOB["errors"] += 1; errs.append(str(e))
    try:
        tasks = list(dict.fromkeys((t.strip(), gid, pack) for t, gid, pack in tasks if t and t.strip()))
        # 1. language detection (Cloud Translation, optional): only to spot English sentences without common words
        unk = [t for t, gid, pack in tasks if not GU_RE.search(t) and not HI_RE.search(t) and lang_hint(gid, pack) != "en" and t not in VC["det"]]
        unk = list(dict.fromkeys(unk)); det_ok = True
        JOB.update(step="Detecting languages", done=0, total=max(1, len(unk)))
        for i in range(0, len(unk), 100):
            try:
                r = gcall("https://translation.googleapis.com/language/translate/v2/detect", dict(q=unk[i:i + 100])); usage.hit("detect", sum(map(len, unk[i:i + 100])))
                with VLOCK:
                    for t, d in zip(unk[i:i + 100], r["data"]["detections"]): VC["det"][t] = [d[0]["language"].split("-")[0], d[0].get("confidence", 0)]
                JOB["done"] = min(len(unk), i + 100)
            except GErr as e:
                usage.hit("detect", ok=False); det_ok = False; JOB["last"] = f"Language detection skipped ({e}). Built-in detection is used instead."; break
        # 2. native script for Gujarati/Hindi typed in English letters
        need = list(dict.fromkeys((t, lang_of(t, lang_hint(gid, pack))) for t, gid, pack in tasks))
        tr = [(t, l) for t, l in need if l in ("gu", "hi") and not native_of(t, l) and not GU_RE.search(t) and not HI_RE.search(t)]
        JOB.update(step="Writing Gujarati and Hindi script", done=0, total=max(1, len(tr)))
        def one_tr(x):
            t, l = x
            try: n = transliterate(t, l); VC["tr"][l][t] = n; bump()
            except Exception as e: bump(e)
        with ThreadPoolExecutor(6) as ex: list(ex.map(one_tr, tr))
        save_vc()
        # 3. voice clips
        says = list(dict.fromkeys((speak_text(t, l), l) for t, l in need))
        if numbers:
            for n in range(1, 91): says.append((num_say(n), "gu"))
        todo = [(sy, l) for sy, l in says if sy and not ((VOICE / (clip_key(sy, l) + ".mp3")).exists() and clip_key(sy, l) in VC["ms"])]
        JOB.update(step="Recording voices", done=0, total=max(1, len(todo)))
        stop = []
        def one_tts(x):
            if stop: return bump()
            try: synth(*x); bump()
            except GErr as e:
                if str(e).startswith(("400", "401", "403")): stop.append(e)
                bump(e)
        with ThreadPoolExecutor(4) as ex: list(ex.map(one_tts, todo))
        if numbers:
            with VLOCK: VC["num"] = {str(n): clip_key(num_say(n), "gu") for n in range(1, 91)}
        save_vc()
        if full and not stop:  # forget clips no question uses any more (old voice, edited text)
            keep = {clip_key(sy, l) for sy, l in says}
            for f in VOICE.glob("*.mp3"):
                if f.stem not in keep: f.unlink(missing_ok=True)
            with VLOCK: VC["ms"] = {k: v for k, v in VC["ms"].items() if k in keep}
            save_vc()
        n_clips = len(list(VOICE.glob("*.mp3")))
        if stop: JOB["msg"] = f"Google refused: {stop[0]}"
        else: JOB["msg"] = f"Done: {n_clips} voice clips ready" + (f", {JOB['errors']} failed ({errs[0]})" if errs else "") + ("" if det_ok else ". (Translation API not enabled, so built-in language detection was used.)")
    except Exception as e: JOB["msg"] = f"Stopped: {e!r}"; print("prepare:", repr(e))
    finally: JOB.update(running=False, step="")

def all_tasks():
    out = []
    for d in GAMES:
        if not d["file"] or d["id"] not in READ_GAMES: continue
        for pack, items in load_packs(d).items():
            for it in items: out += [(t, d["id"], pack) for t in item_texts(d["id"], it)]
    out += [(t, "antakshari", "") for c in ANTAKSHARI for t in item_texts("antakshari", dict(q=c))]
    return out

def start_job(tasks, numbers=False, full=False):
    with VLOCK:
        if JOB["running"]: return False
        JOB.update(running=True, done=0, total=1, errors=0, msg="", last="")
    threading.Thread(target=prepare, args=(tasks, numbers, full), daemon=True).start(); return True

def round_voice(g, voice=True):
    """At the start of a question: the clips to read and the native script to show, from what is already prepared."""
    it, gid = item(g), g["id"]; texts = item_texts(gid, it); pack = it.get("pack", "")
    k = kind(g); nat = {}
    for t in texts:
        n = native_of(t, lang_of(t, lang_hint(gid, pack)))
        if n: nat[t] = n
    say = []
    if voice and SET["tts"] and gkey() and texts:
        lead = texts[0] if gid == "emoji" else it.get("q")
        seq = [lead, *it["opts"]] if k == "choice" else texts[:1]
        need = 1 if gid == "emoji" else len(seq)   # emoji: the prompt is enough if some film names are not recorded yet
        for j, t in enumerate(seq):
            l = lang_of(t, lang_hint(gid, pack)); ck = clip_key(speak_text(t, l), l)
            if ck in VC["ms"] and (VOICE / (ck + ".mp3")).exists(): say.append(dict(u=f"/voice/{ck}.mp3", ms=VC["ms"][ck]))
            else: say = say[:need] if j >= need else []; break
    return say, nat

# ---------------------------------------------------------------- rooms
CV = threading.Condition(threading.RLock())
ROOMS, LIVE, DIRTY = {}, {}, [False]
LIVE_N = [0]
_rooms_f, _pin_f = DATA / "rooms.json", DATA / "admin_pin.txt"
_pinj = DATA / "admin_pin.json"   # a PIN changed on the admin page; it wins until the ADMIN_PIN setting itself is changed (the way back in)
def _pin_env(): return hashlib.sha256(os.environ.get("ADMIN_PIN", "").encode()).hexdigest()[:16]
def _pin_load():
    try:
        j = json.loads(_pinj.read_text("utf8"))
        if j.get("env") == _pin_env() and j.get("pin"): return j["pin"], "admin"
    except Exception: pass
    if os.environ.get("ADMIN_PIN"): return os.environ["ADMIN_PIN"], "env"
    return (_pin_f.read_text().strip() if _pin_f.exists() else ""), "file"
PIN, PIN_FROM = _pin_load(); PIN_ENV = PIN_FROM != "file"
if not PIN: PIN = f"{secrets.randbelow(10**6):06d}"; _pin_f.write_text(PIN)
def set_pin(new):
    """The admin chose a new PIN (6 to 12 digits)."""
    global PIN
    new = str(new or "").strip()
    if not re.fullmatch(r"\d{6,12}", new): raise Oops("The PIN must be 6 to 12 digits.")
    tmp = _pinj.with_suffix(".tmp"); tmp.write_text(json.dumps({"pin": new, "env": _pin_env()}), "utf8"); os.replace(tmp, _pinj)
    if not os.environ.get("ADMIN_PIN"): _pin_f.write_text(new)
    PIN = new

def touch(r): r["v"] = max(now(), r["v"] + 1); DIRTY[0] = True; CV.notify_all()
def online(p): return now() - p["seen"] < 45000
def active(r): return [p for p in r["players"].values() if online(p)]
# ---------------------------------------------------------------- rooms look after themselves
"""A phone that is off or away for 5 minutes leaves the room by itself. The player is only put aside (r["away"]): the same phone
   coming back is in again with its name, star and points. With nobody left the game stops and the TV goes back to its lobby."""
AWAY = int(float(os.environ.get("AWAY_SECS") or 300) * 1000); BOOT = now()   # after a restart every phone gets the full time again
QUIET = {}   # room -> (game, since when nobody is in the room)
NIGHT, FINALE = 6 * 3600000, 90000   # a longer pause than NIGHT is another evening (the totals start again); how long the automatic grand finale stays on the TV
def total(x): return x.get("tot", 0) + x["score"]   # the whole evening's points: what earlier games gave plus the score shown now
try: ACTN = len(re.findall(r"(?m)^    [a-z]\w*\(c\) \{", (PUBLIC / "winner.js").read_text("utf8"))) or 1
except OSError: ACTN = 1
def next_act(r):
    """The number of the victory act (ACTS in winner.js) that the TV and the phones show together: in random order, none twice before all were seen."""
    if not r.get("acts"): r["acts"] = random.sample(range(ACTN), ACTN)
    return r["acts"].pop()
ACT = 6400   # how long an act is: LEN in winner.js
def podium_secs(n): return 5.2 if n > 2 else 3.6 if n > 1 else 2.4   # until the winner is up: POD in tv.html
def start_finale(r, ms=None):
    """The evening's total, for everybody who scored, also with the phone already in a pocket. ms: goes back to the lobby after that."""
    for p in list(r.get("away", {}).values()):
        if total(p) > 0 and now() - p["seen"] < NIGHT: comeback(r, p)
    up = now() + int(1000 * podium_secs(len(r["players"]))); r["fact"] = dict(act=next_act(r), t_up=up, t_act=up + 4000)
    r.update(finale=True, lined=False, fin0=now(), fin=now() + ms if ms else None); touch(r)
def folk(r): return [*r["players"].values(), *r.get("away", {}).values()]
def comeback(r, p):
    """The phone of somebody who was away is back. If the star was taken meanwhile, another free one."""
    r["away"].pop(p["id"], None); used = {x["av"] for x in r["players"].values()}
    if p["av"] in used:
        free = [a["id"] for a in load_avatars() if a["id"] not in used]
        if free: p.update(av=random.choice(free), newstar=now())
    if p["team"] not in [t["id"] for t in r["teams"]]: p["team"] = None
    r["players"][p["id"]] = p; touch(r); return p
def by_token(r, tok):
    if not tok: return None
    p = next((p for p in r["players"].values() if p["token"] == tok), None)
    if p: return p
    p = next((p for p in r.get("away", {}).values() if p["token"] == tok), None); return p and comeback(r, p)
def tidy(r):
    """Called all the time: who has been away too long leaves, and a game nobody plays any more stops."""
    n, g, c = now(), r["game"], r["code"]; idle = lambda p: n - max(p["seen"], BOOT); ps = list(r["players"].values())
    slow = AWAY * 6 if r["finale"] or g and g.get("paused") else AWAY if g and g["phase"] == "end" else 0   # the winners stay on the TV together, and a host's pause is respected
    if not slow or all(idle(p) > slow for p in ps):
        for p in ps:
            if idle(p) > max(AWAY, slow):
                A = r.setdefault("away", {}); A[p["id"]] = r["players"].pop(p["id"]); touch(r)
                for k in [k for k, x in A.items() if n - x["seen"] > 7 * 86400000] + list(A)[:-200]: A.pop(k, None)
    if r["players"] or not (g or r.get("rest") or r["finale"]): QUIET.pop(c, None); return
    if ps: t0 = 0   # the last ones have just been put aside: they were gone long enough
    else:   # everybody logged out, or a host is trying a game with no phones
        k = (g or {}).get("uid"); t0 = QUIET.setdefault(c, (k, n))
        if t0[0] != k: t0 = QUIET[c] = (k, n)
        t0 = t0[1]
    if n - t0 <= max(AWAY, slow): return
    QUIET.pop(c, None)
    if g and g["phase"] not in ("end", "error"):   # what wasn't played yet goes back to the front of the line-up
        whole = g["kind"] in ("tambola", "snakes"); left = g["n"] if whole or g["i"] < 0 else g["n"] - g["i"]
        if whole or left > 1: r["queue"].insert(0, dict(id=g["id"], pack=g["pack"] if packs_of(packs_cached(G[g["id"]]), g["pack"]) else None, n=g.get("want") if g["phase"] == "loading" else left))
    r.update(game=None, rest=None, finale=False); print("nobody left in", c + ": back to the lobby", flush=True); touch(r)

HOSTED = ("antakshari", "puran", "whoami")   # a host adds or starts these: the buzzer needs a judge, the other two are never offered on their own
def can_start(r):
    """What a player may start from the phone now: the next lined-up game, or any game while nothing is lined up. skip: that game starts by itself after a wait, which a player may cut short. None: a game is on, or only the host may."""
    g = r["game"]
    if not r.get("pstart", True) or g and g["phase"] not in ("end", "error"): return None
    more = dict(again=len(r["played"])) if not r["queue"] and r.get("played") and (r["finale"] or not g and r.get("ng", 0) > 1) else {}   # everything once more, from 0 points
    if r["finale"]: return more or None
    judge = lambda d: d["id"] == "antakshari" or r["buzz"] and d["kind"] == "type"   # somebody has to say who was right
    q = next((x for x in r["queue"] if x["id"] in G), None)
    if r.get("rest") or q and g and g.get("ends") and (r["auto"] or r.get("brk")):   # a break the host has paused stays paused
        return dict(next=q["id"], pack=q.get("pack"), skip=1) if q and (r.get("rest") or {}).get("left") is None else None
    if q: return dict(next=q["id"], pack=q.get("pack"), **({"host": 1} if judge(G[q["id"]]) else {}))
    return dict(games=[d["id"] for d in GAMES if cust_game(r, d["id"]) == d["id"] and d["id"] not in HOSTED and not judge(d)], **more)
def player_start(r, p, b):
    c = can_start(r); g = r["game"]
    if not c: return {"msg": "" if g and g["phase"] not in ("end", "error") else "The host has paused the break." if r.get("rest") and r.get("pstart", True) else "The host starts the games in this room."}
    if g and g["phase"] == "end" and now() < (g.get("t_act") or 0) + ACT: return {"msg": "Let the winners have their moment…"}
    if b.get("again"): return player_again(r, p, c)
    if r["finale"]: return {"msg": "The line-up just changed. Look again."}
    gid = c.get("next") or b.get("game")
    if c.get("host"): return {"msg": "This game needs the host to start it."}
    if gid not in (c.get("games") or [gid]) or gid not in G or c.get("next") and b.get("game") != gid: return {"msg": "The line-up just changed. Look again."}
    need = G[gid].get("min", 1)
    if len(active(r)) < need and not c.get("skip"): return {"msg": f"This game needs {need} players. Ask someone to join!"}
    if c.get("next"): advance(r)
    else:
        L = left_info(r).get(gid)
        if L and (L["left"] if L.get("mix") is None else L["mix"]) < 1: return {"msg": "All its questions have been played here. Pick another game."}
        start_game(r, gid, None, min(G[gid]["n"], max_rounds(r, gid, None)))
    g = r["game"]
    if not g: return {"msg": "That one can't start now. Pick another game."}
    if c.get("skip"): g.update(by=p["id"], how="skip"); touch(r); return {"ok": 1}   # the host's own evening, only sooner
    g.update(self=True, by=p["id"])   # it runs by itself to the end, also with autopilot off: the host may not be there
    if g["phase"] == "intro" and not g["ends"]: set_intro_timer(r, g)
    touch(r); return {"ok": 1}
def player_again(r, p, c):
    """The whole evening once more, asked for by a player: everybody from 0 points, and only questions not played here yet."""
    if not c.get("again"): return {"msg": "The line-up just changed. Look again."}
    if r["finale"] and now() < (r.get("fact") or {}).get("t_act", 0) + ACT: return {"msg": "Let the winners have their moment…"}
    need = (G.get(r["played"][0]["id"]) or {}).get("min", 1)
    if len(active(r)) < need: return {"msg": f"This game needs {need} players. Ask someone to join!"}
    try: play_again(r, dict(all=True))
    except Oops: return {"msg": "Every question has been played here! The host can start again with earlier ones."}
    if (can_start(r) or {}).get("host"): return {"ok": 1}   # lined up; that game needs the host
    advance(r); g = r["game"]
    if g:
        g.update(self=True, by=p["id"], how="again")
        if g["phase"] == "intro" and not g["ends"]: set_intro_timer(r, g)
    touch(r); return {"ok": 1}
def live(r, ev):
    L = LIVE.setdefault(r["code"], []); LIVE_N[0] = ev["n"] = max(LIVE_N[0] + 1, now()); ev["at"] = now()   # numbers only go up, also after an undo took pieces away, or the TV would skip the next one
    if ev["t"] == "clear": L.clear()
    L.append(ev); del L[:-6000]; CV.notify_all()

def new_room(name):
    while True:
        code = "".join(secrets.choice("BCDFGHJKLMNPRSTVWXZ") for _ in range(4))
        if code not in ROOMS: break
    r = ROOMS[code] = dict(code=code, name=name[:40] or "Family Game Night", created=now(), v=now(), players={}, teams=[], game=None, queue=[], used={},
                           auto=True, bgm=True, voice=False, fresh=True, music="xmas", vol=70, look="dark", first_only=False, buzz=False, pace=1.0, custom="", reveal="game", finale=False)
    touch(r); return r

# ---------------------------------------------------------------- customer rooms
"""A customer rents one room. The owner (admin PIN) makes it, sets when it expires and passes on the activation code.
   The customer logs in at /host with email + code and can only do what HOST_DO lists, in that room, until it expires."""
HOST_DO = {"start", "queue", "queuemany", "unqueue", "queueall", "move", "clearq", "qn", "qpack", "reuse", "reuseall", "next", "stop", "replay", "hint", "time", "pause",
           "judge", "points", "kick", "addteam", "delteam", "team", "shuffle", "zero", "dskip", "ddel", "dclear", "set", "resetevent", "again", "rest"}
HOST_SET = {"finale", "xnames", "brk", "pstart"}   # everything else under "set" is the owner's
EXPIRED = "This room has expired. Ask your organiser if you need more time."
ONLINE = bool(os.environ.get("FLY_APP_NAME") or os.environ.get("PUBLIC_URL"))   # on the internet, not just the home Wi-Fi
class Tries:
    """Slows down guessing: at most `most` misses per key (an email, an internet address) in `secs` seconds."""
    def __init__(self, most, secs): self.most, self.secs, self.d, self.lock = most, secs, {}, threading.Lock()
    def full(self, k):
        with self.lock:
            t = time.time()
            if len(self.d) > 5000: self.d = {x: v for x, v in self.d.items() if t - v[-1] < self.secs}
            v = self.d[k] = [x for x in self.d.get(k, []) if t - x < self.secs]
            if not v: del self.d[k]
            return len(v) >= self.most
    def miss(self, k):
        with self.lock: self.d.setdefault(k, []).append(time.time())
LOGIN_FAILS, PIN_FAILS, ROOM_FAILS = Tries(10, 60), Tries(10, 600), Tries(120, 60)
# ---------------------------------------------------------------- who is using the app, blocked connections and allowed places (the owner only)
SEEN = {}   # (address, what, room) -> first and last seen, and which screens. Only in memory, a day at most. Never which star or player: that stays secret from the owner too
_blk_f, _geo_f = DATA / "blocked.json", DATA / "geo_rule.json"
try: BLOCK = {k: v for k, v in json.loads(_blk_f.read_text("utf8")).items() if isinstance(v, dict)}   # address -> when, town
except Exception: BLOCK = {}
GEOR = {"on": False, "allow": []}   # the places the app may be opened from: [country, state] ("" = the whole country)
try: GEOR.update({k: v for k, v in json.loads(_geo_f.read_text("utf8")).items() if k in GEOR and type(v) is type(GEOR[k])})
except Exception: pass
NOENTRY = dict(blocked="Admin has blocked your viewing access.", region="Dhabadhabi isn't available in your area.")
def net_of(ip):
    """What gets blocked: the address itself, or for the long new ones (IPv6) the household's part, as the rest changes by itself."""
    a = geo.address(ip)
    return None if not a else str(a) if a.version == 4 else str(ipaddress.ip_network((a, 64), strict=False))
def place_ok(x): return any(c == x["cc"] and (not s or s.casefold() == x["region"].casefold()) for c, s in GEOR["allow"])
def no_entry(ip):
    """Why this address may not come in ("blocked" or "region"), or None. An address whose place isn't known is let in: a party must not stop because of a gap in the database."""
    if BLOCK and net_of(ip) in BLOCK: return "blocked"
    if GEOR["on"] and GEOR["allow"]:
        x = geo.look(ip)
        if x and not place_ok(x): return "region"
def saw(ip, what, room="", who=""):
    k = (ip, what, room); t = SEEN.get(k); n = now()
    if not t or n - t["seen"] > 600000: t = SEEN[k] = dict(since=n, who={})
    t["seen"] = n; t["who"][str(who)[:16]] = n
    if len(t["who"]) > 60: t["who"].pop(next(iter(t["who"])))
    if len(SEEN) > 1500:   # website visitors (often robots) go first
        for x in sorted(SEEN, key=lambda x: (x[1] in ("tv", "phone", "host"), SEEN[x]["seen"]))[:300]: del SEEN[x]
SESS = {}   # every open screen on its own: (address, what, room, screen, device) -> since, seen. Only in memory; which player a phone belongs to never leaves the server
def device(ua):
    """A short name for the machine behind a User-Agent, or "" when it says nothing useful."""
    ua = str(ua or "")[:400]
    for k, n in (("CrKey", "Chromecast"), ("AFT", "Fire TV"), ("Tizen", "Samsung TV"), ("Web0S", "LG TV"), ("WebOS", "LG TV"), ("Android TV", "Android TV"), ("GoogleTV", "Google TV"), ("iPhone", "iPhone"), ("iPad", "iPad"), ("CrOS", "Chromebook"), ("Android", "Android phone" if "Mobile" in ua else "Android tablet"),
                 ("Windows", "Windows PC"), ("Macintosh", "Mac or iPad"), ("Linux", "Linux PC")):
        if k in ua: break
    else: return ""
    b = next((n for k, n in (("Edg", "Edge"), ("SamsungBrowser", "Samsung browser"), ("OPR/", "Opera"), ("Firefox", "Firefox"), ("FxiOS", "Firefox"), ("CriOS", "Chrome"), ("Chrome", "Chrome"), ("Safari", "Safari")) if k in ua), "")
    return f"{n}, {b}" if b and "TV" not in n and n != "Chromecast" else n
def sess(ip, what, room, who, ua):
    k = (ip, what, room, str(who)[:16], device(ua)); n = now(); t = SESS.get(k)
    if not t or n - t[1] > 60000: SESS[k] = [n, n]
    else: t[1] = n
    if len(SESS) > 2000:
        for x in sorted(SESS, key=lambda x: SESS[x][1])[:500]: del SESS[x]
def load_api(me, ua):
    """The owner's "System load": how busy the server is, and every screen that is open now."""
    with CV:
        sess(me, "admin", "", "", ua); n = now(); out = []
        for k in [k for k, t in SESS.items() if n - t[1] > 600000]: del SESS[k]
        for (ip, what, room, who, dev), t in sorted(SESS.items(), key=lambda x: -x[1][0]):
            if n - t[1] > 45000 or no_entry(ip) and what != "admin": continue
            r = ROOMS.get(room); x = geo.look(ip) or {}
            out.append(dict(ip=ip, what=what, dev=dev, since=t[0], code=room, room=r["name"] if r else "", login=(r.get("cust") or {}).get("email", "") if r and what == "host" else "", me=net_of(ip) == net_of(me), **{y: x.get(y) for y in ("cc", "country", "region", "city")}))
        return dict(now=n, sess=out[:400], n={w: sum(x["what"] == w for x in out) for w in ("tv", "phone", "host", "admin")}, web=load.visits(), rooms=len(ROOMS), games=sum(bool(r["game"] and r["game"]["phase"] != "end") for r in ROOMS.values()), load=load.view())
def seen_api(b, me):
    """The owner's "Who is using Dhabadhabi": the list for the table and the map, blocking, and the allowed places."""
    do = b.get("do")
    with CV:
        if do == "block":
            net = net_of(b.get("ip"))
            if not net: raise Oops("That is not an IP address.")
            if net == net_of(me): raise Oops("That is the internet connection you are on now, so it can't be blocked from here.")
            BLOCK[net] = dict(at=now()); files = _blk_f, BLOCK
        elif do == "unblock": BLOCK.pop(str(b.get("ip")), None); files = _blk_f, BLOCK
        elif do == "places":
            L = b.get("allow"); L = L if isinstance(L, list) else GEOR["allow"]
            L = [[x[0], re.sub(r"\s+", " ", x[1]).strip()[:60]] for x in L if isinstance(x, list) and len(x) == 2 and all(isinstance(y, str) for y in x) and re.fullmatch(r"[A-Z]{2}", x[0])][:100]
            on = b.get("on") if isinstance(b.get("on"), bool) else GEOR["on"]
            if on and not L: raise Oops("Choose at least one place first.") if not GEOR["on"] else Oops("Switch the limit off first, or keep one place.")
            GEOR.update(on=on, allow=[x for i, x in enumerate(L) if x not in L[:i]]); files = _geo_f, GEOR
        elif do: raise Oops("Unknown request")
        if do:
            try: files[0].write_text(json.dumps(files[1], ensure_ascii=False), "utf8")
            except OSError: raise Oops("Couldn't save. Is the disk full?")
            CV.notify_all()   # open screens find out at once
        n = now(); out = []
        for k in [k for k, t in SEEN.items() if n - t["seen"] > 86400000]: del SEEN[k]
        for (ip, what, room), t in sorted(SEEN.items(), key=lambda x: -x[1]["seen"]):
            x = geo.look(ip) or {}; no = no_entry(ip); no = None if what == "admin" else no   # the admin page stays open for everyone
            out.append(dict(ip=ip, what=what, code=room, room=ROOMS[room]["name"] if room in ROOMS else "", since=t["since"], seen=t["seen"], on=not no and what not in ("web", "try") and n - t["seen"] < 45000,
                            n=sum(n - y < 45000 for y in t["who"].values()) or len(t["who"]), no=no, me=net_of(ip) == net_of(me), **{y: x.get(y) for y in ("cc", "country", "region", "city", "lat", "lon")}))
        out.sort(key=lambda t: not t["on"]); h = geo.look(me)
        return dict(now=n, seen=out[:400], places=GEOR, ready=bool(geo.DB), here=h and [h["cc"], h["region"]], here_ok=not h or not GEOR["allow"] or place_ok(h),
                    blocked=[dict(ip=k, at=v.get("at", 0), **{y: (geo.look(k.split("/")[0]) or {}).get(y) for y in ("cc", "country", "region", "city")}) for k, v in sorted(BLOCK.items(), key=lambda x: -x[1].get("at", 0))])
def expired(r): return bool(r and r.get("cust")) and now() >= r["cust"]["exp"]
def new_code():
    c = "".join(secrets.choice("ABCDEFGHJKMNPQRSTUVWXYZ23456789") for _ in range(8)); return c[:4] + "-" + c[4:]
def exp_ok(x, past=False):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not (0 if past else now()) < x < now() + 3 * 365 * 86400000: raise Oops("Choose an expiry date and time in the future.")
    return int(x)
# ---- game night requests: anyone can send the form at /request; only the owner's PIN can read them (/api/requests)
_req_f = DATA / "requests.json"
try: REQS = json.loads(_req_f.read_text("utf8"))
except (OSError, ValueError): REQS = []
REQ_LOCK, REQ_ONE, REQ_ALL = threading.Lock(), Tries(5, 3600), Tries(200, 86400)   # per visitor an hour, and for everybody together a day
REQ_STATUS = ("new", "contacted", "booked", "closed")
for _q in REQS:   # older requests: today's game names
    for _x in _q.get("games", []):
        if _x.get("id") in G: _x["name"] = G[_x["id"]]["name"]
def req_save(L):
    """Written in full before it replaces the old file, and only then used: a full disk can't lose what is there."""
    global REQS
    t = _req_f.with_suffix(".tmp")
    try: t.write_text(json.dumps(L, ensure_ascii=False), "utf8"); os.replace(t, _req_f)
    except OSError: raise Oops("That could not be saved. Please try again in a moment.")
    REQS = L
def mail_ok(x): return len(x) <= 120 and bool(re.fullmatch(r"[^\s@<>\"']+@[^\s@<>\"']+\.[^\s@<>\"']+", x))
def new_request(b, who):
    line = lambda x, n: " ".join(x.split())[:n] if isinstance(x, str) else ""
    def num(k, lo, hi, what):
        x = b.get(k)
        if x in (None, ""): return None
        if isinstance(x, bool) or not isinstance(x, (int, float)) or not lo <= x <= hi: raise Oops(f"Please check the {what}.")
        return x
    if b.get("website"): return {"ok": 1}   # a box people never see: only spam robots fill it in
    if REQ_ONE.full(who): raise Oops("You have sent several requests already. Please wait an hour, we will be in touch.")
    if REQ_ALL.full("all") or len(REQS) >= 2000: raise Oops("We can't take more requests right now. Please try again tomorrow.")
    q = dict(name=line(b.get("name"), 80), email=line(b.get("email"), 200).lower(), phone=line(b.get("phone"), 30), event=line(b.get("event"), 80))
    if not q["name"]: raise Oops("Please type your name.")
    if not q["email"] and not q["phone"]: raise Oops("Please give an email address or a phone number, so we can reach you.")
    if q["email"] and not mail_ok(q["email"]): raise Oops("Please check the email address.")
    if q["phone"] and not (re.fullmatch(r"\+?[0-9 ().-]+", q["phone"]) and 7 <= len(re.sub(r"\D", "", q["phone"])) <= 15): raise Oops("Please check the phone number.")
    q["date"], q["time"] = line(b.get("date"), 10), line(b.get("time"), 5)
    if q["date"]:
        try: d = time.mktime(time.strptime(q["date"], "%Y-%m-%d"))
        except (ValueError, OverflowError): raise Oops("Please check the date.")
        if not -2 * 86400 < d - time.time() < 3 * 366 * 86400: raise Oops("Please choose a date in the future.")
    if q["time"] and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", q["time"]): raise Oops("Please check the start time.")
    q["hours"], q["adults"], q["kids"] = num("hours", .5, 24, "hours"), num("adults", 0, 5000, "number of adults"), num("kids", 0, 5000, "number of kids")
    games = {}
    for x in b["games"][:len(GAMES)] if isinstance(b.get("games"), list) else []:
        g = G.get(x["id"]) if isinstance(x, dict) and isinstance(x.get("id"), str) else None
        if not g or g["id"] in games: continue
        n = x.get("n"); one = g["kind"] in ("tambola", "snakes"); own = x.get("packs") if isinstance(x.get("packs"), list) else []
        games[g["id"]] = dict(id=g["id"], name=g["name"], packs=[k for k in load_packs(g) if k in own], idea=line(x.get("idea"), 120),
                              n=int(n) if not one and not isinstance(n, bool) and isinstance(n, (int, float)) and 1 <= n <= 30 else None)
    q["games"] = list(games.values()); q["notes"] = b["notes"].strip()[:2000] if isinstance(b.get("notes"), str) else ""
    q.update(id=secrets.token_hex(6), at=now(), status="new", note="")
    with REQ_LOCK: req_save([q] + REQS)
    REQ_ONE.miss(who); REQ_ALL.miss("all"); return {"ok": 1}
def requests_api(b):
    do = b.get("do")
    with REQ_LOCK:
        if do == "clear":   # only the closed ones the owner was looking at
            ids = b.get("ids") if isinstance(b.get("ids"), list) else []
            req_save([x for x in REQS if not (x["status"] == "closed" and x["id"] in ids)])
        elif do:
            q = next((x for x in REQS if x["id"] == b.get("id")), None)
            if not q: raise Oops("That request is gone.")
            if do == "status" and b.get("status") in REQ_STATUS: new = {**q, "status": b["status"]}
            elif do == "note" and isinstance(b.get("note"), str): new = {**q, "note": b["note"].strip()[:2000]}
            elif do == "del": new = None
            else: raise Oops("Unknown request")
            req_save([y for y in (new if x is q else x for x in REQS) if y])
        return {"requests": REQS}
def new_customer(b):
    email = str(b.get("email") or "").strip().lower()
    if not mail_ok(email): raise Oops("Please type the customer's email address.")
    exp = exp_ok(b.get("exp")); r = new_room(str(b.get("name") or "").strip())
    r["cust"] = dict(email=email, code=new_code(), exp=exp, key=secrets.token_urlsafe(24))
    r.update(ded_on=True, ded_std=True, music="bollywood")   # the customer can't change settings, so start from ones that suit any event
    if b.get("req"): from_request(r, b["req"])
    return r
def from_request(r, rid):
    """Put the games somebody asked for on /request into their new room's line-up, with their categories and rounds."""
    q = next((x for x in REQS if x["id"] == rid), None)
    if not q: return
    for x in q["games"]:
        d = G.get(cust_game(r, x["id"]))
        if not d: continue   # the game was removed since
        pack = " + ".join(k for k in x["packs"] if k in packs_cached(d)) or None
        r["queue"].append(dict(id=d["id"], pack=pack, n=max(1, min(int(x["n"] or d["n"]), max_rounds(r, d["id"], pack)))))
    touch(r)
    with REQ_LOCK:
        try: req_save([{**x, "status": "booked", "room": r["code"]} if x["id"] == rid else x for x in REQS])
        except Oops: pass   # the room is made; the owner can still mark the request by hand
def edit_customer(r, b):
    c = r.get("cust")
    if not c: raise Oops("That is not a customer room.")
    if b.get("do") == "exp": c["exp"] = exp_ok(b.get("exp"))
    elif b.get("do") == "expire": c["exp"] = now()
    elif b.get("do") == "code": c.update(code=new_code(), key=secrets.token_urlsafe(24)); c.pop("mailed", None)   # whoever used the old code is logged out
    else: raise Oops("Unknown request")
    touch(r); return {}
MAILS = Tries(100, 86400)
def mail_api(b):
    """Email from the owner's own Google account: set up in Settings, and a customer's room details sent to that customer, nobody else."""
    do = b.get("do")
    try:
        if do == "save":
            addr, key = mailer.clean(b.get("addr"), b.get("key")); mailer.check(addr, key); SET.update(mail_addr=addr, mail_key=key); save_settings()
        elif do == "clear": SET.update(mail_addr="", mail_key=""); save_settings()
        elif do == "send":
            if not SET["mail_key"]: raise Oops("Add your Google account first: Settings, Email.")
            subj, text, page = (str(b.get(k) or "").strip() for k in ("subj", "text", "html"))
            if not (subj and text and page): raise Oops("The email is empty.")
            with CV:
                r = ROOMS.get(str(b.get("room", "")).upper()); c = r and r.get("cust")
                if not c: raise Oops("That is not a customer room.")
                to, code = SET["mail_addr"] if b.get("me") else c["email"], c["code"]
            if MAILS.full("all"): raise Oops("That is 100 emails today, enough for one day.")
            MAILS.miss("all"); mailer.send(SET["mail_addr"], SET["mail_key"], to, subj, text, page)   # outside the lock: Google may take a few seconds
            with CV:
                if not b.get("me") and c["code"] == code: c["mailed"] = now(); touch(r)
            return dict(ok=1, to=to)
        elif do != "get": raise Oops("Unknown request")
    except mailer.MailErr as e: raise Oops(str(e))
    return dict(on=bool(SET["mail_key"]), addr=SET["mail_addr"])
def host_login(b):
    email, code = str(b.get("email") or "").strip().lower()[:120], re.sub(r"[^A-Z0-9]", "", str(b.get("code") or "").upper())
    if LOGIN_FAILS.full(email): raise Oops("Too many tries. Wait a minute.")
    r = next((r for r in ROOMS.values() if r.get("cust") and r["cust"]["email"] == email and secrets.compare_digest(r["cust"]["code"].replace("-", ""), code)), None)
    if not r: LOGIN_FAILS.miss(email); raise Oops("That email and activation code don't match.")
    if expired(r): raise Oops(EXPIRED)
    return dict(room=r["code"], key=r["cust"]["key"])
def host_ok(r, key):
    c = r and r.get("cust")
    if not c or not secrets.compare_digest(c["key"].encode(), str(key or "").encode()): raise Oops("Please log in again.")
    if expired(r): raise Oops(EXPIRED)
def host_admin(r, b):
    host_ok(r, b.get("host"))
    if b.get("do") not in HOST_DO: raise Oops("That is not available for this room.")
    if b["do"] == "set": b = {k: v for k, v in b.items() if k in HOST_SET or k == "do"}
    return admin(r, b)

def rest_left(r):
    """ms left of the break between two games, or None when there is no break."""
    x = r.get("rest"); return None if not x else x["left"] if x.get("left") is not None else x["ends"] - now()
def start_rest(r):
    """The winners have had their moment: a break before the next game. There is no game during it, so songs play and guests can dedicate."""
    d = int(r["brk"]); r["game"] = None; r["rest"] = dict(ends=now() + d, dur=d, left=None); touch(r); ded_go(r)
def rest_tick(r):
    if not r.get("rest") or r["game"]: return
    if not r["queue"]: r["rest"] = None; touch(r)   # nothing left to wait for
    elif r["finale"]: rest_pause(r, True)   # the grand finale is on the TV
    elif r["rest"].get("left") is None and now() >= r["rest"]["ends"]: advance(r)
def rest_pause(r, on):
    x = r["rest"]
    if on == (x.get("left") is not None): return
    if on: x["left"] = max(1000, x["ends"] - now())
    else: x["ends"] = now() + x["left"]; x["left"] = None
    touch(r)
def set_intro_timer(r, g): g["ends"] = now() + 9000 if r["auto"] or g.get("self") else None
def kind(g): return g["items"][g["i"]].get("kind") or g["kind"] if 0 <= g["i"] < len(g["items"]) else g["kind"]
def item(g): return g["items"][g["i"]]
def secs(r, s): return int(s * 1000 * r["pace"])

ANTAKSHARI = "A B CH D DH G H J K KH L M N P R S T Y".split()
def packs_of(packs, pack):
    """A line-up entry's categories: one name, or several joined with " + " (from a customer's request). [] means a mix of all."""
    if not isinstance(pack, str) or not pack: return []
    if pack in packs: return [pack]
    L = pack.split(" + "); return L if all(k in packs for k in L) else []
def start_game(r, gid, pack, n):
    gid = cust_game(r, gid); begin_game(r, gid, pack, n)   # raises if it can't start
    x = dict(id=gid, pack=pack if packs_of(packs_cached(G[gid]), pack) else None, n=max(1, min(30, int(n or G[gid]["n"])))); L = r.setdefault("played", [])
    same = next((y for y in L if (y["id"], y["pack"]) == (x["id"], x["pack"])), None)
    if same: same["n"] = x["n"]
    else: L.append(x); del L[:-40]
def play_again(r, b):
    """The game that just ended, or everything played so far, once more from 0 points. Only new questions, unless the host was told
       they are used up and said yes (reuse)."""
    g, L = r["game"], r.get("played", [])
    if g and g["phase"] not in ("end", "error"): raise Oops("Another game is on now.")
    if b.get("all"): L = [dict(x) for x in L]
    else: L = [dict(x) for x in L if x["id"] == b.get("game") and x["pack"] == (b.get("pack") or None)][:1]
    if not L: raise Oops("There is nothing to play again yet.")
    need = (G.get(L[0]["id"]) or {}).get("min") or 1
    if not b.get("all") and len(r["players"]) < need: raise Oops(f"This game needs at least {need} players.")
    info = left_info(r); out = []
    for x in L:
        if x["id"] not in G: continue
        I = info.get(x["id"]); own = packs_of(I["packs"], x["pack"]) if I else []
        left = 30 if not I else sum(I["packs"][k] for k in own) if own else I["mix"] if I.get("mix") is not None else I["left"]
        if left < 1:
            if not b.get("reuse"): continue
            keys = {y["key"] for k in own for y in packs_cached(G[x["id"]])[k]}   # only the categories being played again come round again
            r["used"][x["id"]] = [k for k in r["used"].get(x["id"], []) if own and k not in keys]
            left = max_rounds(r, x["id"], x["pack"])
        out.append(dict(x, n=min(x["n"], left)))
    if not out: raise Oops("Every question here has been played.")
    for x in [*folk(r), *r["teams"]]: x["score"] = 0; x["tot"] = 0 if b.get("all") else x.get("tot", 0)
    r["finale"] = False
    if b.get("all"): r.update(ng=0, lined=False, game=None, rest=None, queue=out + r["queue"], played=[]); touch(r)
    else:
        want = L[0]["n"]; start_game(r, out[0]["id"], out[0]["pack"], out[0]["n"])
        for y in r["played"]:
            if (y["id"], y["pack"]) == (out[0]["id"], out[0]["pack"]): y["n"] = want   # a shorter repeat doesn't shrink the game for good
def begin_game(r, gid, pack, n):
    if gid not in G: raise Oops("That game is no longer available.")
    r["rest"] = None
    if now() - r.get("last", now()) > NIGHT:   # yesterday's points and games don't count tonight
        for x in [*folk(r), *r["teams"]]: x["tot"] = x["score"] = 0
        r.update(played=[], ng=0, lined=False)
    r["last"] = now()
    d = G[gid]; n = max(1, min(30, int(n or d["n"]))); r["finale"] = False
    g = dict(id=gid, uid=secrets.token_hex(4), kind=d["kind"], pack=pack or "Mix", i=-1, phase="intro", ends=None, items=[], n=n, game_score={})
    if r.get("fresh", True):   # every game starts everyone from 0 (the last game's final scores were already shown)
        for x in [*folk(r), *r["teams"]]: x["tot"] = total(x); x["score"] = 0
    for p in folk(r): p["fifty"] = True
    r["game"] = g; packs = load_packs(d)
    own = packs_of(packs, pack); pool = [x for k in own for x in packs[k]] or [x for v in packs.values() for x in v]
    if gid in SONGY and not any(packs[k] for k in own): pool = [x for k, v in packs.items() if k.startswith("Bollywood") for x in v] or [x for v in packs.values() for x in v]  # default: Hindi songs only
    every_song = pool
    if gid == "song":   # a song without a clip is never asked (its film can still be a wrong option)
        pool = [x for x in pool if song_ok(x)]
        if not pool: r["game"] = None; raise Oops("These songs have no clips yet. They are being looked up: try again in a few minutes.")
    if gid == "antakshari": pool = [dict(q=c, a="", key=c) for c in ANTAKSHARI]
    if gid == "tambola":
        nums = list(range(1, 91)); random.shuffle(nums)
        g.update(items=[dict(q="Tambola", a="")], pool=nums, called=[], tickets={}, claims={}, paused=False); touch(r); return
    if gid == "snakes":
        g.update(n=1, items=[dict(q="Snakes and Ladders", a="")], pos={}, fin=[], turn=0, stp="roll", roll={}, move={}, news=[], paused=False, hand={}, played={}, land={}, got={}, slide={}, quick=False, t_step=0, watch=[]); g["jumps"], g["gifts"] = sl_deal()
        set_intro_timer(r, g); touch(r); return
    used = set(r["used"].get(gid, []))
    if gid == "antakshari" and len([x for x in pool if x["key"] not in used]) < n: r["used"][gid] = []; used = set()   # letters come round again
    fresh = [x for x in pool if x.get("finale") or x["key"] not in used]   # the finale line closes every game, so it never runs out
    if not any(not x.get("finale") for x in fresh):
        r["game"] = None; raise Oops(f"Every {d['name']} question has been played in this room. Tap ↺ Reuse questions on its card to play them again.")
    pick = random.sample(fresh, len(fresh))   # always a random order; never the file's order
    if len(own) > 1:   # several categories: take from each in turn, so a small one is not left out
        seen = {}; rank = []
        for x in pick: seen[x["pack"]] = seen.get(x["pack"], -1) + 1; rank.append(seen[x["pack"]])
        pick = [x for _, x in sorted(zip(rank, pick), key=lambda t: t[0])]
    if gid == "song":
        g.update(phase="loading", want=n); cand = sorted(pick, key=lambda x: song_state(x) != "ready")[:n + 5]; touch(r)
        threading.Thread(target=load_songs, args=(r, g, cand, every_song), daemon=True).start(); return
    if gid == "hum": g["spare"] = [dict(x) for x in pick[n:n * 3]]; song_choices(g["spare"], every_song)   # for a hummer who doesn't know the song
    finale = [x for x in pick if x.get("finale")][:1]
    pick = [x for x in pick if not x.get("finale")]
    pick = pick[:n - len(finale)] if n > 1 else pick[:n]
    if d.get("ladder"): order = {x["key"]: i / len(v) for v in packs.values() for i, x in enumerate(v)}; pick.sort(key=lambda x: order[x["key"]])
    else: random.shuffle(pick)
    if n > 1: pick += finale
    g["items"] = [dict(x) for x in pick]; g["n"] = len(pick)
    if gid == "hum": song_choices(g["items"], every_song)
    if d.get("mcq"):   # shown as four choices: the wrong ones are other answers from the same file, new every time
        uniq = lambda xs: list({y["a"].casefold(): y["a"] for y in xs}.values())
        every = uniq([y for v in packs.values() for y in v])
        for x in g["items"]:   # same pack first (Bollywood with Bollywood), the whole file if a pack is small
            for answers in (uniq(packs.get(x.get("pack"), [])), every):
                others = [a for a in answers if a.casefold() != x["a"].casefold()]
                if len(others) >= 3: x.update(kind="choice", wrong=random.sample(others, 3)); break
    if r.get("voice") and SET["tts"] and gkey() and gid in READ_GAMES:
        tasks = [(t, gid, x.get("pack", "")) for x in g["items"] for t in item_texts(gid, x)]
        if any(True for t, gg, pk in tasks if clip_key(speak_text(t, lang_of(t, lang_hint(gg, pk))), lang_of(t, lang_hint(gg, pk))) not in VC["ms"]): start_job(tasks)
    if d["kind"] == "perform": g["actors"] = random.sample([p["id"] for p in r["players"].values()], len(r["players"]))
    set_intro_timer(r, g); touch(r)

def start_item(r):
    g = r["game"]; g["i"] += 1
    if g["i"] >= len(g["items"]): return end_game(r)
    it, d, k = item(g), G[g["id"]], kind(g)
    if it.get("key"): r["used"].setdefault(g["id"], []).append(it["key"])
    if k == "type" and r["buzz"]: it["kind"] = k = "buzz"
    g.update(phase="play", ans={}, gain={}, order=[], wrong=[], feed=[], hint=False, clip=0, replay=0, buzzed=None, locked=[], closest={}, times={}, allin=False,
             t0=now(), dur=secs(r, d["secs"]), first=None)
    g["pts"] = max_points(g) if k not in ("tambola", "snakes") else None  # these carry their own points
    g["ends"] = now() + g["dur"]
    if k == "choice": it["opts"] = [it["a"], *it["wrong"]]; random.shuffle(it["opts"])
    if k == "order":
        it["opts"] = list(it["seq"])
        while it["opts"] == it["seq"]: random.shuffle(it["opts"])
    if k == "likely":   # everyone playing, plus the names the admin added for people in the room without a phone
        names = [[p["id"], p["name"]] for p in r["players"].values()]; have = {n.casefold() for _, n in names}
        for j, n in enumerate(r.get("xnames", [])):
            if n.casefold() not in have: have.add(n.casefold()); names.append([f"x{j}", n])
        random.shuffle(names); it["people"] = names
    if acting(g):
        g["swaps"] = 0
        on = [p for p in g["actors"] if p in r["players"] and online(r["players"][p])] or [p for p in g["actors"] if p in r["players"]]
        late = [p["id"] for p in active(r) if p["id"] not in g["actors"]]; g["actors"] += late; on += late
        if not on: return end_game(r)
        acted = g.setdefault("acted", {}); g["actor"] = min(on, key=lambda p: acted.get(p, 0)); acted[g["actor"]] = acted.get(g["actor"], 0) + 1
    if k == "tambola": g["ends"] = now() + 4000
    if k == "snakes": sl_turn(r)
    say, g["nat"] = round_voice(g, r.get("voice", False)) if k not in ("tambola", "snakes") else ([], {})
    nopt = len(it.get("opts") or []) if k in ("choice", "order") else len(it.get("people") or []) if k == "likely" else 0
    if say or nopt:  # the TV shows the question, waits, then brings in the options one by one (read aloud if the room wants); phones get them after
        at = say[0]["ms"] if say else 0   # the question (and its reading)
        steps = []
        for j in range(nopt):
            at += OPT_LEAD if j == 0 else OPT_STEP
            steps.append(at)
            if j + 1 < len(say): at += say[j + 1]["ms"]   # this option's clip plays as it appears
        g.update(phase="read", say=say, read0=now() + 700, steps=steps)
        g["ends"] = g["read0"] + at + 900
    live(r, {"t": "clear"}); touch(r)

READ_GAP = 450

# ---- question pictures (flags). The link is a code, so the file name (fr.svg) never gives the answer away.
IMG_KEY, IMG = secrets.token_bytes(16), {}
def img_url(ref):
    m = re.fullmatch(r"flag:([a-z]{2}(?:-[a-z]{2,3})?)", ref or "")
    f = m and PUBLIC / "flags" / f"{m[1]}.svg"
    if not f or not f.exists(): return None
    t = hmac.new(IMG_KEY, ref.encode(), "sha256").hexdigest()[:20]; IMG[t] = f; return f"/qimg/{t}.svg"
OPT_LEAD = 3000   # after the question, this long before the first option
OPT_STEP = 1000   # then the options pop in on the TV one after another, this far apart

_packs_cache = {}
def packs_cached(d):
    """load_packs, but only reread a file when it changed (the admin page asks often)."""
    if not d["file"]: return {}
    f = qfile(d["file"]); m = (str(f), f.stat().st_mtime) if f.exists() else 0
    c = _packs_cache.get(d["id"])
    if not c or c[0] != m: c = _packs_cache[d["id"]] = (m, load_packs(d))
    return c[1]

def left_info(r):
    """Questions not yet played in this room, per game and per pack. Antakshari, Tambola and Snakes and Ladders never run out."""
    out = {}
    for d in GAMES:
        if d["id"] in ("antakshari", "tambola", "snakes"): continue
        used = set(r["used"].get(d["id"], []))
        packs = packs_cached(d); songs = [x for v in packs.values() for x in v] if d["id"] == "song" else []
        if songs: packs = {k: [x for x in v if song_ok(x)] for k, v in packs.items()}   # only songs with a clip count
        per = {k: [x for x in v if not x.get("finale")] for k, v in packs.items()}
        allk = {x["key"] for v in per.values() for x in v}
        left = {k: len([x for x in v if x["key"] not in used]) for k, v in per.items()}
        mix = sum(n for k, n in left.items() if k.startswith("Bollywood")) if d["id"] in SONGY and any(k.startswith("Bollywood") for k in left) else None   # the song games' mix is Hindi songs only
        out[d["id"]] = dict(total=len(allk), left=len(allk - used), packs=left, mix=mix)
        if songs: out["song"]["wait"] = sum(song_state(x) == "wait" for x in songs)
    return out

def max_rounds(r, gid, pack):
    """Most rounds a game can have: the questions still unplayed in the chosen pack (or the whole game), at most 30."""
    L = left_info(r).get(gid)
    if not L: return 30
    own = packs_of(L["packs"], pack)
    n = sum(L["packs"][k] for k in own) if own else (L["mix"] if L.get("mix") is not None else L["left"])
    return max(1, min(30, n))

def round_secs(r, d):
    """A rough length of one round, in seconds: reading, answering (people usually answer early), the answer and the countdown."""
    k, pace = d["kind"], r["pace"]
    if k == "tambola": return int(60 * 7 * pace)   # one "round": about 60 numbers until a full house
    if k == "snakes": return int(60 * 5 * pace)   # 3 minutes with a big group, 6 with a small one
    voice = r.get("voice") and SET["tts"] and gkey() and d["id"] in READ_GAMES
    read = (12 if voice else 7) if k in ("choice", "likely", "order") or d.get("mcq") else (6 if voice else 0)
    answer = d["secs"] * pace * (.8 if k == "perform" else .6)
    vote = 20 * pace if k == "write" else 0
    return int(read + answer + vote + reveal_ms(k) / 1000)
def begin_play(r):
    g = r["game"]; g.update(phase="play", t0=now()); g["ends"] = now() + g["dur"]; touch(r)

def r5(x): return int(round(x / 5) * 5)
def max_points(g):
    """What the best answer to this question can score: its own 'points:', else by game and difficulty."""
    it, d = item(g), G[g["id"]]
    if it.get("pts"): return it["pts"]
    if d.get("ladder"): return min(500, 50 * (g["i"] + 1))  # each question harder (and worth more) than the last
    base = d.get("pts", 100)
    if re.search(r"tough|hard|difficult", it.get("pack", ""), re.I): base *= 1.5
    return r5(base)

def award(r, pid, pts):
    g = r["game"]
    if pid in r["players"] and pts: r["players"][pid]["score"] += pts; g["gain"][pid] = g["gain"].get(pid, 0) + pts; g["game_score"][pid] = g["game_score"].get(pid, 0) + pts

def reveal(r):
    g = r["game"]
    if g["phase"] not in ("play", "vote", "buzzed"): return
    it, k, P = item(g), kind(g), g.get("pts") or 100
    if k == "choice":
        ok = sorted((a["t"], pid) for pid, a in g["ans"].items() if it["opts"][a["o"]] == it["a"])
        g["order"] = [p for _, p in ok]; g["first"] = ok[0][1] if ok else None
        for i, (t, pid) in enumerate(ok):
            if G[g["id"]].get("ladder"): award(r, pid, P if i == 0 else r5(P / 2))
            elif r["first_only"]: award(r, pid, P if i == 0 else 0)
            else: award(r, pid, P if i == 0 else r5(P * (.5 + .4 * max(0, 1 - t / g["dur"]))))
    if k == "order":   # all four right: points like a quiz (faster is more); otherwise a little for each one in the right place
        seq = it["seq"]; g["places"] = {pid: sum(it["opts"][i] == seq[j] for j, i in enumerate(a["o"])) for pid, a in g["ans"].items()}
        ok = sorted((a["t"], pid) for pid, a in g["ans"].items() if g["places"][pid] == len(seq))
        g["order"] = [p for _, p in ok]; g["first"] = ok[0][1] if ok else None
        for i, (t, pid) in enumerate(ok): award(r, pid, P if i == 0 else r5(P * (.5 + .4 * max(0, 1 - t / g["dur"]))))
        for pid, n in g["places"].items():
            if 0 < n < len(seq): award(r, pid, r5(P * .1 * n))
    if k == "likely":
        c = {}
        for v in g["ans"].values(): c[v] = c.get(v, 0) + 1
        top = max(c.values(), default=0); g["tally"] = c; g["winners"] = [p for p, x in c.items() if x == top]
        for pid, v in g["ans"].items():
            if v in g["winners"]: award(r, pid, P); g["order"].append(pid)
    if k == "write":
        opts = g.get("opts", []) ; best = 0
        for o in opts: o["votes"] = [p for p, v in g["ans"].items() if v == o["id"]]; best = max(best, len(o["votes"]) if not o.get("true") else 0)
        for o in opts:
            if o.get("true"):
                for p in o["votes"]: award(r, p, P); g["order"].append(p)
            else:
                for a in o["by"]: award(r, a, r5(P / 2) * len(o["votes"]) + (r5(P / 2) if g["id"] == "quip" and best and len(o["votes"]) == best else 0))
        if g["gain"]: g["first"] = max(g["gain"], key=g["gain"].get)
    if k in ("choice", "order"): g["top"] = [[p, t] for t, p in ok[:5]]
    elif k in ("type", "perform"): g["top"] = [[p, g["times"][p]] for p in g["order"][:5] if p in g.get("times", {})]
    if acting(g) and g["order"]: award(r, g["actor"], min(P, r5(P * (.3 + .3 * len(g["order"])))))
    for t in r["teams"]: t["score"] += max([g["gain"].get(p["id"], 0) for p in r["players"].values() if p["team"] == t["id"]], default=0)
    tally_stats(r, g, k)
    g["phase"] = "reveal"; g["ends"] = now() + reveal_ms(k) if r["auto"] or g.get("self") or g.get("allin") else None; touch(r)

def tally_stats(r, g, k):
    """Per-game numbers for the streak badges and the end-of-game awards."""
    st = g.setdefault("st", {}); one = lambda pid: st.setdefault(pid, dict(r=0, f=0, s=0, b=0, v=0, l=0, a=0, t=[]))
    if k == "write":
        for o in g.get("opts", []):
            for a in ([] if o.get("true") else o["by"]): one(a)["l" if g["id"] == "quip" else "v"] += len(o["votes"])
    if acting(g) and g.get("actor") in r["players"]: one(g["actor"])["a"] += len(g["order"])
    if k in ("choice", "order", "type", "perform", "buzz") and g.get("first") in r["players"]: one(g["first"])["f"] += 1
    if k in ("choice", "order", "type", "perform"):
        for pid, ms in (g.get("top") or []): one(pid)["t"].append(ms)
    if k in ("choice", "order", "type", "perform", "buzz", "likely") or g["id"] == "bluff":
        for pid in set(eligible(r, g)) | set(g["ans"]) | set(g["order"]):
            if pid not in r["players"] or (acting(g) and pid == g.get("actor")): continue
            x = one(pid)
            if pid in g["order"]: x["r"] += 1; x["s"] += 1; x["b"] = max(x["b"], x["s"])
            else: x["s"] = 0
    g["streak"] = {p: x["s"] for p, x in st.items() if x["s"] >= 2}

AWARDS = [   # icon, title, caption, stat, the least that counts
    ("⚡", "Fastest Finger", "First to get it right {n} times", "f", 2),
    ("🎯", "Sharpshooter", "{n} right answers", "r", 3),
    ("🔥", "On Fire", "{n} right in a row", "b", 3),
    ("🎭", "Bluff Master", "Fooled {n} people", "v", 2),
    ("😂", "Crowd Favourite", "{n} votes for the funniest", "l", 2),
    ("🌟", "Star Performer", "{n} people guessed their act", "a", 2),
]
def awards(r, g):
    st = {p: x for p, x in g.get("st", {}).items() if p in r["players"]}; out = []; won = set()
    for icon, t, cap, key, least in SL_AWARDS if g["kind"] == "snakes" else AWARDS:
        best = max((x.get(key, 0) for x in st.values()), default=0)
        if best < least: continue
        who = sorted((p for p, x in st.items() if x.get(key, 0) == best), key=lambda p: (p in won, sum(st[p]["t"]) / len(st[p]["t"]) if st[p]["t"] else 9e9))   # a tie goes to someone without an award yet, then the quicker
        out.append(dict(icon=icon, t=t, d=cap.format(n=best), id=who[0])); won.add(who[0])
    return out[:5]

def start_vote(r):
    g = r["game"]; it = item(g); opts = []
    for pid, t in g["text"].items():
        same = next((o for o in opts if phon(o["t"]) == phon(t) and phon(t)), None)
        if same: same["by"].append(pid)
        else: opts.append(dict(id=secrets.token_hex(3), t=t, by=[pid]))
    if g["id"] == "bluff": opts.append(dict(id=secrets.token_hex(3), t=it["a"], by=[], true=True))
    random.shuffle(opts); g.update(opts=opts, ans={}, allin=False)
    if len(opts) < 2: g["phase"] = "vote"; return reveal(r)
    g.update(phase="vote", t0=now(), dur=secs(r, 20 + 4 * len(opts))); g["ends"] = now() + g["dur"]; touch(r)

def end_game(r):
    g = r["game"]
    if g["kind"] == "snakes": sl_score(r)
    g["awards"] = awards(r, g) if g["kind"] != "tambola" else []
    # the podium, the awards and one victory act (winner.js); then the next game or the break, or the lobby when nothing is lined up
    r["ng"] = r.get("ng", 0) + 1; r["last"] = now()
    up = podium_secs(len([p for p in g["game_score"] if p in r["players"]])); aw = 3 + .9 * len(g["awards"])   # time to read the points, and the awards
    t = now(); g.update(act=next_act(r), t_up=t + int(1000 * up), t_act=t + int(1000 * (up + 2.1 + aw))); wait = int(1000 * (up + aw + 9.7))   # 2.1 + the act + a little
    g.update(phase="end", t_end=now(), ends=now() + wait if r["auto"] or r.get("brk") or not r["queue"] else None); touch(r)

def advance(r):
    g = r["game"]
    if not g or g["phase"] in ("end", "error"):
        r["game"] = r["rest"] = None
        while r["queue"]:
            q = r["queue"].pop(0)
            try: start_game(r, q["id"], q.get("pack"), q.get("n")); r["lined"] = True; return
            except Oops: r["game"] = None   # nothing left to play in it: on to the next one
        if g and r.get("lined") and r.get("ng", 0) > 1 and any(total(p) > 0 for p in folk(r)): start_finale(r, FINALE)   # the last lined-up game is over: who won the evening
        touch(r)
    elif g["phase"] == "intro": g["text"] = {}; start_item(r)
    elif g["phase"] == "read": begin_play(r)
    elif g["phase"] == "play" and kind(g) == "write" and g["text"]: start_vote(r)
    elif g["phase"] == "play" and kind(g) in ("tambola", "snakes"): end_game(r)
    elif g["phase"] in ("play", "vote", "buzzed"): reveal(r)
    elif g["phase"] == "reveal": g["text"] = {}; start_item(r)

def eligible(r, g): return [p["id"] for p in active(r) if p["id"] != (g.get("actor") if acting(g) else None)]
def maybe_done(r):
    """Everyone has written: go to the vote. Everyone has answered or voted: 5 more seconds, then the reveal."""
    g = r["game"]; k = kind(g); e = eligible(r, g)
    if not e: return
    if g["phase"] == "play" and k == "write":
        if all(p in g["text"] for p in e): start_vote(r)
        return
    if g["phase"] == "vote" or (g["phase"] == "play" and k in ("choice", "likely", "order")): done = all(p in g["ans"] for p in e)
    elif g["phase"] == "play" and k in ("type", "perform"): done = all(p in g["order"] for p in e)
    else: return
    if done and not g.get("allin") and g.get("ends"): g["allin"] = True; g["ends"] = min(g["ends"], now() + ALLIN_WAIT); touch(r)

class Oops(Exception): pass

# ---------------------------------------------------------------- tambola
def make_ticket():
    while True:
        cnt = [1] * 9
        for _ in range(6): c = random.choice([i for i in range(9) if cnt[i] < 3]); cnt[c] += 1
        rows = [[0] * 9 for _ in range(3)]
        for c in range(9):
            lo, hi = (1, 9) if c == 0 else (c * 10, 90 if c == 8 else c * 10 + 9)
            for rr, x in zip(sorted(random.sample(range(3), cnt[c])), sorted(random.sample(range(lo, hi + 1), cnt[c]))): rows[rr][c] = x
        if all(sum(1 for x in row if x) == 5 for row in rows): return rows
PRIZES = dict(early5=("Early Five", 100), corners=("Four Corners", 100), top=("Top Line", 150), middle=("Middle Line", 150), bottom=("Bottom Line", 150), house=("Full House", 400))
def has_prize(t, prize, called):
    rows = [[x for x in row if x] for row in t]; al = sum(rows, []); s = set(called)
    need = dict(corners=[rows[0][0], rows[0][-1], rows[2][0], rows[2][-1]], top=rows[0], middle=rows[1], bottom=rows[2], house=al)
    return sum(x in s for x in al) >= 5 if prize == "early5" else all(x in s for x in need[prize])

# ---------------------------------------------------------------- snakes and ladders
"""Everyone plays at once. Nobody chooses anything: the dice and the cards decide. The steps inside the "play" phase (g["stp"]): "roll" (shake; a card in the hand goes off by itself),
   "dice" (everybody's dice show at the same moment), "cards" (bananas and swaps land; only when there are any), "move" (all stars walk together,
   then two quiet seconds to look) and "slide" (up the ladders, down the snakes, and two seconds again). The server decides everything; the TV and the phones only draw it.
   Start on 1, land exactly on 100."""
LADDERS = {4: (14, "Touched Dadi's feet"), 9: (31, "Papa said yes the first time"), 21: (42, "Helped Mummy in the kitchen"), 28: (49, "Got the window seat"), 36: (44, "Found ₹500 in old jeans"),
           51: (67, "No line at the shaadi buffet"), 71: (91, "Rishta approved by everybody"), 80: (98, "Dada's blessing and ₹101 shagun")}
SNAKES = {17: (7, "Ate the mithai kept for guests"), 26: (6, "Told Mummy the daal has no salt"), 39: (20, "Said 5 minutes, came in an hour"), 47: (27, "Sharmaji's son scored more"), 56: (34, "Spilled chutney on a white kurta"),
          64: (43, "Wrong message in the family group"), 73: (52, "Nazar lag gayi!"), 87: (58, "Mummy picked up the chappal"), 95: (70, "Phone died at 1%"), 99: (60, "Fufaji got upset")}
SL_HOP, SL_SLIDE, SL_ROLL, SL_MAX = 180, 2200, 8, 600   # ms per square, ms on a snake or ladder, seconds to roll, seconds for the whole game
SL_ONE = 89   # two dice up to here, one from here on: with one dice all the way, half the games ran into the time limit
SL_DICE, SL_LOOK = 1700, 2000   # ms to see everybody's dice; ms to look at the board after every move
SL_CARDS = dict(banana=4, rocket=3, shield=2, swap=2)   # how often each card turns up
SL_PTS = (300, 200, 150, 120)   # 1st, 2nd, 3rd, anyone else who gets home; the rest score their square
SL_AWARDS = [("🐍", "Snake Charmer", "Bitten {n} times and still smiling", "bit", 2), ("🪜", "Ladder Lover", "Climbed {n} ladders", "up", 2), ("🍌", "Banana Bandit", "Hit {n} stars with a banana", "ban", 1), ("🎲", "Lucky Six", "Rolled {n} sixes", "six", 3)]

def sl_xy(n): y, x = divmod(n - 1, 10); return (9 - x if y % 2 else x, y)
def sl_gap(a, b): (x, y), (p, q) = sl_xy(a), sl_xy(b); return max(abs(x - p), abs(y - q))   # squares between two squares, corners count as one
def sl_line(a, b): (x, y), (p, q) = sl_xy(a), sl_xy(b); return [(x + (p - x) * i / 8, y + (q - y) * i / 8) for i in range(9)]
def sl_deal():
    """A new board for every game: 8 ladders, 10 snakes and 15 presents in random places. No square is used twice, a slide never ends on another one,
       snake heads keep apart, and snakes and ladders keep as clear of each other as they can, so the board stays readable."""
    while True:
        up, dn = [w for _, w in LADDERS.values()], [w for _, w in SNAKES.values()]; random.shuffle(up); random.shuffle(dn); jumps, used, lines, tries = [], {1, 100}, [], 0
        # the last row always has two snakes; the rest go one to each part of the board, and the ladders start all over it
        want = [("s", 95, 99), ("s", 91, 94)] + [("s", 14 + i * 9, 24 + i * 9) for i in range(8)] + [("l", 2 + i * 10, 11 + i * 10) for i in range(8)]
        while want and tries < 1500:
            tries += 1; kd, lo, hi = want[0]; a = random.randint(lo, hi); b = a + random.randint(9, 26) if kd == "l" else a - random.randint(9, 34)
            if not 2 <= b <= 98 or a in used or b in used or sl_xy(a)[1] == sl_xy(b)[1] or abs(sl_xy(a)[0] - sl_xy(b)[0]) > 5: continue
            if kd == "s" and any(sl_gap(a, h) < 2 for h, t, _ in jumps if t < h): continue
            ln = sl_line(a, b); room = min(((x - p) ** 2 + (y - q) ** 2 for l in lines for x, y in ln for p, q in l), default=9)
            if room < (1 if tries < 700 else .35 if tries < 1200 else 0): continue
            used |= {a, b}; lines.append(ln); jumps.append([a, b, (up if kd == "l" else dn).pop()]); want.pop(0)
        if want: continue
        gifts, free = [], [n for n in range(4, 98) if n not in used]; random.shuffle(free)
        for gap in (2, 1):
            for n in free:
                if len(gifts) < 15 and n not in gifts and all(sl_gap(n, x) >= gap for x in gifts): gifts.append(n)
        return jumps, sorted(gifts)
def sl_board(g):
    """(jumps: square -> (to, why), near: snake's head -> the squares it can reach, presents)"""
    J = {a: (b, why) for a, b, why in g["jumps"]}
    return J, {h: {n for n in range(t + 1, 100) if n not in J and sl_gap(n, h) == 1} for h, (t, _) in J.items() if t < h}, set(g["gifts"])
SL_HUNT = 5   # so many snakes hunt each turn, each over one square beside its head (red on the screens), and always bite there. With all ten hunting, half the games ran into the time limit
SL_SNAPS = ("Stood too close to the snake", "The snake was hungry", "Tried to pat the snake", "Thought it was a garden hose")

def sl_join(r, g):
    """Someone who joins in the middle starts level with the last star, not from the bottom."""
    new = [p for p in r["players"] if p not in g["pos"]]
    if new:
        at = min([g["pos"][p["id"]] for p in active(r) if g["pos"].get(p["id"], 100) < 100], default=1)
        for p in new: g["pos"][p] = at; g["hand"][p] = []
def sl_card(r):
    c = {k: n for k, n in SL_CARDS.items() if len(active(r)) > 1 or k in ("rocket", "shield")}; return random.choices(list(c), list(c.values()))[0]
def sl_roll(r, g, pid, t, card=True):
    """The dice of one star, added up, and the card it holds goes off. One roll a turn."""
    g["roll"][pid] = dict(d=[random.randint(1, 6) for _ in range(1 if g["pos"][pid] >= SL_ONE else 2)], t=t)
    if card: sl_play_card(r, g, pid)
def sl_stat(g, pid): return g.setdefault("st", {}).setdefault(pid, dict(bit=0, up=0, six=0, ban=0, t=[]))
def sl_step(g, stp, ms, **k): g.update(stp=stp, t_step=now(), ends=now() + ms, **k)
def sl_upgrade(r):
    """An unfinished game saved by an older version starts again: a new board, everyone on square 1."""
    g = r.get("game")
    if not g or g.get("kind") != "snakes" or g["phase"] == "end" or "watch" in g:
        if g and any("two" in x for x in g.get("roll", {}).values()): g["roll"] = {}   # dice from the time when players chose: they shake again
        if g and g.get("kind") == "snakes" and "land" not in g: g["land"] = {}; g.update(stp="slide", slide={}, ends=now()) if g["stp"] in ("fight", "move") else None   # from the time of the tapping
        return
    with CV:
        try: start_game(r, "snakes", None, 1); advance(r)
        except Exception as e: print("snakes restart:", repr(e)); r["game"] = None
def sl_turn(r):
    g = r["game"]; sl_join(r, g); g["turn"] += 1; g["dur"] = secs(r, SL_ROLL + (5 if g["turn"] == 1 else 0))
    near = [(h, sq) for h, sq in sl_board(g)[1].items() if sq]; g["watch"] = [[h, random.choice(sorted(sq))] for h, sq in random.sample(near, min(SL_HUNT, len(near)))]
    sl_step(g, "roll", g["dur"], roll={}, move={}, played={}, news=[], land={}, got={}, slide={}, quick=False)
def sl_waiting(r, g): return [p["id"] for p in active(r) if g["pos"].get(p["id"], 1) < 100 and p["id"] not in g["roll"]]
def sl_quick(r, g):
    if not sl_waiting(r, g) and not g["quick"]: g["quick"] = True; g["ends"] = min(g["ends"], now() + 500)
def sl_play_card(r, g, pid):
    """The first card in the hand that can do something now is played, at a star picked at random: one ahead if there is any. A shield waits for trouble."""
    pos, hand = g["pos"], g["hand"].get(pid, []); aimed = {x["to"] for x in g["played"].values()}
    for c in hand:
        to = None
        if c == "shield": continue
        if c == "rocket":
            if pos[pid] + sum(g["roll"][pid]["d"]) + 5 > 100: continue
        else:
            L = [p["id"] for p in active(r) if p["id"] != pid and p["id"] not in aimed and 1 < pos.get(p["id"], 1) < 100]; ahead = [p for p in L if pos[p] > pos[pid]]
            if c == "banana": ahead = ahead or L
            if not ahead: continue
            to = random.choice(ahead)
        hand.remove(c); g["played"][pid] = dict(c=c, to=to); return
def sl_dice(r):
    """Time is up, or everyone has shaken: all the dice show together."""
    g = r["game"]; sl_join(r, g)
    for pid in sl_waiting(r, g): sl_roll(r, g, pid, 10**9)   # whoever didn't shake: the app does it for them
    sl_step(g, "dice", SL_DICE); touch(r)
def sl_move(r):
    """Bananas and swaps land first, then the stars walk."""
    g = r["game"]; sl_join(r, g); pos, news = g["pos"], []
    for pid, x in g["played"].items():
        to = x["to"]
        if not to or not all(p in r["players"] and pos[p] < 100 for p in (pid, to)): continue
        if "shield" in g["hand"].get(to, []): g["hand"][to].remove("shield"); news.append(dict(i="🛡️", id=to, by=pid, up=True, n=pos[to], t="Shield up! Nothing happened")); continue
        if x["c"] == "banana": pos[to] = max(1, pos[to] - 3); sl_stat(g, pid)["ban"] += 1; news.append(dict(i="🍌", id=to, by=pid, up=False, n=pos[to], t="Slipped on a banana!"))
        else: pos[pid], pos[to] = pos[to], pos[pid]; news.append(dict(i="🔄", id=pid, by=to, up=True, n=pos[pid], t="Swapped places!"))
    if not news: return sl_walk(r)
    sl_step(g, "cards", 3000, news=news); touch(r)
def sl_walk(r):
    g = r["game"]; pos, mv, news, longest = g["pos"], {}, [], 0; J, near, gifts = sl_board(g)
    for pid in sl_waiting(r, g): sl_roll(r, g, pid, 10**9, False)   # joined in the middle of the turn
    for pid, x in sorted(g["roll"].items(), key=lambda z: z[1].get("t", 10**9)):   # two stars reach 100 together: the faster roll is placed first
        if pid not in r["players"] or pos[pid] >= 100: continue
        a, st, n = pos[pid], sl_stat(g, pid), sum(x["d"]); n += 5 if g["played"].get(pid, {}).get("c") == "rocket" and a + n + 5 <= 100 else 0; b = a + n if a + n <= 100 else a
        pos[pid] = b; mv[pid] = [a, b, x["d"]]; longest = max(longest, (b - a) * SL_HOP); st["six"] = st.get("six", 0) + x["d"].count(6)
        if b == 100: g["fin"].append(pid)
        if b == a: continue
        hand = g["hand"].setdefault(pid, [])
        if b in gifts and len(hand) < 2: hand.append(sl_card(r)); g["got"][pid] = hand[-1]
        if b in J and J[b][0] < b and "shield" in hand: hand.remove("shield"); news.append(dict(i="🛡️", id=pid, up=True, n=b, t="The shield stopped the snake!"))
        elif b in J: g["land"][pid] = dict(up=J[b][0] > b, to=J[b][0], why=J[b][1])
    safe = set(); here = {p["id"] for p in active(r)}; wt = {w[0]: w[1:] for w in g.get("watch", [])}
    hungry = [(h, p) for h, sq in wt.items() for p in here if pos[p] in sq]; random.shuffle(hungry)
    for h, pid in hungry:   # a hunting snake bites whoever stands on its red square
        if pid in g["land"] or pid in safe: continue
        hand = g["hand"].get(pid, []); safe.add(pid)
        if "shield" in hand: hand.remove("shield"); news.append(dict(i="🛡️", id=pid, up=True, n=pos[pid], t="The shield stopped the snake!"))
        else: g["land"][pid] = dict(up=False, to=J[h][0], why=random.choice(SL_SNAPS), by=h)
    sl_step(g, "move", 300 + longest + SL_LOOK, move=mv, news=news); touch(r)
def sl_slide(r):
    """Up the ladders and down the snakes, all together."""
    g = r["game"]; news, sl = [], {}
    for pid, f in g["land"].items():
        if pid not in r["players"]: continue
        a, c = g["pos"][pid], f["to"]; g["pos"][pid] = c; sl[pid] = [a, c, 0 if f["up"] else f.get("by") or a]; sl_stat(g, pid)["up" if f["up"] else "bit"] += 1
        news.append(dict(i="🪜" if f["up"] else "🐍", id=pid, up=f["up"], n=c, t=f["why"]))
    news.sort(key=lambda h: -abs(h["n"] - sl.get(h["id"], [h["n"]])[0])); sl_step(g, "slide", 300 + SL_SLIDE + SL_LOOK, slide=sl, news=news); touch(r)
def sl_tick(r):
    g = r["game"]
    if g["paused"] or now() < g["ends"]: return
    if g["stp"] == "roll": return sl_dice(r)
    if g["stp"] == "dice": return sl_move(r)
    if g["stp"] == "cards": return sl_walk(r)
    if g["stp"] == "move" and g["land"]: return sl_slide(r)
    fin = [p for p in g["fin"] if p in r["players"]]; left = [p for p in active(r) if g["pos"].get(p["id"], 1) < 100]; n = len(fin) + len(left)
    if len(fin) >= (1 if n < 3 else 2 if n < 6 else 3) or (fin and not left) or now() - g["t0"] > secs(r, SL_MAX): return end_game(r)
    sl_turn(r); touch(r)
def sl_score(r):
    g = r["game"]; fin = [p for p in g["fin"] if p in r["players"]]
    for i, pid in enumerate(fin): award(r, pid, SL_PTS[min(i, 3)])
    for pid, at in g["pos"].items():
        if pid not in g["fin"]: award(r, pid, at)
    for t in r["teams"]: t["score"] += max([g["gain"].get(p["id"], 0) for p in r["players"].values() if p["team"] == t["id"]], default=0)

# ---------------------------------------------------------------- player + admin actions
def ink_op(o):
    """One checked piece of a drawing: a line ("" = pen), a fill or a shape, or None if it makes no sense."""
    if not isinstance(o, dict) or not isinstance(o.get("p"), list) or not 2 <= len(o["p"]) <= 400 or len(o["p"]) % 2: return None
    k, c, s = o.get("k") or "", str(o.get("c")), o.get("s")
    if k not in ("", "fill", "line", "rect", "oval") or not re.fullmatch(r"#[0-9a-fA-F]{6}", c) or k and len(o["p"]) != (2 if k == "fill" else 4): return None
    try: p = [round(max(-.1, min(1.1, float(x))), 4) for x in o["p"]]; w = max(1.0, min(60.0, float(o.get("w", 6))))
    except (TypeError, ValueError): return None
    return {"t": "ink", "p": p, "c": c, "w": w, "k": k, "s": s if type(s) is int else 0}

def play(r, p, b):
    g, do = r["game"], b.get("do")
    if do == "react":
        if str(b.get("e")) in "👏😂🔥❤️😱🍅" and now() - p.get("rt", 0) > 350: p["rt"] = now(); live(r, {"t": "react", "e": b["e"], "id": p["id"]})
        return {}
    if do == "go": return player_start(r, p, b)
    if do == "team":
        if b.get("team") in [t["id"] for t in r["teams"]]: p["team"] = b["team"]; touch(r)
        return {}
    if do == "leave":   # gone for good: joining again makes a new player with a score of 0
        r["players"].pop(p["id"], None); touch(r); return {"ok": 1}
    if do == "rename":   # any time; the real name stays hidden until the reveal, as always
        name = str(b.get("text", "")).strip()[:20]
        if not name: raise Oops("Please type your name.")
        p["name"] = name; touch(r); return {"ok": 1}
    if do == "star":   # any time, even in the middle of a game
        if b.get("av") not in [x["id"] for x in load_avatars()] or any(x["av"] == b["av"] for x in r["players"].values() if x is not p): raise Oops("Someone just took that star! Pick another.")
        p["av"] = b["av"]; touch(r); return {"ok": 1}
    if not g: return {}
    pid, k, text = p["id"], kind(g), str(b.get("text", "")).strip()[:90]
    if b.get("uid") != f'{g["uid"]}-{g["i"]}': return {"msg": "That round is over."}
    if do == "ink" and k == "perform" and g["phase"] == "play" and pid == g["actor"] and G[g["id"]].get("ink"):
        if b.get("clear"): live(r, {"t": "clear"})
        elif type(b.get("undo")) is int:   # one stroke, fill or shape taken back
            L = LIVE.setdefault(r["code"], []); L[:] = [e for e in L if not (e["t"] == "ink" and e.get("s") == b["undo"])]; live(r, {"t": "undo", "s": b["undo"]})
        else:
            ops = b.get("ops")
            for o in (ops if isinstance(ops, list) else [ops])[:60]:
                e = ink_op(o)
                if e: live(r, e)
        return {}
    if do == "swap" and g["id"] == "hum" and g["phase"] in ("read", "play") and pid == g["actor"]:   # "I don't know this one": twice a turn, until someone has answered
        if g["ans"] or g["order"]: return {"msg": "Someone has already answered!"}
        if g["swaps"] >= 2 or not g.get("spare"): return {"msg": "No more swaps. Give it a try!"}
        x = g["spare"].pop(0); g["items"][g["i"]] = x; g["swaps"] += 1; r["used"].setdefault("hum", []).append(x["key"])
        if x.get("wrong"): x["opts"] = [x["a"], *x["wrong"]]; random.shuffle(x["opts"])
        g.update(phase="play", feed=[], wrong=[], t0=now(), ends=now() + g["dur"]); touch(r); return {"ok": 1}
    if g["phase"] == "play":
        if do == "pick" and k == "choice" and pid not in g["ans"] and not (acting(g) and pid == g["actor"]):
            o = b.get("o")
            if isinstance(o, int) and 0 <= o < len(item(g)["opts"]): g["ans"][pid] = dict(o=o, t=now() - g["t0"]); touch(r); maybe_done(r)
        elif do == "order" and k == "order" and pid not in g["ans"]:
            o, n = b.get("o"), len(item(g)["opts"])
            if isinstance(o, list) and sorted(x for x in o if isinstance(x, int)) == list(range(n)): g["ans"][pid] = dict(o=o, t=now() - g["t0"]); touch(r); maybe_done(r)
        elif do == "fifty" and k == "choice" and G[g["id"]].get("ladder") and p.get("fifty") and pid not in g["ans"]:
            it = item(g); wrong = [i for i, x in enumerate(it["opts"]) if x != it["a"]]
            p["fifty"] = False; g.setdefault("cut", {})[f'{pid}:{g["i"]}'] = random.sample(wrong, max(0, len(wrong) - 1)); touch(r)
        elif do == "pick" and k == "likely" and pid not in g["ans"]:
            i = b.get("o"); pp = item(g)["people"]
            if isinstance(i, int) and 0 <= i < len(pp): g["ans"][pid] = pp[i][0]; touch(r); maybe_done(r)
        elif do == "guess" and k in ("type", "perform") and text and pid not in g["order"] and not (k == "perform" and pid == g["actor"]):
            j = judge(text, item(g)); fd = g.setdefault("feed", [])
            if k == "perform":   # live guesses on the TV; a near-miss or a right answer never shows its text, so nobody can copy it
                fd.append(dict(id=pid, t=text[:40] if j == 0 else "", s=["no", "close", "ok"][j], n=fd[-1]["n"] + 1 if fd else 0)); del fd[:-30]
            if j < 2:
                g["wrong"].append(dict(id=pid, t=text)); del g["wrong"][:-60]; touch(r)
                return {"msg": "So close! Try again." if j else "Not that one. Try again.", "close": j}
            g["order"].append(pid); g["times"][pid] = now() - g["t0"]; rank = len(g["order"]) - 1
            if rank == 0: g["first"] = pid
            share = [1, .8, .65, .5][rank] if rank < 4 else .4
            if r["first_only"] and k == "type" and rank: share = 0
            award(r, pid, r5(g["pts"] * share * (2 / 3 if g["hint"] else 1))); touch(r); maybe_done(r)
            return {"ok": 1}
        elif do == "write" and k == "write" and text and pid not in g["text"]:
            if g["id"] == "bluff" and judge(text, item(g)) == 2: return {"msg": "That's the real answer! Shh. Now write a fake one."}
            g["text"][pid] = text; touch(r); maybe_done(r)
        elif do == "buzz" and k == "buzz":
            tl = [r["players"][x]["team"] for x in g["locked"] if x in r["players"] and r["players"][x]["team"]]
            if pid in g["locked"] or p["team"] in tl: return {"msg": "You already had a go."}
            g.update(phase="buzzed", buzzed=pid, left=max(5000, g["ends"] - now()), ends=None); touch(r)
        elif do == "claim" and k == "tambola":
            z = b.get("prize"); t = g["tickets"].get(pid)
            if z not in PRIZES or not t: return {}
            if z in g["claims"]: return {"msg": "Already claimed!"}
            if not has_prize(t, z, g["called"]): return {"msg": "Bogey! Not complete yet."}
            g["claims"][z] = pid; award(r, pid, PRIZES[z][1]); g["shout"] = dict(id=pid, prize=PRIZES[z][0], at=now())
            for tm in r["teams"]:
                if tm["id"] == p["team"]: tm["score"] += PRIZES[z][1]
            if z == "house": end_game(r)
            touch(r); return {"ok": 1}
        elif do == "roll" and k == "snakes":
            if g["paused"]: return {"msg": "Paused. One moment…"}
            sl_join(r, g)
            if b.get("turn") != g["turn"]: return {}
            if g["stp"] != "roll" or g["pos"][pid] >= 100 or pid in g["roll"]: return {}
            sl_roll(r, g, pid, now() - g["t_step"]); sl_quick(r, g); touch(r); return {"ok": 1}
    elif g["phase"] == "vote" and do == "pick" and pid not in g["ans"]:
        o = next((o for o in g["opts"] if o["id"] == b.get("o")), None)
        if o and pid not in o["by"]: g["ans"][pid] = o["id"]; touch(r); maybe_done(r)
    return {}

def admin(r, b):
    do, g = b.get("do"), r["game"]; P = r["players"].get(b.get("id"))
    if r.get("cust"):
        if b.get("game") == "song": b = {**b, "game": cust_game(r, "song")}
        if isinstance(b.get("games"), list): b = {**b, "games": [{**x, "id": cust_game(r, "song")} if isinstance(x, dict) and x.get("id") == "song" else x for x in b["games"]]}
    if do == "start":
        if b.get("game") not in G: raise Oops("Unknown game")
        need = G[b["game"]].get("min", 1)
        if len(r["players"]) < need: raise Oops(f"This game needs at least {need} players.")
        start_game(r, b["game"], b.get("pack"), b.get("n"))
    elif do == "queue" and b.get("game") in G:
        n = b.get("n") if isinstance(b.get("n"), (int, float)) else G[b["game"]]["n"]
        r["queue"].append(dict(id=b["game"], pack=b.get("pack"), n=max(1, min(int(n), max_rounds(r, b["game"], b.get("pack"))))))
    elif do == "queuemany" and isinstance(b.get("games"), list):   # a ready-made night: several games at once; ones with nothing left are skipped
        L = left_info(r)
        for x in b["games"][:12]:
            if not isinstance(x, dict) or x.get("id") not in G or (x["id"] in L and L[x["id"]]["left"] == 0): continue
            n = x.get("n") if isinstance(x.get("n"), (int, float)) else G[x["id"]]["n"]
            pk = x["pack"] if packs_of(packs_cached(G[x["id"]]), x.get("pack")) else None
            r["queue"].append(dict(id=x["id"], pack=pk, n=max(1, min(int(n), max_rounds(r, x["id"], pk)))))
    elif do == "unqueue": r["queue"] = [q for i, q in enumerate(r["queue"]) if i != b.get("i")]
    elif do == "queueall":
        for d in GAMES:
            if cust_game(r, d["id"]) == d["id"]: r["queue"].append(dict(id=d["id"], pack=None, n=None))
    elif do == "move" and isinstance(b.get("i"), int):
        i = b["i"]; q = r["queue"]; to = b.get("to")
        if isinstance(to, int):   # dragged to a new place
            if 0 <= i < len(q) and 0 <= to < len(q): q.insert(to, q.pop(i))
            touch(r); return {}
        j = i + (1 if (b.get("n") or 0) > 0 else -1)
        if 0 <= i < len(q) and 0 <= j < len(q): q[i], q[j] = q[j], q[i]
    elif do == "clearq": r["queue"] = []
    elif do == "qn" and isinstance(b.get("i"), int) and 0 <= b["i"] < len(r["queue"]) and isinstance(b.get("n"), (int, float)):
        q = r["queue"][b["i"]]; q["n"] = max(1, min(int(b["n"]), max_rounds(r, q["id"], q.get("pack"))))
    elif do == "reuse" and b.get("game") in G: r["used"].pop(b["game"], None)
    elif do == "qpack" and isinstance(b.get("i"), int) and 0 <= b["i"] < len(r["queue"]):   # change a lined-up game's category
        q = r["queue"][b["i"]]; d = G[q["id"]]; pk = b.get("pack") or None
        if pk is None or packs_of(packs_cached(d), pk): q["pack"] = pk; q["n"] = max(1, min(int(q.get("n") or d["n"]), max_rounds(r, q["id"], pk)))
    elif do == "reuseall": r["used"] = {}   # fresh start: every question in every game can come up again
    elif do == "next":
        # "seen" stops a double tap from skipping a step
        if b.get("seen") and g and b["seen"] != step(g): return {}
        r["finale"] = False; advance(r)
    elif do == "stop": r["game"] = None
    elif do == "rest":   # the break between two games: start it now, a minute longer, pause or go on
        if b.get("w") == "start":
            if g and g["phase"] == "end" and r.get("brk") and r["queue"]: start_rest(r)
        elif r.get("rest") and b.get("w") == "add":
            x = r["rest"]; add = min(60000, max(0, 3600000 - rest_left(r))); x["ends"] += add; x["dur"] += add
            if x.get("left") is not None: x["left"] += add
        elif r.get("rest") and b.get("w") in ("pause", "go"): rest_pause(r, b["w"] == "pause")
    elif do == "replay" and g: g["replay"] = g.get("replay", 0) + 1; g["clip"] = min(3, g.get("clip", 0) + (1 if b.get("more") else 0))
    elif do == "hint" and g and g["phase"] == "play": g["hint"] = True
    elif do == "time" and g and g.get("ends"): g["ends"] += 15000; g["dur"] = g.get("dur", 0) + 15000
    elif do == "pause" and g and g["kind"] == "tambola": g["paused"] = not g["paused"]; g["ends"] = now() + 3000
    elif do == "pause" and g and g["kind"] == "snakes" and g["phase"] == "play":
        g["paused"] = not g["paused"]
        if not g["paused"]: g["ends"] = now() + (g["dur"] if g["stp"] == "roll" else 1500)
    elif do == "judge" and g and g["phase"] == "buzzed":
        pid = g["buzzed"]
        if b.get("ok"): g["order"], g["first"] = [pid], pid; award(r, pid, g.get("pts") or 100); reveal(r)
        else:
            g["locked"].append(pid); g.update(phase="play", buzzed=None, ends=now() + g["left"], replay=g["replay"] + 1)
            lt = {r["players"][x]["team"] for x in g["locked"] if x in r["players"]} - {None}
            if all(p["id"] in g["locked"] or p["team"] in lt for p in active(r)): g["allin"] = True; reveal(r)
    elif do == "points" and P:
        n = max(-500, min(500, int(b.get("n", 0)))); P["score"] += n
        for t in r["teams"]:
            if t["id"] == P["team"]: t["score"] += n
        if b.get("funny"): live(r, {"t": "react", "e": "😂", "id": P["id"]})
    elif do == "kick" and P: del r["players"][P["id"]]
    elif do == "addteam" and len(r["teams"]) < 8:
        c = next((c for c in TEAM_COLORS if c not in [t["color"] for t in r["teams"]]), TEAM_COLORS[0])
        r["teams"].append(dict(id=secrets.token_hex(3), name=str(b.get("name") or f"Team {len(r['teams'])+1}")[:24], color=c, score=0))
    elif do == "delteam":
        r["teams"] = [t for t in r["teams"] if t["id"] != b.get("team")]
        for p in r["players"].values(): p["team"] = None if p["team"] == b.get("team") else p["team"]
    elif do == "team" and P: P["team"] = b.get("team") if b.get("team") in [t["id"] for t in r["teams"]] else None
    elif do == "shuffle" and r["teams"]:
        ps = list(r["players"].values()); random.shuffle(ps)
        for i, p in enumerate(ps): p["team"] = r["teams"][i % len(r["teams"])]["id"]
    elif do == "dskip":
        if r.get("dnow"): r["dnow"] = None; ded_go(r)
        else: r.pop("dhold", None)   # skipping during a game: the paused song won't come back
    elif do == "plist":   # the admin's playlist between games: players' dedications still play first
        name = str(b.get("id") or "")
        if not name:
            r["pl"] = None
            if (r.get("dnow") or {}).get("pl"): r["dnow"] = None
            r["dfwd"] = [d for d in r.get("dfwd", []) if not d.get("pl")]
            if (r.get("dhold") or {}).get("pl"): r.pop("dhold", None)
        else:
            keys = [x["k"] for x in pl_songs() if name == PL_ALL or x["pack"] == name]
            if not keys: raise Oops("No songs in that playlist can play yet.")
            random.shuffle(keys); r["pl"] = dict(name=name, keys=keys, i=0)
    elif do == "ddel": r["ded"] = [d for j, d in enumerate(r.get("ded", [])) if j != b.get("i")]
    elif do == "dclear": r["ded"] = []; r["dfwd"] = []; r["dnow"] = None; r.pop("dhold", None)
    elif do == "set":
        if isinstance(b.get("xnames"), str):   # Most Likely To: extra people to vote for (one per line or comma)
            xs = {}
            for n in b["xnames"].replace(",", "\n").splitlines():
                if n.strip(): xs.setdefault(n.strip()[:20].casefold(), n.strip()[:20])
            r["xnames"] = list(xs.values())[:30]
        if "clips" in b and r.get("cust"): r["clips"] = bool(b["clips"]); cust_line(r)   # Gaana Pehchano in a customer room: the owner's choice only (not in HOST_SET)
        if "ded_on" in b:
            r["ded_on"] = bool(b["ded_on"])
            if not r["ded_on"]: r["dnow"] = None
        for k in ("auto", "bgm", "voice", "fresh", "first_only", "buzz", "finale", "geo", "pstart"):
            if k in b: r[k] = bool(b[k])
        if b.get("finale"): start_finale(r)   # opened by the host: it stays until the host closes it
        if isinstance(b.get("brk"), (int, float)) and 0 <= b["brk"] <= 60:   # minutes between two games, 0 for none; a break that is on now stays as it is
            r["brk"] = int(b["brk"] * 60000)
            if g and g["phase"] == "end" and r["queue"]:
                if r["brk"] and not g["ends"]: g["ends"] = now() + 10000
                elif not r["brk"] and not r["auto"]: g["ends"] = None
        if b.get("reveal") in ("game", "finale"): r["reveal"] = b["reveal"]
        if b.get("music") in THEMES or bgm.pick(b.get("music")): r["music"] = b["music"]
        if b.get("look") in ("dark", "light"): r["look"] = b["look"]
        if isinstance(b.get("vol"), (int, float)): r["vol"] = max(0, min(100, int(b["vol"])))   # background music only
        if b.get("pace") in (0.7, 1, 1.5): r["pace"] = b["pace"]
        if b.get("auto") and g and g["phase"] in ("intro", "reveal"): g["ends"] = now() + (reveal_ms(kind(g)) if g["phase"] == "reveal" else 9000)
        if b.get("auto") is False and g and (g["phase"] in ("intro", "reveal") or g["phase"] == "end" and r["queue"] and not r.get("brk")): g["ends"] = None
    elif do == "again": play_again(r, b)
    elif do == "resetevent":   # after trying things out: no test guests or scores, every question fresh; teams and line-up stay
        r.update(game=None, rest=None, players={}, away={}, used={}, played=[], ded=[], dfwd=[], dhist=[], dnow=None, finale=False, ng=0, lined=False); r.pop("dhold", None)
        for t in r["teams"]: t["score"] = t["tot"] = 0
    elif do == "zero":
        for x in [*folk(r), *r["teams"]]: x["score"] = x["tot"] = 0
    elif do == "close": del ROOMS[r["code"]]; LIVE.pop(r["code"], None)
    touch(r); return {}

def step(g): return f'{g["uid"]}-{g["i"]}-{g["phase"]}'

# ---------------------------------------------------------------- what each screen may see
APP_V = hashlib.sha1(b"".join(p.read_bytes() for p in sorted(PUBLIC.glob("*.*")) if p.suffix in (".html", ".js", ".css"))).hexdigest()[:10]
def view(r, role, me, base):
    g = r["game"]; show = r["finale"] or bool(g and g["phase"] == "end" and r["reveal"] == "game")
    pts = total if r["finale"] or not g else lambda x: x["score"]   # the grand finale, and every screen between games, is about the whole evening; during a game its own points
    ps = [dict(id=p["id"], av=p["av"], team=p["team"], score=pts(p), on=online(p), **({"name": p["name"]} if show else {})) for p in r["players"].values()]
    s = dict(v=r["v"], now=now(), code=r["code"], room=r["name"], join=f'{base}/j/{r["code"]}', tv=f'{base}/tv/{r["code"]}', players=ps, teams=[{**{k: v for k, v in t.items() if k != "tot"}, "score": pts(t)} for t in r["teams"]], unmask=show, reveal=r["reveal"],
             finale=r["finale"], queue=[dict(id=q["id"], pack=q.get("pack"), n=q.get("n")) for q in r["queue"]], auto=r["auto"], bgm=r.get("bgm", True), voice=r.get("voice", False), fresh=r.get("fresh", True), music=r.get("music", "xmas"), vol=r.get("vol", 70), look=r.get("look", "dark"), first_only=r["first_only"], buzz=r["buzz"], pace=r["pace"], game=None)
    s["brk"] = r.get("brk", 0) / 60000; q = next((x for x in r["queue"] if x["id"] in G), None)
    if r.get("rest") and not g and q: x = r["rest"]; s["rest"] = dict(ends=x["ends"], left=x.get("left"), **{k: G[q["id"]].get(k) for k in ("id", "icon", "name", "en")})
    if r.get("cust"): s["exp"] = r["cust"]["exp"]
    if role != "admin": s["app"] = APP_V   # open TVs and phones load themselves again after an update
    s["pstart"] = r.get("pstart", True); s["clips"] = clips_on(r); s["geo"] = r.get("geo", True)
    if role != "admin": s["go"] = can_start(r)
    if role == "tv": w = {d.get("pid") for d in [*r.get("ded", []), r.get("dnow") or {}, r.get("dhold") or {}]}; s["gone"] = [dict(id=p["id"], av=p["av"]) for p in r.get("away", {}).values() if p["id"] in w]   # the star of a song whose sender left
    if role == "admin":
        s["away"] = len(r.get("away", {})); s["played"] = r.get("played", []); s["qleft"] = left_info(r); s["per"] = {d["id"]: round_secs(r, d) for d in GAMES}; s["defn"] = {d["id"]: d["n"] for d in GAMES}
        s["xnames"] = r.get("xnames", []); s["mtracks"] = {t: len(tracks(t)) for t in THEMES}; s["mlists"] = bgm.names()
        s["mfiles"] = music_urls(r.get("music", "xmas"))   # for the admin's preview
    if r["finale"] and r.get("fact"): s["fact"] = r["fact"]
    s["ded"] = ded_view(r, role)
    if role == "tv": th = r.get("music", "xmas"); s["tracks"] = music_urls(th); s["music"] = "bollywood" if th.startswith("u_") else th   # an empty or deleted playlist: the built-in music plays
    line = list(dict.fromkeys(q["id"] for q in r["queue"] if q["id"] in G)); tonight = [G[x] for x in line] or [x for x in GAMES if cust_game(r, x["id"]) == x["id"]]   # the lobby shows the lined-up games in order; all games while nothing is lined up
    if role == "tv" and not g: s["lined"] = bool(line); s["games"] = [dict(id=x["id"], en=x.get("en"), icon=x["icon"], name=x["name"], tag=x.get("tag", "")) for x in tonight]
    if role == "tv" and SET["wifi_ssid"] and not r.get("cust") and not ONLINE: s["wifi"] = dict(ssid=SET["wifi_ssid"], pw=SET["wifi_pass"])
    if me: s["me"] = dict(id=me["id"], name=me["name"], av=me["av"], team=me["team"], score=pts(me), fifty=me.get("fifty", True), **({"newstar": me["newstar"]} if now() - me.get("newstar", 0) < 30000 else {}))
    if not g: return s
    d = G[g["id"]]; ph = g["phase"]; k = kind(g); pid = me["id"] if me else None
    o = s["game"] = dict(id=g["id"], en=d.get("en"), name=d["name"], icon=d["icon"], rules=d["rules"], kind=k, pack=g["pack"], phase=ph, i=g["i"], n=g["n"], ends=g["ends"], dur=g.get("dur"),
                         uid=f'{g["uid"]}-{g["i"]}', step=step(g), cd=COUNTDOWN, allin=g.get("allin", False), pts=g.get("pts"), ladder=d.get("ladder"), error=g.get("error"), ink=d.get("ink"))
    if ph == "end": o["rank"] = sorted(([p, x] for p, x in g["game_score"].items() if p in r["players"]), key=lambda z: -z[1]); o["awards"] = g.get("awards", []); o.update({k: g.get(k) for k in ("act", "t_up", "t_act")}); return s
    if g.get("by") and ph in ("intro", "loading"): o["by"] = g["by"]; o["how"] = g.get("how")
    if ph in ("intro", "loading", "error") or g["i"] < 0: return s
    it, rv = item(g), ph == "reveal"
    actor = acting(g) and pid == g["actor"]
    if k == "tambola":
        o.update(called=g["called"], paused=g["paused"], shout=g.get("shout"), prizes=[dict(id=z, name=n, pts=x, by=g["claims"].get(z)) for z, (n, x) in PRIZES.items()])
        if me: o["ticket"] = g["tickets"].setdefault(pid, make_ticket())
        ck = VC["num"].get(str(g["called"][-1])) if g["called"] and SET["tts"] else None
        if ck and ck in VC["ms"]: o["callv"] = f"/voice/{ck}.mp3"
        return s
    if k == "snakes":
        sl_join(r, g); stp = g["stp"]; wait = set(sl_waiting(r, g))
        o.update(stp=stp, turn=g["turn"], paused=g["paused"], fin=g["fin"], pos=g["pos"], done=[p for p in g["roll"] if p not in wait] if stp == "roll" else [],
                 news=g["news"], mv0=g["t_step"], hop=SL_HOP, slide=SL_SLIDE)
        o.update(jumps=g["jumps"], gifts=g["gifts"], watch=g.get("watch", []) if stp in ("roll", "dice", "cards", "move") else [])   # the phones show the same board as the TV
        if stp == "dice": o["dice"] = {p: x["d"] for p, x in g["roll"].items()}   # nobody sees a dice before everybody has shaken
        if stp == "move": o["move"] = g["move"]; o["land"] = {p: [f["up"], f.get("by") or (0 if f["up"] else g["pos"].get(p))] for p, f in g["land"].items()}
        if stp == "slide": o["slid"] = g["slide"]
        if me:
            late = stp not in ("roll", "dice", "cards"); own = g["land"].get(pid) if stp == "move" else None
            o.update(hand=g["hand"].get(pid, []) if stp != "roll" or pid not in g["roll"] else [], played=g["played"].get(pid) if stp != "roll" else None, got=g["got"].get(pid) if late else None,
                     shook=pid in g["roll"], mine=(g["roll"].get(pid) or {}).get("d") if stp in ("dice", "cards") else None, mine_l=own and [own["up"], own["why"]])
        return s
    o["done"] = list(g["text"]) if k == "write" and ph == "play" else g["order"] if k in ("type", "perform") else list(g["ans"])
    if k != "perform" or actor or rv or role == "admin": o["q"] = it["q"]
    if g["id"] == "hum": o["actor"] = g["actor"]; o["amActor"] = actor
    if g["id"] == "hum" and actor and not rv: o["q"] = it["key"]; o["sub"] = " • ".join(x for x in (it["artist"], "🎬 " + song_film(it) if song_film(it) else "") if x)
    nat = g.get("nat") or {}
    if SET["native"] and nat:
        if it.get("q") in nat and "q" in o: o["qn"] = nat[it["q"]]
        if k == "choice": o["optn"] = [nat.get(x, "") for x in it["opts"]]
    en = it.get("en") or {}   # a Gujarati line's English goes under it, after the script line if there is one
    if en and "q" in o and k == "choice":
        both = lambda a, t: " · ".join(x for x in (a, en.get(t, "")) if x)
        o["qn"] = both(o.get("qn", ""), it["q"]); o["optn"] = [both((o.get("optn") or [""] * 9)[i], t) for i, t in enumerate(it["opts"])]
    if ph == "read" and role in ("tv", "admin"): o.update(say=g["say"], read0=g["read0"], gap=READ_GAP, steps=g.get("steps", []))
    if k == "perform": o["actor"] = g["actor"]; o["amActor"] = actor; o["feed"] = g.get("feed", [])[-8:]   # the guesses, live on the TV
    if it.get("img") and "q" in o: o["img"] = img_url(it["img"])
    if k == "choice":
        o["opts"] = it["opts"]
        if pid: o["mine"] = g["ans"].get(pid, {}).get("o"); o["cut"] = g.get("cut", {}).get(f'{pid}:{g["i"]}', [])
    if k == "order":
        o["opts"] = it["opts"]
        if pid: o["mine"] = g["ans"].get(pid, {}).get("o")
    if k == "likely":
        o["opts"] = [n for _, n in it["people"]]
        if pid: o["mine"] = next((i for i, x in enumerate(it["people"]) if x[0] == g["ans"].get(pid)), None)
    if k == "write":
        if pid: o["wrote"] = g["text"].get(pid)
        if ph != "play":
            o["opts"] = [dict(id=x["id"], t=x["t"], **(dict(by=x["by"], votes=x.get("votes", []), true=x.get("true", False)) if rv else {})) for x in g.get("opts", [])]
            if pid: o["mine"] = g["ans"].get(pid); o["own"] = [x["id"] for x in g.get("opts", []) if pid in x["by"]]
    if k == "buzz": o.update(buzzed=g["buzzed"], locked=g["locked"])
    if it.get("audio") and role in ("tv", "admin"): o.update(audio=f'/media/{r["code"]}/{g["uid"]}/{g["i"]}' if it["audio"] == "local" else it["audio"], clip=g["clip"], replay=g["replay"])
    if it.get("audio"): o["song"] = True
    if g["hint"] and it.get("note"): o["hint"] = it["note"]
    if pid: o["right"] = pid in g["order"]; o["myGain"] = g["gain"].get(pid, 0)
    if rv or role == "admin": o["a"] = it["a"]; o["note"] = it.get("note"); o["wrong"] = g["wrong"][-14:]
    if rv:
        o.update(gain=g["gain"], first=g["first"], order=g["order"], finale=it.get("finale"), top=g.get("top", []), streak=g.get("streak", {}))
        if k == "choice": o["picks"] = {p: x["o"] for p, x in g["ans"].items()}
        if k == "order": o["seq"] = it["seq"]; o["places"] = g.get("places", {})
        if k == "likely": o["tally"] = [g["tally"].get(x[0], 0) for x in it["people"]]
    return s

def ticker():
    saved = 0; seen_on = {}
    while True:
        time.sleep(.2)
        with CV:
            for r in list(ROOMS.values()):
                if expired(r):   # time is up: the game stops and every screen is told; giving it more time opens it again
                    if r["game"] or r.get("dnow") or not r["cust"].get("shut"): r["game"] = r["dnow"] = r["rest"] = None; r["cust"]["shut"] = True; touch(r)
                    continue
                if r.get("cust"): r["cust"]["shut"] = False
                try: tidy(r)
                except Exception as e: print("tidy:", r["code"], repr(e))
                on = tuple(p["id"] for p in active(r))
                if seen_on.get(r["code"]) != on: seen_on[r["code"]] = on; touch(r)
                g = r["game"]
                if r["finale"] and r.get("fin") and now() >= r["fin"]: r["finale"] = False; touch(r)   # seen enough: the lobby and its songs
                try: rest_tick(r)
                except Exception as e: print("break:", repr(e)); r["rest"] = None
                try: ded_tick(r); ded_go(r)
                except Exception as e: print("dedication:", repr(e)); r["dnow"] = None
                if not g: continue
                try:
                    if g["phase"] == "play" and g.get("ends"):
                        k, el = kind(g), (now() - g["t0"]) / max(1, g["dur"])
                        if k == "tambola":
                            if not g["paused"] and now() >= g["ends"]:
                                if g["pool"]: g["called"].append(g["pool"].pop()); g["ends"] = now() + secs(r, 7); touch(r)
                                else: end_game(r)
                            continue
                        if k == "snakes": sl_tick(r); continue
                        if item(g).get("audio"):
                            c = 2 if el > .5 else 1 if el > .24 else 0
                            if c > g["clip"]: g["clip"] = c; touch(r)
                        if k == "type" and not g["hint"] and el > .5 and item(g).get("note"): g["hint"] = True; touch(r)
                    if g.get("ends") and now() >= g["ends"]:
                        if g["phase"] == "play" and kind(g) == "write" and not g["text"]: reveal(r)
                        elif g["phase"] == "end" and r.get("brk") and r["queue"]: start_rest(r)
                        elif g["phase"] == "end" and r["queue"] and not r["auto"]: g["ends"] = None; touch(r)   # a game was added meanwhile: without autopilot the host starts it
                        else: advance(r)
                except Exception as e: print("ticker:", r["code"], repr(e)); r["game"] = None; touch(r)
            if DIRTY[0] and time.time() - saved > 2: snap = json.dumps(ROOMS); DIRTY[0] = False; saved = time.time()
            else: snap = None
        if snap:
            try: tmp = _rooms_f.with_suffix(".tmp"); tmp.write_text(snap, "utf8"); os.replace(tmp, _rooms_f)
            except OSError as e: print("save failed:", e); DIRTY[0] = True

# ---------------------------------------------------------------- http
def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try: s.connect(("192.0.2.1", 9)); return s.getsockname()[0]
    except OSError: return "127.0.0.1"
    finally: s.close()
LAN = lan_ip()
PAGES = {"": "index.html", "admin": "admin.html", "tv": "tv.html", "j": "play.html", "print": "print.html", "catalog": "catalog.html", "request": "catalog.html", "login": "login.html", "legal": "legal.html", "host": "admin.html", "cast": "cast.html"}
FOUND = ("", "request", "catalog", "login", "legal")   # pages search engines may list; rooms, TVs and the admin pages never
CATALOG = {   # title and description of the two pages made from catalog.html
 "request": ("Request a Game Night - Dhabadhabi", "Planning a wedding, birthday, Diwali party or family night? Pick the party games you like and tell us about your event. We contact you to plan it."),
 "catalog": ("Party Game List: All Games and Categories | Dhabadhabi", "Every Dhabadhabi party game with its categories and number of questions: Bollywood, Antakshari, Tambola, kahevat, quizzes, drawing and more. Print it or fill it in.")}
SHARE = {   # each kind of link has its own picture (public/….jpg, 1200 x 630) and what it says
 "invite": "You're invited! Tap to join the game", "share-tv": "Put it on the TV", "share-host": "Run your party: choose games, put it on the TV, guests join, start",
 "share-request": "Plan your party: request a Game Night", "share-games": "All our games", "share-plan": "Party plan: the games, how long, and how to join", "share": "Dhabadhabi: party games for the whole family, on your TV and your phones"}
def preview(data, base, parts, who):
    """The picture, title and line WhatsApp and others show for a shared link. The home page has its own. A room's name is shown only for a real, open room, and guessing codes is slowed down as everywhere else."""
    first, code = parts[0], parts[1].upper() if len(parts) > 1 else ""; name = ""
    way = code.lower() if first == "login" and code else first
    pic = {"j": "invite", "player": "invite", "tv": "share-tv", "cast": "share-tv", "host": "share-host", "request": "share-request", "catalog": "share-games", "print": "share-plan"}.get(way, "share")
    if first in ("j", "tv", "cast", "print") and code and not ROOM_FAILS.full(who):
        with CV: r = ROOMS.get(code); name = r["name"] if r and not expired(r) else ""
        if not r: ROOM_FAILS.miss(who)
    if first == "j": t, d = f"🎉 You're invited: {name}" if name else "🎉 You're invited to play!", "Tap to join on your phone. Type your name, pick a secret star and play along on the TV. Nothing to install."
    elif first in ("tv", "cast"): t, d = f"📺 TV screen: {name}" if name else "📺 Dhabadhabi TV screen", "Open this on the TV or the laptop connected to it. Guests scan the QR code to join."
    elif first == "print": t, d = f"📄 Party plan: {name}" if name else "📄 Party plan", "The games, how long they take, and the QR code to join."
    elif first == "request": t, d = "🎉 Request a Game Night", "Pick the games you like and tell us about your party. We contact you to plan it."
    elif first == "catalog": t, d = "🎲 All our party games", CATALOG["catalog"][1]
    elif first == "host": t, d = "🎤 Run your party", "Log in with your email and activation code, choose your games and start."
    elif first == "login": t, d = {"player": "📱 Join the game", "tv": "📺 Show the game on your TV", "host": "🎤 Run your party"}.get(code.lower(), "Dhabadhabi: log in"), "Party games on your TV. Everyone plays on their phone."
    else: t, d = "Dhabadhabi", "Party games on your TV. Everyone plays on their phone."
    e = html.escape; m = lambda k, v: f'<meta property="og:{k}" content="{e(v)}">'
    tags = m("title", t) + m("description", d) + m("type", "website") + m("site_name", "Dhabadhabi") + m("url", f"{base}/{'/'.join(urllib.parse.quote(x) for x in parts)}") + m("image", f"{base}/{pic}.jpg?v=2") + m("image:width", "1200") + m("image:height", "630") + m("image:alt", SHARE[pic]) + '<meta name="twitter:card" content="summary_large_image">'
    return data.replace(b"</title>", b"</title>" + tags.encode(), 1)
def page_fill(data, base, first):
    """Fills in the {…} parts of a public page. The games are in the page itself, so search engines read them without running any script."""
    e = lambda s: html.escape(str(s or "")); t, d = CATALOG.get(first, ("", ""))
    games = lambda: '<div class="gr">' + "".join(f'<div><i aria-hidden="true">{g["icon"]}</i><p><b>{e(g["name"])}{" <small>· " + e(g["en"]) + "</small>" if g.get("en") else ""}</b><span>{e(g["tag"])}</span></p></div>' for g in GAMES) + "</div>"
    for k, v in {"{BASE}": e(base), "{CANON}": e(f"{base}/{first}"), "{TITLE}": e(t), "{DESC}": e(d), "{NG}": str(len(GAMES)), "{GAMES}": games()}.items(): data = data.replace(k.encode(), v.encode())
    return data

class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"; timeout = 65
    def log_message(self, *a): pass
    def base(self):
        if os.environ.get("PUBLIC_URL"): return os.environ["PUBLIC_URL"].rstrip("/")
        h = self.headers.get("Host", ""); name = h.rsplit(":", 1)[0]
        if name in ("localhost", "127.0.0.1", "") or not re.fullmatch(r"[\w.\-]+(:\d+)?", h): return f"http://{LAN}:{PORT}"
        return f'{"https" if self.headers.get("X-Forwarded-Proto") == "https" else "http"}://{h}'
    def device(self):
        """This phone's id from its long-lived cookie, or None."""
        m = re.search(r"(?:^|;\s*)mdev=([\w-]{16,40})", self.headers.get("Cookie", "")); return m and m[1]
    def ip(self):
        """The phone's address on the home Wi-Fi. Behind a proxy every phone looks the same, so then there is none."""
        a = self.client_address[0]
        return None if self.headers.get("X-Forwarded-For") or a.startswith("127.") or a == "::1" else a
    def send(self, code, body, ctype="application/json; charset=utf-8", extra=()):
        if not isinstance(body, bytes): body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body)))
        h = dict([("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"), ("Referrer-Policy", "strict-origin-when-cross-origin"),
                  *([("Strict-Transport-Security", "max-age=31536000")] if self.headers.get("X-Forwarded-Proto") == "https" else []), *extra])
        for k, v in h.items(): self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD": self.wfile.write(body)
    def file(self, p, cache="no-cache"):
        data = p.read_bytes(); ct = bgm.CT.get(p.suffix) or mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        if p.suffix in (".html", ".js", ".css"): ct = {"html": "text/html", "js": "text/javascript", "css": "text/css"}[p.suffix[1:]] + "; charset=utf-8"
        way = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path).strip("/").split("/"); first = way[0]; robots = []
        if p.suffix == ".html" and first in PAGES and first: data = preview(data, self.base(), way, self.who())
        if p.suffix == ".html" and first in FOUND: data = page_fill(data, self.base(), first)   # link previews (WhatsApp) and search engines need full addresses
        elif p.suffix == ".html": robots = [("X-Robots-Tag", "noindex")]
        m = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        if m and int(m[1]) < len(data):
            a, b = int(m[1]), min(int(m[2] or len(data) - 1), len(data) - 1)
            return self.send(206, data[a:b + 1], ct, [("Content-Range", f"bytes {a}-{b}/{len(data)}"), ("Accept-Ranges", "bytes")])
        self.send(200, data, ct, [("Accept-Ranges", "bytes"), ("Cache-Control", cache), *robots])
    def who(self):
        """The visitor's internet address, for slowing down guessing. Fly sets Fly-Client-IP itself, so a visitor can't fake it there."""
        return (self.headers.get("Fly-Client-IP") if os.environ.get("FLY_APP_NAME") else None) or self.client_address[0]
    def pin_ok(self, pin):
        w = self.who()
        if PIN_FAILS.full(w): raise Oops("Too many wrong PINs. Wait 10 minutes.")   # per address: someone guessing can't lock the owner out
        if secrets.compare_digest(str(pin or "").encode(), PIN.encode()): return True
        PIN_FAILS.miss(w); raise Oops("Wrong admin PIN.")
    def room_miss(self):
        ROOM_FAILS.miss(self.who())
    def handle_one(self, fn):
        t0 = load.begin(); self.bad = False
        try: self.handle_two(fn)
        finally: load.done(t0, self.path.startswith(("/api/state", "/api/live")), self.bad)
    def handle_two(self, fn):
        try: fn()
        except Oops as e: self.send(400, {"error": str(e)})
        except (ConnectionError, TimeoutError): self.close_connection = True
        except Exception as e:
            print("error:", self.path.split("?")[0], repr(e)); self.bad = True
            try: self.send(500, {"error": "Something went wrong."})
            except OSError: pass
    def do_GET(self): self.handle_one(self._get)
    do_HEAD = do_GET
    def do_POST(self): self.handle_one(self._post)
    def missing(self):
        """Nothing at this address. Somebody who opened it in a browser goes to the home page (always that, never an address from the link); pictures, scripts and API calls get a plain 404."""
        if "text/html" in self.headers.get("Accept", ""): return self.send(302, b"", "text/html; charset=utf-8", [("Location", "/")])
        self.send(404, {"error": "not found"})
    def _get(self):
        if self.headers.get("Host", "").lower() == "www." + SITE and self.path.startswith("/") and self.command in ("GET", "HEAD"):   # one address for everybody, or a login on one isn't known on the other
            return self.send(301, b"", "text/plain", [("Location", f"https://{SITE}{self.path}")])
        u = urllib.parse.urlsplit(self.path); q = dict(urllib.parse.parse_qsl(u.query)); parts = urllib.parse.unquote(u.path).strip("/").split("/")
        if (parts[0] in PAGES or parts[-1].endswith(".html")) and parts[0] not in ("admin", "legal") and parts != ["login", "admin"]:   # the home page too (the owner's wish). The owner can always get in, from anywhere, and the terms can always be read
            no = no_entry(self.who())
            if no: saw(self.who(), parts[0] if parts[0] in ("tv", "host") else "phone" if parts[0] == "j" else "web" if parts == [""] else "try", parts[1].upper() if len(parts) > 1 and parts[1].upper() in ROOMS else ""); return self.send(403, (PUBLIC / "blocked.html").read_bytes().replace(b"{WHY}", no.encode()), "text/html; charset=utf-8")
        if parts == [""] and self.command == "GET": saw(self.who(), "web"); load.visit(net_of(self.who()), self.headers.get("User-Agent"))
        if parts[0] != "api":
            if parts == ["robots.txt"]: return self.send(200, f"User-agent: *\nAllow: /\n\nSitemap: {self.base()}/sitemap.xml\n".encode(), "text/plain; charset=utf-8")   # nothing is shut out here: a robot has to open a page to see its "noindex"
            if parts == ["sitemap.xml"]: return self.send(200, ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(f"<url><loc>{html.escape(self.base())}/{x}</loc></url>" for x in FOUND) + "</urlset>\n").encode(), "application/xml; charset=utf-8")
            if parts[0] in PAGES and len(parts) <= 2: return self.file(PUBLIC / PAGES[parts[0]])
            if parts[0] == "qimg" and len(parts) == 2:
                f = IMG.get(parts[1].removesuffix(".svg")); return self.file(f, "max-age=3600") if f else self.missing()
            if parts[0] == "voice" and len(parts) == 2 and re.fullmatch(r"[0-9a-f]{40}\.mp3", parts[1]):
                f = VOICE / parts[1]; return self.file(f, "max-age=31536000") if f.exists() else self.missing()
            if parts[0] == "music" and len(parts) == 3 and parts[1] in THEMES:
                d = (MUSIC / parts[1]).resolve(); f = (d / parts[2]).resolve()
                return self.file(f, "max-age=3600") if f.parent == d and f.is_file() else self.missing()
            if parts[0] == "music" and len(parts) == 3:   # the owner's uploads
                f = bgm.path(parts[1], parts[2]); return self.file(f, "private, max-age=86400") if f and f.is_file() else self.missing()
            if parts[0] == "dsong" and len(parts) == 2:
                f = (SONGS / parts[1]).resolve()
                return self.file(f, "max-age=3600") if f.parent == SONGS.resolve() and f.is_file() and f.suffix.lower() in AUDIO else self.missing()
            if parts[0] == "media" and len(parts) == 4:
                with CV: r = ROOMS.get(parts[1]); g = r and r["game"]; f = g and g["uid"] == parts[2] and parts[3].isdigit() and int(parts[3]) < len(g["items"]) and g["items"][int(parts[3])].get("file")
                return self.file(SONGS / f, "no-store") if f else self.missing()
            try: p = (PUBLIC / "/".join(parts)).resolve(); ok = PUBLIC in p.parents and p.is_file()
            except (OSError, ValueError): ok = False   # a nonsense address: too long, or with characters no file can have
            if ok: return self.file(p, "max-age=86400" if p.suffix in (".jpg", ".png", ".webp", ".woff2") else "no-cache")
            return self.missing()
        a = parts[1] if len(parts) > 1 else ""
        if a == "meta": return self.send(200, dict(avatars=load_avatars(), games=[{**{k: g.get(k) for k in ("id", "en", "icon", "name", "tag", "secs", "n", "rules", "min", "kind", "file", "mcq")}, "packs": {k: len(v) for k, v in load_packs(g).items()}, "per": round_secs(dict(pace=1), g), "eng": eng_pack(g)} for g in GAMES]))
        if a == "homesong": return self.send(200, bgm.home())
        if a == "dsongs":
            packs, mine = {}, yt_mine(); put = lambda x: packs.setdefault(x["pack"], []).append(dict(k=x["k"], a=x["a"], film=x["film"] or x.get("artist", "")))
            for x in mine:
                if x["pb"] == PL_MINE: put(x)
            for x in ded_songs():
                # offer only songs that will play in full: own mp3s, songs already found on YouTube, or ones YouTube can still look up today
                ok = ded_full(x) or (yt_live() and x["k"] not in YT)
                if ok: put(x)
            for x in mine:
                if x["pb"] != PL_MINE: put(x)   # the owner moved it to another category
            return self.send(200, {"packs": [dict(name=k, songs=v) for k, v in packs.items()]})
        if a == "host":   # this computer's network name: YouTube lets labels' songs play on a page opened by name, not by a bare number address
            n = re.sub(r"[^a-z0-9-]", "", socket.gethostname().lower())
            return self.send(200, {"name": n + ".local" if n else ""})
        if a == "open":   # the home page's room list: stars only, never real names
            if ONLINE: return self.send(200, {"rooms": []})   # on the internet nobody gets a list of rooms: a code, link or QR is needed
            with CV: rooms = [dict(code=r["code"], name=r["name"], game=r["game"] and r["game"]["phase"] != "end" and G[r["game"]["id"]]["name"],
                                  stars=[dict(av=p["av"], on=online(p)) for p in sorted(r["players"].values(), key=lambda p: not online(p))])
                              for r in sorted(ROOMS.values(), key=lambda r: -r["created"]) if not r.get("cust")]   # customer rooms are private: only their QR code or link gets you in
            return self.send(200, {"rooms": rooms})
        if a == "qr":
            if q.get("wifi"):
                if not SET["wifi_ssid"] or ONLINE: raise Oops("No Wi-Fi set")
                url = wifi_text()
            elif q.get("admin"):  # scan to sign in: carries the PIN, so only an admin may get it
                self.pin_ok(q.get("pin")); url = f'{self.base()}/admin#pin={urllib.parse.quote(PIN)}'
            else:
                with CV: ok = q.get("room") in ROOMS
                if not ok: raise Oops("No such room")
                url = f'{self.base()}/j/{q["room"]}'
            b = io.BytesIO(); segno.make(url, error="m", micro=False).save(b, kind="svg", border=2, dark="#2a0a1f", light="#fff", xmldecl=False, svgns=True, omitsize=True)
            return self.send(200, b.getvalue(), "image/svg+xml")
        if a in ("state", "live"):
            admin_role = q.get("role") == "admin"
            host = q.get("host") if admin_role else None
            if admin_role and not host: self.pin_ok(q.get("pin"))
            if ROOM_FAILS.full(self.who()): return self.send(429, {"error": "Too many wrong room codes. Wait a minute."})   # 429: screens in a game just retry
            end = time.time() + 20
            with CV:
                while True:
                    no = None if admin_role and not host else no_entry(self.who())
                    if no: return_code = 403, {"error": NOENTRY[no], "gone": 1, "blocked": 1}; break   # checked on every turn, so an open TV closes at once
                    r = ROOMS.get(q.get("room", "").upper())
                    if not r:
                        if a == "state": self.room_miss()   # a TV left on for a deleted room keeps asking /live: not guessing
                        return_code = 404, {"error": "This room is closed.", "gone": 1}; break
                    if host: host_ok(r, host)   # checked on every turn, so a new code or the expiry ends it at once
                    elif expired(r) and not admin_role: return_code = 404, {"error": EXPIRED, "gone": 1}; break
                    if a == "live":
                        n = int(q.get("n", 0)); ev = [e for e in LIVE.get(r["code"], []) if e["n"] > n]
                        if ev or time.time() >= end: return_code = 200, dict(now=now(), ev=ev); break
                    else:
                        me = by_token(r, q.get("token"))
                        if q.get("token") and not me: return_code = 200, dict(left=1, v=0); break
                        if me: me["seen"] = now()
                        saw(self.who(), "phone" if me else "host" if host else "admin" if admin_role else "tv" if q.get("tv") else "phone", r["code"], me["id"] if me else q.get("tv", ""))
                        sess(self.who(), "phone" if me else "host" if host else "admin" if admin_role else "tv" if q.get("tv") else "phone", r["code"], me["id"] if me else q.get("tv", ""), self.headers.get("User-Agent"))
                        if str(r["v"]) != q.get("v") or time.time() >= end: return_code = 200, view(r, "admin" if admin_role else "tv" if not me else "player", me, self.base()); break
                    CV.wait(max(.05, end - time.time()))
            if q.get("tv") and return_code[0] == 200 and a == "state" and r.get("geo", True):   # the TV shows the town it is in (never its address)
                x = geo.look(self.who())
                if x and x["city"]: return_code[1]["town"] = [", ".join(dict.fromkeys(y for y in (x["city"], x["region"] or x["country"]) if y))[:60], x["cc"].lower()]
            if host and return_code[0] == 200 and a == "state": [return_code[1].pop(k, None) for k in ("mfiles", "mtracks", "mlists")]
            return self.send(*return_code)
        self.missing()
    def upload(self, u, n):
        """One background song from the owner, as the plain body of the request; the PIN is in a header."""
        got = [0]
        def read(k): b = self.rfile.read(k); got[0] += len(b); return b
        def drain(most):   # take the rest of the file before answering, or the browser never sees why it was refused
            self.close_connection = True
            while got[0] < n <= most and read(min(65536, n - got[0])): pass
        try: self.pin_ok(self.headers.get("X-Pin"))
        except Oops: drain(1 << 20); raise
        try:
            q = dict(urllib.parse.parse_qsl(u.query)); s = q.get("secs", "")
            i = bgm.upload(q.get("list"), q.get("name", ""), int(s) if s.isdigit() and len(s) < 7 else 0, n, read)
        except bgm.Bad as e: drain(bgm.MAX); raise Oops(str(e))
        self.send(200, music_view([i]))
    def _post(self):
        n = int(self.headers.get("Content-Length") or 0); u = urllib.parse.urlsplit(self.path)
        if u.path == "/api/bgup": return self.upload(u, n)
        if n > 200000: self.close_connection = True; raise Oops("Too big")
        try: b = json.loads(self.rfile.read(n) or b"{}"); assert isinstance(b, dict)
        except (ValueError, AssertionError): raise Oops("Bad request")
        a = urllib.parse.urlsplit(self.path).path
        if a in ("/api/rooms", "/api/create", "/api/customer", "/api/content", "/api/voice", "/api/ai", "/api/requests", "/api/usage", "/api/songs", "/api/seen", "/api/load", "/api/bgm", "/api/mail") or a == "/api/admin" and not b.get("host"): self.pin_ok(b.get("pin"))
        elif no_entry(self.who()): return self.send(403, {"error": NOENTRY[no_entry(self.who())], "gone": 1, "blocked": 1})
        if a == "/api/mail": return self.send(200, mail_api(b))
        if a == "/api/load": return self.send(200, load_api(self.who(), self.headers.get("User-Agent")))
        if a == "/api/seen": return self.send(200, seen_api(b, self.who()))
        if a == "/api/bgm":
            try: return self.send(200, music_view(bgm.api(b)))
            except bgm.Bad as e: raise Oops(str(e))
        if a == "/api/request": return self.send(200, new_request(b, self.who()))
        if a == "/api/songs": return self.send(200, songs_api(b))
        if a == "/api/usage": return self.send(200, usage.api(b))
        if a == "/api/requests": return self.send(200, requests_api(b))
        if a == "/api/voice": return self.send(200, voice_api(b))
        if a == "/api/content": return self.send(200, content_api(b))
        if a == "/api/ai": return self.send(200, ai_api(b))
        if a == "/api/dedicate": return self.send(200, dedicate(b))
        if a == "/api/dedtv":
            b["_from"] = self.ip()
            with CV:
                out = ded_report(b); r = ROOMS.get(str(b.get("room", "")).upper())
                if r and not expired(r): ded_go(r)
            return self.send(200, out)
        if a == "/api/ytsearch": return self.send(200, yt_search(b))
        if a == "/api/ytlink": return self.send(200, yt_link(b))
        cookie = None
        with CV:
            if a == "/api/create": out = {"code": new_room(str(b.get("name", "")).strip())["code"]}
            elif a == "/api/login": out = host_login(b)
            elif a == "/api/customer" and b.get("do") == "new": out = {"code": new_customer(b)["code"]}
            elif a == "/api/rooms": out = {"rooms": [dict(code=r["code"], name=r["name"], players=len(r["players"]), online=len(active(r)), game=r["game"] and G[r["game"]["id"]]["name"], tv=f'{self.base()}/tv/{r["code"]}', join=f'{self.base()}/j/{r["code"]}',
                                                               **(dict(cust={k: r["cust"].get(k) for k in ("email", "code", "exp", "mailed")}, login=f"{self.base()}/host") if r.get("cust") else {})) for r in sorted(ROOMS.values(), key=lambda r: -r["created"])]}
            else:
                if ROOM_FAILS.full(self.who()): return self.send(429, {"error": "Too many wrong room codes. Wait a minute."})   # 429: screens in a game just retry
                r = ROOMS.get(str(b.get("room", "")).upper())
                if not r: self.room_miss(); raise Oops("No room with that code.")
                if a == "/api/admin": out = host_admin(r, b) if b.get("host") else admin(r, b)
                elif a == "/api/customer": out = edit_customer(r, b)
                elif expired(r): raise Oops(EXPIRED)
                elif a == "/api/join":
                    name, av = str(b.get("name", "")).strip()[:20], b.get("av")
                    if not name: raise Oops("Please type your name.")
                    if av not in [x["id"] for x in load_avatars()]: raise Oops("Please pick a star.")
                    if any(p["av"] == av for p in r["players"].values()): raise Oops("Someone just took that star! Pick another.")
                    p = dict(id=secrets.token_hex(4), token=secrets.token_urlsafe(16), name=name, av=av, team=b.get("team") if b.get("team") in [t["id"] for t in r["teams"]] else None, score=0, seen=now(), fifty=True)
                    dev = self.device() or secrets.token_urlsafe(18); p.update(dev=dev, ip=self.ip())
                    r["players"][p["id"]] = p; touch(r); out = {"token": p["token"], "id": p["id"]}; cookie = dev
                elif a == "/api/resume":   # a phone opening the room: same player as before? (its saved token, else this phone's cookie, else its Wi-Fi address)
                    dev, ip, ps = self.device(), self.ip(), folk(r)
                    p = next((p for p in ps if b.get("token") and p["token"] == b["token"]), None) \
                        or next((p for p in ps if dev and p.get("dev") == dev), None)
                    if not p and ip:
                        same = [p for p in ps if p.get("ip") == ip]
                        if len(same) == 1: p = same[0]   # only when exactly one player came from this address
                    if p:
                        if p["id"] in r.get("away", {}): comeback(r, p)
                        dev = p.get("dev") or dev or secrets.token_urlsafe(18); p.update(dev=dev, ip=ip or p.get("ip"), seen=now()); touch(r)
                        out = {"token": p["token"], "id": p["id"], "name": p["name"], "back": p["token"] != b.get("token")}; cookie = dev
                    else: out = {}
                elif a == "/api/play":
                    p = by_token(r, b.get("token"))
                    if not p: raise Oops("Please join again.")
                    out = play(r, p, b)
                else: raise Oops("Unknown request")
        self.send(200, out, extra=[("Set-Cookie", f"mdev={cookie}; Max-Age=31536000; Path=/; SameSite=Lax; HttpOnly" + ("; Secure" if self.headers.get("X-Forwarded-Proto") == "https" else ""))] if cookie and cookie != self.device() else ())

class Server(ThreadingHTTPServer):
    daemon_threads = True; request_queue_size = 64; allow_reuse_address = os.name != "nt"
    def handle_error(self, *a): pass
    def server_bind(self):   # skip the full network-name lookup Python does here: on some networks it takes 5 seconds
        import socketserver; socketserver.TCPServer.server_bind(self); self.server_name, self.server_port = "localhost", self.server_address[1]

if __name__ == "__main__":
    merge_edits()
    if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf8", errors="replace")
    if _rooms_f.exists():
        try:
            for c, r in json.loads(_rooms_f.read_text("utf8")).items():
                if r.get("cust") or now() - r["v"] < 14 * 86400000:   # customer rooms stay until the owner deletes them
                    if r.get("cust") and not r.get("ded_std"): r["ded_on"] = r["ded_std"] = True   # song dedications are now standard in customer rooms (the owner can still switch them off)
                    fix_stars(r); sl_upgrade(r); r["v"] = now(); ROOMS[c] = r; r["queue"] = [q for q in r.get("queue", []) if q.get("id") in G]; cust_line(r)   # drop games that were removed
                    if r["game"] and r["game"]["phase"] == "loading": r["game"] = None
                    elif r["game"] and r["game"].get("ends"): d = r["game"]["ends"]; r["game"]["ends"] = max(d, now() + 8000)
        except Exception as e: print("Could not restore rooms:", e)
    if ONLINE or os.environ.get("GEO_FILE"): geo.start(DATA)   # at home every address is a local one
    srv = Server(("0.0.0.0", PORT), H); load.start(DATA); threading.Thread(target=ticker, daemon=True).start()
    if not os.environ.get("NO_WARM"):
        threading.Thread(target=warm_songs, daemon=True).start()
        threading.Thread(target=warm_yt, daemon=True).start()
        threading.Thread(target=usage.weekly, daemon=True).start()
    if os.environ.get("FLY_APP_NAME"): print(f"\n  DHABADHABI is running on Fly.io: https://{os.environ['FLY_APP_NAME']}.fly.dev/admin" + ("" if PIN_ENV else f"\n  Admin PIN: {PIN}  (set the ADMIN_PIN secret to choose your own)") + "\n", flush=True)
    else: print(f"\n  DHABADHABI is running\n\n  Admin (this computer):  http://localhost:{PORT}/admin\n  Admin (phone):          http://{LAN}:{PORT}/admin\n  Admin PIN:              {PIN}\n\n  Phones must be on the same Wi-Fi. Press Ctrl+C to stop.\n", flush=True)
    if not os.environ.get("NO_BROWSER"): webbrowser.open(f"http://localhost:{PORT}/admin#pin={PIN}")
    import signal; signal.signal(signal.SIGTERM, lambda *a: (_ for _ in ()).throw(KeyboardInterrupt()))   # Fly (and Docker) stop the app with a signal
    try: srv.serve_forever()
    except KeyboardInterrupt: pass
    finally:
        usage.save(); load.save()
        # save the rooms one last time, so nothing from the last two seconds is lost when the machine stops
        try:
            with CV: snap = json.dumps(ROOMS)
            tmp = _rooms_f.with_suffix(".tmp"); tmp.write_text(snap, "utf8"); os.replace(tmp, _rooms_f); print("rooms saved", flush=True)
        except Exception as e: print("save failed:", e)
