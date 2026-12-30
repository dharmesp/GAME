"""The owner's own background music: playlists of uploaded songs, kept in DATA_DIR/bgm so an update never removes them.
A room can use a playlist instead of a built-in theme; its id ("u_…") then stands in the room's "music" setting,
or "u_…/file" for one song of it, which plays on repeat."""
import json, os, re, secrets, shutil, threading
MAX = 25 << 20      # one song
SPARE = 150 << 20   # always left free: rooms and voices live on the same disk
DIR, L, LOCK = None, [], threading.RLock()
CT = {".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".ogg": "audio/ogg", ".wav": "audio/wav"}
class Bad(Exception): pass

def start(folder):
    global DIR, L
    DIR = folder / "bgm"; DIR.mkdir(exist_ok=True)
    for f in DIR.glob("*.part"): f.unlink(missing_ok=True)   # uploads cut off by a restart
    try: L = json.loads((DIR / "lists.json").read_text("utf8"))
    except (OSError, ValueError): L = []
def save():
    t = DIR / "lists.tmp"; t.write_text(json.dumps(L, ensure_ascii=False), "utf8"); os.replace(t, DIR / "lists.json")
def get(i): return next((x for x in L if x["id"] == i), None)
def pick(v):
    """A room's choice, if it still exists: (playlist, its songs to play). A whole playlist, or one song."""
    if not isinstance(v, str): return None
    i, _, f = v.partition("/"); x = get(i); L1 = [s for s in x["songs"] if not f or s["f"] == f] if x else []
    return (x, L1) if x and (L1 or not f) else None
def urls(v):
    p = pick(v); return [f"/music/{p[0]['id']}/{s['f']}" for s in p[1]] if p else []
def path(i, f):
    x = get(i); return DIR / f if x and any(s["f"] == f for s in x["songs"]) else None
def home():
    """The one song visitors can play on the home page, if the owner chose one."""
    return next((dict(url=f"/music/{x['id']}/{s['f']}", name=s["name"]) for x in L for s in x["songs"] if s.get("home")), {})
def names(): return [dict(id=x["id"], name=x["name"], n=len(x["songs"]), songs=[dict(f=s["f"], name=s["name"]) for s in x["songs"]]) for x in L]
def clean(s, d=""): return re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f<>]", " ", str(s or ""))).strip()[:80] or d
def free_name(x, name, me=None):
    """A name no other song in the playlist has: "Garba", then "Garba (2)", "Garba (3)"."""
    used = {s["name"].lower() for s in x["songs"] if s is not me}; n, out = 1, name
    while out.lower() in used: n += 1; out = f"{name[:73]} ({n})"
    return out
def room_left(): return max(0, shutil.disk_usage(DIR).free - SPARE)
def view(): return dict(lists=L, left=room_left(), max=MAX)

def kind(h):
    """What the file really is, from its first bytes; the name is not trusted."""
    if h[:3] == b"ID3" or len(h) > 1 and h[0] == 0xFF and h[1] & 0xE0 == 0xE0 and h[1] & 6: return ".mp3"
    if h[4:8] == b"ftyp": return ".m4a"
    if h[:4] == b"OggS": return ".ogg"
    if h[:4] == b"RIFF" and h[8:12] == b"WAVE": return ".wav"

def set_home(s):
    for y in L:
        for t in y["songs"]: t.pop("home", None)
    if s: s["home"] = 1

def new(name):
    if len(L) >= 30: raise Bad("30 playlists is the most. Delete one first.")
    x = dict(id="u_" + secrets.token_hex(6), name=clean(name, "My music")[:40], songs=[]); L.append(x); return x

def upload(i, name, secs, size, read):
    """One song, straight to the disk piece by piece. read(n) gives the next bytes. i = "home": the home page song, kept in a playlist of its own."""
    ad = i == "home"
    if ad: i = next((x["id"] for x in L if x["name"] == "Home page"), None)
    if not 0 < size <= MAX: raise Bad(f"This file is too big: {MAX >> 20} MB is the most for one song.")
    if size > room_left(): raise Bad("No space left on the server. Delete some songs first.")
    with LOCK:
        if i and not get(i): raise Bad("That playlist was deleted.")
        if i and len(get(i)["songs"]) >= 300: raise Bad("300 songs is the most for one playlist.")
    f = secrets.token_hex(16); part = DIR / (f + ".part"); ext = None; todo = size
    try:
        with open(part, "wb") as fh:
            while todo:
                b = read(min(65536, todo))
                if not b: raise Bad("The upload was cut off. Try again.")
                if ext is None:
                    ext = kind(b)
                    if not ext: raise Bad("Not a music file this app can play. Use MP3 or M4A.")
                fh.write(b); todo -= len(b)
        with LOCK:
            x = get(i) if i else new("Home page") if ad else (L[0] if L else new("My music"))
            if not x: raise Bad("That playlist was deleted.")
            os.replace(part, DIR / (f + ext))
            x["songs"].append(dict(f=f + ext, name=free_name(x, clean(re.sub(r"\.(mp3|m4a|mp4|ogg|wav)$", "", str(name), flags=re.I).replace("_", " "), "Song")), size=size, secs=max(0, min(36000, int(secs or 0)))))
            if ad: set_home(x["songs"][-1])
            save()
            return x["id"]
    finally: part.unlink(missing_ok=True)

def api(b):
    """Everything but the upload. Returns the playlists that changed."""
    do, x = b.get("do"), get(b.get("list"))
    with LOCK:
        if do == "get": return []
        if do == "new":
            if not clean(b.get("name")): raise Bad("Type a name for the playlist.")
            x = new(b["name"])
        elif not x: raise Bad("That playlist was deleted.")
        elif do == "name": x["name"] = clean(b.get("name"), x["name"])[:40]
        elif do == "del":
            L.remove(x); save()
            for s in x["songs"]: (DIR / s["f"]).unlink(missing_ok=True)
            return [x["id"]]
        elif do in ("song", "delsong", "home"):
            s = next((s for s in x["songs"] if s["f"] == b.get("f")), None)
            if not s: raise Bad("That song was deleted.")
            if do == "song": s["name"] = free_name(x, clean(b.get("name"), s["name"]), s)
            elif do == "home":   # one at a time; the same song again takes it off
                on = not s.get("home")
                set_home(s if on else None); save(); return []
            else: x["songs"].remove(s); save(); (DIR / s["f"]).unlink(missing_ok=True)
        else: raise Bad("Unknown request")
        save(); return [x["id"]]
