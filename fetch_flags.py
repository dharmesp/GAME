"""Downloads the country flags used by the World Tour questions into public/flags.
Run after adding a flag:  python fetch_flags.py
Flags come from flagcdn.com (Flagpedia), drawn from Wikimedia Commons. National flags are public domain."""
import re, time, urllib.request
from pathlib import Path
ROOT = Path(__file__).parent; OUT = ROOT / "public" / "flags"; OUT.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "FamilyGameNight/1.0"}

def get(url):
    for wait in (5, 20, 0):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read()
        except Exception:
            if not wait: raise
            time.sleep(wait)

def main():
    lines = [l for f in (ROOT / "content").glob("*.txt") for l in f.read_text("utf-8-sig").splitlines() if not l.startswith("#")]
    codes = sorted({c for l in lines for c in re.findall(r"img:\s*flag:([a-z]{2}(?:-[a-z]{2,3})?)", l)})
    new = 0
    for c in codes:
        f = OUT / f"{c}.svg"
        if f.exists(): continue
        try: data = get(f"https://flagcdn.com/{c}.svg")
        except Exception as e: print("could not get", c, e); continue
        if not data.lstrip().startswith((b"<svg", b"<?xml")): print("not an SVG:", c); continue
        f.write_bytes(data); new += 1; print("got", c)
    (OUT / "CREDITS.txt").write_text(
        "Country flags from flagcdn.com (Flagpedia.net), drawn from Wikimedia Commons.\n"
        "National flags are in the public domain.\n\n" + "\n".join(f"{c}.svg" for c in codes) + "\n", "utf8")
    print(f"{new} new, {len(codes)} flags in all")

if __name__ == "__main__": main()
