"""What the app asks of Claude and Google, day by day, and about what it costs (owner only: "📊 API use and costs" on the admin page).
Only counts are kept in DATA_DIR/usage.json: never a question, a name or a key. Costs are worked out when a call is made, so a later
price change never rewrites the past. Days are California days, as in Google's bills and its daily YouTube limit."""
import calendar, csv, html, io, json, os, re, threading, time, urllib.request

CHECKED = "2026-12-29"   # when the prices below were last compared with the official pages by hand
# dollars per million tokens or characters; free: characters a month; limit: searches a day
PRICE = {"opus56_in": 4, "opus56_out": 20, "opus48_in": 5, "opus48_out": 25,
         "std": 4, "std_free": 4_000_000, "neural2": 16, "neural2_free": 1_000_000, "chirp": 30, "chirp_free": 1_000_000, "studio": 160, "studio_free": 1_000_000,
         "detect": 20, "detect_free": 500_000, "yt_limit": 100}
PAGES = {"claude": ("Claude", "https://platform.claude.com/docs/en/about-claude/pricing.md", "https://platform.claude.com/docs/en/about-claude/pricing"),
         "voice": ("Google voice", "https://cloud.google.com/text-to-speech/pricing?hl=en", "https://cloud.google.com/text-to-speech/pricing"),
         "detect": ("Google Translation", "https://cloud.google.com/translate/pricing?hl=en", "https://cloud.google.com/translate/pricing"),
         "yt": ("YouTube search", "https://developers.google.com/youtube/v3/determine_quota_cost?hl=en", "https://developers.google.com/youtube/v3/determine_quota_cost")}
NAMES = dict(claude="Claude: Ask AI", v_std="Google voice: Standard and WaveNet", v_neural2="Google voice: Neural2", v_chirp="Google voice: Chirp HD", v_studio="Google voice: Studio",
             detect="Google Translation: language check", yt="YouTube search", script="Google: Gujarati and Hindi script")
MODELS = {"claude-opus-5-6": "opus56", "claude-opus-4-8": "opus48"}
U = dict(days={}, old={}, since="", prices={}, checked="", tried="", bad=[], log=[])
_f, LOCK, _timer, CHECKING = None, threading.RLock(), None, threading.Lock()

def pt(t=None):
    """California time as a struct_time, with its daylight saving (second Sunday of March to first Sunday of November)."""
    t = time.time() if t is None else t; y = time.gmtime(t).tm_year
    sun = lambda m, n: 1 + (6 - calendar.weekday(y, m, 1)) % 7 + 7 * (n - 1)
    dst = calendar.timegm((y, 3, sun(3, 2), 10, 0, 0)) <= t < calendar.timegm((y, 11, sun(11, 1), 9, 0, 0))
    return time.gmtime(t - (7 if dst else 8) * 3600)
def day(): return time.strftime("%Y-%m-%d", pt())

def start(folder, old=None):
    """old: Claude's cost per month from before this record existed."""
    global _f
    _f = folder / "usage.json"
    try: U.update({k: v for k, v in json.loads(_f.read_text("utf8")).items() if k in U})
    except FileNotFoundError: U.update(since=day(), old={k: v for k, v in (old or {}).items() if v})
    except (OSError, ValueError):   # unreadable: keep it aside, start a new one
        U.update(since=day())
        try: os.replace(_f, _f.with_suffix(".damaged"))
        except OSError: pass
    if U["checked"] >= CHECKED: PRICE.update({k: v for k, v in U["prices"].items() if k in PRICE})
    else: U["checked"] = CHECKED
def save():
    global _timer
    with LOCK:
        _timer = None
        if not _f: return
        try: t = _f.with_suffix(".tmp"); t.write_text(json.dumps(U), "utf8"); os.replace(t, _f)
        except OSError as e: print("usage not saved:", e, flush=True)
def soon():
    """Making voices is thousands of calls: write the file once every two seconds at most."""
    global _timer
    with LOCK:
        if not _timer: _timer = threading.Timer(2, save); _timer.daemon = True; _timer.start()

def _add(svc, **k):
    with LOCK:
        d = U["days"].setdefault(day(), {}).setdefault(svc, {})
        for a, b in k.items():
            if b: d[a] = round(d.get(a, 0) + b, 9)
    soon()
def month_sum(svc, key, month=None):
    month = month or day()[:7]
    with LOCK: return sum(v.get(svc, {}).get(key, 0) for d, v in U["days"].items() if d.startswith(month))
def today(svc):
    with LOCK: return U["days"].get(day(), {}).get(svc, {}).get("n", 0)
def hit(svc, ch=0, ok=True):
    """One call to a Google service. ch: characters sent. A failed call is counted but not charged."""
    if not ok: return _add(svc, n=1, err=1)
    cost = 0
    if ch:
        p = svc.removeprefix("v_"); free = PRICE[p + "_free"]
        with LOCK: used = month_sum(svc, "ch"); cost = (max(0, used + ch - free) - max(0, used - free)) * PRICE[p] / 1e6; _add(svc, n=1, ch=ch, cost=cost)
    else: _add(svc, n=1)
def voice_kind(name):
    """The price group of a voice. No name is Google's default, taken as a Standard voice; an unknown one is counted at a high price rather than a low one."""
    n = (name or "standard").lower()
    return "v_std" if "standard" in n or "wavenet" in n else "v_neural2" if "neural2" in n or "polyglot" in n else "v_studio" if "studio" in n else "v_chirp"
def claude(model, tin, tout, ok=True):
    p = MODELS.get(model, "opus48"); cost = (tin * PRICE[p + "_in"] + tout * PRICE[p + "_out"]) / 1e6
    _add("claude", n=1, err=0 if ok else 1, tin=tin, tout=tout, cost=cost); return cost
def claude_month():
    m = day()[:7]; return month_sum("claude", "cost") + U["old"].get(m, 0)

# ---- prices from the official pages, once a week
def _text(b): return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)\b.*?</\1>", " ", b, flags=re.S))))
def read_prices(which, page):
    """The prices found on one page, or an error when it no longer looks as expected."""
    t, out = _text(page), {}
    def num(rx, *keys):
        m = re.search(rx, t)
        if not m: raise ValueError(f"{keys[0]} not found")
        for k, v in zip(keys, m.groups()): out[k] = float(v.replace(",", ""))
    if which == "claude":
        c = r"\| \$([\d.]+) / MTok [^|]*"; skip = r"\| \$[\d.]+ / MTok [^|]*"   # input, two cache writes, cache read, output
        for name, k in (("5.6", "opus56"), ("4.8", "opus48")): num(rf"Claude Opus {re.escape(name)} {c}{skip}{skip}{skip}{c}\|", k + "_in", k + "_out")
    elif which == "voice":
        for name, k in (("Standard", "std"), ("Neural2", "neural2"), (r"Chirp 3: HD", "chirp"), ("Studio", "studio")):
            num(rf"{name} voices \(sku:[\w-]+\) 0 to ([\d.]+) million characters US\$[\d.]+ per character \(US\$ ?([\d.]+) ?per 1 million", k + "_free", k); out[k + "_free"] *= 1e6
    elif which == "detect": num(r"language detection and text translation by using the NMT model First ([\d,]+) characters.{0,200}?per month \$([\d.]+) / 1,000,000", "detect_free", "detect")
    else: num(r"search list (\d+) quota per day", "yt_limit")
    for k, v in out.items():
        if not PRICE[k] / 10 <= v <= PRICE[k] * 10: raise ValueError(f"{k} looks wrong: {v}")
        out[k] = int(v) if v == int(v) else v
    return out
def _get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=15) as r: return r.read(3_000_000).decode("utf8", "replace")
def check(get=_get):
    """Compare our prices with the official pages. A page that can't be read changes nothing and is named on the admin page."""
    if not CHECKING.acquire(blocking=False): return
    try:
        new, bad = {}, []
        for k, (name, url, _) in PAGES.items():
            try: new.update(read_prices(k, get(url)))
            except Exception as e: bad.append(name); print("price check:", name, repr(e)[:150], flush=True)
        with LOCK:
            U["log"] = ([dict(day=day(), what=k, was=PRICE[k], now=v) for k, v in new.items() if v != PRICE[k]] + U["log"])[:40]
            PRICE.update(new); U["tried"], U["bad"] = day(), bad
            if not bad: U["checked"] = day()
            U["prices"] = dict(PRICE)
        save()
    finally: CHECKING.release()
def weekly():
    while True:
        last = U["tried"] or U["checked"]
        if time.time() - calendar.timegm(time.strptime(last, "%Y-%m-%d")) > 7.5 * 86400: check()
        time.sleep(3600)

def table():
    """Every day and service as a spreadsheet file."""
    o = io.StringIO(); w = csv.writer(o); w.writerow(["Day", "Service", "Calls", "Failed calls", "Tokens in", "Tokens out", "Characters", "Estimated cost (USD)"])
    with LOCK:
        for m, c in sorted(U["old"].items()): w.writerow([m, NAMES["claude"] + " (before daily counting)", "", "", "", "", "", f"{c:.6f}"])
        for d, v in sorted(U["days"].items()):
            for s, x in v.items(): w.writerow([d, NAMES.get(s, s), x.get("n", 0), x.get("err", 0), x.get("tin", 0), x.get("tout", 0), x.get("ch", 0), f'{x.get("cost", 0):.6f}'])
    return o.getvalue()
def api(b):
    if b.get("do") == "check": check()
    if b.get("do") == "csv": return {"csv": table()}
    now_, m = day(), b.get("month")
    with LOCK:
        months = {}
        for d, v in U["days"].items():
            x = months.setdefault(d[:7], [0, 0])
            for s, y in v.items(): x[s != "claude"] += y.get("cost", 0)
        for k, c in U["old"].items(): months.setdefault(k, [0, 0])[0] += c
        months.setdefault(now_[:7], [0, 0])
        if m not in months: m = now_[:7]
        return json.loads(json.dumps(dict(today=now_, month=m, months=sorted(([k, *v] for k, v in months.items()), reverse=True), days={d: v for d, v in U["days"].items() if d.startswith(m)}, old=U["old"].get(m, 0),
            since=U["since"], names=NAMES, price=PRICE, checked=U["checked"], tried=U["tried"], bad=U["bad"], log=U["log"][:10], pages=[[a, c] for a, _, c in PAGES.values()])))
