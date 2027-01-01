"""Plays every game with simulated players.  python tests/test_games.py"""
import json, os, random, re, subprocess, sys, tempfile, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R)); PORT = 8765; B = f"http://127.0.0.1:{PORT}"
os.environ["DATA_DIR"] = tempfile.mkdtemp(); os.environ["NO_WARM"] = "1"
import server as S
def call(path, b=None):
    q = urllib.request.Request(B + path, json.dumps(b).encode() if b is not None else None, {"Content-Type": "application/json"})
    try: return json.load(urllib.request.urlopen(q, timeout=30))
    except urllib.error.HTTPError as e: return {"http": e.code, **json.load(e)}
# answer matching
MUH = {"Naach na": dict(q="Naach na", a="aangan tedha"), "Chor ni": dict(q="Chor ni", a="તણખલું (tankhlu)", alt=["tankhlu", "tinku"]),
       "Gharda": dict(q="Gharda", a="ગાડાં વાળે (gada vale)", alt=["gaada vale"]), "Dali dali": dict(q="Dali dali", a="ઢાંકણીમાં (dhankni ma)", alt=["kuldi ma"]),
       "Vave tevu": dict(q="Vave tevu", a="લણે (lane)", alt=["lano"])}
def it(g, key): return MUH[key] if g == "muhavara" else next(i for v in S.load_packs(S.G[g]).values() for i in v if key in i["q"] or key == i["a"])
for g, key, text, want in [("muhavara", "Naach na", "Aangan tedaa", 2), ("muhavara", "Naach na", "आंगन टेढ़ा", 2), ("muhavara", "Chor ni", "તણખલું", 2), ("muhavara", "Chor ni", "tankhalu", 2),
    ("muhavara", "Gharda", "gaada vaale", 2), ("muhavara", "Gharda", "bavaliye", 0), ("muhavara", "Dali dali", "ઢાંકણીમાં", 2), ("emoji", "3 Idiots", "three idiots", 2), ("song", "Tujhe Dekha To", "tujhe dekha toh", 2),
    ("song", "Chaiyya Chaiyya", "chaiya chaiya", 2), ("song", "Happy", "sad", 0), ("draw", "Samosa", "somosa", 2), ("draw", "Diya", "dog", 0), ("bluff", "octopus", "brains", 0), ("song", "Jai Ho", "jay ho", 2), ("muhavara", "Vave tevu", "લણે (lane)", 2), ("muhavara", "Vave tevu", "lane", 2), ("muhavara", "Vave tevu", "લણે", 2)]:
    got = S.judge(text, it(g, key)); assert got == want, (text, got, want)
for g in S.GAMES:
    for name, pk in S.load_packs(g).items():
        for x in pk:
            if g["kind"] == "order": assert len(x["seq"]) == 4 and len({y.casefold() for y in x["seq"]}) == 4, x
            if g["kind"] == "choice": assert len(x["wrong"]) == 3 and len({x["a"], *x["wrong"]}) == 4, x
            assert x["a"], x
        assert len({x["key"] for x in pk}) == len(pk), ("duplicate", g["id"], name)
for g in S.GAMES:   # the note is the meaning, never one of the options
    if S.ckind(g) == "choice":
        for v in S.load_packs(g).values():
            for x in v: assert "alt" not in x and x["note"] not in x["wrong"], (g["id"], x)
kp = S.load_packs(S.G["kahevat"]); ks = [x for v in kp.values() for x in v]; assert len(ks) >= 140 and len({x["key"] for x in ks}) == len(ks), len(ks)
for x in ks: assert not S.GU_RE.search(x["q"]) or (set(x["en"]) == {x["q"], x["a"], *x["wrong"]} and len(set(x["en"].values())) == 5 and x["note"]), ("every Gujarati line has its English", x)
for _ in range(300):
    t = S.make_ticket(); assert all(sum(map(bool, r)) == 5 for r in t) and all(any(r[c] for r in t) for c in range(9))
# voice: language sense, what is spoken, MP3 length, and the reading phase (made-up clips, no internet)
for t, hint, want in [("ચોરની દાઢીમાં... (Chor ni dadhi ma)", "gu", "gu"), ("Diva tale andharu", "gu", "gu"), ("have khali Thums Up pive", "gu", "gu"),
                      ("Someone gets defensive before anyone accuses them.", "gu", "en"), ("Kitne aadmi the?", "hi", "hi"), ("Garba", "en", "en")]:
    assert S.lang_of(t, hint) == want, (t, S.lang_of(t, hint))
assert S.speak_text("ચોરની દાઢીમાં... (Chor ni dadhi ma)", "gu") == "ચોરની દાઢીમાં..."
assert S.mp3_ms(bytes([0xFF, 0xF3, 0x44, 0xC4]) + bytes(3996)) == 1000  # MPEG-2 layer III, 32 kbps: 4000 bytes = 1 s
S.SET.update(google_key="test", tts=True); S.VC["tr"]["gu"]["tankhlu"] = "તણખલું"
for d in (S.G["kbc"], S.G["kahevat"], S.G["muhavara"], S.G["emoji"]):
    for pk, items in S.load_packs(d).items():
        for x in items:
            for t in S.item_texts(d["id"], x):
                l = S.lang_of(t, S.lang_hint(d["id"], pk)); k = S.clip_key(S.speak_text(t, l), l); S.VC["ms"][k] = 1200; (S.VOICE / (k + ".mp3")).write_bytes(b"x")
with S.CV:
    vr = S.new_room("Voice"); vr["players"]["p1"] = dict(id="p1", token="t", name="A", av=S.load_avatars()[0]["id"], team=None, score=0, seen=S.now(), fifty=True)
    vr["voice"] = False; S.start_game(vr, "kbc", None, 2); S.advance(vr); vg = vr["game"]   # voice off: options pop in on the TV, 1.5 s apart, no clips
    assert vg["phase"] == "read" and vg["say"] == [] and vg["steps"] == [3000, 4000, 5000, 6000] and vg["ends"] == vg["read0"] + 6900, vg.get("steps")
    assert S.view(vr, "tv", None, "")["game"]["steps"] and S.play(vr, vr["players"]["p1"], {"do": "pick", "o": 0, "uid": vg["uid"]}) is not None and not vg["ans"], "no answers until all options are shown"
    S.advance(vr); assert vg["phase"] == "play"
    vr["voice"] = True
    for gid in ("kbc", "kahevat"):
        S.start_game(vr, gid, None, 3); S.advance(vr); vg = vr["game"]
        assert vg["phase"] == "read" and len(vg["say"]) == 5 and vg["ends"] >= vg["read0"] + 5 * 1200, (gid, vg["phase"])
        v = S.view(vr, "tv", None, ""); assert v["game"]["say"] and "a" not in v["game"] and S.view(vr, "player", vr["players"]["p1"], "")["game"].get("say") is None
        assert S.play(vr, vr["players"]["p1"], {"do": "pick", "o": 0, "uid": v["game"]["uid"]}) == {} and not vg["ans"], "no answers while reading"
        S.advance(vr); assert vg["phase"] == "play" and vg["ends"] > S.now()
    S.start_game(vr, "emoji", None, 2); S.advance(vr); assert vr["game"]["phase"] == "read" and len(vr["game"]["say"]) in (1, 5), "emoji prompt is read (then the four films, once recorded)"
assert S.kind(vr["game"]) == "choice" and len(S.item(vr["game"])["opts"]) == 4 and S.item(vr["game"])["a"] in S.item(vr["game"])["opts"], "emoji shows four choices"
S.SET.update(google_key="", tts=True); S.ROOMS.pop(vr["code"])
print("ok voice and reading phase")
# rooms look after themselves: phones that are away leave, come back with their points, and an empty game stops
rn = S.now; ck = [rn()]; S.now = lambda: ck[0]; S.BOOT = 0
def pl(r, i, **k): p = r["players"][f"q{i}"] = dict(id=f"q{i}", token=f"t{i}", name=f"Zz-{i}", av=S.load_avatars()[i]["id"], team=None, score=0, seen=ck[0], fifty=True); p.update(k); return p
def late(r, ms, *on):
    ck[0] += ms
    for p in on: r["players"][p]["seen"] = ck[0]
    S.tidy(r)
with S.CV:
    r = S.new_room("Tidy"); a, b, c = (pl(r, i) for i in range(3)); S.start_game(r, "kbc", None, 5); S.advance(r); S.advance(r); a["score"] = 70; g = r["game"]
    late(r, 299000, "q1", "q2"); assert len(r["players"]) == 3; late(r, 2000, "q1", "q2"); assert set(r["players"]) == {"q1", "q2"} and r["game"] is g and S.view(r, "admin", None, "")["away"] == 1 and "Zz-0" not in json.dumps(S.view(r, "tv", None, ""))
    assert S.by_token(r, "nope") is None and S.by_token(r, None) is None and S.by_token(r, "t0") is a and a["score"] == 70 and not r["away"] and "newstar" not in a, "back with the points"
    a["seen"] -= 400000; late(r, 1000, "q1", "q2"); av = a["av"]; pl(r, 7, av=av); a["team"] = "old"; S.by_token(r, "t0"); assert a["av"] != av and len({p["av"] for p in r["players"].values()}) == 4 and a["team"] is None and S.view(r, "player", a, "")["me"]["newstar"], "somebody else has the star now"
    late(r, 301000); assert r["game"] is None and not r["players"] and len(r["away"]) == 4 and r["queue"][0] == dict(id="kbc", pack=None, n=5), "nobody left: back to the lobby, the game waits in the line-up"
    S.start_game(r, "kbc", None, 3); assert a["score"] == 0, "a new game starts everyone from 0, also who is away"; S.tidy(r); late(r, 299000); assert r["game"]; late(r, 2000); assert r["game"] is None, "a game with no phones at all stops too"
    # a break doesn't start a game for nobody; paused games and the finale wait longer; the winners stay together
    r["queue"] = [dict(id="kbc", pack=None, n=3)]; pl(r, 1); r["brk"] = 600000; S.start_rest(r); late(r, 301000); assert r["rest"] is None and r["game"] is None and len(r["queue"]) == 1
    r["queue"] = []; pl(r, 1); pl(r, 2); S.start_game(r, "tambola", None, 1); S.advance(r); r["game"]["paused"] = True; late(r, 1200000); assert r["game"] and len(r["players"]) == 2; late(r, 700000); assert r["game"] is None and r["queue"][0]["id"] == "tambola"
    r["queue"] = []; r["away"] = {}; x = pl(r, 1, score=5); pl(r, 2); S.start_game(r, "kbc", None, 1); S.end_game(r); late(r, 400000, "q2"); assert len(r["players"]) == 2, "the podium stays whole"; late(r, 301000); assert r["game"] is None and not r["players"]
    x["score"] = 5; S.admin(r, {"do": "set", "finale": True}); assert set(r["players"]) == {"q1"} and r["finale"]; S.tidy(r); assert r["players"] and r["finale"], "scorers are in the finale with the phone in a pocket"; late(r, 1900000); assert not r["finale"] and not r["players"]
    # players start the games
    r["away"] = {}; r["brk"] = 0; r["auto"] = False; a, b = pl(r, 0), pl(r, 1); go = lambda p, gid: S.play(r, p, {"do": "go", "game": gid}); L = S.can_start(r)["games"]; assert "kbc" in L and "snakes" in L and not {"antakshari", "puran", "whoami"} & set(L)
    assert "needs 3" in go(a, "bluff")["msg"] and "msg" in go(a, "puran") and "msg" in go(a, None) and r["game"] is None
    assert go(a, "kbc") == {"ok": 1} and r["game"]["by"] == "q0" and r["game"]["ends"], "runs by itself, autopilot off"; g = r["game"]; assert go(b, "emoji") == {"msg": ""} and r["game"] is g and S.view(r, "player", b, "")["go"] is None and S.view(r, "tv", None, "")["game"]["by"] == "q0"
    for _ in range(200):
        if g["phase"] == "end": break
        assert g["ends"], g["phase"]; S.advance(r)
    assert g["phase"] == "end" and "winners" in go(a, "kbc")["msg"]; ck[0] += 21000; r["queue"] = [dict(id="emoji", pack=None, n=2), dict(id="kbc", pack=None, n=2)]
    assert S.can_start(r) == dict(next="emoji", pack=None) and "changed" in go(a, "kbc")["msg"] and go(a, "emoji") == {"ok": 1} and r["game"]["id"] == "emoji" and len(r["queue"]) == 1
    # a wait before the next game can be skipped by any player, but not one the host paused
    r["game"] = None; r["queue"] = [dict(id="kbc", pack=None, n=2)] * 3; r["brk"] = 600000; S.start_rest(r); assert S.can_start(r) == dict(next="kbc", pack=None, skip=1); S.rest_pause(r, True); assert S.can_start(r) is None and "paused" in go(b, "kbc")["msg"]; S.rest_pause(r, False)
    assert go(b, "kbc") == {"ok": 1} and not r["rest"] and go(a, "kbc") == {"msg": ""} and len(r["queue"]) == 2; v = S.view(r, "tv", None, "")["game"]; assert (v["by"], v["how"]) == ("q1", "skip") and "Zz-" not in json.dumps(v), "the star, never the name"
    S.end_game(r); assert r["game"]["ends"] and S.can_start(r)["skip"] and "winners" in go(a, "kbc")["msg"]; ck[0] += 9000; assert "winners" in go(a, "kbc")["msg"], "not before the celebration is over"; ck[0] += 12000; assert go(a, "kbc") == {"ok": 1} and len(r["queue"]) == 1; r["brk"] = 0
    r["game"] = None; r["queue"] = [dict(id="antakshari", pack=None, n=2)]; assert "host" in go(a, "antakshari")["msg"] and r["game"] is None
    r["queue"] = []; S.admin(r, {"do": "set", "pstart": False}); assert S.can_start(r) is None and "host starts" in go(a, "kbc")["msg"] and "pstart" in S.HOST_SET; S.ROOMS.pop(r["code"])
S.now = rn; S.BOOT = rn(); print("ok rooms look after themselves, players start games")
# a game is over: one celebration, then the next game, or the lobby when nothing is lined up
with S.CV:
    r = S.new_room("End")
    for i in range(4): r["players"][f"q{i}"] = dict(id=f"q{i}", token=f"t{i}", name=f"Zz-{i}", av=S.load_avatars()[i]["id"], team=None, score=0, seen=S.now(), fifty=True)
    def over(auto, brk, queue): r.update(auto=auto, brk=brk, queue=[dict(id="kbc", pack=None, n=2)] * queue); S.start_game(r, "kbc", None, 2); r["game"]["game_score"] = {f"q{i}": 10 for i in range(4)}; S.end_game(r); e = r["game"]["ends"]; return e and round((e - S.now()) / 1000)
    assert over(False, 0, 0) == over(True, 0, 0) == over(True, 60000, 1) == 18 and over(False, 0, 1) is None, "one act, and a host without autopilot starts the next game"
    over(True, 0, 0); e = S.view(r, "tv", None, "")["game"]; assert e["t_up"] < e["t_act"] <= r["game"]["ends"] - 6400 - 500; r["acts"] = []; assert S.ACTN >= 20 and sorted(S.next_act(r) for _ in range(S.ACTN)) == list(range(S.ACTN)), "the TV and the phones show the same act, in random order"; over(True, 0, 0); assert "games" in S.can_start(r); S.advance(r); assert r["game"] is None; S.ROOMS.pop(r["code"])
print("ok one celebration, then on")
# the last lined-up game is over: the grand finale by itself, with the whole evening's points; any player may start it all again
with S.CV:
    r = S.new_room("Finale"); r["auto"] = False; V = lambda: S.view(r, "tv", None, ""); keys = lambda: {k: set(v) for k, v in r["used"].items()}
    for i in range(3): r["players"][f"f{i}"] = dict(id=f"f{i}", token=f"f{i}", name=f"Ff-{i}", av=S.load_avatars()[i]["id"], team=None, score=0, seen=S.now(), fifty=True)
    P = r["players"]; r["queue"] = [dict(id=x, pack=None, n=2) for x in ("kbc", "emoji")]
    def play(pts):
        g = r["game"]; g["items"] = g["items"] or [1]; seen = [x["key"] for x in g["items"]]
        for p, n in zip(("f0", "f1", "f2"), pts): P[p]["score"] += n; g["game_score"][p] = n
        r["used"][g["id"]] = list({*r["used"].get(g["id"], []), *seen}); S.end_game(r); return set(seen)
    S.advance(r); k1 = play((100, 50, 0)); S.advance(r); assert not r["finale"] and r["game"]["id"] == "emoji" and P["f0"]["score"] == 0
    k2 = play((0, 30, 90)); assert not V()["finale"]; S.advance(r); v = V(); sc = {p["id"]: p["score"] for p in v["players"]}
    assert v["finale"] and r["game"] is None and sc == {"f0": 100, "f1": 80, "f2": 90}, sc
    assert v["go"] == {"again": 2} and "moment" in S.player_start(r, P["f1"], {"again": 1})["msg"] and r["finale"]
    r["fact"]["t_act"] -= 30000; assert "msg" in S.player_start(r, P["f1"], {"game": "kbc"}) and S.player_start(r, P["f1"], {"again": 1}) == {"ok": 1}
    g = r["game"]; assert not r["finale"] and g["id"] == "kbc" and g["how"] == "again" and g["by"] == "f1" and g["ends"] and [q["id"] for q in r["queue"]] == ["emoji"] and all(S.total(p) == 0 for p in P.values())
    assert not k1 & play((10, 0, 0)); S.advance(r); assert not k2 & play((10, 0, 0)), "no question twice"; S.advance(r); assert r["finale"]; r["finale"] = False; assert {p["score"] for p in V()["players"]} == {20, 0}, "between games every screen shows the whole evening's points"
    assert S.can_start(r)["again"] == 2 and S.can_start(r)["games"], "still offered in the lobby"
    S.start_game(r, "world", None, 2); play((5, 0, 0)); S.advance(r); assert not r["finale"] and r["game"] is None, "a single game picked by somebody: back to the lobby"
    r["queue"] = [dict(id="kbc", pack=None, n=2)]; r["last"] -= S.NIGHT + 9; S.advance(r); assert S.total(P["f0"]) == 0 and r["ng"] == 0 and len(r["played"]) == 1, "another evening"
    play((5, 0, 0)); S.advance(r); assert not r["finale"], "one game is no evening"
    r["pstart"] = False; r["ng"] = 2; assert S.can_start(r) is None; S.admin(r, {"do": "set", "finale": True}); assert r["finale"] and not r["fin"]; S.ROOMS.pop(r["code"])
print("ok grand finale by itself")
# snakes and ladders: the board, the rules, whole games with a pretend clock
OLD = [[a, b, w] for a, (b, w) in {**S.LADDERS, **S.SNAKES}.items()]; GIFTS = [5, 12, 19, 24, 33, 38, 45, 53, 59, 62, 68, 75, 82, 89, 93]; boards = [S.sl_deal() for _ in range(300)]
for jumps, gifts in boards:   # every game has its own board, and every board is a fair one
    J = {a: b for a, b, _ in jumps}; ends = [x for a, b, _ in jumps for x in (a, b)]; heads = [a for a, b in J.items() if b < a]
    assert len(jumps) == 18 and len(heads) == 10 and len(set(ends)) == 36 and all(2 <= x < 100 for x in ends) and len(set(w for *_, w in jumps)) == 18, "no square twice, nothing on 1 or 100"
    assert all(S.sl_gap(a, b) >= 2 for a in heads for b in heads if a != b) and len([h for h in heads if h > 90]) >= 2 and len(gifts) == len(set(gifts)) == 15 and not set(gifts) & set(ends), gifts
    assert all((b > a) == (w in [x for _, x in S.LADDERS.values()]) for a, b, w in jumps); _, near, _ = S.sl_board(dict(jumps=jumps, gifts=gifts)); assert all(J[h] < n < 100 and n not in J for h, sq in near.items() for n in sq)
assert len({json.dumps(b) for b in boards}) == 300
clk = [S.now()]; real_now = S.now; S.now = lambda: clk[0]
def sl_room(n, old=True):   # on the classic board, unless old=False
    r = S.new_room("SL")
    for i in range(n): r["players"][f"p{i:02}"] = dict(id=f"p{i:02}", token=str(i), name=f"Zz-{i}", av=S.load_avatars()[i]["id"], team=None, score=0, seen=clk[0], fifty=True)
    S.start_game(r, "snakes", None, 5); S.advance(r); r["game"].update(jumps=OLD, gifts=GIFTS) if old else None; return r, r["game"]
def tick(r, ms=1000):
    clk[0] += ms
    for p in r["players"].values():
        if not p.get("gone"): p["seen"] = clk[0]
    S.sl_tick(r)
def set_dice(r, **d):   # these dice this turn, then move
    g = r["game"]; g["roll"] = {p: dict(d=[x[0]], t=i) for i, (p, x) in enumerate(d.items())}; S.sl_move(r)
    if g["stp"] == "cards": S.sl_walk(r)
    return g["move"]
def skip(r): clk[0] = max(clk[0], r["game"]["ends"]); [p.update(seen=clk[0]) for p in r["players"].values() if not p.get("gone")]; S.sl_tick(r)
turn0 = S.sl_turn; calm = [True]
def sl_turn(r):   # no snake waits anywhere, unless a test asks for it
    turn0(r)
    if calm[0]: r["game"]["watch"] = []
S.sl_turn = sl_turn
with S.CV:
    r, g = sl_room(4); assert g["n"] == 1 and g["turn"] == 1 and set(g["pos"].values()) == {1} and g["ends"] - clk[0] == 13000 and not any(g["hand"].values())
    do = lambda p, **k: S.play(r, r["players"][p], dict(uid=g["uid"] + "-0", turn=g["turn"], **k))
    g["hand"] = {p: [] for p in g["pos"]}; g["pos"].update(p00=1, p01=14, p02=1, p03=20)
    m = set_dice(r, p00=[3], p01=[3], p02=[3], p03=[2]); assert m["p00"] == [1, 4, [3]] and m["p01"] == [14, 17, [3]] and g["pos"]["p01"] == 17 and {p: f["up"] for p, f in g["land"].items()} == {"p00": True, "p01": False, "p02": True} and g["ends"] - clk[0] >= 2000 + 3 * S.SL_HOP, "two seconds to look after the last step"; assert S.view(r, "player", r["players"]["p01"], "")["game"]["mine_l"][0] is False and do("p01", do="tapped") != {"ok": 1}, "no tapping"
    skip(r); assert g["stp"] == "slide" and [g["pos"][p] for p in ("p00", "p01", "p02", "p03")] == [14, 7, 14, 22] and len(g["news"]) == 3 and g["ends"] - clk[0] >= S.SL_SLIDE + 2000, "up, down, up, all together, then two seconds"; assert g["st"]["p01"]["bit"] == 1
    skip(r); assert g["stp"] == "roll" and g["turn"] == 2 and not g["roll"]
    # nobody chooses: one roll a turn, and it counts at once
    g["hand"] = {p: [] for p in g["pos"]}; g["pos"].update(p00=10); assert do("p00", do="roll") == {"ok": 1}; d = g["roll"]["p00"]["d"]; assert len(d) == 2 and all(1 <= x <= 6 for x in d) and do("p00", do="roll") == {} and g["roll"]["p00"]["d"] == d and do("p00", do="choose", o=1) != {"ok": 1} and do("p00", do="card", c="banana", to="p01") != {"ok": 1}
    v = S.view(r, "tv", None, "")["game"]; assert v["done"] == ["p00"] and not {"roll", "hand", "mine", "played", "move", "dice"} & set(v), "no dice before everybody has shaken"
    v = S.view(r, "player", r["players"]["p01"], "")["game"]; assert v["mine"] is None and "move" not in v and v["jumps"] == g["jumps"] and v["gifts"] == g["gifts"] and v["watch"] == g["watch"], "the phone gets the same board"
    v = S.view(r, "player", r["players"]["p00"], "")["game"]; assert v["shook"] and v["mine"] is None and v["played"] is None, "not even on the own phone"
    g["pos"]["p01"] = 89; g["roll"].pop("p01", None); assert do("p01", do="roll") and len(g["roll"]["p01"]["d"]) == 1, "one dice close to home"
    for p in ("p02", "p03"): do(p, do="roll")
    assert g["quick"] and g["ends"] - clk[0] <= 500, "everyone rolled: no waiting"
    skip(r); assert g["stp"] == "dice" and set(S.view(r, "tv", None, "")["game"]["dice"]) == set(g["pos"]) and S.view(r, "player", r["players"]["p00"], "")["game"]["mine"] == d, "all the dice at the same moment"
    # cards go off by themselves with the roll
    S.sl_turn(r); g["pos"].update(p00=40, p01=30, p02=20, p03=97); g["hand"].update(p00=["banana", "swap"], p01=["swap"], p02=["rocket"], p03=["rocket", "shield"]); [do(p, do="roll") for p in ("p02", "p03", "p00")]
    assert g["played"] == {"p02": dict(c="rocket", to=None), "p00": dict(c="banana", to="p03")} and g["hand"]["p00"] == ["swap"] and g["hand"]["p03"] == ["rocket", "shield"], "a banana flies at a star ahead; no rocket so close to 100"
    do("p01", do="roll"); assert g["played"]["p01"] == dict(c="swap", to="p00"), "nobody is hit twice"; g["roll"] = {p: dict(d=[1], t=1) for p in g["pos"]}
    S.sl_move(r); assert g["stp"] == "cards" and g["pos"]["p03"] == 97 and g["hand"]["p03"] == ["rocket"] and g["pos"]["p01"] == 40 and g["pos"]["p00"] == 30 and {n["i"] for n in g["news"]} == {"🔄", "🛡️"}, "the shield stops the banana; places swapped"
    skip(r); assert g["move"]["p02"] == [20, 26, [1]] and g["land"]["p02"], "a rocket adds five"
    S.sl_turn(r); g["pos"].update(p00=60, p01=1, p02=1, p03=1); g["hand"].update(p00=["swap", "banana"], p01=[], p02=["swap"], p03=[]); do("p00", do="roll"); assert not g["played"], "nobody ahead to swap with, nobody past the start to hit"; do("p02", do="roll"); assert g["played"]["p02"]["to"] == "p00"
    S.sl_turn(r); g["hand"] = {p: [] for p in g["pos"]}; g["pos"].update(p00=60, p01=30, p02=2, p03=2); g["hand"]["p01"] = ["banana"]; S.sl_dice(r); assert g["stp"] == "dice"; skip(r); assert g["stp"] == "cards" and g["pos"]["p00"] == 57 and len(g["roll"]) == 4, "whoever doesn't shake still plays"
    S.sl_turn(r); g["hand"] = {p: [] for p in g["pos"]}; g["hand"]["p02"] = ["shield"]; g["pos"]["p02"] = 25; set_dice(r, p02=[1]); assert "p02" not in g["land"] and g["pos"]["p02"] == 26 and g["hand"]["p02"] == [], "a shield stops a snake"
    S.sl_turn(r); g["hand"]["p00"] = []; g["pos"]["p00"] = 3; set_dice(r, p00=[2]); assert len(g["hand"]["p00"]) == 1 and g["got"]["p00"] in S.SL_CARDS, "a present gives a card"
    # a hunting snake always bites on its red square, and nobody is bitten beside it
    for sq, want in ((96, True), (85, False)): S.sl_turn(r); g["watch"] = [[95, sq]]; g["hand"] = {p: [] for p in g["pos"]}; g["pos"].update(p00=94, p01=2, p02=2, p03=2); set_dice(r, p00=[2], p01=[1], p02=[1], p03=[1]); assert ("p00" in g["land"]) == want
    S.sl_turn(r); g["watch"] = [[95, 96]]; g["pos"].update(p00=94, p01=2, p02=2, p03=2); set_dice(r, p00=[2], p01=[1], p02=[1], p03=[1]); assert g["land"]["p00"]["by"] == 95 and S.view(r, "tv", None, "")["game"]["land"] == {"p00": [False, 95]} == S.view(r, "player", r["players"]["p01"], "")["game"]["land"]; skip(r); assert g["pos"]["p00"] == 70; skip(r)
    calm[0] = False; S.sl_turn(r); calm[0] = True; near = S.sl_board(g)[1]; assert len(g["watch"]) == S.SL_HUNT and all(len(w) == 2 and w[1] in near[w[0]] for w in g["watch"]) and S.view(r, "tv", None, "")["game"]["watch"] == g["watch"]
    # joining late, leaving, the finish
    g["fin"].clear(); g["hand"] = {p: [] for p in g["pos"]}; g["pos"].update(p00=94, p01=97, p02=96, p03=11); m = set_dice(r, p01=[5], p02=[2], p00=[6], p03=[6]); assert m["p01"][:2] == [97, 97] and m["p00"][:2] == [94, 100] and g["fin"] == ["p00"], "too many: stay; exactly 100 is home"
    [skip(r) for _ in range(2 if g["land"] else 1)]; assert g["stp"] == "roll"
    r["players"]["p99"] = dict(r["players"]["p03"], id="p99", token="99", name="Zz-late", score=0); low = min(g["pos"].values()); S.sl_turn(r); assert g["pos"]["p99"] == low and g["hand"]["p99"] == [], "someone new starts level with the last star"
    r["players"]["p02"].update(gone=True, seen=0); m = set_dice(r, p01=[3]); assert "p02" not in m and "p99" in m and g["fin"] == ["p00", "p01"], "a phone that left waits; the others go on"; at2 = g["pos"]["p02"]
    r["teams"] = [dict(id="t1", name="A", color="#fff", score=0)]; r["players"]["p00"]["team"] = r["players"]["p99"]["team"] = "t1"
    while g["phase"] == "play": skip(r)
    assert g["turn"] and g["game_score"]["p00"] == 300 and g["game_score"]["p01"] == 200 and g["game_score"]["p02"] == at2 and r["teams"][0]["score"] == 300, g["game_score"]
    raw = json.dumps(S.view(r, "tv", None, "")); assert "Zz-0" in raw; S.ROOMS.pop(r["code"])
    r, g = sl_room(3); g["pos"].update(p00=97, p01=97, p02=5); set_dice(r, p01=[3], p00=[3]); assert g["fin"] == ["p01", "p00"], "together on 100: the faster choice first"; S.ROOMS.pop(r["code"])
    # an unfinished game from an older version starts again on a new board; the points add up only where the host wants that
    r, g = sl_room(2); g["pos"]["p00"] = 55; r["players"]["p00"]["score"] = 70; r["fresh"] = False; old = g["uid"]; S.sl_upgrade(r); assert r["game"] is g, "today's games go on as they were"; g["roll"] = {"p00": dict(two=[1, 2], o=None)}; S.sl_upgrade(r); assert r["game"] is g and not g["roll"]; g.pop("land"); g["stp"] = "fight"; S.sl_upgrade(r); S.sl_tick(r); assert g["stp"] == "roll", "a game saved in the middle of a fight goes on"
    [g.pop(k) for k in ("watch", "jumps", "gifts", "hand", "played", "land")]; S.sl_upgrade(r); g = r["game"]; assert g["uid"] != old and g["phase"] == "play" and g["stp"] == "roll" and set(g["pos"].values()) == {1} and len(g["jumps"]) == 18 and r["players"]["p00"]["score"] == 70
    assert S.view(r, "tv", None, "")["app"] == S.APP_V and "app" not in S.view(r, "admin", None, ""); [skip(r) for _ in range(9)]; S.ROOMS.pop(r["code"])
    calm[0] = False
    for n in (1, 2, 5, 12, 30):
        ts = []
        for _ in range(12):
            r, g = sl_room(n, False); t0 = clk[0]
            for _ in range(3000):
                v = json.dumps(S.view(r, "tv", None, ""), ensure_ascii=False)
                if g["phase"] == "end": break
                assert "Zz-" not in v, "names stay secret"; json.dumps(r); tick(r, 500)
            assert g["phase"] == "end" and clk[0] - t0 <= (S.SL_MAX + 40) * 1000 and len(S.view(r, "tv", None, "")["game"]["rank"]) == n; ts.append((clk[0] - t0) / 60000); S.ROOMS.pop(r["code"])
        print(f"ok snakes and ladders, {n} players: {min(ts):.1f} to {max(ts):.1f} minutes if nobody shakes early")
S.now = real_now
# an update meets the admin's edits
P = lambda **k: [dict(name=n, notes=[], lines=list(l)) for n, l in k.items()]
def mg(base, ship, mine): return {p["name"]: p["lines"] for p in S.merge_packs(base, ship, mine) if p["lines"]}
b0 = P(A=["q1 | a", "q2 | a", "q3 | a", "q4 | a"], B=["r1 | a", "r2 | a"])
assert mg(b0, P(A=["q1 | fixed", "q2 | fixed", "q3 | fixed", "q5 | new"], B=["r1 | a", "r2 | a", "r3 | new"], C=["s | new"]), P(A=["q1 | a", "q2 | mine", "q4 | a", "own | x"], Bee=["r1 | a", "r2 | a"])) == \
    {"A": ["q1 | fixed", "q2 | mine", "own | x", "q5 | new"], "Bee": ["r1 | a", "r2 | a", "r3 | new"], "C": ["s | new"]}, "corrections come in, edits and deletions stay, renamed packs are found"
assert mg(b0, P(A=b0[0]["lines"], B=["r1 | a", "r2 | a", "r3 | new"]), P(A=["q1 | a"])) == {"A": ["q1 | a"]}, "a deleted pack stays deleted"
assert mg(P(A=["flag? | x | img: flag:in"]), P(A=["flag? | x | img: flag:in", "flag? | y | img: flag:us"]), P(A=["flag? | x | img: flag:in"]))["A"][-1].endswith("flag:us")
assert mg(P(A=["same | 1"]), P(A=["same | 1", "same | 2"]), P(A=["same | 1", "own | x"]))["A"] == ["same | 1", "own | x", "same | 2"]
for _g in S.GAMES:
    if _g["file"]: _r = S.read_raw(_g); assert S.merge_packs(_r, _r, _r) == _r, _g["id"]
print("ok question edits merge with updates")
env = {**os.environ, "PORT": str(PORT), "ADMIN_PIN": "123456", "NO_BROWSER": "1"}
srv = subprocess.Popen([sys.executable, str(R / "server.py")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
try:
    for _ in range(40):
        try: call("/api/meta"); break
        except OSError: time.sleep(.2)
    assert call("/api/create", {"pin": "000000"})["http"] == 400
    def run(gid):
        code = call("/api/create", {"pin": "123456", "name": "Test"})["code"]
        A = lambda do, **k: call("/api/admin", {"pin": "123456", "room": code, "do": do, **k})
        names = ["Zz-Asha", "Zz-Bina", "Zz-Chirag", "Zz-Dev"]; avs = [a["id"] for a in S.load_avatars()]; T = []
        for i, n in enumerate(names):
            T.append(call("/api/join", {"room": code, "name": n, "av": avs[i]})["token"])
        assert "took that star" in call("/api/join", {"room": code, "name": "x", "av": avs[0]})["error"]
        A("addteam", name="Red"); A("addteam", name="Blue"); A("shuffle")
        st = lambda t=None, adm=False: call(f"/api/state?room={code}" + (f"&token={t}" if t else "") + ("&role=admin&pin=123456" if adm else ""))
        pl = lambda t, do, s, **k: call("/api/play", {"room": code, "token": t, "do": do, "uid": s["game"]["uid"], **k})
        if gid in ("kbc", "emoji", "quip"): A("set", auto=False)  # everyone answered still moves on by itself
        n = 2 if gid not in ("kahevat", "muhavara") else 4
        r = A("start", game=gid, n=n, pack="Gujarati Kahevat" if gid == "muhavara" else None); assert not r.get("error"), (gid, r)
        for _ in range(100):
            if st()["game"]["phase"] != "loading": break
            time.sleep(.3)
        seen = set(); lastq = None
        for step in range(40):
            tv = st(); g = tv["game"]; seen.add(g["phase"]); raw = json.dumps(tv, ensure_ascii=False); ad = st(adm=True)["game"]
            assert g["phase"] != "error", gid
            if g["phase"] == "end": break
            if g["phase"] == "reveal": assert g.get("a") is not None; lastq = ad
            if g["phase"] in ("play", "reveal") and gid not in ("tambola", "snakes"): assert g["pts"] and g["pts"] > 0, (gid, "every question has max points")
            if g["phase"] == "reveal" and g["kind"] != "write": assert all(v <= g["pts"] for v in g["gain"].values()), (gid, g["pts"], g["gain"])
            if g["phase"] == "reveal" and g.get("allin"): assert g["ends"], (gid, "everyone answered: should move on by itself")
            if g["phase"] == "reveal" and g["kind"] in ("choice", "type", "perform", "order") and g["order"]: assert g["top"] and g["top"][0][0] == g["first"] and len(g["top"]) <= 5, (gid, g["top"])
            if gid != "likely": assert "Zz-" not in raw, (gid, "real name leaked")
            else: assert not any("name" in p for p in tv["players"])
            if g["phase"] == "play" and gid == "snakes":
                s = [st(t) for t in T]; turn = g["turn"]; assert g["stp"] == "roll" and "move" not in g and "roll" not in g, "no dice before the stars move"
                assert pl(T[0], "roll", s[0], turn=turn + 1) == {} and st(T[0])["game"]["mine"] is None, "an old or future turn never counts"
                assert pl(T[0], "roll", s[0], turn=turn) == {"ok": 1}; mine = st(T[0])["game"]; assert mine["shook"] and pl(T[0], "roll", s[0], turn=turn) == {} and mine["mine"] is None, "one roll a turn"
                A("pause"); assert "Paused" in pl(T[1], "roll", s[1], turn=turn)["msg"]; A("pause")
                for j in (1, 2, 3): assert pl(T[j], "roll", s[j], turn=turn)["ok"]
                w = st(); assert w["game"]["ends"] - w["now"] <= 1300 and len(w["game"]["done"]) == 4, "everyone rolled: no waiting"
                time.sleep(.9); w = st()["game"]; assert w["stp"] == "dice" and len(w["dice"]) == 4 and w["dice"] == st(T[1])["game"]["dice"]; time.sleep(1.9); w = st()["game"]; assert w["stp"] == "move" and len(w["move"]) == 4 and st(T[0])["game"]["move"] == w["move"], "all move together, on the TV and the phones"
                A("next")
            elif g["phase"] == "play" and gid != "tambola":
                for v in (tv, st(T[0])): assert "a" not in v["game"] and "note" not in v["game"], "answer leaked"
                if gid in ("draw", "charades"): assert "q" not in g
                if gid == "hum": assert len(g["opts"]) == 4 and "sub" not in g and "Which film" in g["q"]
                if gid == "song": assert "audio" in g and "audio" not in st(T[0])["game"]
                for j, t in enumerate(T):
                    s = st(t); q = s["game"]
                    if q["phase"] != "play": break
                    k = q["kind"]
                    if k == "choice" and q.get("amActor"): assert pl(t, "pick", s, o=0) == {} and "mine" in q and st(t)["game"]["mine"] is None, "the hummer can't answer"
                    elif k == "choice":
                        if j == 3 and q["ladder"] and s["me"]["fifty"]: pl(t, "fifty", s); c = st(t)["game"]["cut"]; assert len(c) == 2 and q["opts"].index(ad["a"]) not in c
                        pl(t, "pick", s, o=q["opts"].index(ad["a"]) if j != 1 else random.randrange(4))
                    elif k == "likely": pl(t, "pick", s, o=0 if j < 3 else 1)
                    elif k == "order":
                        assert "seq" not in q, "order: the right order stays secret"
                        right = [q["opts"].index(x) for x in ad["a"].split(" → ")]
                        assert pl(t, "order", s, o=[0, 0, 1, 2]) == {} and st(t)["game"]["mine"] is None, "order: must use each item once"
                        pl(t, "order", s, o=right if j != 1 else right[::-1]); assert st(t)["game"]["mine"] is not None
                    elif k == "write":
                        if gid == "bluff": assert "real answer" in pl(t, "write", s, text=ad["a"])["msg"]
                        pl(t, "write", s, text=f"fib number {'abcd'[j]*3}")
                    elif k == "buzz":
                        bz = pl(t, "buzz", s)
                        if bz.get("msg") == "You already had a go.": continue  # a teammate was already judged wrong
                        assert st()["game"]["phase"] == "buzzed", (j, bz); A("judge", ok=bool(q["locked"]))
                    elif q.get("amActor"): 
                        if q["ink"]: pl(t, "ink", s, ops={"p": [.1, .1, .5, .5], "c": "#ff0000", "w": 9})
                    else:
                        assert pl(t, "guess", s, text="qqqq")["msg"]; gr = pl(t, "guess", s, text=ad["a"]); assert gr.get("ok"), (gid, ad["a"], gr, s["game"]["uid"], ad["uid"])
                now_s = st(); g2 = now_s["game"]
                if g2["phase"] == "play" and g2["uid"] == g["uid"] and g2["kind"] in ("choice", "likely", "type", "perform", "order"):
                    assert g2["allin"] and g2["ends"] - now_s["now"] <= S.ALLIN_WAIT, (gid, "everyone answered: 2 second clock")
                if st()["game"]["phase"] == "play" and st()["game"]["uid"] == g["uid"]: A("next")
            elif g["phase"] == "vote":
                for j, t in enumerate(T):
                    s = st(t); q = s["game"]
                    if q["phase"] != "vote": break
                    own = [o for o in q["opts"] if o["id"] in q["own"]]; assert len(own) == 1 and "true" not in q["opts"][0]; 
                    pl(t, "pick", s, o=own[0]["id"]); assert st(t)["game"]["mine"] is None
                    pl(t, "pick", s, o=random.choice([o["id"] for o in q["opts"] if o["id"] not in q["own"]]))
                if st()["game"]["phase"] == "vote" and st()["game"]["uid"] == g["uid"]: A("next")
            elif gid == "tambola" and g["phase"] == "play":
                s = st(T[0]); assert "Bogey" in pl(T[0], "claim", s, prize="house")["msg"]; time.sleep(4.6); assert st()["game"]["called"]; A("next")
            else: A("next", seen=g["step"]); 
        assert g["phase"] == "end", (gid, g["phase"]); assert "Zz-Asha" in raw, "names should appear at the end"
        assert gid == "tambola" or g["rank"], gid
        if gid == "muhavara": assert "Gharda" in lastq["q"] and lastq["finale"]
        print("ok", gid, sorted(seen))
        return code, A, st, T, avs, names
    with ThreadPoolExecutor(5) as ex: rooms = list(ex.map(run, [g["id"] for g in S.GAMES]))
    code, A, st, T, avs, names = rooms[0]
    assert call("/api/play", {"room": code, "token": T[0], "do": "star", "av": avs[20]})["ok"]
    A("stop"); assert "Zz-" not in json.dumps(st()); before = {p["id"]: p["score"] for p in st()["players"]}
    kc = call("/api/content", {"pin": "123456", "game": "kbc"}); shipped = (S.CONTENT / "kbc.txt").read_bytes(); kc["packs"][0]["lines"].append("Zz edited? | A | B | C | D")
    assert call("/api/content", {"pin": "123456", "game": "kbc", "packs": kc["packs"]})["ok"] and (S.CONTENT / "kbc.txt").read_bytes() == shipped, "hosted edits stay out of content/"
    # pretend the next version ships one more question: after the restart both are there
    bf = S.EDITS / "kbc.base.txt"; gone = kc["packs"][1]["lines"][0]; bf.write_text(bf.read_text("utf-8").replace(gone + "\n", ""), "utf-8"); mf = S.EDITS / "kbc.txt"; mf.write_text(mf.read_text("utf-8").replace(gone + "\n", ""), "utf-8")
    time.sleep(3); srv.terminate(); srv.wait(); srv = subprocess.Popen([sys.executable, str(R / "server.py")], env=env, stdout=subprocess.DEVNULL); time.sleep(2)
    assert {p["id"]: p["score"] for p in st()["players"]} == before and st(T[0])["me"]["name"] == names[0]; print("ok restart keeps players and scores", before.values())
    kl = [l for p in call("/api/content", {"pin": "123456", "game": "kbc"})["packs"] for l in p["lines"]]; assert "Zz edited? | A | B | C | D" in kl and gone in kl and len(kl) == len(set(kl)), "edits survive a restart and an update"
    mf.unlink(); bf.unlink(); print("ok question edits survive restart and update")
    # admin-only and path safety
    assert call(f"/api/state?room={code}&role=admin&pin=1")["http"] == 400
    for p in ("/../server.py", "/..%2fdata%2fadmin_pin.txt", "/%2e%2e/server.py"): assert call(p)["http"] == 404
    # question editor: admin only, reads every file, refuses bad lines without writing
    assert call("/api/content", {"pin": "1", "game": "kbc"})["http"] == 400
    for g in S.GAMES:
        if not g["file"]: continue
        c = call("/api/content", {"pin": "123456", "game": g["id"]}); assert c["kind"] == S.ckind(g) and sum(len(x["lines"]) for x in c["packs"]) == sum(len(v) for v in S.load_packs(g).values() if v and "file" not in v[0]), g["id"]
    f = S.qfile("kbc"); was = f.read_bytes(); c = call("/api/content", {"pin": "123456", "game": "kbc"})
    c["packs"][0]["lines"].append("Two options only | A | B"); c["packs"][1]["lines"].append("Same | X | X | Y | Z")
    bad = call("/api/content", {"pin": "123456", "game": "kbc", "packs": c["packs"]})["errors"]
    assert [(e["pack"], e["row"]) for e in bad] == [(0, len(c["packs"][0]["lines"]) - 1), (1, len(c["packs"][1]["lines"]) - 1)], bad
    assert f.read_bytes() == was, "a refused save must not touch the file"
    assert call("/api/content", {"pin": "123456", "game": "tambola"})["http"] == 400
    print("ok question editor")
    # the same phone comes back: by its saved token, else by its device cookie; leaving frees the star and the score
    code = call("/api/create", {"pin": "123456", "name": "Back"})["code"]; av = S.load_avatars()[5]["id"]
    q = urllib.request.Request(B + "/api/join", json.dumps({"room": code, "name": "Zz-Back", "av": av}).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(q, timeout=30) as resp: tok = json.load(resp)["token"]; ck = resp.headers.get("Set-Cookie", "")
    assert ck.startswith("mdev=") and "HttpOnly" in ck, ck
    dev = ck.split(";")[0]
    def resume(token=None, cookie=None):
        h = {"Content-Type": "application/json", **({"Cookie": cookie} if cookie else {})}
        return json.load(urllib.request.urlopen(urllib.request.Request(B + "/api/resume", json.dumps({"room": code, "token": token}).encode(), h), timeout=30))
    assert resume(tok)["token"] == tok and resume(tok)["back"] is False, "saved token"
    r = resume(None, dev); assert r["token"] == tok and r["back"] and r["name"] == "Zz-Back", "lost the token: the cookie finds the player"
    assert resume(None) == {} and resume("nope", "mdev=someoneelse_123456789") == {}, "a stranger is not matched (and 127.0.0.1 never matches by address)"
    assert call("/api/play", {"room": code, "token": tok, "do": "leave"})["ok"] and resume(tok, dev) == {}, "after leaving, nothing to resume"
    assert call(f"/api/state?room={code}&token={tok}").get("left") == 1
    j = call("/api/join", {"room": code, "name": "Zz-Back", "av": av}); assert j["token"] != tok, "the star is free again"
    assert next(p for p in call(f"/api/state?room={code}&role=admin&pin=123456")["players"] if p["id"] == j["id"])["score"] == 0
    print("ok rejoin and leave")
    o = call("/api/open"); rm = next(x for x in o["rooms"] if x["code"] == code)
    assert rm["stars"] and all(set(s) == {"av", "on"} for s in rm["stars"]) and "Zz-Back" not in json.dumps(o), "room list: stars only, no names"
    print("ok home page room list")
    page = urllib.request.urlopen(B + "/", timeout=30).read().decode(); pic = re.search(r'og:image" content="(https?://[^"]+/share\.jpg)\?v=\d+"', page)
    assert pic and "{BASE}" not in page, "the link preview needs a full address"
    assert urllib.request.urlopen(B + "/share.jpg", timeout=30).read()[:2] == b"\xff\xd8"
    import http.client
    def www(host, path):
        h = http.client.HTTPConnection(B.split("//")[1], timeout=30); h.request("GET", path, headers={"Host": host}); r = h.getresponse(); r.read(); h.close(); return r.status, r.getheader("Location")
    assert www("www.dhabadhabi.fun", "/tv/ABCD") == (301, "https://dhabadhabi.fun/tv/ABCD") and www("dhabadhabi.fun", "/") == (200, None), "www goes to the plain address"
    assert www("www.dhabadhabi.fun", "//evil.example/")[1].startswith("https://dhabadhabi.fun/"), "www never sends anyone to another site"
    get = lambda p: urllib.request.urlopen(B + p, timeout=30)
    for p in ("/", "/request", "/catalog", "/login/player", "/legal"):
        r = get(p); t = r.read().decode(); can = re.search(r'rel="canonical" href="(http[^"]+)"', t)
        assert can and not r.headers.get("X-Robots-Tag") and not re.search(r"\{(BASE|CANON|TITLE|DESC|NG|GAMES)\}", t), f"{p}: search engines need its own full address"
    for p in ("/admin", "/host", "/tv/ABCD", "/j/ABCD", "/print/ABCD", "/cast/ABCD"): assert get(p).headers.get("X-Robots-Tag") == "noindex", f"{p} must stay out of search engines"
    assert "Sitemap: http" in get("/robots.txt").read().decode(); sm = get("/sitemap.xml").read().decode(); assert sm.count("<loc>") == 5 and "/admin" not in sm
    import html as H
    assert all(H.escape(g["name"]) in page for g in call("/api/meta")["games"]), "every game is in the home page itself"
    assert json.loads(re.search(r'ld\+json">(.*?)</script>', page)[1])["@graph"][0]["name"] == "Dhabadhabi"
    og = lambda p: dict(re.findall(r'property="og:([\w:]+)" content="([^"]*)"', get(p).read().decode()))
    pn = call("/api/create", {"pin": "123456", "name": 'Zz "Usha" & <Raj>'})["code"]; o = og(f"/j/{pn}")
    assert H.unescape(o["title"]) == '🎉 You\'re invited: Zz "Usha" & <Raj>' and o["image"].endswith("/invite.jpg?v=2") and o["url"].endswith(f"/j/{pn}") and "Zz" in og(f"/tv/{pn.lower()}")["title"], o
    assert og("/j/ZZZZ")["title"].endswith("invited to play!") and all(og(x)["image"].endswith(f"/{y}.jpg?v=2") for x, y in (("/", "share"), ("/legal", "share"), ("/admin", "share"), ("/login", "share"), ("/request", "share-request"), ("/catalog", "share-games"), ("/host", "share-host"), ("/login/host", "share-host"), ("/login/tv", "share-tv"), ("/login/player", "invite"), (f"/tv/{pn}", "share-tv"), (f"/print/{pn}", "share-plan"))), "each link has its own picture"
    for x in S.SHARE: b = get(f"/{x}.jpg").read(); assert b[:2] == b"\xff\xd8" and len(b) < 300000, x   # WhatsApp skips big pictures
    call("/api/admin", {"pin": "123456", "room": pn, "do": "close"})
    print("ok search engines and shared links")
    ids = {g["id"] for g in call("/api/meta")["games"]}; ev = re.search(r"const EVENTS = (\[.*?\]);\n", page, re.S)[1]
    evs = [re.findall(r'"(\w+)"', x) for x in re.findall(r'", (\[[^\[\]]*\])\]', ev)]
    assert len(evs) == 6 and all(len(e) == 5 and set(e) <= ids and not set(e) & {"puran", "whoami"} for e in evs), "home page evenings: real games only, never Puran Pandit or Who Am I?"
    print("ok home page preview and evenings")
    import http.client
    def visit(path, accept="text/html,*/*;q=0.8"):
        c = http.client.HTTPConnection(B.split("//")[1], timeout=30); c.request("GET", path, headers={"Accept": accept}); r = c.getresponse(); r.read(); c.close(); return r.status, r.getheader("Location")
    for p in ("/foo", "/wp-login.php", "/admin/a/b", "/server.py", "/.env", "/data/rooms.json", "/%2e%2e/server.py", "//evil.com", "/https://evil.com", "/%00", "/" + "x" * 3000, "/api/nope", "/qimg/zz"):
        assert visit(p) == (302, "/"), ("a wrong address goes home", p, visit(p)); assert visit(p, "image/png")[0] == 404, p
    assert all(visit(p) == (200, None) for p in ("/", "/admin", "/host", "/login/tv", "/request", "/catalog", "/legal", "/tv/ZZZZ", "/common.js"))
    print("ok wrong addresses go to the home page")
    # customer rooms: the owner makes them and sets the expiry; the customer gets games only, in that one room, until it expires
    PINB = {"pin": "123456"}; soon = lambda ms: S.now() + ms
    err = lambda path, b, want: (lambda x: (_ for _ in ()).throw(AssertionError((path, b, x))) if want not in x.get("error", "") else None)(call(path, b))
    err("/api/customer", {"pin": "1", "do": "new", "email": "a@b.co", "exp": soon(9e6)}, "PIN")
    err("/api/customer", {**PINB, "do": "new", "email": "nope", "exp": soon(9e6)}, "email"); err("/api/customer", {**PINB, "do": "new", "email": "a@b.co", "exp": 5}, "expiry")
    cr = call("/api/customer", {**PINB, "do": "new", "email": " Guest@Example.com ", "name": "Shah Wedding", "exp": soon(9e6)})["code"]
    c2 = call("/api/customer", {**PINB, "do": "new", "email": "other@example.com", "name": "Other", "exp": soon(9e6)})["code"]
    info = lambda c: next(x for x in call("/api/rooms", PINB)["rooms"] if x["code"] == c)["cust"]
    ac = info(cr)["code"]; assert info(cr)["email"] == "guest@example.com" and "key" not in info(cr) and cr not in json.dumps(call("/api/open")), "not on the public room list"
    err("/api/login", {"email": "guest@example.com", "code": info(c2)["code"]}, "match"); err("/api/login", {"email": "other@example.com", "code": ac}, "match")
    lg = call("/api/login", {"email": "GUEST@example.com", "code": ac.lower().replace("-", " ")}); hk = lg["key"]; assert lg["room"] == cr
    Hd = lambda do, room=cr, **k: call("/api/admin", {"host": hk, "room": room, "do": do, **k}); hs = lambda key=hk: call(f"/api/state?room={cr}&role=admin&host={key}")
    for do in ("close", "plist", "rename", None): assert "not available" in Hd(do)["error"], do
    for room in (c2, code): assert "log in" in Hd("queueall", room=room)["error"], "only their own room"
    for path in ("/api/create", "/api/rooms", "/api/customer", "/api/content", "/api/voice"): err(path, {"host": hk, "room": cr, "do": "get", "game": "kbc"}, "PIN")
    assert "log in" in hs("wrong")["error"] and call(f"/api/state?room={c2}&role=admin&host={hk}")["http"] == 400 and call(f"/api/state?room={cr}&role=admin")["http"] == 400
    FAILW = hs(); assert Hd("set", pace=1.5, reveal="finale", ded_on=False, music="xmas", xnames="Dadi") == {}; w = hs()
    assert w["pace"] == 1 and w["reveal"] == "game" and w["ded"]["on"] and w["music"] == FAILW["music"] and w["xnames"] == ["Dadi"], "settings are the owner's"
    ct = call("/api/join", {"room": cr, "name": "Zz-Guest", "av": S.load_avatars()[3]["id"]})["token"]
    for again in range(2): assert Hd("start", game="kbc", n=2) == {} and hs()["game"]["id"] == "kbc" and Hd("stop") == {}, "play as often as they like"
    # who is using the app: only the owner sees it; a blocked connection or place is shut out, and the owner never is
    for ip, net in (("8.8.4.4", "8.8.4.4"), ("::ffff:8.8.4.4", "8.8.4.4"), ("2001:db8:1:2:3::9", "2001:db8:1:2::/64"), ("x", None), (None, None)): assert S.net_of(ip) == net, ip
    WHO = lambda **b: call("/api/seen", {**PINB, **b}); tvp = f"/api/state?room={cr}&tv=tvA"; assert call(tvp)["code"] == cr
    w = WHO(); t = next(t for t in w["seen"] if t["what"] == "tv"); assert (t["ip"], t["on"], t["me"], t["code"], t["cc"], t["n"]) == ("127.0.0.1", True, True, cr, None, 1) and w["blocked"] == [] and not w["ready"], w
    assert "Zz-" not in json.dumps(w) and not any("who" in t for t in w["seen"]), "never who is who"
    for b in ({"host": hk, "room": cr}, {}):   # from another address: wrong PINs are counted per address
        h2 = http.client.HTTPConnection("127.0.0.1", int(B.rsplit(":", 1)[1]), timeout=30, source_address=("127.0.0.2", 0)); h2.request("POST", "/api/seen" if b else "/api/load", json.dumps(b)); x = h2.getresponse(); assert x.status == 400 and b"PIN" in x.read(); h2.close()
    # system load: open screens and how busy the server is, only for the owner, never who is who
    LO = lambda b: call("/api/load", b); w = LO(PINB); t = {x["what"]: x for x in w["sess"]}; assert w["n"]["tv"] == 1 and t["tv"]["code"] == cr and "admin" in t and w["load"]["open"] >= 1 and w["load"]["limit"] == S.load.LIMIT, w
    assert w["web"]["since"] > 0; ua0 = "Mozilla/5.0 (iPhone) Safari/604.1"; hits = lambda ua: urllib.request.urlopen(urllib.request.Request(B + "/", headers={"User-Agent": ua})).read()
    for ua in ("Python-urllib/3", "Mozilla/5.0 (compatible; Googlebot/2.1)", "WhatsApp/2"): hits(ua)
    k = LO(PINB)["web"]["week"]; hits(ua0); hits(ua0); x = LO(PINB)["web"]; assert (x["now"], x["day"], x["week"]) == (1, 1, 1) and k == 0, x
    L_ = S.load; import pathlib; L_._vf = pathlib.Path(tempfile.mkdtemp()) / "visitors.json"; [L_.visit(f"10.0.0.{i}", ua0) for i in range(4)]; a_, b_, c_, d_ = L_.V["seen"]; now_ = int(time.time()); L_.V["seen"].update({b_: now_ - 7200, c_: now_ - 3 * 86400, d_: now_ - 8 * 86400})
    v = L_.visits(); assert (v["now"], v["day"], v["week"]) == (1, 2, 3); L_.save(); f_ = L_._vf.read_text("utf8"); assert "10.0.0" not in f_ and d_ not in f_ and c_ in f_, "no addresses, 7 days at most"
    assert t["host"]["login"] and "Zz-" not in json.dumps(w) and not any(k in x for x in w["sess"] for k in ("who", "id", "av", "token"))
    assert re.search(r"hard_limit = (\d+)", (S.ROOT / "fly.toml").read_text("utf8"))[1] == str(S.load.LIMIT)
    for ua, want in (("Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) Version/18.0 Mobile Safari/604.1", "iPhone, Safari"), ("Mozilla/5.0 (Linux; Android 15; SM-S921) Chrome/130 Mobile Safari/537.36", "Android phone, Chrome"), ("Mozilla/5.0 (Windows NT 10.0) Chrome/130 Safari/537.36 Edg/130", "Windows PC, Edge"), ("Mozilla/5.0 (Linux; Android 9; AFTMM) Chrome/98", "Fire TV"), ("<script>", ""), (None, "")): assert S.device(ua) == want, (ua, S.device(ua))
    assert "you are on now" in WHO(do="block", ip="127.0.0.1")["error"] and "not an IP" in WHO(do="block", ip="x")["error"]
    assert "127.0.0.1" not in json.dumps(hs()) + json.dumps(call(f"/api/state?room={cr}")), "addresses stay with the owner"
    assert WHO(do="block", ip="8.8.4.4")["blocked"][0]["ip"] == "8.8.4.4" and call(tvp)["code"] == cr; assert WHO(do="unblock", ip="8.8.4.4")["blocked"] == []
    assert "at least one place" in WHO(do="places", on=True)["error"]; w = WHO(do="places", on=True, allow=[["US", "California"], ["US", "California"], ["IN", ""], ["x", ""], "IN", [1, 2]]); assert w["places"] == {"on": True, "allow": [["US", "California"], ["IN", ""]]} and call(tvp)["code"] == cr, "a home address is always let in"
    assert WHO(do="places", on=False, allow=[])["places"] == {"on": False, "allow": []}
    P0, L0 = dict(S.GEOR), S.geo.look
    try:
        S.geo.look = lambda ip: {"1": dict(cc="US", region="california"), "2": dict(cc="US", region="Texas"), "3": dict(cc="IN", region="Goa")}.get(ip); S.GEOR.update(on=True, allow=[["US", "California"], ["IN", ""]])
        assert [S.no_entry(x) for x in "1234"] == [None, "region", None, None]; S.GEOR["on"] = False; assert S.no_entry("2") is None
        S.BLOCK["9.9.9.9"] = {}; assert S.no_entry("9.9.9.9") == S.no_entry("::ffff:9.9.9.9") == "blocked" and S.no_entry("9.9.9.8") is None
    finally: S.GEOR.update(P0); S.geo.look = L0; S.BLOCK.pop("9.9.9.9", None)
    def away(p, ip="127.0.0.2"):
        h = http.client.HTTPConnection("127.0.0.1", int(B.rsplit(":", 1)[1]), timeout=30, source_address=(ip, 0)); h.request("GET", p); x = h.getresponse(); t = x.read(); h.close(); return x.status, b"viewing access" in t
    WHO(do="block", ip="127.0.0.2")
    for p in ("/", "/?code=ABCD", "/index.html", "/tv.html", "/catalog", "/request", "/login", "/login/player", "/login/host", "/host", f"/tv/{cr}", f"/j/{cr}"): assert away(p) == (403, True) and away(p, "127.0.0.1")[0] == 200, f"blocked: {p}"
    for p in ("/admin", "/login/admin", "/legal", "/common.css"): assert away(p)[0] == 200, f"always open: {p}"
    assert any(t["what"] == "web" and t["no"] == "blocked" for t in WHO()["seen"]); WHO(do="unblock", ip="127.0.0.2"); assert away("/")[0] == 200
    assert hs()["geo"] is True and Hd("set", geo=False) == {} and hs()["geo"] is True, "the town switch is the owner's"
    assert "Zz-Guest" not in json.dumps(hs()), "names stay secret from the customer too"
    Hd("start", game="kbc", n=2); assert call("/api/customer", {**PINB, "room": cr, "do": "exp", "exp": soon(1500)}) == {}; time.sleep(2.2)
    for x in (hs(), Hd("start", game="kbc"), call("/api/login", {"email": "guest@example.com", "code": ac}), call(f"/api/state?room={cr}"), call(f"/api/state?room={cr}&token={ct}"),
              call("/api/join", {"room": cr, "name": "Late", "av": S.load_avatars()[4]["id"]}), call("/api/play", {"room": cr, "token": ct, "do": "leave"})): assert "expired" in x.get("error", ""), x
    assert call(f"/api/state?room={cr}&role=admin&pin=123456")["game"] is None, "the game stops; the owner can still look in"
    call("/api/customer", {**PINB, "room": cr, "do": "exp", "exp": soon(9e6)}); assert hs()["code"] == cr and call(f"/api/state?room={cr}&token={ct}")["me"]["name"] == "Zz-Guest", "more time: everything is back"
    Hd("queuemany", games=[{"id": "kbc", "n": 5}]); q0 = hs()["queue"]; Hd("start", game="kbc", n=2); Hd("next"); assert hs()["qleft"]["kbc"]["left"] < hs()["qleft"]["kbc"]["total"] and Hd("resetevent") == {}
    w = hs(); assert w["qleft"]["kbc"]["left"] == w["qleft"]["kbc"]["total"] and not w["players"] and w["queue"] == q0 and call(f"/api/state?room={cr}&token={ct}").get("left") == 1, "reset for the real event"
    Hd("clearq"); Hd("queuemany", games=[{"id": x, "n": 3} for x in ("kbc", "emoji", "world")]); order = lambda: [q["id"] for q in hs()["queue"]]
    Hd("move", i=2, to=0); assert order() == ["world", "kbc", "emoji"]; Hd("move", i=0, to=1); assert order() == ["kbc", "world", "emoji"]; Hd("move", i=1, to=9); Hd("move", i=2, n=-1); assert order() == ["kbc", "emoji", "world"], "drag and arrows"
    Hd("queue", game="kbc"); assert [x["id"] for x in call(f"/api/state?room={cr}")["games"]] == ["kbc", "emoji", "world"], "the TV lobby shows the lined-up games"; q9 = hs()["queue"]; Hd("clearq"); assert len(call(f"/api/state?room={cr}")["games"]) == len(S.GAMES), "every game, Guess the Song too"
    call("/api/customer", {**PINB, "room": cr, "do": "code"}); assert "log in" in hs()["error"], "a new code logs the old one out"; err("/api/login", {"email": "guest@example.com", "code": ac}, "match")
    for _ in range(12): x = call("/api/login", {"email": "guest@example.com", "code": "AAAA"})
    assert "Too many" in x["error"] and call("/api/login", {"email": "other@example.com", "code": info(c2)["code"]})["room"] == c2, "guessing is slowed, for that email only"
    with S.CV:
        S.SET["wifi_ssid"] = "HomeNet"; wr = S.new_customer({"email": "w@x.yz", "exp": soon(9e6)}); nr = S.new_room("Home")
        assert "wifi" not in S.view(wr, "tv", None, "") and "wifi" in S.view(nr, "tv", None, ""), "the owner's own Wi-Fi is not shown to customers"
        S.SET["wifi_ssid"] = ""; S.ROOMS.pop(wr["code"]); S.ROOMS.pop(nr["code"])
    A2 = lambda **k: call("/api/admin", {**PINB, "room": cr, **k})
    assert A2(do="set", pace=1.5, look="light", ded_on=False) == {}; w = call(f"/api/state?room={cr}&role=admin&pin=123456"); assert w["pace"] == 1.5 and w["look"] == "light" and not w["ded"]["on"], "the owner changes any setting for a customer"
    # guessing is slowed per visitor; online there is no public room list and no Wi-Fi password
    t = S.Tries(3, 60); [t.miss("bad") for _ in range(3)]; assert t.full("bad") and not t.full("good")
    S.ONLINE = True
    with S.CV: S.SET["wifi_ssid"] = "HomeNet"; nr = S.new_room("Home"); assert "wifi" not in S.view(nr, "tv", None, ""); S.SET["wifi_ssid"] = ""; S.ROOMS.pop(nr["code"])
    S.ONLINE = False
    assert b"Cast" in urllib.request.urlopen(B + "/cast/" + cr, timeout=30).read(); hd = urllib.request.urlopen(B + "/admin", timeout=30).headers; assert hd["X-Frame-Options"] == "DENY" and hd["Referrer-Policy"]
    # the owner's own background music: uploads, playlists, who may do what
    def up(body, pin="123456", src="127.0.0.1", **q):
        h2 = http.client.HTTPConnection("127.0.0.1", int(B.rsplit(":", 1)[1]), timeout=30, source_address=(src, 0)); h2.request("POST", "/api/bgup?" + urllib.parse.urlencode(q), body, {"X-Pin": pin}); x = h2.getresponse(); o = json.loads(x.read()); h2.close(); return x.status, o
    MU = lambda **k: call("/api/bgm", {"pin": "123456", **k}); song = b"ID3" + bytes(300000)
    st, m = up(song, name="../../My_Song <b>.mp3", secs="200"); assert st == 200 and len(m["lists"]) == 1, m; ml = m["lists"][0]; s1 = ml["songs"][0]
    assert ml["name"] == "My music" and s1["name"] == "../../My Song b" and re.fullmatch(r"[0-9a-f]{32}\.mp3", s1["f"]) and s1["size"] == len(song) and s1["secs"] == 200, "the file gets a name of its own"
    for body, q, why in ((b"<html>" + bytes(300000), {}, "Not a music"), (b"", {}, "too big"), (song, {"list": "u_nope"}, "deleted")): st, o = up(body, name="x.mp3", **q); assert st == 400 and why in o["error"], o
    assert "PIN" in up(b"ID3", pin="000000", src="127.0.0.2")[1]["error"], "the owner only"
    h2 = http.client.HTTPConnection("127.0.0.1", int(B.rsplit(":", 1)[1]), timeout=30, source_address=("127.0.0.2", 0)); h2.request("POST", "/api/bgm", json.dumps({"host": hk, "room": cr, "do": "get"})); x = h2.getresponse(); assert x.status == 400 and b"PIN" in x.read(), "never a customer"; h2.close()
    mu = f"/music/{ml['id']}/{s1['f']}"
    got = urllib.request.urlopen(B + mu, timeout=30); assert got.read() == song and got.headers["Content-Type"] == "audio/mpeg"
    for bad in (f"/music/{ml['id']}/lists.json", f"/music/{ml['id']}/..%2flists.json", f"/music/u_x/{s1['f']}", "/bgm/lists.json"): assert visit(bad)[0] != 200, bad
    o = A2(do="set", music=ml["id"]); assert o == {}, o; assert A2(do="set", music="u_nope") == {}; w = call(f"/api/state?room={cr}&role=admin&pin=123456"); assert w["music"] == ml["id"] and w["mfiles"] == [mu] and w["mlists"][0]["n"] == 1
    tvs = call(f"/api/state?room={cr}"); assert tvs["tracks"] == [mu] and tvs["music"] == "bollywood" and "mlists" not in tvs and not {"mlists", "mfiles"} & set(hs()), "the TV plays it; the customer sees none of it"
    n3 = [up(song, name="My Song b.MP3", list=ml["id"])[1]["lists"][0]["songs"][-1] for _ in range(2)] + [up(song, name="../../my song b.mp3", list=ml["id"])[1]["lists"][0]["songs"][-1]]; assert [x["name"] for x in n3] == ["My Song b", "My Song b (2)", "../../my song b (2)"], n3
    assert MU(do="song", list=ml["id"], f=n3[1]["f"], name="My Song b")["lists"][0]["songs"][2]["name"] == "My Song b (2)" and MU(do="song", list=ml["id"], f=n3[0]["f"], name="My Song B")["lists"][0]["songs"][1]["name"] == "My Song B", "a taken name gets a number"
    for x in n3: MU(do="delsong", list=ml["id"], f=x["f"])
    assert MU(do="get")["use"][ml["id"]] == [w["room"]] and MU(do="song", list=ml["id"], f=s1["f"], name="Garba")["lists"][0]["songs"][0]["name"] == "Garba" and "error" in MU(do="new", name=" ")
    one = ml["id"] + "/" + s1["f"]; tv1 = lambda: call(f"/api/state?room={cr}"); n5 = up(song, name="Two.mp3", list=ml["id"])[1]["lists"][0]["songs"][-1]; assert len(tv1()["tracks"]) == 2
    for bad in (ml["id"] + "/nope.mp3", "u_x/" + s1["f"], one + "/x", ["u_x"], 5): A2(do="set", music=bad)
    A2(do="set", music=ml["id"] + "/" + n5["f"]); assert tv1()["tracks"] == [f"/music/{ml['id']}/{n5['f']}"] and MU(do="get")["use"][ml["id"]] == [w["room"]], "one song only"
    MU(do="delsong", list=ml["id"], f=n5["f"]); assert tv1()["tracks"] == [mu] and call(f"/api/state?room={cr}&role=admin&pin=123456")["music"] == ml["id"], "its song deleted: the rest of the playlist"
    A2(do="set", music=one); assert tv1()["tracks"] == [mu]; A2(do="set", music=ml["id"])
    n4 = up(song, name="Ad.mp3", list=ml["id"])[1]["lists"][0]["songs"][-1]; hm = lambda: call("/api/homesong"); assert hm() == {}, "nothing until the owner chooses"
    MU(do="home", list=ml["id"], f=s1["f"]); assert hm() == {"url": mu, "name": "Garba"}; MU(do="home", list=ml["id"], f=n4["f"]); assert hm()["name"] == "Ad" and sum("home" in x for x in MU(do="get")["lists"][0]["songs"]) == 1
    MU(do="home", list=ml["id"], f=n4["f"]); assert hm() == {}; MU(do="home", list=ml["id"], f=n4["f"]); MU(do="delsong", list=ml["id"], f=n4["f"]); assert hm() == {}, "gone with the song"
    hu = [up(song, name=n, list="home")[1]["lists"][-1] for n in ("Ad one.mp3", "Ad two.mp3")]; assert hu[1]["name"] == "Home page" and hu[1]["id"] == hu[0]["id"] != ml["id"] and hm()["name"] == "Ad two" and len(hu[1]["songs"]) == 2, hu; MU(do="del", list=hu[1]["id"]); assert hm() == {}
    assert MU(do="delsong", list=ml["id"], f=s1["f"])["lists"][0]["songs"] == [] and call(f"/api/state?room={cr}")["tracks"] == [] and visit(mu)[0] != 200
    assert MU(do="del", list=ml["id"])["lists"] == [] and call(f"/api/state?room={cr}&role=admin&pin=123456")["music"] == "bollywood" and [f.name for f in (Path(os.environ["DATA_DIR"]) / "bgm").iterdir()] == ["lists.json"], "nothing left behind"
    print("ok own background music")
    print("ok customer rooms")
    # name and star can change at any time, even mid-game; the new real name never reaches the TV
    j2 = call("/api/join", {"room": code, "name": "Zz-Two", "av": S.load_avatars()[6]["id"]})
    call("/api/admin", {"pin": "123456", "room": code, "do": "start", "game": "world", "n": 2}); call("/api/admin", {"pin": "123456", "room": code, "do": "next"})
    assert call("/api/play", {"room": code, "token": j2["token"], "do": "rename", "text": "  Zz-Renamed  "})["ok"]
    assert "error" in call("/api/play", {"room": code, "token": j2["token"], "do": "rename", "text": "   "})
    assert call("/api/play", {"room": code, "token": j2["token"], "do": "star", "av": S.load_avatars()[7]["id"]})["ok"], "star switch mid-game"
    assert "took" in call("/api/play", {"room": code, "token": j2["token"], "do": "star", "av": av}).get("error", ""), "someone else's star"
    me = call(f"/api/state?room={code}&token={j2['token']}")["me"]; assert me["name"] == "Zz-Renamed" and me["av"] == S.load_avatars()[7]["id"]
    assert "Zz-Renamed" not in json.dumps(call(f"/api/state?room={code}")), "real name stays off the TV"
    print("ok rename and star any time")
    # every game starts from 0 points, unless the room adds them up across games
    with S.CV:
        rr = S.new_room("Fresh"); rr["players"]["p1"] = dict(id="p1", token="t1", name="A", av=S.load_avatars()[0]["id"], team=None, score=250, seen=S.now(), fifty=True)
        S.start_game(rr, "kbc", None, 2); assert rr["players"]["p1"]["score"] == 0, "points reset at the start of a game"
        rr["players"]["p1"]["score"] = 120; rr["fresh"] = False; S.start_game(rr, "kbc", None, 2); assert rr["players"]["p1"]["score"] == 120, "points kept when adding up"
    print("ok points start from zero each game")
    # Most Likely To: the admin can add people without a phone; they can be voted for, and players are never doubled
    with S.CV:
        lr = S.new_room("Likely"); S.admin(lr, {"do": "set", "xnames": "Dadi, Nana\n  dadi \nZz-A"})
        assert lr["xnames"] == ["Dadi", "Nana", "Zz-A"], lr["xnames"]
        for i, n in enumerate(["Zz-A", "Zz-B", "Zz-C"]): lr["players"][f"p{i}"] = dict(id=f"p{i}", token=f"t{i}", name=n, av=S.load_avatars()[i]["id"], team=None, score=0, seen=S.now(), fifty=True)
        S.start_game(lr, "likely", None, 1); S.advance(lr); S.advance(lr); lg = lr["game"]
        names = [n for _, n in S.item(lg)["people"]]; assert sorted(names) == ["Dadi", "Nana", "Zz-A", "Zz-B", "Zz-C"], names
        d = names.index("Dadi"); u = S.view(lr, "tv", None, "")["game"]["uid"]
        for p in lr["players"].values(): S.play(lr, p, {"do": "pick", "o": d, "uid": u})
        if lg["phase"] != "reveal": S.advance(lr)
        v = S.view(lr, "tv", None, "")["game"]; assert v["tally"][d] == 3 and all(p["score"] > 0 for p in lr["players"].values()), v.get("tally")
        S.ROOMS.pop(lr["code"])
    print("ok most likely extra names")
    # streaks and end-of-game awards: A always first and right, B always wrong; the awards name stars (ids), never real names
    with S.CV:
        ar = S.new_room("Awards")
        for i, n in enumerate(["Zz-A", "Zz-B"]): ar["players"][f"p{i}"] = dict(id=f"p{i}", token=f"t{i}", name=n, av=S.load_avatars()[i]["id"], team=None, score=0, seen=S.now(), fifty=True)
        S.start_game(ar, "kbc", None, 4); S.advance(ar); ag = ar["game"]
        for q in range(4):
            if ag["phase"] == "read": S.advance(ar)
            it = S.item(ag); u = S.view(ar, "tv", None, "")["game"]["uid"]; ok = it["opts"].index(it["a"])
            S.play(ar, ar["players"]["p0"], {"do": "pick", "o": ok, "uid": u}); S.play(ar, ar["players"]["p1"], {"do": "pick", "o": (ok + 1) % 4, "uid": u})
            if ag["phase"] != "reveal": S.advance(ar)
            v = S.view(ar, "player", ar["players"]["p0"], "")["game"]
            assert v["streak"].get("p0", 0) == (q + 1 if q else 0) and "p1" not in v["streak"], v["streak"]
            S.advance(ar)
        assert ag["phase"] == "end"; v = S.view(ar, "tv", None, "")["game"]; got = {w["t"]: w["id"] for w in v["awards"]}
        assert got.get("Fastest Finger") == "p0" and got.get("Sharpshooter") == "p0" and got.get("On Fire") == "p0", v["awards"]
        assert "Zz-A" not in json.dumps(v["awards"]), "awards carry stars, not names"
        S.ROOMS.pop(ar["code"])
    print("ok streaks and awards")
    # a ready-made night adds several games at once; unknown games are skipped
    with S.CV:
        qr = S.new_room("Preset"); S.admin(qr, {"do": "queuemany", "games": [{"id": "kbc", "n": 6}, {"id": "nope"}, {"id": "emoji", "n": 99}, {"id": "tambola", "n": 1}]})
        assert [q["id"] for q in qr["queue"]] == ["kbc", "emoji", "tambola"] and qr["queue"][0]["n"] == 6 and qr["queue"][1]["n"] <= 30, qr["queue"]
        S.ROOMS.pop(qr["code"])
    print("ok ready-made nights")
    # song dedications: several per player, first come first served, no song twice, only between games, played one after another
    real_audio = S.ded_audio
    S.ded_audio = lambda it: ("yt", "vid" + it["k"])   # no internet in tests
    songs = S.ded_songs(); assert len(songs) >= 150 and len({x["pack"] for x in songs}) >= 5, len(songs)
    with S.CV:
        dr = S.new_room("Dedicate"); ps = []
        for i in range(3): ps.append(dict(id=f"d{i}", token=f"dt{i}", name=f"Zz-D{i}", av=S.load_avatars()[i]["id"], team=None, score=0, seen=S.now(), fifty=True)); dr["players"][f"d{i}"] = ps[-1]
    D = lambda i, k, to="Mummy": S.dedicate({"room": dr["code"], "token": f"dt{i}", "song": songs[k]["k"], "to": to})
    def no(f, why):
        try: f(); raise AssertionError("should refuse: " + why)
        except S.Oops: pass
    assert D(0, 0)["ok"] and D(0, 1, "Dadi")["ok"] and D(0, 2, "Nana")["ok"] and D(1, 3, "  Papa  ")["ok"]
    assert [(d["pid"], d["to"]) for d in dr["ded"]] == [("d0", "Mummy"), ("d0", "Dadi"), ("d0", "Nana"), ("d1", "Papa")], "first come, first served"
    no(lambda: D(2, 0), "the same song twice")
    no(lambda: S.dedicate({"room": dr["code"], "token": "dt2", "song": songs[4]["k"], "to": " "}), "no name")
    D(0, 5); D(0, 6); no(lambda: D(0, 7), "at most 5 waiting per player")
    v = S.view(dr, "player", ps[2], ""); assert "src" not in json.dumps(v["ded"]) and "Zz-D" not in json.dumps(v["ded"]), "phones see stars, never names or links"
    assert S.view(dr, "tv", None, "")["ded"]["q"][0]["src"].startswith("vid")
    with S.CV: S.ded_tick(dr)
    n = dr["dnow"]; assert n["pid"] == "d0" and n["ends"] - n["t0"] == S.DED_CAP, "a full song runs until the TV says it ended"; assert n["mo"] and 6000 < n["t0"] - S.now() <= S.DED_MO and S.view(dr, "tv", None, "")["ded"]["now"]["mo"] == 1, "the message comes first, then the song"
    S.ded_report({"room": dr["code"], "k": n["k"], "t0": n["t0"], "dur": 245.5, "at": 10}); assert n["ends"] == n["p0"] + 247000 and n["real"] and abs(S.now() - 10000 - n["p0"]) < 1000
    S.ded_report({"room": dr["code"], "k": "nope", "t0": n["t0"], "done": 1}); assert dr["dnow"] is n, "a stale TV report is ignored"
    S.ded_report({"room": dr["code"], "k": n["k"], "t0": n["t0"], "done": 1}); assert dr["dnow"] is None
    with S.CV: S.ded_tick(dr)
    assert dr["dnow"]["to"] == "Dadi"
    n = dr["dnow"]; n["t0"] = n["p0"] = S.now() - 60000; n["ends"] = n["p0"] + 200000; n["real"] = True   # the TV is a minute into a 200 s song
    with S.CV: S.start_game(dr, "kbc", None, 3); S.ded_tick(dr)
    assert dr["dnow"] is None and dr["dhold"]["to"] == "Dadi" and abs(dr["dhold"]["pos"] - 60000) < 1000, "a game pauses the song"
    assert S.view(dr, "admin", None, "")["ded"]["hold"]["a"] == n["a"]
    no(lambda: D(2, 8), "not during a game")
    with S.CV: dr["game"]["phase"] = "end"; dr["game"]["t_end"] = S.now(); dr["game"]["ends"] = None; S.ded_tick(dr)
    assert dr["dnow"] is None and dr.get("dhold"), "the podium has its moment first"
    with S.CV: dr["game"]["t_end"] = S.now() - 13000; S.ded_tick(dr)
    m = dr["dnow"]; assert m["to"] == "Dadi" and m["real"] and abs((m["t0"] - m["p0"]) - 60000) < 1000 and m["ends"] - m["p0"] == 200000 and not dr.get("dhold") and "mo" not in m and m["t0"] - S.now() < 3000, "then it carries on from where it stopped, without the message again"
    with S.CV: S.start_game(dr, "kbc", None, 3); S.ded_tick(dr); S.admin(dr, {"do": "dskip"})
    assert not dr.get("dhold"), "skip during a game drops the paused song"
    with S.CV: dr["game"] = None
    k0 = dr["ded"][0]["k"]; assert S.dedicate({"room": dr["code"], "token": "dt0", "do": "remove", "song": k0})["ok"] and all(d["k"] != k0 for d in dr["ded"])
    with S.CV: S.admin(dr, {"do": "set", "ded_on": False})
    no(lambda: D(2, 9), "switched off")
    S.ROOMS.pop(dr["code"])
    print("ok song dedications")
    # the song clip queue, against a pretend Apple: found, not found, limit reached, carrying on; a song without a clip is never asked
    keep = dict(S.SONG_CACHE), S.packs_cached, S.save_songs, S.urllib.request.urlopen; S.SONG_CACHE.clear(); S.save_songs = lambda: None
    CS = [dict(q=f"Song{w}", a=f"Song {w}", alt=[], artist=f"Singer {w}", film=f"Film {w}", note="", key=w, pack="New") for w in ("Alpha", "Bravo", "Chandni", "Dilbar", "Emotion", "Farishta")]
    S.packs_cached = lambda d: {"New": CS} if d["id"] == "song" else keep[1](d); apple = dict(mode="ok", n=0)
    def fake(q, timeout=0):
        u = S.urllib.parse.unquote_plus(q.full_url); apple["n"] += 1
        if apple["mode"] == "limit": raise urllib.error.HTTPError(u, 403, "limit", {}, None)
        if q.get_method() == "HEAD":
            if apple["mode"] == "gone": raise urllib.error.HTTPError(u, 404, "gone", {}, None)
            return S.io.BytesIO(b"")
        x = next(x for x in CS if x["a"] in u); res = [] if x["key"] == "Bravo" else [dict(trackName=x["a"], artistName="Someone Else" if x["key"] == "Dilbar" else x["artist"], collectionName=x["film"] + " (Original Soundtrack)", previewUrl="http://apple/" + x["key"])]
        return S.io.BytesIO(json.dumps({"results": res}).encode())
    S.urllib.request.urlopen = fake; S.ITUNES.update(err=0, wait=0)
    try:
        assert S.clips_api({})["wait"] == 6; S.CLIPS["first"] = [S.song_k(CS[1])]; w = S.clip_step(); c = S.clips_api({}); assert c["miss"] == 1 and c["none"][0]["a"] == "Song Bravo" and w >= 9, "new ones first; no clip: not found; the pace follows the number of searches"
        S.clip_step(); apple["mode"] = "limit"; w = S.clip_step(); c = S.clips_api({}); assert (c["ready"], c["wait"], c["miss"]) == (1, 4, 1) and 55 < c["off"] <= 60 and c["why"] == "busy" and w > 55, c
        n = apple["n"]; S.clip_step(); assert apple["n"] == n, "Apple is left alone while the limit lasts"
        S.ITUNES["err"] = 0; S.clip_step(); assert S.itunes_off() > 100, "and longer the second time"
        with S.CV: qr = S.new_room("Clips")
        L = S.left_info(qr)["song"]; assert L["left"] == 1 and L["packs"]["New"] == 1 and L["wait"] == 4, "only songs with a clip count"
        apple["mode"] = "ok"; S.ITUNES["err"] = 0
        while S.clips_api({})["wait"]: S.clip_step()
        c = S.clips_api({}); assert (c["ready"], c["miss"], c["off"]) == (5, 1, 0) and S.SONG_CACHE[S.song_k(CS[3])][0], "another singer on Apple, but the same film: it is the song"
        S.load_packs, kl = (lambda d: {"New": CS}), S.load_packs
        for _ in range(8):
            with S.CV: S.start_game(qr, "song", "New", 6)
            for _ in range(100):
                if qr["game"]["phase"] != "loading": break
                time.sleep(.02)
            g = qr["game"]; assert g["phase"] == "intro" and g["n"] == 5 and all(x["audio"] and "Bravo" not in x["note"] for x in g["items"]), "never a song without a clip"
        S.load_packs = kl
        for k in S.SONG_CACHE: S.SONG_CACHE[k][1] -= 4.5 * 86400
        S.clip_step(); assert S.clips_api({})["ready"] == 5; apple["mode"] = "gone"; S.clip_step(); assert S.clips_api({})["wait"] == 1, "a clip that disappeared goes back in the queue"
        apple["mode"] = "ok"; assert S.clips_api({"do": "clipretry"})["miss"] == 0; S.ROOMS.pop(qr["code"])
    finally: S.packs_cached, S.save_songs, S.urllib.request.urlopen = keep[1:]; S.SONG_CACHE.clear(); S.SONG_CACHE.update(keep[0]); S.ITUNES.update(err=0, wait=0)
    zc = call("/api/content", {"pin": "123456", "game": "song", "do": "clips"}); assert zc.get("wait", -1) >= 0, zc
    print("ok song clip queue")
    # Guess the Song: players name the film; the four options are films, never song titles
    sg = next(x for x in S.GAMES if x["id"] == "song"); pool = [dict(y) for v in S.load_packs(sg).values() for y in v]
    for _ in range(20):
        got = [dict(x) for x in random.sample(pool, 12)]; S.song_choices(got, pool)
        titles = {y["a"].casefold() for y in pool}
        for x in got:
            if S.song_film(x):
                opts = [x["a"]] + x["wrong"]
                assert x["a"] == S.song_film(x) and "film" in x["q"], x
                assert len({o.casefold() for o in opts}) == 4, ("no film twice", opts)
                assert all(o.casefold() not in titles or o.casefold() in {S.song_film(y).casefold() for y in pool} for o in opts), ("films only", opts)
                assert x["note"].startswith("🎵 "), "the song's name shows at the reveal"
            else: assert " — " in x["a"] or x["a"] in [y["a"] for y in pool], ("no film: the song itself", x)
    carol = next(y for y in pool if y["pack"].startswith("Christmas")); assert not S.song_film(carol)
    assert not S.song_film({"film": "Punjabi hit"}) and not S.song_film({"film": "1978"}) and S.song_film({"film": "Padosan"}) == "Padosan"
    print("ok guess the song: film options")
    # any song from a YouTube search: family-safe music only, results cached, only a searched video can be dedicated
    calls = []
    def fake(params):
        calls.append(params)
        return [{"id": {"videoId": "abc123"}, "snippet": {"title": "Kesariya &amp; Love | Brahmastra | Arijit", "channelTitle": "Sony Music - Topic", "liveBroadcastContent": "none"}},
                {"id": {"videoId": "kar1"}, "snippet": {"title": "Kesariya Karaoke", "channelTitle": "X", "liveBroadcastContent": "none"}}]
    S.yt_call = fake; S.ded_audio = real_audio
    with S.CV:
        yr = S.new_room("YT"); yr["players"]["y0"] = dict(id="y0", token="yt0", name="Zz-Y", av=S.load_avatars()[0]["id"], team=None, score=0, seen=S.now(), fifty=True)
    res = S.yt_search({"room": yr["code"], "token": "yt0", "q": "kesariya"})["items"]
    assert [x["k"] for x in res] == ["yabc123"] and res[0]["a"] == "Kesariya & Love" and res[0]["film"] == "Sony Music", res
    assert calls[0]["safeSearch"] == "strict" and calls[0]["videoCategoryId"] == "10"
    S.yt_search({"room": yr["code"], "token": "yt0", "q": "Kesariya "}); assert len(calls) == 1, "same words are not searched twice"
    try: S.dedicate({"room": yr["code"], "token": "yt0", "song": "yNOTSEARCHED", "to": "Ma"}); raise AssertionError("only searched videos")
    except S.Oops: pass
    S.dedicate({"room": yr["code"], "token": "yt0", "song": "yabc123", "to": "Ma"})
    assert yr["ded"][0]["kind"] == "yt" and yr["ded"][0]["src"] == "abc123" and yr["ded"][0]["a"] == "Kesariya & Love"
    S.ROOMS.pop(yr["code"])
    print("ok youtube search")
    # a pasted YouTube link: checked with YouTube's public preview (no key, no daily limit)
    import io, urllib.error
    seen = []
    def fake_open(rq, timeout=0):
        u = rq.full_url if hasattr(rq, "full_url") else rq; seen.append(u)
        if "NoEmbed" in u: raise urllib.error.HTTPError(u, 401, "no", {}, None)
        return io.BytesIO(json.dumps({"title": "Kesariya - Full Song | Brahmastra", "author_name": "Sony Music India"}).encode())
    real_open = S.urllib.request.urlopen; S.urllib.request.urlopen = fake_open
    try:
        with S.CV:
            lr = S.new_room("YL"); lr["players"]["l0"] = dict(id="l0", token="lt0", name="Zz-L", av=S.load_avatars()[0]["id"], team=None, score=0, seen=S.now(), fifty=True)
        it = S.yt_link({"room": lr["code"], "token": "lt0", "url": "https://youtu.be/BddP6PYo2gs?si=abc"})["item"]
        assert it["k"] == "yBddP6PYo2gs" and it["a"] == "Kesariya - Full Song" and it["film"] == "Sony Music India", it
        assert S.yt_link({"room": lr["code"], "token": "lt0", "url": "https://www.youtube.com/watch?v=BddP6PYo2gs&t=5"})["item"]["k"] == "yBddP6PYo2gs" and len(seen) == 1, "same video is not checked twice"
        S.YT_LAST.clear()
        for bad in ("hello there", "https://example.com/watch?v=BddP6PYo2gs"):
            try: S.yt_link({"room": lr["code"], "token": "lt0", "url": bad}); raise AssertionError("not a youtube link: " + bad)
            except S.Oops: pass
        try: S.yt_link({"room": lr["code"], "token": "lt0", "url": "https://youtube.com/shorts/NoEmbed1234"}); raise AssertionError("embedding off")
        except S.Oops as e: assert "outside YouTube" in str(e)
        S.ded_audio = real_audio
        S.dedicate({"room": lr["code"], "token": "lt0", "song": "yBddP6PYo2gs", "to": "Ma"}); assert lr["ded"][0]["src"] == "BddP6PYo2gs"
        saved = json.loads((S.DATA / "youtube_players.json").read_text("utf8"))
        assert saved[0] == {"k": "yBddP6PYo2gs", "a": "Kesariya - Full Song", "film": "Sony Music India"}, "a dedicated link is kept for next time"
        S.YTV.clear(); S.YTV.update({x["k"]: x for x in S.YTKEEP}); assert "yBddP6PYo2gs" in S.YTV, "saved links can be dedicated after a restart"
    finally: S.urllib.request.urlopen = real_open
    S.ROOMS.pop(lr["code"])
    print("ok youtube links")
    # the owner's song table: hide, move, rename, new source, remove and bring back, guests' songs waiting for an OK
    keep = (list(S.YTKEEP), dict(S.YT)); S.urllib.request.urlopen = lambda rq, timeout=0: io.BytesIO(json.dumps({"title": "Nice Song", "author_name": "Channel"}).encode())
    A = lambda do=None, **k: S.songs_api({"do": do, **k}); row = lambda k: next((x for x in A()["songs"] if x["k"] == k), None); names = lambda: [x["k"] for x in S.ded_songs() + S.yt_mine()]
    def no2(why, *a, **k):
        try: A(*a, **k); raise AssertionError(why)
        except S.Oops: pass
    try:
        lib = [x for x in S.ded_songs() if not x.get("file")]; k1, k2, p1 = lib[0]["k"], lib[1]["k"], lib[0]["pack"]; kv = S.YTKV[0]
        A("set", ks=[k1], w="hide"); assert k1 not in names() and row(k1)["hide"] and S.YTKV[0] > kv; A("set", ks=[k1], w="show"); assert k1 in names()
        A("set", ks=[k1, k2], w="del"); assert k1 not in names() and row(k2)["del"]; A("set", ks=[k1, k2], w="back"); assert {k1, k2} <= set(names())
        A("edit", k=k1, a="New Name", film="New Film", pack="Our own", url="https://youtu.be/AAAAAAAAAA1"); x = next(x for x in S.ded_songs() if x["k"] == k1)
        assert (x["a"], x["film"], x["pack"]) == ("New Name", "New Film", "Our own") and S.ded_audio(x) == ("yt", "AAAAAAAAAA1") and json.loads(S._sed_f.read_text("utf8"))["songs"][k1]["a"] == "New Name"
        A("pack", p=p1, name="Renamed"); assert any(x["pack"] == "Renamed" for x in S.ded_songs()) and not any(x["pack"] == p1 for x in S.ded_songs()); no2("two with one name", "pack", p=p1, name="Our own")
        A("pack", p=p1, hide=True); assert k2 not in names(); A("pack", p=p1, hide=False); assert k2 in names()
        A("add", url="https://youtu.be/BBBBBBBBBB2", pack="Our own"); assert row("yBBBBBBBBBB2") == dict(k="yBBBBBBBBBB2", a="Nice Song", film="Channel", pack="Our own", v="BBBBBBBBBB2", by="own", bad=False), row("yBBBBBBBBBB2")
        no2("twice", "add", url="https://youtu.be/BBBBBBBBBB2"); no2("no link", "add", a="X"); no2("not a link", "add", url="https://example.com"); no2("unknown", "zap"); no2("unknown", "set", ks=[k1], w="zap")
        A("guests", ok=True)
        with S.CV: S.yt_keep(dict(k="yCCCCCCCCCC3", a="Guest", film=""))
        assert row("yCCCCCCCCCC3")["wait"] and "yCCCCCCCCCC3" not in names()
        A("set", ks=["yCCCCCCCCCC3"], w="ok"); assert "yCCCCCCCCCC3" in names(); A("edit", k="yCCCCCCCCCC3", a="Fixed", url="https://youtu.be/DDDDDDDDDD4"); assert row("yDDDDDDDDDD4")["a"] == "Fixed" and not row("yCCCCCCCCCC3")
        with S.CV: S.yt_keep(dict(k="yDDDDDDDDDD4", a="Old title", film=""))
        assert row("yDDDDDDDDDD4")["a"] == "Fixed", "the owner's name stays when it is dedicated again"
        A("set", ks=["yDDDDDDDDDD4"], w="hide"); assert S.yt_off("yDDDDDDDDDD4"); A("set", ks=["yDDDDDDDDDD4"], w="del"); assert not row("yDDDDDDDDDD4") and not S.yt_off("yDDDDDDDDDD4")
    finally:
        S.urllib.request.urlopen = real_open; S.YTKEEP = keep[0]; S.YT.clear(); S.YT.update(keep[1]); S.SED.update(songs={}, packs={}, ok=False); S.ytk_save(); S.yt_save(); S._sed_f.unlink(missing_ok=True)
    print("ok song table")
    # the admin's playlist between games: plays by itself, players' dedications go first
    lib = S.ded_songs()[:3]
    for i, x in enumerate(lib): S.YT[x["k"]] = f"pl{i}"
    with S.CV:
        pr = S.new_room("PL"); pr["players"]["q0"] = dict(id="q0", token="pt0", name="Zz-P", av=S.load_avatars()[0]["id"], team=None, score=0, seen=S.now(), fifty=True)
        opts = dict(S.ded_view(pr, "admin")["plo"]); assert opts[S.PL_ALL] >= 3 and opts[lib[0]["pack"]] >= 1, opts
        S.admin(pr, {"do": "plist", "id": lib[0]["pack"]}); assert pr["pl"]["name"] == lib[0]["pack"]
        S.ded_tick(pr); n = pr["dnow"]; assert n and n["pl"] and n["pid"] is None and n["kind"] == "yt", n
        v = S.view(pr, "tv", None, ""); assert v["ded"]["now"]["pl"] == 1 and v["ded"]["plist"] == lib[0]["pack"]
    S.ded_audio = lambda it: ("yt", "dedvid")
    S.dedicate({"room": pr["code"], "token": "pt0", "song": next(x["k"] for x in lib if x["k"] != n["k"]), "to": "Ma"})
    S.dedicate({"room": pr["code"], "token": "pt0", "song": n["k"], "to": "Pa"})   # the playlist's own song can still be dedicated
    with S.CV:
        S.ded_tick(pr); assert pr["dnow"] is n, "the playlist song finishes first"
        n["ends"] = S.now() - 1; S.ded_tick(pr); S.ded_tick(pr); assert pr["dnow"]["pid"] == "q0" and pr["dnow"]["to"] == "Ma", "a dedication plays next"
        pr["dnow"]["ends"] = S.now() - 1; S.ded_tick(pr); S.ded_tick(pr); assert pr["dnow"]["to"] == "Pa"
        pr["dnow"]["ends"] = S.now() - 1; S.ded_tick(pr); S.ded_tick(pr); assert pr["dnow"].get("pl"), "then the playlist carries on"
        S.admin(pr, {"do": "plist", "id": ""}); assert pr["pl"] is None and pr["dnow"] is None, "stopping the playlist stops its song"
        try: S.admin(pr, {"do": "plist", "id": "Nope"}); raise AssertionError("empty playlist")
        except S.Oops: pass
    S.ded_audio = real_audio
    for x in lib: S.YT.pop(x["k"], None)
    S.ROOMS.pop(pr["code"])
    print("ok playlist")
    # a label blocks its video outside YouTube (error 150): the TV moves on to another upload of the same song at once
    with S.CV:
        br = S.new_room("Blocked"); br["players"]["b0"] = dict(id="b0", token="bt0", name="Zz-B", av=S.load_avatars()[0]["id"], team=None, score=0, seen=S.now(), fifty=True)
        k = songs[3]["k"]; S.YT[k] = "v1"; S.YTALT[k] = ["v2", "v3"]
        br["ded"] = [dict(k=k, a="Test song", film="", to="Ma", pid="b0", kind="yt", src="v1")]; S.ded_tick(br); n = br["dnow"]
    S.ded_report({"room": br["code"], "k": k, "t0": n["t0"], "done": 1, "err": "150"}); assert br["dnow"] is n, "waits for other TVs"
    n["fail"]["at"] = 0
    with S.CV: S.ded_tick(br)
    assert br["dnow"] is None and br["ded"][0]["src"] == "v2" and br["ded"][0]["tries"] == 1 and "v1" not in S.YTBAD and S.YT[k] == "v1", br["ded"]
    with S.CV: S.YTFAIL["v1"] = 1; S.ded_retry(br, n)   # the same video fails a second time: now it is remembered as blocked
    assert "v1" in S.YTBAD and S.YT[k] == "v2", (S.YT[k], S.YTBAD)
    br["ded"] = br["ded"][:1]
    with S.CV: S.ded_tick(br); n = br["dnow"]
    S.ded_report({"room": br["code"], "k": k, "t0": n["t0"], "done": 1})   # just ended: no retry
    assert br["ded"] == [] and S.YT[k] == "v2", br["ded"]
    with S.CV: S.YT[k] = "w1"; S.YTALT[k] = ["w2"]; br["ded"] = [dict(k=k, a="Test song", film="", to="Ma", pid="b0", kind="yt", src="w1")]; S.ded_tick(br); n = br["dnow"]
    S.ded_report({"room": br["code"], "k": k, "t0": n["t0"], "done": 1, "err": "150", "ip": 1})   # a TV opened by number: try the next upload, remember nothing
    n["fail"]["at"] = 0
    with S.CV: S.ded_tick(br)
    assert br["ded"][0]["src"] == "w2" and "w1" not in S.YTBAD and S.YT[k] == "w1", br["ded"]
    with S.CV: br["ded"] = [dict(k=k, a="Test song", film="", to="Ma", pid="b0", kind="yt", src="w3")]; S.ded_tick(br); n = br["dnow"]
    S.ded_report({"room": br["code"], "k": k, "t0": n["t0"], "dur": 200}); S.ded_report({"room": br["code"], "k": k, "t0": n["t0"], "done": 1, "err": "150", "ip": 1})
    n.get("fail", {})["at"] = 0
    with S.CV: S.ded_tick(br)
    assert br["dnow"] is n, "one TV failing does not stop a song another TV is playing"
    say = lambda **b: S.ded_report({"room": br["code"], "k": k, "t0": n["t0"], **b})
    say(tv="A", dur=200, at=5); say(tv="B", dur=200, at=5); say(tv="A", done=1, err="5"); assert br["dnow"] is n
    p0 = n["p0"]; say(tv="B", dur=200, at=0); assert n["p0"] >= p0 + 4000 and n["ends"] == n["p0"] + 201500, "a TV that had to wait still gets the end of the song"
    say(tv="B", done=1, err="5"); assert br["dnow"] is None, "the last TV's player crashed: no silence, the next song plays"
    with S.CV: S.YT[k] = "s1"; S.YTALT[k] = ["s2"]; br["ded"] = [dict(k=k, a="Test song", film="", to="Ma", pid="b0", kind="yt", src="s1")]; S.ded_tick(br); n = br["dnow"]
    say(tv="B", done=1, short=1); assert br["dnow"] is None and br["ded"][0]["src"] == S.YT[k] == "s2" and br["ded"][0]["to"] == "Ma" and "s1" in S.YTBAD, "a short clip gives way to the full song"
    with S.CV: S.SED["songs"][k] = {"v": "s2"}; S.ded_tick(br); n = br["dnow"]
    say(tv="B", done=1, short=1); assert br["dnow"] is None and br["ded"] == [] and S.YT[k] == "s2", "the owner's own choice stays"
    S.SED["songs"].pop(k)
    # a break between two games: winners, then songs and a countdown, then the next game by itself
    import copy
    with S.CV:
        bk = S.new_room("Break"); bk["players"]["b0"] = copy.deepcopy(br["players"]["b0"]); A = lambda **b: S.admin(bk, b); T = lambda: S.view(bk, "tv", None, "")
        assert T()["brk"] == 0 and "rest" not in T(); A(do="set", brk=3); A(do="set", brk=99); A(do="set", brk="x"); assert T()["brk"] == 3
        def finish(): S.start_game(bk, "kbc", None, 2); S.end_game(bk)
        A(do="set", auto=False); finish(); assert bk["game"]["ends"]; S.advance(bk); assert bk["game"] is None and not bk["rest"], "last game: no break, back to the lobby"
        A(do="queue", game="emoji", n=2); finish(); assert 12000 < bk["game"]["ends"] - S.now() < 26000, "also without autopilot"
        k = S.ded_songs()[0]["k"]; S.YT[k] = "brk"; bk["ded"] = [dict(k=k, a="Song", film="", to="Ma", pid="b0", kind="yt", src="brk")]
        A(do="rest", w="start"); t = T(); assert bk["game"] is None and t["rest"]["id"] == "emoji" and 178000 < t["rest"]["ends"] - S.now() <= 180000 and t["ded"]["now"]["a"] == "Song", "the song starts with the break"
        A(do="rest", w="add"); assert S.rest_left(bk) > 238000; A(do="rest", w="pause"); a = S.rest_left(bk); time.sleep(.05); assert S.rest_left(bk) == a and T()["rest"]["left"] == a; bk["rest"]["ends"] = 0; S.rest_tick(bk); assert bk["rest"], "paused"
        A(do="rest", w="add"); assert S.rest_left(bk) == a + 60000; A(do="rest", w="go"); assert T()["rest"]["left"] is None and abs(S.rest_left(bk) - a - 60000) < 1000
        for _ in range(80): A(do="rest", w="add")
        assert S.rest_left(bk) <= 3600000, "an hour at most"
        n = bk["dnow"]; n.update(real=True, p0=S.now() - 60000, ends=S.now() + 140000); bk["rest"]["ends"] = S.now() - 1
        S.rest_tick(bk); S.ded_tick(bk); assert bk["game"]["id"] == "emoji" and not bk["rest"] and bk["dhold"]["a"] == "Song" and not bk["queue"], "time is up: the game starts, the song waits for the next break"
        A(do="queue", game="kbc", n=2); S.end_game(bk); S.start_rest(bk); assert bk["dnow"]["a"] == "Song" and bk["dnow"]["p0"] < S.now() - 50000, "and carries on"
        bk["dnow"] = None; bk["ded"] = [dict(k=k, a="Late", film="", to="Ma", pid="b0", kind="yt", src="brk")]; bk["rest"]["ends"] = S.now() + 9000; S.ded_tick(bk); assert bk["dnow"] is None, "no new song in the last seconds"
        A(do="set", finale=True); S.rest_tick(bk); assert T()["rest"]["left"], "the finale holds the break"; A(do="set", finale=False); A(do="rest", w="go")
        A(do="clearq"); S.rest_tick(bk); assert not bk["rest"] and "rest" not in T(), "nothing to wait for"
        A(do="queue", game="kbc", n=2); finish(); S.start_rest(bk); A(do="start", game="emoji", n=2); assert bk["game"] and not bk["rest"], "starting a game ends the break"
        A(do="set", brk=0); S.end_game(bk); assert bk["game"]["ends"] is None; A(do="set", brk=2); assert bk["game"]["ends"]; A(do="rest", w="start"); A(do="next"); assert bk["game"]["id"] == "kbc" and not bk["rest"], "start now"
        assert "brk" in S.HOST_SET and "rest" in S.HOST_DO; S.YT.pop(k); S.ROOMS.pop(bk["code"])
    print("ok break between games")
    k = br["dhist"][-1]["k"]
    # swiping on the TV: next, back, and never a moment without a song in between
    with S.CV:
        L = S.ded_songs()[4:7]
        for i, x in enumerate(L): S.YT[x["k"]] = f"sw{i}"
        br["dhist"] = []; br["ded"] = [dict(k=x["k"], a=x["a"], film="", to="Ma", pid="b0", kind="yt", src=f"sw{i}") for i, x in enumerate(L)]; S.ded_tick(br)
    cur = lambda: br["dnow"]["src"]
    def swipe(way): n = br["dnow"]; S.ded_report({"room": br["code"], "k": n["k"], "t0": n["t0"], "tv": "B", "done": 1, "move": way})
    seen = []
    for way in (1, -1, -1, 1, 1): old = br["dnow"]; swipe(way); seen.append(cur()); assert br["dnow"] is not old; old["t0"] -= 1; br["dnow"]["t0"] -= 50
    assert seen == ["sw1", "sw0", "sw0", "sw1", "sw2"] and br["ded"] == [] and not br["dfwd"], seen
    swipe(-1); assert cur() == "sw1" and not br["dnow"].get("mo"), "the message is not shown twice"
    with S.CV: S.admin(br, {"do": "dskip"}); assert cur() == "sw2"
    swipe(1); assert br["dnow"] is None, "nothing left"
    S.ded_report({"room": br["code"], "k": "x", "t0": 1, "done": 1, "move": 1})
    for x in L: S.YT.pop(x["k"])
    S.ROOMS.pop(br["code"])
    print("ok blocked videos")
    # Guess the Song is on in customer rooms; where the owner switches it off, Hum It! takes its place, whatever is asked for
    with S.CV:
        hr = S.new_customer({"email": "hum@x.yz", "exp": soon(9e6)}); own = S.new_room("Own"); hr["fresh"] = False
        S.admin(hr, {"do": "queue", "game": "song", "n": 3}); assert S.clips_on(hr) and [x["id"] for x in hr["queue"]] == ["song"] and "song" in [x["id"] for x in S.view(hr, "admin", None, "")["queue"]], "on from the start"
        S.host_admin(hr, {"host": hr["cust"]["key"], "do": "set", "clips": False}); assert S.clips_on(hr), "not the customer's to switch"
        S.admin(hr, {"do": "clearq"}); S.admin(hr, {"do": "set", "clips": False})
        for i in range(3): hr["players"][f"h{i}"] = dict(id=f"h{i}", token=f"ht{i}", name=f"Zz-H{i}", av=f"v{i}", score=0, team=None, seen=S.now(), fifty=True)
        S.admin(hr, {"do": "queue", "game": "song", "n": 3}); S.admin(hr, {"do": "queuemany", "games": [{"id": "song", "n": 4}]}); assert [x["id"] for x in hr["queue"]] == ["hum", "hum"], hr["queue"]
        S.admin(hr, {"do": "clearq"}); S.admin(hr, {"do": "queueall"}); assert "song" not in [x["id"] for x in hr["queue"]] and "hum" in [x["id"] for x in hr["queue"]]
        S.admin(own, {"do": "queue", "game": "song"}); assert own["queue"][0]["id"] == "song", "the owner's own rooms keep it"
        hr["queue"] = [dict(id="song", pack=None, n=3)]; hr["played"] = [dict(id="song", pack=None, n=3)]; S.cust_line(hr); assert hr["queue"][0]["id"] == hr["played"][0]["id"] == "hum", "saved rooms are changed too"
        hr["queue"] = []; assert "song" not in [x["id"] for x in S.view(hr, "tv", None, "")["games"]]
        S.admin(hr, {"do": "start", "game": "song", "n": 2}); hg = hr["game"]; assert hg["id"] == "hum" and len(hg["items"]) == 2 and all(x["pack"].startswith("Bollywood") for x in hg["items"]); S.advance(hr)
        A_ = hr["players"][hg["actor"]]; O_ = [p for p in hr["players"].values() if p is not A_]; see = lambda p: S.view(hr, "player", p, "")["game"]; first = see(A_); it0 = hg["items"][0]
        assert first["amActor"] and first["q"] == it0["key"] and it0["a"] in first["sub"] and it0["key"] in it0["note"] and len(set(it0["opts"])) == 4 and it0["a"] in it0["opts"], "the hummer sees the song and its film"
        for v in (see(O_[0]), S.view(hr, "tv", None, "")["game"]): assert "Which film" in v["q"] and not v.get("sub") and "a" not in v and "note" not in v and it0["key"] not in [v["q"]], "only the hummer sees the song"
        assert all("audio" not in S.view(hr, x, None, "")["game"] for x in ("tv", "admin"))
        play = lambda p, do, **k: S.play(hr, p, {"do": do, "uid": f'{hg["uid"]}-{hg["i"]}', **k})
        assert play(O_[0], "swap") == {} and see(A_)["q"] == first["q"], "only the hummer may swap"
        assert play(A_, "swap") == {"ok": 1} and see(A_)["q"] != first["q"] and hg["phase"] == "play" and len(set(see(O_[0])["opts"])) == 4 and play(A_, "swap") == {"ok": 1} and "No more" in play(A_, "swap")["msg"], "two swaps a turn"
        it1 = hg["items"][0]; ri = it1["opts"].index(it1["a"]); play(A_, "pick", o=ri); assert A_["id"] not in hg["ans"]; play(O_[0], "pick", o=ri); assert "already answered" in play(A_, "swap")["msg"]
        play(O_[1], "pick", o=(ri + 1) % 4); assert hg["allin"], "everyone but the hummer has answered"; S.reveal(hr); assert hg["gain"][O_[0]["id"]] == 120 and hg["gain"][A_["id"]] > 0 and O_[1]["id"] not in hg["gain"] and hg["first"] == O_[0]["id"], hg["gain"]
        # the owner can switch it on again; the customer can't
        S.host_admin(hr, {"host": hr["cust"]["key"], "do": "set", "clips": True}); assert not S.clips_on(hr) and not S.view(hr, "admin", None, "")["clips"], "not the customer's to switch on"
        hr["game"] = None; S.admin(hr, {"do": "set", "clips": True}); S.admin(hr, {"do": "queue", "game": "song", "n": 3}); assert [x["id"] for x in hr["queue"]] == ["song"] and S.view(hr, "tv", None, "")["games"][0]["id"] == "song"
        hr["game"] = dict(id="song"); S.admin(hr, {"do": "set", "clips": False}); assert hr["queue"][0]["id"] == "hum" and hr["game"] is None, "switched off again: straight away"
        S.ROOMS.pop(hr["code"]); S.ROOMS.pop(own["code"])
    print("ok hum it")
    # stars are made-up characters, each with its own emoji; nobody from the epics
    av = S.load_avatars(); assert len(av) >= 80 and len({a["id"] for a in av}) == len(av) and len({a["emoji"] for a in av if not a["pic"]}) == sum(not a["pic"] for a in av), "every star looks different"
    assert not any(a["pic"] for a in av) and not {S.slug(x["a"]) for v in S.load_packs(S.G["whoami"]).values() for x in v} & {a["id"] for a in av} and "Ramayan" not in " ".join(a["group"] for a in av)
    old = dict(players={"a": dict(av="tom-hanks"), "b": dict(av=av[0]["id"]), "c": dict(av="kajol")}); S.fix_stars(old); got = [p["av"] for p in old["players"].values()]; assert got[1] == av[0]["id"] and len(set(got)) == 3 and set(got) <= {a["id"] for a in av}, "saved rooms get new stars"
    # the English party: its categories exist, need no Indian languages, and a line-up can hold them
    for gid, ks in S.ENGLISH.items():
        have = S.load_packs(S.G[gid]); assert all(k in have for k in ks), (gid, ks); assert not any(S.GU_RE.search(json.dumps(x, ensure_ascii=False)) or S.HI_RE.search(json.dumps(x, ensure_ascii=False)) for k in ks for x in have[k]), gid
    assert S.eng_pack(S.G["world"]) == "" and S.eng_pack(S.G["puran"]) is None and S.eng_pack(S.G["quip"]) == "Party Comedy"
    with S.CV:
        er = S.new_customer({"email": "eng@x.yz", "exp": soon(9e6)}); S.admin(er, {"do": "queuemany", "games": [{"id": "song", "n": 5, "pack": S.eng_pack(S.G["song"])}, {"id": "kbc", "n": 9, "pack": S.eng_pack(S.G["kbc"])}, {"id": "world", "n": 3, "pack": "made up"}]})
        assert [(x["id"], x["pack"], x["n"]) for x in er["queue"]] == [("song", " + ".join(S.SONG_EN), 5), ("kbc", S.eng_pack(S.G["kbc"]), 9), ("world", None, 3)], er["queue"]
        er["players"]["e"] = dict(id="e", token="et", name="Zz", av="v", score=0, team=None, seen=S.now(), fifty=True); S.start_game(er, "kbc", S.eng_pack(S.G["kbc"]), 9); assert {x["pack"] for x in er["game"]["items"]} == set(S.ENGLISH["kbc"]); S.ROOMS.pop(er["code"])
    for d in S.GAMES:   # every question line is whole and appears once in its game
        if d["file"] and d["id"] != "hum":
            ks = [x["key"] for v in S.load_packs(d).values() for x in v if not x.get("finale") and "file" not in x]; dup = {k for k in ks if ks.count(k) > 1}; assert not dup, (d["id"], dup)
    print("ok english party")
    # what people type in Chitrakaar and Dumb Charades shows on the TV; a near-miss or the answer never shows its text
    with S.CV:
        for gid in ("draw", "charades"):
            fr = S.new_room("Feed")
            for i in range(4): fr["players"][f"f{i}"] = dict(id=f"f{i}", token=f"ft{i}", name=f"Zz-{i}", av=S.load_avatars()[i]["id"], team=None, score=0, seen=S.now(), fifty=True)
            S.start_game(fr, gid, None, 2); S.advance(fr); fg = fr["game"]; who = [p for p in fr["players"] if p != fg["actor"]]; say = lambda p, t: S.play(fr, fr["players"][p], dict(uid=f'{fg["uid"]}-{fg["i"]}', do="guess", text=t))
            say(who[0], "purple washing machine"); say(who[1], S.item(fg)["a"]); fd = S.view(fr, "tv", None, "")["game"]["feed"]
            assert [(x["id"], x["t"], x["s"]) for x in fd] == [(who[0], "purple washing machine", "no"), (who[1], "", "ok")], (gid, fd); [say(who[2], f"zebra number {i}") for i in range(45)]; fd = S.view(fr, "player", fr["players"][fg["actor"]], "")["game"]["feed"]; assert [x["n"] for x in fd] == list(range(39, 47)), "the one drawing sees them too, and every guess has its own number"; S.ROOMS.pop(fr["code"])
    print("ok guesses on the TV")
    # drawing: colours, fills and shapes reach the TV, one stroke can be taken back, nonsense is dropped
    with S.CV:
        dr = S.new_room("Ink"); [dr["players"].update({f"d{i}": dict(id=f"d{i}", token=f"dt{i}", name=f"Zz-{i}", av=S.load_avatars()[i]["id"], team=None, score=0, seen=S.now(), fifty=True)}) for i in range(2)]
        S.start_game(dr, "draw", None, 1); S.advance(dr); dg = dr["game"]; me = dr["players"][dg["actor"]]; no = next(p for p in dr["players"].values() if p is not me); ink = lambda p, **k: S.play(dr, p, dict(uid=f'{dg["uid"]}-{dg["i"]}', do="ink", **k)); L = lambda: [(e["t"], e.get("k"), e.get("s")) for e in S.LIVE[dr["code"]] if e["t"] != "clear"]
        ink(me, ops=[{"p": [.1, .1, .5, .5], "c": "#ff7a00", "w": 9, "s": 1}, {"p": [.1, .1, .6, .6], "c": "#123a8c", "w": 4, "k": "rect", "s": 2}, {"p": [.3, .3], "c": "#ffd400", "w": 1, "k": "fill", "s": 3}]); ink(me, ops={"p": [.1, .1, .5, .5], "c": "#e02424", "w": 9})
        assert L() == [("ink", "", 1), ("ink", "rect", 2), ("ink", "fill", 3), ("ink", "", 0)], L()
        ink(me, ops=[{"p": [.1], "c": "#ff7a00"}, {"p": [.1, .2], "c": "red", "k": "fill"}, {"p": [.1, .2, .3, .4], "c": "#ff7a00", "k": "bomb"}, {"p": ["x", .2, .3, .4], "c": "#ff7a00"}, {"p": [.1] * 402, "c": "#ff7a00"}, 7, None]); ink(no, ops=[{"p": [.1, .1, .5, .5], "c": "#ff7a00", "s": 9}]); ink(no, undo=1); assert len(L()) == 4, "nonsense and other players draw nothing"
        top = S.LIVE[dr["code"]][-1]["n"]; ink(me, undo=0); assert S.LIVE[dr["code"]][-1]["n"] > top, "the TV must see the undo"; ink(me, ops={"p": [.1, .1, .5, .5], "c": "#e02424", "w": 9}); S.LIVE[dr["code"]][:] = [e for e in S.LIVE[dr["code"]] if e["t"] != "undo"]
        ink(me, undo=2); assert L() == [("ink", "", 1), ("ink", "fill", 3), ("ink", "", 0), ("undo", None, 2)]; ink(me, clear=1); assert L() == []; S.ROOMS.pop(dr["code"])
    print("ok drawing tools")
    # play again: new questions, everyone from 0; used-up questions only come back after a yes
    with S.CV:
        ar = S.new_room("Again"); ar["fresh"] = False; D = list(S.load_packs(S.G["dialogue"])); small = D[3]; m = len(S.load_packs(S.G["dialogue"])[small])
        for i in range(3): ar["players"][f"a{i}"] = dict(id=f"a{i}", token=f"t{i}", name=f"N{i}", av=f"v{i}", score=50, team=None, seen=S.now())
        ar["teams"] = [dict(id="t", name="T", color="#fff", score=9)]
        def play(): g = ar["game"]; k = [x["key"] for x in g["items"]]; ar["used"].setdefault(g["id"], []).extend(k); g["phase"] = "end"; return k
        bad = lambda b, want: (lambda e: (_ for _ in ()).throw(AssertionError((b, e))) if want not in e else None)(oops(lambda: S.play_again(ar, b)))
        def oops(f):
            try: f()
            except S.Oops as e: return str(e)
            return ""
        bad({"game": "kbc"}, "nothing"); S.start_game(ar, "dialogue", small, m - 2); bad({"game": "dialogue", "pack": small}, "on now"); a = play()
        S.play_again(ar, {"game": "dialogue", "pack": small}); b2 = play(); assert len(b2) == 2 and not set(a) & set(b2) and all(p["score"] == 0 for p in ar["players"].values()) and ar["teams"][0]["score"] == 0, "only the new ones are left, from 0"
        bad({"game": "dialogue", "pack": small}, "has been played"); ar["used"]["dialogue"].append("other"); S.play_again(ar, {"game": "dialogue", "pack": small, "reuse": 1}); assert len(play()) == m - 2 and "other" in ar["used"]["dialogue"], "after a yes that category is fresh, others stay used"
        S.start_game(ar, "kbc", None, 5); k1 = play(); S.start_game(ar, "snakes", None, 1); ar["game"]["phase"] = "end"; ar["players"]["a0"]["score"] = 70
        assert [(x["id"], x["n"]) for x in S.view(ar, "admin", None, "")["played"]] == [("dialogue", m - 2), ("kbc", 5), ("snakes", 1)] and "played" not in S.view(ar, "tv", None, "")
        S.play_again(ar, {"all": 1, "reuse": 1}); assert [x["id"] for x in ar["queue"]] == ["dialogue", "kbc", "snakes"] and ar["game"] is None and ar["players"]["a0"]["score"] == 0 and ar["played"] == []
        ar["queue"].pop(0); S.advance(ar); assert ar["game"]["id"] == "kbc" and not set(k1) & {x["key"] for x in ar["game"]["items"]}, "the second evening has new questions"
        S.ROOMS.pop(ar["code"])
    assert "again" in S.HOST_DO, "the host has it too"
    print("ok play again")
    # game night requests: anyone can send one, only the owner's PIN reads them, and what comes in is checked
    R0 = {"name": " Asha  Shah ", "email": "Asha@Example.com", "phone": "+1 555 123 4567", "event": "Shah Wedding", "date": time.strftime("%Y-%m-%d", time.localtime(time.time() + 9e5)), "time": "18:30", "hours": 1.5, "adults": 20, "kids": 5, "notes": "<b>hi</b>\nline 2",
          "games": [{"id": "kbc", "packs": [list(S.load_packs(S.G["kbc"]))[0], "made up"], "n": 12, "idea": "Space"}, {"id": "kbc"}, {"id": "nope"}, {"id": "snakes", "n": 9}, 7, {"id": "song", "n": float("nan")}], "status": "booked", "note": "x"}
    for k, v in (("name", " "), ("email", "nope"), ("email", "a b@c.de"), ("phone", "javascript:1"), ("phone", "12"), ("date", "2020-01-01"), ("date", "soon"), ("time", "25:00"), ("hours", 99), ("kids", -1), ("adults", "5"), ("hours", True)): assert "lease" in call("/api/request", {**R0, k: v}).get("error", ""), (k, v)
    assert "reach you" in call("/api/request", {**R0, "email": "", "phone": ""})["error"] and call("/api/request", {**R0, "website": "spam"}) == {"ok": 1} and call("/api/requests", PINB)["requests"] == [], "nothing bad is kept"
    assert call("/api/request", R0) == {"ok": 1} and call("/api/request", {"name": "Only Phone", "phone": "(555) 123-4567", "games": "x"}) == {"ok": 1}; L = call("/api/requests", PINB)["requests"]; q = L[1]
    assert L[0]["name"] == "Only Phone" and L[0]["games"] == [] and q["name"] == "Asha Shah" and q["email"] == "asha@example.com" and q["status"] == "new" and q["note"] == "", "the sender can't set the owner's fields"
    assert [(x["id"], len(x["packs"]), x["n"], x["idea"]) for x in q["games"]] == [("kbc", 1, 12, "Space"), ("snakes", 0, None, ""), ("song", 0, None, "")], q["games"]
    RA = lambda **k: call("/api/requests", {**PINB, "id": q["id"], **k}); assert RA(do="status", status="contacted")["requests"][1]["status"] == "contacted" and "error" in RA(do="status", status="zz") and RA(do="note", note=" called ")["requests"][1]["note"] == "called"
    assert len(json.loads((Path(os.environ["DATA_DIR"]) / "requests.json").read_text("utf8"))) == 2 and len(RA(do="del")["requests"]) == 1 and "gone" in RA(do="note", note="x")["error"], "kept on disk; deleting removes it"
    with S.CV:   # a request turns into a room with its games lined up; several categories in one game are asked in equal parts
        W = list(S.load_packs(S.G["world"])); D = list(S.load_packs(S.G["dialogue"]))
        S.new_request({"name": "Combo", "email": "c@x.yz", "games": [{"id": "world", "packs": W[:3], "n": 9}, {"id": "kbc"}, {"id": "snakes"}, {"id": "dialogue", "packs": [D[3]], "n": 30}]}, "test"); rq = S.REQS[0]
        cb = S.new_customer({"email": "c@x.yz", "exp": soon(9e6), "req": rq["id"]}); assert [(x["id"], x["pack"], x["n"]) for x in cb["queue"]] == [("world", " + ".join(W[:3]), 9), ("kbc", None, 10), ("snakes", None, 1), ("dialogue", D[3], len(S.load_packs(S.G["dialogue"])[D[3]]))], cb["queue"]
        assert S.REQS[0]["status"] == "booked" and S.REQS[0]["room"] == cb["code"]
        S.start_game(cb, "world", cb["queue"][0]["pack"], 9); assert sorted(x["pack"] for x in cb["game"]["items"]) == sorted(W[:3] * 3), "three from each"
        S.start_game(cb, "dialogue", " + ".join((D[0], D[3])), 20); c = [x["pack"] for x in cb["game"]["items"]]; assert len(c) == 20 and c.count(D[3]) == len(S.load_packs(S.G["dialogue"])[D[3]]), "a small category gives all it has, the other fills up"
        assert S.packs_of({"A": 1, "A + B": 1}, "A + B") == ["A + B"] and S.packs_of({"A": 1}, "A + gone") == [] and S.new_customer({"email": "d@x.yz", "exp": soon(9e6), "req": "nope"})["queue"] == []
        S.ROOMS.pop(cb["code"])
    for _ in range(4): x = call("/api/request", R0)
    assert "several requests" in x["error"] and len(call("/api/requests", PINB)["requests"]) == 4, "five an hour from one visitor"
    ss = call("/api/songs", PINB); assert len(ss["songs"]) > 50 and ss["packs"][0][0] == S.PL_MINE and {x["name"] for x in call("/api/dsongs")["packs"]} <= {p[1] for p in ss["packs"]}
    n0 = call("/api/requests", PINB)["requests"]; a0, b0 = n0[0]["id"], n0[1]["id"]; [call("/api/requests", {**PINB, "id": x, "do": "status", "status": s}) for x, s in ((a0, "closed"), (b0, "new"))]
    assert len(call("/api/requests", {**PINB, "do": "clear", "ids": "x"})["requests"]) == len(n0), "needs a list"
    assert [x["id"] for x in call("/api/requests", {**PINB, "do": "clear", "ids": [a0, b0]})["requests"]] == [x["id"] for x in n0 if x["id"] != a0], "only closed requests are cleared"
    assert "PIN" in call("/api/requests", {"host": hk})["error"] and "Asha" not in json.dumps([call("/api/meta"), call("/api/open")]), "customers and visitors can't read them"
    print("ok game night requests")
    # the admin PIN can be changed on the admin page; changing the ADMIN_PIN setting itself takes over again (the way back in)
    old_env, old_pin = os.environ.pop("ADMIN_PIN", None), S.PIN
    for bad in ("12345", "abcdefgh", "1234567890123"):
        try: S.set_pin(bad); raise AssertionError("bad pin " + bad)
        except S.Oops: pass
    S.set_pin("24681357"); assert S.PIN == "24681357" and S._pin_load() == ("24681357", "admin"), "kept after a restart"
    assert S.voice_api({"do": "pin", "new": "13572468"})["ok"] and S.PIN == "13572468"
    os.environ["ADMIN_PIN"] = "99887766"; assert S._pin_load() == ("99887766", "env"), "a new ADMIN_PIN secret wins"
    S.set_pin("11223344"); assert S._pin_load() == ("11223344", "admin"), "then a PIN changed on the admin page wins again"
    os.environ.pop("ADMIN_PIN"); S.PIN = old_pin
    if old_env is not None: os.environ["ADMIN_PIN"] = old_env
    print("ok admin pin change")
    print("ALL PASSED")
finally: srv.terminate()
