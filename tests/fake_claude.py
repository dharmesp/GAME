"""A stand-in for the Claude API, so the tests cost nothing. The words in the request choose what it answers."""
import http.server, json, threading
SEEN = []; HITS = {"busy": 0}
def row(op, id="", category="", **f): return dict(op=op, id=id, category=category, **f)
def q(n, **k): return {**dict(question=f"Zz question {n}?", right=f"right {n}", wrong1="w1", wrong2="w2", wrong3="w3", note="", flag=""), **k}
def answer(text):
    if "SPACE" in text:
        return [row("add", category="Space", **q(1, note="A | fact")), row("add", category="Space", **q(2)), row("add", category="space", **q(2)),            # the third is a repeat
                row("add", category="Flags", **q(3, flag="jp")), row("add", category="Flags", **q(4, flag="zz")), row("add", category="Space", **q(5, wrong1="right 5")),   # no such flag; two equal options
                row("change", "1.1", "Flags", **q(6)), row("remove", "1.2", "Flags", **q("", right="")), row("remove", "99.9", "x", **q(7))]
    if "KAHEVAT" in text:
        g = dict(question="ઝઝ... (Zz)", right="a", wrong1="b", wrong2="c", wrong3="d", note="m", en_question="Zz in English", en_right="A ; x", en_wrong1="B", en_wrong2="C", en_wrong3="D")
        return [row("add", category="New one", **g), row("add", category="New one", **{**g, "question": "ઝઝઝ... (Zzz)", "en_wrong3": ""})]
    return []
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def out(self, code, body, ct="application/json"):
        self.send_response(code); self.send_header("Content-Type", ct); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def err(self, code, msg): self.out(code, json.dumps({"type": "error", "error": {"type": "x", "message": msg}}).encode())
    def do_GET(self): self.out(200, b"{}") if self.headers["x-api-key"] == "sk-ant-api-good" and self.path == "/v1/models/claude-opus-5-6" else self.err(401, "bad key")
    def do_POST(self):
        b = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); text = b["messages"][0]["content"].split("The owner's request:")[-1]; SEEN.append((dict(self.headers), b))
        if "BUSY" in text and not HITS["busy"]: HITS["busy"] = 1; self.send_response(529); self.send_header("retry-after", "0"); self.send_header("Content-Length", "0"); self.end_headers(); return
        if "BROKE" in text: return self.err(400, "Your credit balance is too low")
        stop = "refusal" if "REFUSE" in text else "max_tokens" if "LONG" in text else "end_turn"; full = json.dumps({"reply": "Done. Please check line 1.", "changes": answer(text)}, ensure_ascii=False)
        ev = [dict(type="message_start", message=dict(model=b["model"], usage=dict(input_tokens=10000))), dict(type="content_block_start", index=0, content_block=dict(type="thinking", thinking="")), dict(type="content_block_start", index=1, content_block=dict(type="text", text="")),
              *[dict(type="content_block_delta", index=1, delta=dict(type="text_delta", text=full[i:i + 50])) for i in range(0, len(full), 50)], dict(type="message_delta", delta=dict(stop_reason=stop), usage=dict(output_tokens=5000)), dict(type="message_stop")]
        self.out(200, "".join(f"event: {e['type']}\ndata: {json.dumps(e, ensure_ascii=False)}\n\n" for e in ev).encode(), "text/event-stream")
def start():
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=s.serve_forever, daemon=True).start(); return f"http://127.0.0.1:{s.server_address[1]}"
