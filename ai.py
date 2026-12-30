"""✨ Ask AI: what each game's questions should be like, and the call to Claude that suggests new ones.
Only the owner's admin page uses this. Nothing here saves anything: server.py checks every suggestion and saves what the owner ticks."""
import json, os, re, time, urllib.error, urllib.request
import usage

MODEL = "claude-opus-5-6"
class AIErr(Exception): pass

W3 = [("wrong1", "wrong option"), ("wrong2", "wrong option"), ("wrong3", "wrong option")]
CHOICE = [("question", "the question"), ("right", "the right answer"), *W3, ("note", "a short line shown after the answer; may be empty")]
SAYING = [("question", "the first half of the saying, ending in ..."), ("right", "its real ending"), ("wrong1", "funny wrong ending"), ("wrong2", "funny wrong ending"), ("wrong3", "funny wrong ending"), ("note", "what the saying means, one simple line")]
# about: what makes a good question (shown to the owner and sent to the AI); ex: requests to tap and change
GUIDE = {
 "kbc": dict(f=CHOICE, about="Multiple-choice questions about India and Gujarat, for all ages in one room. One clearly right answer and three believable wrong ones. Each pack runs from easy to hard.",
    ex=["Add a new category: Indian Festivals, 15 questions, easy to hard", "Add 10 questions about Gujarati food", "Add a new category for kids under 10, 15 easy questions about India", "Find questions that are too hard for children and make them easier"]),
 "kahevat": dict(f=[*SAYING, ("en_question", "the first half in English"), ("en_right", "the right ending in English"), ("en_wrong1", "wrong1 in English"), ("en_wrong2", "wrong2 in English"), ("en_wrong3", "wrong3 in English")],
    about="The first half of a real Gujarati kahevat (or an English proverb), its real ending and three funny, modern wrong endings. Gujarati lines are written in Gujarati script followed by the same words in English letters in brackets, and always carry an English version of all five parts. Only real kahevat that elders would recognise.",
    ex=["Add 10 kahevat about money and business", "Add a new category: Kahevat about Family, 15 lines", "Make the wrong endings in the Tough pack funnier", "Add 10 easy kahevat that children learn at school"]),
 "song": dict(f=[("song", "song name; other accepted names after ;"), ("singer", "main singer, used to find the recording"), ("film", "film")],
    about="Real, well-known film songs with the correct singer and film. The app looks for a clip of each song online and takes the wrong options from the other films, so a new category needs at least 10 songs from different films.",
    ex=["Add a new category: 90s Romantic Hits, 20 songs", "Add 15 dance songs from 2015 to today", "Add a new category: Gujarati Film Songs, 15 songs", "Add 10 Kishore Kumar songs"]),
 "muhavara": dict(f=SAYING, about="The first half of a real Hindi muhavara or kahavat in English letters, its real ending and three funny, modern wrong endings. The meaning comes after the answer.",
    ex=["Add 10 muhavare about food", "Add a new category: Muhavare about Animals, 12 lines", "Make the funny endings funnier, about phones and social media", "Add 10 easy ones for children"]),
 "proverb": dict(f=SAYING, about="The first half of a real English proverb, its real ending and three silly wrong endings that make children laugh. The meaning is one simple line a child understands.",
    ex=["Add 10 easy proverbs for children", "Add a new category: Proverbs about Friendship, 12 lines", "Make the meanings simpler for a 7-year-old", "Add 10 harder proverbs for adults"]),
 "situation": dict(f=[("question", "a short everyday situation"), ("right", "the Gujarati kahevat that fits"), *W3, ("note", "why it fits; may be empty")],
    about="A short, everyday family situation and four real Gujarati kahevat in English letters. Exactly one clearly fits; the other three are real kahevat that don't.",
    ex=["Add 10 situations about weddings and relatives", "Add a new category: Office and Business, 10 situations", "Add 8 situations about children and school"]),
 "emoji": dict(f=[("emojis", "2 to 5 emojis"), ("film", "the film; other accepted names after ;"), ("hint", "year and stars or song")],
    about="Two to five emojis that spell out or picture a well-known film's title or story. The wrong options come from the other films in the game, so a new category needs at least 8 films.",
    ex=["Add a new category: Hollywood Animated Films, 15 films", "Add 10 Shah Rukh Khan films", "Add a new category: Gujarati Films, 12 films", "Make the emojis for the hard ones clearer"]),
 "puran": dict(f=CHOICE, about="Respectful, accurate questions on the Mahabharat, Ramayan, Shiv Puran and Indian culture. One right answer by the best-known telling, three believable wrong ones, and a short note.",
    ex=["Add a new category: Krishna Leela, 15 questions", "Add 10 easy Ramayan questions for children", "Add a new category: Festivals and their Stories, 12 questions", "Add notes to the questions that have none"]),
 "whoami": dict(f=[("question", 'the clue: starts with "Who am I?" and speaks as the character'), ("right", "the character"), *W3, ("note", "a short extra fact; may be empty")],
    about='A character from the Mahabharat or Ramayan describes themselves in one or two sentences, starting "Who am I?". The clue must fit only one of the four characters. Respectful, and no gods.',
    ex=["Add 10 easy characters from the Ramayan", "Add a new category: Women of the Epics, 12 clues", "Make the clues easier for children"]),
 "world": dict(f=[*CHOICE, ("flag", "two-letter code to show that country's flag as the picture, only from the list given; else empty")],
    about="Flags, capitals, food, animals and wonders of the world, for children. Short questions, one clearly right answer, and a funny true fact after it.",
    ex=["Add a new category: Space and Planets, 15 questions for children", "Add 10 questions about animals around the world", "Add 10 questions about famous buildings", "Make the fun facts funnier"]),
 "dialogue": dict(f=[("question", "the line, in quotes"), ("right", "the film"), *W3, ("note", "who says it; may be empty")],
    about="A short, famous film line in quotes and four real films. The line must really be from the right film, and the wrong films should be from a similar time.",
    ex=["Add 10 famous lines from 2000 to today", "Add a new category: Comedy Dialogues, 12 lines", "Add 8 Amitabh Bachchan lines"]),
 "order": dict(f=[("question", 'which order, e.g. "Oldest film first"'), ("first", "1st"), ("second", "2nd"), ("third", "3rd"), ("fourth", "4th"), ("note", "the years or numbers that prove the order")],
    about="Four things to put in order: oldest first, smallest first and so on. Written in the right order (the game shuffles them). The order must be a fact with clear gaps, and the note gives the years or numbers.",
    ex=["Add 8 about animals, smallest to biggest", "Add a new category: Indian History, oldest first, 10 sets", "Add 6 about planets and space"]),
 "bluff": dict(f=[("question", "a strange but true sentence with ____ for the missing word"), ("answer", "the missing word; other wordings after ;"), ("note", "a short extra fact; may be empty")],
    about="A strange but true fact with one word or short phrase missing (____). Players invent fake answers, so the truth must sound unbelievable and it must be easy to make up others.",
    ex=["Add 10 strange facts about animals", "Add a new category: Weird India Facts, 12 facts", "Add 8 strange food facts"]),
 "quip": dict(f=[("text", "the prompt")], about="A prompt that everyone completes with something funny, then votes. Short, about family, food, weddings and desi life. Kind to everyone in the room, never mean.",
    ex=["Add 10 prompts about weddings", "Add a new category: Kids' Corner, 10 silly prompts", "Add 10 prompts about WhatsApp family groups"]),
 "likely": dict(f=[("text", "the question, starting with Who")], about='"Who..." questions where players vote for a person in the room. Funny and warm, fine for all ages, never hurtful or about looks, money or health.',
    ex=["Add 10 about food and parties", "Add a new category: Wedding Guests, 15 questions", "Add 10 about travelling together"]),
 "draw": dict(f=[("text", "the word; other accepted words after ;")], about="Things one person can draw on a phone in 80 seconds and others can guess: everyday objects, food, animals, places. Nothing abstract.",
    ex=["Add 20 easy words for children", "Add a new category: Festival Things, 15 words", "Add 15 food words"]),
 "charades": dict(f=[("text", "what to act; other accepted names after ;")], about="Titles or things one person can act out without speaking. Well known to the whole family, with words that can be mimed.",
    ex=["Add 20 Hollywood films", "Add a new category: Animals and Jobs, 20 for children", "Add 15 recent Bollywood films"]),
}

GUIDE["hum"] = GUIDE["song"]   # Hum It! uses the same songs

def schema(gid):
    s = lambda d: {"type": "string", "description": d}
    p = dict(op={"type": "string", "enum": ["add", "change", "remove"]}, id=s('for change and remove: the number of the existing line, like "2.14"; empty for add'),
             category=s("the category the line belongs to: an existing name exactly as written, or a new name to start a new category"), **{k: s(d) for k, d in GUIDE[gid]["f"]})
    row = {"type": "object", "properties": p, "required": list(p), "additionalProperties": False}
    return {"type": "object", "properties": {"reply": s("one or two plain sentences to the owner: what you did, and anything they should check"), "changes": {"type": "array", "items": row}},
            "required": ["reply", "changes"], "additionalProperties": False}

def prompt(g, packs, text, before=None, flags=()):
    gd = GUIDE[g["id"]]
    system = f"""You write questions for Dhabadhabi, a party game played on a TV by Indian (mostly Gujarati) families, from children to grandparents.

The game: {g["name"]}. {g["rules"]}
What its questions are like: {gd["about"]}

The owner asks for new questions, a new category, or changes to existing ones. Suggest exactly what they ask for, as a list of changes. The owner reviews every line before it is saved.
- Facts must be right. If you are not sure of a fact, a quote or a saying, use a different one. If something should still be double-checked, say so in the reply.
- Match the language, length and humour of the existing lines. Don't repeat a question that is already there.
- Keep everything suitable for children and respectful of every religion and community.
- Only change or remove existing lines when the owner asks for that. A change must give every field in full, not only the one that differs. For remove, leave the fields empty.
- If they don't say how many, suggest 10. Never more than 40 changes in one go; if they want more, do the first 40 and say so.
- If the request doesn't fit this game, make no changes and explain in the reply what would work.
- Don't use the | character."""
    if flags: system += "\n- Flag pictures available: " + ", ".join(flags) + "."
    lines = []
    for i, p in enumerate(packs, 1):
        lines.append(f'Category {i}: {p["name"]}'); lines += [f"{i}.{j} {l}" for j, l in enumerate(p["lines"], 1)]
    user = "The questions the game has now (fields split by |, the right answer or real ending comes straight after the question):\n<questions>\n" + "\n".join(lines) + "\n</questions>\n\n"
    if before: user += "Your last suggestion, not saved:\n<last_suggestion>\nThe owner asked: " + before["text"] + "\n" + json.dumps(before["raw"], ensure_ascii=False) + "\n</last_suggestion>\nThe owner now wants it done differently. Send the whole new list of changes, not only what differs.\n\n"
    return system, user + "The owner's request:\n" + text

def to_line(gid, c, was=""):
    """One suggested change as a line for the content file. Hidden extras of the old line (finale, points, picture) are kept."""
    def v(k):
        s = " ".join(str(c.get(k) or "").replace("|", "/").split()).lstrip("#").strip()
        return re.sub(r"^(finale|points|img|en):", r"\1 -", s)
    f = [v(k) for k, _ in GUIDE[gid]["f"] if not k.startswith("en_") and k != "flag"]
    while f and not f[-1]: f.pop()
    en = [v(k).replace(";", ",") for k, _ in GUIDE[gid]["f"] if k.startswith("en_")]
    if any(en): f.append("en: " + " ; ".join(en))
    keep = [x.strip() for x in was.split("|") if x.strip().startswith(("finale:", "points:", "img:"))]
    if v("flag") and not any(x.startswith("img:") for x in keep): keep.append("img: flag:" + v("flag").lower())
    return " | ".join(f + keep)

def _open(key, path, body=None, timeout=120):
    h = {"x-api-key": key, "anthropic-version": "2026-10-21", "Content-Type": "application/json", "User-Agent": "game-server"}
    if body: h["anthropic-beta"] = "server-side-fallback-2026-07-01"
    q = urllib.request.Request(os.environ.get("ANTHROPIC_BASE_URL", "https://api.anthropic.com").rstrip("/") + path, json.dumps(body).encode() if body else None, h)
    for left in (2, 1, 0):
        try: return urllib.request.urlopen(q, timeout=timeout)
        except urllib.error.HTTPError as e:
            try: msg = json.load(e)["error"]["message"]
            except Exception: msg = ""
            if left and e.code in (429, 500, 502, 503, 529):
                try: wait = float(e.headers.get("retry-after") or 3)
                except ValueError: wait = 3
                if wait <= 30: time.sleep(wait); continue
            if e.code == 401: raise AIErr("Claude did not accept this key. Copy it again from platform.claude.com, or make a new one.")
            if e.code == 402 or "credit balance" in msg.lower(): raise AIErr("Your Claude API account has no credit left. Add some under Billing on platform.claude.com.")
            if e.code == 429: raise AIErr("Claude's limit for your account is reached for now. Wait a minute and ask again.")
            if e.code >= 500: raise AIErr("Claude is busy right now. Try again in a minute.")
            raise AIErr(f"Claude said no ({e.code}): {msg[:200]}")
        except OSError as e:
            if not left: raise AIErr(f"No connection to Claude ({e.__class__.__name__}).")
            time.sleep(1)

def check_key(key):
    with _open(key, "/v1/models/" + MODEL, timeout=20) as r: r.read()

def suggest(key, g, packs, text, before=None, flags=(), progress=lambda n: None):
    """Ask Claude. Returns (the answer as a dict, about how many dollars it cost). Streams, so a long answer never times out."""
    system, user = prompt(g, packs, text, before, flags)
    body = dict(model=MODEL, max_tokens=32000, stream=True, fallbacks="default", system=system, messages=[{"role": "user", "content": user}],
                output_config={"effort": "medium", "format": {"type": "json_schema", "schema": schema(g["id"])}})
    blocks, stop, model, tin, tout, broke = {}, None, MODEL, 0, 0, None
    try:
        with _open(key, "/v1/messages", body) as r:
            for raw in r:
                if not raw.startswith(b"data:"): continue
                e = json.loads(raw[5:]); t = e.get("type")
                if t == "error": raise AIErr("Claude stopped half-way: " + str((e.get("error") or {}).get("message", ""))[:200])
                if t == "message_start": m = e["message"]; model = m.get("model") or model; tin = (m.get("usage") or {}).get("input_tokens", 0)
                elif t == "content_block_start" and e["content_block"].get("type") == "text": blocks[e["index"]] = e["content_block"].get("text", "")
                elif t == "content_block_delta" and e["delta"].get("type") == "text_delta": blocks[e["index"]] = blocks.get(e["index"], "") + e["delta"]["text"]; progress(sum(b.count('"op"') for b in blocks.values()))
                elif t == "message_delta":
                    stop = e["delta"].get("stop_reason") or stop; u = e.get("usage") or {}; tin = u.get("input_tokens") or tin; tout = u.get("output_tokens") or tout
    except AIErr as e: broke = e
    except (OSError, ValueError) as e: broke = AIErr(f"The connection to Claude broke off ({e.__class__.__name__}). Try again.")
    if broke and tin and not tout: tout = sum(map(len, blocks.values())) // 3   # cut off before Claude said how much: a guess from what arrived
    cost = usage.claude(model, tin, tout, ok=not broke and stop == "end_turn")   # counted even when it failed: Claude may charge for it
    if broke: broke.cost = cost; raise broke
    def fail(m): x = AIErr(m); x.cost = cost; return x
    if stop == "refusal": raise fail("Claude declined this request. Try asking in a different way.")
    if stop == "max_tokens": raise fail("That was too much for one go. Ask for fewer questions.")
    if stop != "end_turn": raise fail("Claude's answer didn't come through properly. Try again.")
    parts = [blocks[i] for i in sorted(blocks)]
    for s in (parts[-1] if parts else "", "".join(parts)):   # normally one block; two if a second model had to finish the answer
        try: out = json.loads(s)
        except ValueError: continue
        if isinstance(out, dict) and isinstance(out.get("changes"), list): return out, cost
    raise fail("Claude's answer didn't come through properly. Try again.")
