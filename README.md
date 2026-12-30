# Dhabadhabi: family game night

## Set up a new PC
1. Install [Python 3.9 or newer](https://www.python.org/downloads/) and tick **Add python.exe to PATH**.
2. Get the files: `git clone https://github.com/dharmesp/GAME.git`, or **Code > Download ZIP** on GitHub.
3. Double-click `setup.bat`. It makes a private Python environment in `.venv` and checks everything.

## Play
1. Double-click `start.bat`. The admin page opens by itself.
2. Create a room, click **Open TV** (or type the TV link into the TV's browser), then click **Turn on sound**.
3. Everyone scans the QR code, types their name and picks a secret star (a funny made-up character).
4. The admin starts games or builds a line-up. On the admin computer, Space also moves the game on.

**Snakes and Ladders:** everyone rolls at once by shaking their phone (or tapping the button), then chooses one dice or both. Stop on a snake or a ladder and you tap fast to fight or climb. Each turn every snake waits over two squares beside its head (red on the TV) and bites whoever stops there; now and then it surprises someone on another square close by. Cards (banana, rocket, shield, swap) come from the 🎁 squares. On an iPhone, tap "Allow shaking" once. Shaking needs the hosted https site; on home Wi-Fi, tap to roll.

Phones and the TV must be on the same Wi-Fi as the computer. If Windows asks about the firewall, allow **Private networks**.

## Make it yours
Everything in `content/` is plain text: open it, add lines, save. New questions appear at the next game, no restart needed. On a hosted site, edit them on the admin page instead: those edits are kept on the volume, and an update adds its new questions without undoing yours.

**✨ Ask AI:** on the admin page, open a room → Questions, pick a game and say what you want ("add a new category: Space, 15 questions for children"). You see every suggestion before anything is saved. It needs a Claude API key (main admin page → ⚙️ Settings, once for the whole app) from platform.claude.com (billed by use, separate from a Claude.ai subscription).

**📊 API use and costs:** on the main admin page. Counts every call to Claude and Google per day, with a graph, an estimate of the cost and a spreadsheet to download. Prices are compared with the official pages every week.
- `kahevat_mcq.txt` kahevat with funny options, `kbc.txt` quiz ladder, `muhavara.txt`, `songs.txt`, `emoji.txt`, ...
- Lines starting with `#` begin a new pack.
- Real song intros: put mp3s named `Song - Film.mp3` in `songs/`. They show up as the "My songs folder" pack.
- Stars: edit `avatars.txt` (name | emoji). Made-up characters only: no real people, nobody from religious stories.

## Voice and Gujarati script (optional, Google)
With a Google API key, the TV reads every question aloud (Gujarati questions in a Gujarati voice, English ones in an Indian English voice), then reads the options one by one, and only then opens the answers. Gujarati and Hindi typed in English letters is also shown in its own script (`Diva tale andharu` → દીવા તળે અંધારું), and Tambola numbers are called in Gujarati.

Get the key (about 10 minutes, once):
1. Open [console.cloud.google.com](https://console.cloud.google.com) and sign in.
2. **Select a project → New project**, name it *Dhabadhabi*, create it.
3. **☰ → Billing**: link a billing account. Google needs a card even though the game stays far inside the free monthly allowance (the whole game is about 40,000 characters; see [Text-to-Speech pricing](https://cloud.google.com/text-to-speech/pricing)).
4. **☰ → APIs & Services → Library**: enable **Cloud Text-to-Speech API**. Optional: also enable **Cloud Translation API** for better language detection.
5. **APIs & Services → Credentials → Create credentials → API key**. Copy it.
6. **Edit API key → API restrictions → Restrict key**: tick only the APIs above, and save.

Then in the admin page, **Room tab → 🔊 Voice & Gujarati**: paste the key, **Save key**, **Test key and load voices**, pick voices if you like, and tap **Prepare everything**. It downloads all the voice clips and script once into `data/voice/`, so the game never waits on the internet. Run it again after adding questions or changing the voice; it only fetches what is new.

- The key is kept in `data/settings.json` (not in git) and never sent to the TV or phones. When hosting, you can set `GOOGLE_API_KEY` instead.
- Gujarati script comes from Google's free transliteration service (no key). It is not an official Cloud API, so if it ever stops working, questions simply show without the extra script.
- New family questions are prepared in the background when their game starts; until a question has its voice, it starts without reading.

## Customers (renting a room for an event)
1. Admin page → **Customers → New customer room**: their email, a room name and when it expires.
2. **Copy message** or **Email** sends them the link (`/host`), their email and the activation code.
3. They get a guided setup for that one room and can play as often as they like until it expires. Change the expiry, make a new code or open the room with every setting from the same card, at any time.

## Cast to a TV
Open the TV page in Chrome and tap 📡, or use Chrome's menu → **Cast, save, and share → Cast**.

## Good to know
- **Gaana Pehchano (Guess the Song)** (hear a clip, pick the film) is on in customer rooms, next to **Hum It!** (one guest hums, the others pick the film). To switch it off for one room: open it → Settings → 🎮 How games run. Apple's terms don't allow its clips for paid events.
- Built-in songs are 30-second previews from Apple's public search, so they need internet and often start mid-song.
- Rooms and scores are saved in `data/`, so a restart does not lose the game.
- Admin PIN: shown in the server window, stored in `data/admin_pin.txt`.
- Online hosting: `docker build -t dhabadhabi .` then `docker run -p 8000:8000 -v dhabadhabi:/data -e ADMIN_PIN=choose-one -e PUBLIC_URL=https://your-address dhabadhabi`. Any host that runs `python server.py` also works.
- Tests: `python tests/test_games.py`
