"""Tests sending email against a stand-in for Google: no account, nothing leaves this computer.  python tests/test_mail.py"""
import base64, email, email.policy, json, os, socketserver, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request
from pathlib import Path
R = Path(__file__).resolve().parent.parent; PORT = 8779; B = f"http://127.0.0.1:{PORT}"; GOOD = "abcdefghijklmnop"; BOX = []
class Fake(socketserver.StreamRequestHandler):
    def handle(self):
        say = lambda x: self.wfile.write(x.encode() + b"\r\n"); say("220 fake"); to = ""
        while line := self.rfile.readline().decode().strip():
            u = line.upper()
            if u.startswith("EHLO"): say("250-fake"); say("250 AUTH PLAIN")
            elif u.startswith("AUTH PLAIN"): say("235 ok" if base64.b64decode(line.split()[2]).decode().split("\0")[2] == GOOD else "535 5.7.8 no")
            elif u.startswith("RCPT"): to = line.split("<")[1].split(">")[0]; say("550 5.1.1 nobody" if "nobody" in to else "550 5.4.5 Daily limit" if "limit" in to else "250 ok")
            elif u == "DATA":
                say("354 go"); d = b""
                while (x := self.rfile.readline()) != b".\r\n": d += x[1:] if x.startswith(b"..") else x
                BOX.append((to, email.message_from_bytes(d, policy=email.policy.default))); say("250 ok")
            elif u == "QUIT": say("221 bye"); return
            else: say("250 ok")
class Srv(socketserver.ThreadingTCPServer): daemon_threads = True; allow_reuse_address = os.name != "nt"
fake = Srv(("127.0.0.1", 0), Fake); threading.Thread(target=fake.serve_forever, daemon=True).start()
def call(path, b=None):
    try: return json.load(urllib.request.urlopen(urllib.request.Request(B + path, json.dumps(b).encode() if b is not None else None), timeout=30))
    except urllib.error.HTTPError as e: return json.load(e)
data = tempfile.mkdtemp()
def run(): 
    p = subprocess.Popen([sys.executable, "server.py"], cwd=R, stdout=subprocess.DEVNULL, env={**os.environ, "PORT": str(PORT), "ADMIN_PIN": "123456", "NO_BROWSER": "1", "NO_WARM": "1", "DATA_DIR": data, "MAIL_SMTP": f"127.0.0.1:{fake.server_address[1]}"})
    for _ in range(100):
        try: call("/api/meta"); return p
        except OSError: time.sleep(.1)
p = run()
try:
    P = {"pin": "123456"}; M = lambda do, **b: call("/api/mail", {**P, "do": do, **b})
    assert M("get") == {"on": False, "addr": ""}
    room = lambda to: call("/api/customer", {**P, "do": "new", "email": to, "name": "Shah Wedding", "exp": int(time.time() * 1000) + 9e6})["code"]
    c = room("guest@example.com"); X = dict(room=c, subj="Your room:\n Shah 🎉", html="<p>Hello <b>નમસ્તે</b></p>", text="Hello\n.dot\nનમસ્તે")
    assert "Settings" in M("send", **X)["error"], "not set up yet"
    assert "Gmail address" in M("save", addr="x", key=GOOD)["error"] and "16 letters" in M("save", addr="me@gmail.com", key="MyPassw0rd!")["error"] and "didn't accept" in M("save", addr="me@gmail.com", key="b" * 16)["error"] and not M("get")["on"]
    r = M("save", addr=" Me@Gmail.com ", key="abcd efgh ijkl mnop"); assert r == {"on": True, "addr": "me@gmail.com"}, r
    print("ok set up, wrong passwords refused")
    r = M("send", **X); assert r["ok"] and r["to"] == "guest@example.com", r
    to, m = BOX.pop(); assert to == "guest@example.com" and m["To"] == to and m["From"] == "Dhabadhabi <me@gmail.com>" and m["Subject"] == "Your room: Shah 🎉", m
    assert "<b>નમસ્તે</b>" in m.get_body(("html",)).get_content() and ".dot\nનમસ્તે" in m.get_body(("plain",)).get_content().replace("\r", "")
    sent = lambda: next(x for x in call("/api/rooms", P)["rooms"] if x["code"] == c)["cust"].get("mailed"); assert abs(sent() - time.time() * 1000) < 60000
    call("/api/customer", {**P, "room": c, "do": "code"}); assert not sent(), "a new code has not been sent yet"
    r = M("send", **X, me=True); assert r["to"] == "me@gmail.com" and BOX.pop()[0] == "me@gmail.com" and not sent(), "a copy to the owner"
    r = M("send", **{**X, "to": "stranger@example.com"}); assert r["to"] == "guest@example.com" and BOX.pop()[0] == "guest@example.com", "only ever to that room's customer"
    assert "typing mistake" in M("send", **{**X, "room": room("nobody@example.com")})["error"] and "limit" in M("send", **{**X, "room": room("limit@example.com")})["error"] and "customer" in M("send", **{**X, "room": call("/api/create", {**P, "name": "Mine"})["code"]})["error"]
    assert "empty" in M("send", room=c, subj="x")["error"] and not BOX
    print("ok sending")
    hk = call("/api/login", {"email": "guest@example.com", "code": next(x for x in call("/api/rooms", P)["rooms"] if x["code"] == c)["cust"]["code"]})["key"]
    assert "PIN" in call("/api/mail", {"host": hk, "room": c, "do": "get"})["error"], "the owner only"
    everything = json.dumps([M("get"), call("/api/voice", {**P, "do": "get"}), call("/api/ai", {**P, "do": "get"}), call("/api/rooms", P), call(f"/api/state?room={c}&tv=a")]); assert GOOD not in everything, "the password never leaves the server"
    p.terminate(); p.wait(); p = run(); assert M("get")["on"], "kept after a restart"
    assert M("clear") == {"on": False, "addr": ""} and GOOD not in (Path(data) / "settings.json").read_text("utf8")
    print("ok private, kept, removed")
finally: p.terminate(); p.wait(); fake.shutdown()
print("ALL PASSED")
