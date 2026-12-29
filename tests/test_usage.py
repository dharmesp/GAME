"""API use and costs: counting, free allowances, price pages, who may see it.  python tests/test_usage.py"""
import calendar, csv, io, json, os, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); import usage as U
D = Path(tempfile.mkdtemp()); U._timer = object()   # no background saving here
U.start(D, {"2026-12": 1.5}); t0 = U.day(); near = lambda a, b: abs(a - b) < 1e-6
# California days, winter and summer, and the hours the clock changes
f = lambda *a: time.strftime("%Y-%m-%d %H", U.pt(calendar.timegm((*a, 0, 0))))
assert f(2026, 12, 29, 7) == "2026-12-28 23" and f(2026, 7, 1, 7) == "2026-07-01 00" and f(2027, 3, 14, 9) == "2027-03-14 01" and f(2027, 3, 14, 10) == "2027-03-14 03" and f(2026, 11, 1, 8) == "2026-11-01 01" and f(2026, 11, 1, 9) == "2026-11-01 01" and f(2026, 11, 1, 10) == "2026-11-01 02"
# Claude: by tokens; a failed answer that used tokens still counts
assert near(U.claude("claude-opus-5-6", 10000, 5000), .14) and near(U.claude("claude-opus-4-8", 1000, 1000, ok=False), .03) and U.claude("claude-opus-5-6", 0, 0, ok=False) == 0
x = U.U["days"][t0]["claude"]; assert (x["n"], x["err"], x["tin"], x["tout"]) == (3, 2, 11000, 6000) and near(x["cost"], .17)
# Google: nothing until the month's free letters are gone, then only what is over; each voice group has its own allowance
U.hit("v_std", 3_999_990); assert U.month_sum("v_std", "cost") == 0
U.hit("v_std", 1010); assert near(U.month_sum("v_std", "cost"), 1000 * 4 / 1e6); U.hit("v_std", 500); assert near(U.month_sum("v_std", "cost"), 1500 * 4 / 1e6)
U.hit("v_neural2", 900_000); U.hit("detect", 600_000); U.hit("v_std", ok=False); U.hit("script"); assert U.month_sum("v_neural2", "cost") == 0 and near(U.month_sum("detect", "cost"), 2) and U.month_sum("v_std", "err") == 1
U.U["days"]["2020-01-05"] = {"v_std": {"n": 1, "ch": 9e9}}; U.hit("v_studio", 5); assert near(U.month_sum("v_std", "cost"), .006), "another month's letters don't count"
assert [U.voice_kind(v) for v in ("", "gu-IN-Standard-A", "hi-IN-Wavenet-B", "en-IN-Neural2-A", "gu-IN-Chirp3-HD-Aoede", "en-US-Studio-O", "New")] == ["v_std"] * 3 + ["v_neural2", "v_chirp", "v_studio", "v_chirp"]
for _ in range(3): U.hit("yt")
assert U.today("yt") == 3
# the price pages, cut from the real ones on 2026-12-29
PG = {"claude": "| Claude Opus 5.6 | $4 / MTok | $5 / MTok | $8 / MTok | $0.20 / MTok<sup>2</sup> | $20 / MTok | | Claude Opus 5.5 | $4 / MTok | | Claude Opus 4.8 | $5 / MTok | $6.25 / MTok | $10 / MTok | $0.50 / MTok | $25 / MTok | | Claude Opus 5.6 | $2 / MTok | $10 / MTok |",
      "text-to": "<td>Chirp 3: HD voices (sku:F977-2280-6F1B)</td><td>0 to 1 million characters</td><td>US$0.00003 per character (US$30 per 1 million characters)</td> WaveNet voices (sku:9D01-5995-B545) 0 to 4 million characters US$0.000004 per character (US$4per 1 million characters) Studio voices (sku:84AB-48C0-F9C3) 0 to 1 million characters US$0.00016 per character (US$160 per 1 million characters) Standard voices (sku:9D01-5995-B545) 0 to 4 million characters US$0.000004 per character (US$4 per 1 million characters) Neural2 voices (sku:FEBD-04B6-769B) 0 to 1 million characters US$0.000016 per character (US$16 per 1 million characters)",
      "translate": "language detection and text translation by using the NMT model First 500,000 characters * per month Free (applied as $10 credit every month)† - - 500,000 to 1 billion characters * per month $20.00 / 1,000,000 byte $18.00 / 1,000,000 byte", "youtube": "search list 100 quota per day. Each call costs 1 quota."}
get = lambda u: next(v for k, v in PG.items() if k in u); was = dict(U.PRICE); U.check(get); assert U.PRICE == was and not U.U["bad"] and not U.U["log"] and U.U["checked"] == t0
PG["claude"] = PG["claude"].replace("$20 /", "$22 /"); cost = U.month_sum("claude", "cost"); U.check(get)
assert U.PRICE["opus56_out"] == 22 and [(l["what"], l["was"], l["now"]) for l in U.U["log"]] == [("opus56_out", 20, 22)] and U.month_sum("claude", "cost") == cost, "the past keeps its old price"
PG["claude"] = PG["claude"].replace("$22 /", "$2200 /"); PG["youtube"] = "moved"; U.U["checked"] = "2026-12-30"; U.check(get)
assert U.U["bad"] == ["Claude", "YouTube search"] and U.PRICE["opus56_out"] == 22 and U.PRICE["yt_limit"] == 100 and U.U["checked"] == "2026-12-30", "an odd page changes nothing"
# what the admin page gets, the spreadsheet, and that all of it survives a restart
a = U.api({}); assert a["month"] == t0[:7] and list(a["days"]) == [t0] and near(a["months"][0][1], .17 + a["old"]) and a["months"][-1][0] == "2020-01" and U.api({"month": "2020-01"})["month"] == "2020-01" and U.api({"month": "x"})["month"] == t0[:7]
R = list(csv.reader(io.StringIO(U.api({"do": "csv"})["csv"]))); assert len({len(r) for r in R}) == 1 and any(r[1] == "YouTube search" and r[2] == "3" for r in R)
U.save(); k = json.dumps(U.U); U.U.update(days={}, old={}, log=[]); U.PRICE["opus56_out"] = 1; U.start(D, {"2026-12": 99}); assert json.dumps(U.U) == k and U.PRICE["opus56_out"] == 22
(D / "usage.json").write_text("{bad"); U.U["days"] = {}; U.start(D); assert (D / "usage.damaged").exists()
print("ALL PASSED")
