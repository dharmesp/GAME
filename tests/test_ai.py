"""✨ Ask AI, against a stand-in for Claude (no key, no cost).  python tests/test_ai.py"""
import json, os, subprocess, sys, tempfile, time, urllib.error, urllib.request
from pathlib import Path
R = Path(__file__).resolve().parent; sys.path[:0] = [str(R.parent), str(R)]
import fake_claude
os.environ.update(DATA_DIR=tempfile.mkdtemp(), NO_WARM="1", ANTHROPIC_BASE_URL=fake_claude.start()); os.environ.pop("ANTHROPIC_API_KEY", None)
import ai, server as S
def no(b, why):
    try: S.ai_api(b); raise AssertionError(f"should be refused: {b}")
    except S.Oops as e: assert why in str(e), e
def ask(game, text, **k):
    S.ai_api({"do": "ask", "game": game, "text": text, **k})
    for _ in range(100):
        r = S.ai_api({"do": "get"})
        if r["job"]["state"] != "running": return r
        time.sleep(.05)
    raise AssertionError("never finished")
# every game with questions has its explanation, examples and fields that make a valid line
for g in S.GAMES:
    if not g["file"]: assert g["id"] not in ai.GUIDE; continue
    d = S.content_api({"game": g["id"]})["guide"]; assert d["rules"] and len(d["about"]) > 40 and len(d["ex"]) >= 3, g["id"]
    sc = ai.schema(g["id"])["properties"]["changes"]["items"]; assert set(sc["required"]) == set(sc["properties"]) and sc["additionalProperties"] is False
    line = ai.to_line(g["id"], {k: f"{k} x" for k, _ in ai.GUIDE[g["id"]]["f"] if k != "flag"}); it = S.parse_line(line, S.ckind(g)); assert not S.line_err(line, S.ckind(g)) and it["a"], (g["id"], line)
    if g["id"] == "kahevat": assert it["en"]["right x"] == "en_right x"
assert ai.to_line("kbc", dict(question="# a | b", right="points: 5", wrong1="x", wrong2="y", wrong3="z", note=""), "o | p | q | r | s | n | points: 300 | img: flag:jp") == "a / b | points - 5 | x | y | z | points: 300 | img: flag:jp"
# the key: checked, kept on the server, only its end is shown
no({"do": "ask", "game": "world", "text": "x"}, "key"); no({"do": "key", "key": "hello"}, "sk-ant"); no({"do": "key", "key": "sk-ant-admin-1"}, "sk-ant"); no({"do": "key", "key": "sk-ant-api-bad"}, "not accept")
r = S.ai_api({"do": "key", "key": " sk-ant-api-good "}); assert r["key_set"] and r["key_hint"] == "…good" and "sk-ant-api" not in json.dumps(r) and "sk-ant" not in json.dumps(S.voice_api({"do": "get"}))
no({"do": "ask", "game": "tambola", "text": "x"}, "no questions"); no({"do": "ask", "game": "world", "text": " "}, "Type what")
# suggestions are checked, and nothing is saved until the owner ticks them
g = S.G["world"]; was = S.read_raw(g); r = ask("world", "SPACE please"); j = r["job"]
assert [(c["op"], c["pack"], c["new"]) for c in j["changes"]] == [("add", "Space", True), ("add", "Space", True), ("add", was[0]["name"], False), ("change", was[0]["name"], False), ("remove", was[0]["name"], False)], j
assert j["changes"][0]["line"].endswith("A / fact") and j["changes"][2]["line"].endswith("img: flag:jp") and "img: flag:jp" in j["changes"][3]["line"], "a changed flag question keeps its picture"
assert len(j["left"]) == 4 and S.read_raw(g) == was and abs(j["cost"] - .14) < 1e-9 and r["spend"] == .14, (j["left"], r["spend"])
h, b = fake_claude.SEEN[-1]; h = {k.lower(): v for k, v in h.items()}
assert b["model"] == "claude-opus-5-6" and h["anthropic-version"] == "2026-10-21" and h["x-api-key"] == "sk-ant-api-good" and not {"temperature", "top_p", "tool_choice", "thinking"} & set(b) and "1.1 " in b["messages"][0]["content"] and "jp" in b["system"]
r = ask("world", "SPACE again", again=1); assert "<last_suggestion>" in fake_claude.SEEN[-1][1]["messages"][0]["content"]; j = r["job"]
no({"do": "save", "id": j["id"], "pick": []}, "Tick"); no({"do": "save", "id": "old", "pick": [0]}, "gone")
r = S.ai_api({"do": "save", "id": j["id"], "pick": [0, 3, 4]}); new = S.read_raw(g); assert r["job"]["saved"] == 3
assert new[-1]["name"] == "Space" and len(new[-1]["lines"]) == 1 and new[0]["lines"][0].startswith("Zz question 6") and len(new[0]["lines"]) == len(was[0]["lines"]) - 1 and new[1:-1] == was[1:] and "Space" in S.load_packs(g)
no({"do": "save", "id": j["id"], "pick": [1]}, "gone"); S.ai_api({"do": "undo", "id": j["id"]}); assert S.read_raw(g) == was, "undo brings everything back"
# a line the owner edited meanwhile is left alone, and undo never overwrites newer edits
j = ask("world", "SPACE")["job"]; p = S.read_raw(g); p[0]["lines"][0] = "Mine? | a | b | c | d"; S.save_raw(g, p); S.ai_api({"do": "save", "id": j["id"], "pick": [0, 3]}); assert S.read_raw(g)[0]["lines"][0].startswith("Mine?")
p = S.read_raw(g); p[0]["lines"].append("Mine too? | a | b | c | d"); S.save_raw(g, p); no({"do": "undo", "id": j["id"]}, "changed since")
j = ask("kahevat", "KAHEVAT")["job"]; assert len(j["changes"]) == 1 and "en: Zz in English ; A , x ; B" in j["changes"][0]["line"] and "english missing" in j["left"][0], j
# trouble at Claude's end
assert ask("kbc", "BUSY SPACE")["job"]["state"] == "done", "a busy answer is tried again"
for w, m in (("REFUSE", "declined"), ("LONG", "fewer"), ("BROKE", "credit")): j = ask("kbc", w)["job"]; assert j["state"] == "error" and m in j["error"], j
u = S.usage.api({})["days"][S.usage.day()]["claude"]; assert u["n"] == len(fake_claude.SEEN) - 1 and u["err"] == 3 and u["tin"] == 10000 * (u["n"] - 1) and abs(u["cost"] - .14 * (u["n"] - 1)) < 1e-6, (u, len(fake_claude.SEEN))   # one busy answer was tried again; the one without credit cost nothing
r = S.ai_api({"do": "clearkey"}); assert not r["key_set"]
# only the owner's PIN opens it: not a customer's login, not nobody
srv = subprocess.Popen([sys.executable, str(R.parent / "server.py")], env={**os.environ, "PORT": "8764", "ADMIN_PIN": "123456", "NO_BROWSER": "1"}, stdout=subprocess.DEVNULL)
def call(path, b):
    for _ in range(60):
        try: return 200, json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8764" + path, json.dumps(b).encode()), timeout=10))
        except urllib.error.HTTPError as e: return e.code, json.load(e)
        except OSError: time.sleep(.1)
try:
    own = {"pin": "123456"}; assert call("/api/ai", {**own, "do": "get"})[1]["key_set"] is False
    room = call("/api/customer", {**own, "do": "new", "email": "a@example.com", "name": "C", "exp": S.now() + 9_000_000})[1]; code, rm = room["code"], room.get("room")
    rooms = call("/api/rooms", own)[1]["rooms"]; cu = next(r for r in rooms if r.get("cust")); login = call("/api/login", {"email": "a@example.com", "code": cu["cust"]["code"]}); assert login[0] == 200, login
    host = {"host": login[1].get("key") or login[1].get("host"), "room": cu["code"]}; assert host["host"], login
    r = call("/api/usage", own); assert r[0] == 200 and r[1]["price"]["std"] == 4, r   # costs are for the owner only
    for b in (host, {}):
        for do in ("get", "csv", "check"): r = call("/api/usage", {**b, "do": do}); assert r[0] != 200 and "price" not in r[1], (b, do, r)
    for b in (host, {}, {"pin": "1"}):
        for do in ("get", "ask", "key", "save"): assert call("/api/ai", {**b, "do": do, "game": "kbc", "text": "x"})[0] == 400 or b == {"pin": "1"}, (b, do)
finally: srv.terminate()
print("ALL PASSED")
