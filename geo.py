"""Which town an internet address is in, from the free DB-IP City Lite database (CC BY 4.0: every page that shows a result links to db-ip.com).
   The database lies on our own disk, so no visitor's address is sent to anyone. A new one comes out every month."""
import functools, gzip, ipaddress, mmap, os, re, shutil, struct, threading, time, urllib.request
URL = "https://download.db-ip.com/free/dbip-city-lite-%s.mmdb.gz"
DB = None   # the open database
class MMDB:
    """A small reader for the MaxMind DB file format."""
    def __init__(s, path):
        with open(path, "rb") as f: s.b = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        i = s.b.rfind(b"\xab\xcd\xefMaxMind.com")
        if i < 0: raise ValueError("not a location database")
        s.base = i + 14; m = s.val(s.base)[0]
        s.n, s.rs = m["node_count"], m["record_size"]; s.nb = s.rs // 4; s.base = s.n * s.nb + 16; s.v6 = m["ip_version"] == 6; s.v4 = 0
        if s.rs not in (24, 28, 32): raise ValueError("unknown record size")
        if s.v6:
            for _ in range(96):
                if s.v4 >= s.n: break
                s.v4 = s.rec(s.v4, 0)
    def rec(s, n, bit):
        o = n * s.nb; b = s.b
        if s.rs == 24: return int.from_bytes(b[o + 3 * bit:o + 3 * bit + 3], "big")
        if s.rs == 32: return int.from_bytes(b[o + 4 * bit:o + 4 * bit + 4], "big")
        return ((b[o + 3] >> 4) << 24 | int.from_bytes(b[o:o + 3], "big")) if not bit else ((b[o + 3] & 15) << 24 | int.from_bytes(b[o + 4:o + 7], "big"))
    def val(s, o):
        b = s.b; c = b[o]; o += 1; t = c >> 5
        if t == 1:
            z = c >> 3 & 3; x = c & 7
            if z == 0: p = x << 8 | b[o]
            elif z == 1: p = (x << 16 | int.from_bytes(b[o:o + 2], "big")) + 2048
            elif z == 2: p = (x << 24 | int.from_bytes(b[o:o + 3], "big")) + 526336
            else: p = int.from_bytes(b[o:o + 4], "big")
            return s.val(s.base + p)[0], o + z + 1
        if t == 0: t = 7 + b[o]; o += 1
        n = c & 31
        if n == 29: n = 29 + b[o]; o += 1
        elif n == 30: n = 285 + int.from_bytes(b[o:o + 2], "big"); o += 2
        elif n == 31: n = 65821 + int.from_bytes(b[o:o + 3], "big"); o += 3
        if t == 7:
            d = {}
            for _ in range(n): k, o = s.val(o); d[k], o = s.val(o)
            return d, o
        if t == 11:
            L = []
            for _ in range(n): x, o = s.val(o); L.append(x)
            return L, o
        if t == 14: return bool(n), o
        r = bytes(b[o:o + n]); o += n
        return (r.decode("utf8", "replace") if t == 2 else struct.unpack(">d", r)[0] if t == 3 else struct.unpack(">f", r)[0] if t == 15 else r if t == 4 else int.from_bytes(r, "big", signed=t == 8)), o
    def get(s, a):
        n, bits = (s.v4, 32) if a.version == 4 else (0, 128); v = int(a)
        if a.version == 6 and not s.v6: return None
        for i in range(bits - 1, -1, -1):
            if n >= s.n: break
            n = s.rec(n, v >> i & 1)
        return s.val(s.base + n - s.n - 16)[0] if n > s.n else None
def address(ip):
    try: a = ipaddress.ip_address(str(ip).strip())
    except ValueError: return None
    return getattr(a, "ipv4_mapped", None) or a
@functools.lru_cache(4096)
def _look(ip, db):
    a = address(ip)
    if not a or not a.is_global: return None
    try: d = db.get(a)
    except Exception: return None   # a damaged spot in the file: not known
    if not isinstance(d, dict) or not re.fullmatch(r"[A-Z]{2}", (d.get("country") or {}).get("iso_code") or ""): return None
    name = lambda x: ((x or {}).get("names") or {}).get("en") or ""; p = d.get("location") or {}; sub = d.get("subdivisions") or [{}]
    return dict(cc=d["country"]["iso_code"], country=name(d["country"]), region=name(sub[0]), city=re.sub(r"\s*\(.*", "", name(d.get("city"))), lat=p.get("latitude"), lon=p.get("longitude"))
def look(ip):
    """{cc, country, region, city, lat, lon}, or None when it isn't known (home networks, no database yet)."""
    return _look(str(ip), DB) if DB else None
def use(path):
    global DB
    db = MMDB(path); x = _look("8.8.8.8", db)
    if not x or x["cc"] != "US": raise ValueError("the location database gives wrong answers")
    DB = db
def fetch(folder, month):
    new, gz = folder / f"geo-{month}.mmdb", folder / "geo.part.gz"; part = folder / "geo.part"
    try:
        with urllib.request.urlopen(urllib.request.Request(URL % month, headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r, open(gz, "wb") as f: shutil.copyfileobj(r, f, 1 << 18)
        with gzip.open(gz) as r, open(part, "wb") as f: shutil.copyfileobj(r, f, 1 << 18)
        use(part)   # a broken download never replaces a good database
        os.replace(part, new); use(new)
        for f in folder.glob("geo-*.mmdb"):
            if f != new: f.unlink(missing_ok=True)
    finally:
        for f in (gz, part): f.unlink(missing_ok=True)
def start(folder):
    """Use the saved database at once, and look for this month's in the background, once a day."""
    if os.environ.get("GEO_FILE"): return use(os.environ["GEO_FILE"])
    old = sorted(folder.glob("geo-*.mmdb"))
    if old:
        try: use(old[-1])
        except Exception as e: print("location database:", repr(e))
    def loop():
        while True:
            m = time.strftime("%Y-%m", time.gmtime())
            if not DB or not (folder / f"geo-{m}.mmdb").exists():
                for x in dict.fromkeys((m, time.strftime("%Y-%m", time.gmtime(time.time() - 20 * 86400)))):   # on the first days of a month the new one may not be out yet
                    if DB and (folder / f"geo-{x}.mmdb").exists(): break
                    try: fetch(folder, x); print("location database:", x); break
                    except Exception as e: print("location database:", x, repr(e))
            time.sleep(86400 if DB else 1800)
    threading.Thread(target=loop, daemon=True).start()
