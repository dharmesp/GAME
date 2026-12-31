"""How hard the server is working, for "System load" in the owner's menu. Only in memory: a sample every 10 seconds, kept for an hour. No names or addresses here."""
import collections, os, threading, time
LIMIT = 250   # open connections Fly lets in at once: hard_limit in fly.toml (the tests check that they match)
STEP, KEEP = 10, 360
LOCK = threading.Lock(); START = time.time()
N = dict(open=0, peak=0, req=0, err=0, ms=0.0, slow=0.0, timed=0)   # since the last sample
HIST = collections.deque(maxlen=KEEP)   # (time, most connections, cpu %, memory MB, requests, errors, average ms, slowest ms)
def begin():
    with LOCK: N["open"] += 1; N["req"] += 1; N["peak"] = max(N["peak"], N["open"])
    return time.time()
def done(t0, waits, bad=False):
    """waits: a request that stays open on purpose until there is news; how long it took says nothing about the server."""
    with LOCK:
        N["open"] -= 1; N["err"] += bad
        if not waits: d = (time.time() - t0) * 1000; N["ms"] += d; N["timed"] += 1; N["slow"] = max(N["slow"], d)
def _cpu():
    """(busy, total) so far: of the whole machine on Linux, of this program elsewhere."""
    try:
        with open("/proc/stat") as f: v = [int(x) for x in f.readline().split()[1:9]]
        return sum(v) - v[3] - v[4], sum(v)
    except (OSError, ValueError, IndexError): return time.process_time(), time.time() * (os.cpu_count() or 1)
def memory():
    """(used, total) in MB, or (None, None) where that isn't known."""
    try:
        with open("/proc/meminfo") as f: m = {x.split(":")[0]: int(x.split()[1]) for x in f}
        return round((m["MemTotal"] - m["MemAvailable"]) / 1024), round(m["MemTotal"] / 1024)
    except (OSError, ValueError, KeyError, IndexError): return None, None
_last = [_cpu()]
def sample():
    c = _cpu(); (a, b), _last[0] = _last[0], c; cpu = max(0, min(100, 100 * (c[0] - a) / (c[1] - b))) if c[1] > b else 0
    with LOCK:
        HIST.append((int(time.time() * 1000), N["peak"], round(cpu, 1), memory()[0], N["req"], N["err"], round(N["ms"] / N["timed"], 1) if N["timed"] else 0, round(N["slow"])))
        N.update(peak=N["open"], req=0, err=0, ms=0.0, slow=0.0, timed=0)
def run():
    while True:
        time.sleep(STEP)
        try: sample()
        except Exception as e: print("load:", repr(e))
def start(): threading.Thread(target=run, daemon=True).start()
def view():
    with LOCK: h = list(HIST); n = N["open"]
    k = 3 if len(h) > 60 else 1   # the first ten minutes in full, then three samples to a point
    last = h[-6:]; used, total = memory(); avg = lambda i: sum(x[i] for x in last) / len(last) if last else 0
    return dict(open=n, limit=LIMIT, cpu=round(avg(2)), mem=used, mem_all=total, rpm=round(sum(x[4] for x in last) * 60 / (len(last) * STEP)) if last else 0, err=sum(x[5] for x in h), ms=round(avg(6)), slow=max((x[7] for x in last), default=0),
                peak=max([n, *(x[1] for x in h)]), up=int((time.time() - START) * 1000), hist=[[max(x[0] for x in h[i:i + k]), max(x[1] for x in h[i:i + k]), round(max(x[2] for x in h[i:i + k]))] for i in range(0, len(h), k)])
