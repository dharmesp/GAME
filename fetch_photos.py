"""Downloads freely licensed paintings and statues of the epic characters (Wikimedia Commons) into public/avatars.
Run once:  python fetch_photos.py      Credits are written to public/avatars/CREDITS.txt"""
import json, re, time, urllib.parse, urllib.request
from pathlib import Path
ROOT = Path(__file__).parent; OUT = ROOT / "public" / "avatars"; OUT.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "FamilyGameNight/1.0"}
def slug(n): return re.sub(r"[^a-z0-9]+", "-", n.lower()).strip("-")
def get(url): 
    for wait in (20, 60, 90, 0):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read()
        except Exception:
            if not wait: raise
            time.sleep(wait)
def api(host, **q): return json.loads(get(f"https://{host}/w/api.php?" + urllib.parse.urlencode({"action": "query", "format": "json", "formatversion": 2, **q})))
def main():
    want = {}
    for line in (ROOT / "content/avatars.txt").read_text("utf8").splitlines():
        if line.strip() and not line.startswith("#"):
            p = [x.strip() for x in line.split("|")]
            if len(p) > 2 and p[2] == "-": continue   # emoji only
            want[p[0]] = p[2] if len(p) > 2 else p[0]
    old = OUT / "CREDITS.txt"
    credits = [l for l in old.read_text("utf8").splitlines() if ": " in l and l.split(": ")[0] in want] if old.exists() else []
    done = {l.split(": ")[0] for l in credits if (OUT / (slug(l.split(": ")[0]) + ".jpg")).exists()}
    credits = [l for l in credits if l.split(": ")[0] in done]; titles = [x for x in want.items() if x[0] not in done]
    for name, title in titles:
        try:
            pg = api("en.wikipedia.org", prop="pageimages", piprop="thumbnail|name", pithumbsize=330, pilicense="free", redirects=1, titles=title)["query"]["pages"][0]
            info = api("commons.wikimedia.org", prop="imageinfo", iiprop="extmetadata|url", titles="File:" + pg["pageimage"])["query"]["pages"][0]["imageinfo"][0]
            m = info["extmetadata"]; val = lambda k: re.sub(r"<[^>]+>|\s+", " ", m.get(k, {}).get("value", "")).strip()
            f = OUT / (slug(name) + ".jpg")
            if not f.exists(): f.write_bytes(get(pg["thumbnail"]["source"]))
            credits.append(f"{name}: {val('Artist') or 'unknown'}, {val('LicenseShortName')}, {info['descriptionurl']}"); print("ok  ", name)
        except Exception as e: print("miss", name, "-", e)
        time.sleep(4)
    (OUT / "CREDITS.txt").write_text("Pictures of the epic characters, from Wikimedia Commons (cropped on screen).\n\n" + "\n".join(credits), "utf8")
if __name__ == "__main__": main()
