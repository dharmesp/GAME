# Mehfil: project context

Family party game. A TV shows questions, phones join by QR code, an admin runs rooms and games.
Python standard library only, plus `segno` (QR codes) bundled in `vendor/`. No build step, no pip packages.

## Layout
- `server.py`: everything on the server: content loading, answer matching, game engine, HTTP.
- `ai.py`: "✨ Ask AI" on the Questions tab: `GUIDE` explains each game (shown to the owner and sent to Claude) with example requests; plain HTTPS call to the Claude API. `ai_*` in `server.py` checks, saves and undoes.
- `public/`: `admin.html`, `tv.html`, `play.html` (phone), `index.html`, `common.js`, `common.css`.
- `content/*.txt`: questions, one per line, fields split by `|`. `# Name` starts a pack. Read at every game start.
- Question edits made on a hosted site (`DATA_DIR` set) are saved in `DATA_DIR/content`, never in `content/`. Read question files through `qfile()`. After an update `merge_edits()` adds the new questions and keeps the edits.
- `data/` (not in git): admin PIN, saved rooms, song preview cache. `songs/`: the user's own mp3s, not in git.
- `usage.py`: "📊 API use and costs" on the owner's home page (`us*` in `admin.html`, `/api/usage`, owner's PIN only): counts every call to Claude and Google per California day in `DATA_DIR/usage.json`, with the cost worked out at the time of the call (free monthly letters first). Only counts are kept, never questions or names. `PRICE` holds the prices; `check()` compares them with the official pages every week. A new paid call must report itself with `usage.hit()` or `usage.claude()`.
- `tests/test_games.py`: plays every game with simulated players. Run it after any change to `server.py`. `tests/test_ai.py` tests Ask AI against a stand-in (`fake_claude.py`): no key, no cost. `tests/test_usage.py` tests the cost counting.

## How it works
- Screens long-poll `/api/state`; a room's `v` number changes whenever anything changes. Drawing strokes and emoji reactions use `/api/live`.
- Engines (`kind`): choice, type, buzz, write (then vote), likely, order (tap 4 in the right order), perform (draw/charades/hum), tambola, snakes. A game is one entry in `GAMES` plus a content file.
- Phases: intro, play, (vote or buzzed), reveal, end. `advance()` moves on; `ticker()` handles timeouts.
- `view()` decides what each screen may see.

- Customer rooms (`cust` on a room): the owner makes them on `/admin`, sets the expiry and passes on email + code. The customer logs in at `/host` (the same `admin.html` with `HOST` on). `HOST_DO`/`HOST_SET` in `server.py` list everything a customer may do; the owner's PIN can do it all in any room.
- `ONLINE` (Fly or PUBLIC_URL) hides the public room list and the Wi-Fi password.
- Song dedications (`ded*` in `server.py`, `dedAudio`/`ytPlay` in `tv.html`): on by default in customer rooms, only the owner can switch them off. Whole songs from YouTube, played on the TV between games.
- Dedication song table ("🎶 Dedication songs" on the owner's home page, `sg*` in `admin.html`, `songs_api()`, owner's PIN only): library songs, the owner's and guests' YouTube links. Changes to library songs are laid over `content/dedicate.txt` in `DATA_DIR/song_edits.json` (`SED`), never written into it; guests' and the owner's links live in `youtube_players.json` (`YTKEEP`: `own`, `pack`, `hide`, `wait`). Use `ded_songs()`/`yt_mine()` for what guests may pick, `ded_all()` for everything. A hidden link can't be pasted again (`yt_off()`). Guests' links are shared with every room; "wait for my OK" (`SED["ok"]`, off by default) holds new ones back from the list.
- Snakes and Ladders (`sl_*` in `server.py`, `sl*` in `tv.html`, `snakes`/`MO` in `play.html`): everyone plays at once in steps (`stp`: roll with a choice of dice and cards, cards, move, fight, slide). The server decides everything; the TV only animates it. Each turn a snake waits over two squares beside its head (`watch`, red on the TV) and always bites there, and sometimes on the others (`SL_SNAP`). On the TV every snake movement means something (`slSnakes()`: hunt, snap, chew, swallow): no aimless swaying. Every game gets its own random board (`sl_deal()`). Phones count the taps and report once. Cards and dice stay on the player's own phone; bananas name stars, never people. Exactly 100 to win; ends when 3 are home (fewer in small groups) or after 10 minutes. The header and star strip are hidden on the TV during it. Shaking needs https, and on iPhone one tap on "Allow shaking"; the tap button must always work.
- Gaana Pehchano is the name on screen of Guess the Song (`song`; "Guess the Song" is its `en` name).
- Hum It! (`hum`, same `songs.txt`; one player hums as in the perform games, the others pick the film from four as in Guess the Song, made by `song_choices()`) is offered next to Guess the Song everywhere. Apple's terms don't allow its clips for paid entertainment; the owner was told and decided (December 2026) to have Guess the Song on in customer rooms, the request form, catalogue and home page anyway. The owner can switch it off for one customer room (`clips`, on by default, never in `HOST_SET`), and Hum It! then takes its place. `cust_game()` enforces it on the server; pages use `s.clips` and `custGames()`. The hummer may swap an unknown song twice a turn (`swap`).
- Guess the Song clips: free 30-second previews from Apple's search (`find_preview`), as links, never YouTube audio (its rules forbid saving it). `clip_step()` is the background queue: paced, backs off when Apple refuses, rechecks old links. A song is ready, wait or miss (`song_state`); one with no clip is never asked or counted (`song_ok`). The owner sees the queue in Questions → Guess the Song (`#clb`).
- Summary PDF (`print.html`, "📄 Download summary" at the top of the owner's and customer's room page): join QR code, games with categories and times. It lists only the line-up; "All games" on the page switches to the full list. One page, saved through the browser's print window. Customers open it with `#host` (their own login), never the PIN.
- Game catalogue form (`catalog.html` at `/catalog`, "📋 Game catalogue form" on the owner's home page; "Available games" on the public home page): a paper form listing every game, its categories and question counts, for a customer to tick and fill in. Built from `/api/meta`; new games appear by themselves (add them to `GAME_GROUPS` in `common.js`).
- Game night requests: `/request` is the same `catalog.html` as a form to fill in and send (`FORM`). `new_request()` checks everything and saves to `DATA_DIR/requests.json`; `requests_api()` (owner's PIN only) feeds the "Game night requests" table on the admin home page (`rq*` in `admin.html`). They hold people's contact details: never show them anywhere else, send them to Ask AI or log them. "Make their room" lines up the games they asked for (`from_request()`). A line-up entry can hold several categories as "A + B" (`packs_of()`); questions come from each in turn. Nothing is emailed; the owner looks and makes contact.
- Login page (`login.html`: `/login/player`, `/tv`, `/host`, `/admin`): the only place people sign in. `admin.html` sends whoever isn't signed in there (`login(why)`), and players land there after logging out.
- Home page (`index.html`): the public marketing page, with the room code box at the top because guests and logged-out players land there. Say only what the app really does: no made-up reviews, prices or numbers, and no real actors. `FILM` holds the little SVG films (snake, drawing, dedication, reveal), `DEMO` the picture at the top, `TRY` the three questions visitors can play (nothing is sent), `EVENTS` the ready-made evenings: their button opens `/request?event=…&games=id,id` with those games ticked. `share.jpg` is the link preview for WhatsApp; the server fills in `{BASE}` because it needs a full address.
- Wrong addresses (`missing()` in `server.py`): a browser goes to the home page, always `/` and never an address taken from the link; pictures, scripts and API calls get a 404.
- Play again (`play_again()` in `server.py`, `again()` in `admin.html`): the ended game, or everything in `played`, from 0 points and with questions not used yet in this room. Used ones come back only when the host was told and said yes (`reuse`).
- English-speaking guests: `en` in `GAMES` is a short English name shown under a Hindi or Gujarati one (`gEn()`; a new game with such a name needs one). `ENGLISH` in `server.py` lists the categories for the "🌍 English" party style and ready-made night: only ones that need no knowledge of India. The tests check the names.
- Puran Pandit and Who Am I? are never in a ready-made night or party style: a host adds them on purpose.
- Drawing (Chitrakaar): `INKT`/`INKC`/`pad()` in `play.html` (pens, 20 colours, rainbow, fill, shapes, undo), checked by `ink_op()` on the server. Phone and TV both draw with `inkDraw()` in `common.js`, so a fill comes out the same on both.
- TV: the join QR code is top left on every screen (the owner's wish), Snakes and Ladders too. While a song plays in the lobby the page is a cinema (`.cine`, `dedPanel()`): QR and song title on the bar, video big on the left with no border and its colours glowing behind (`.amb`), up next on the right. Nothing may cover the YouTube player. Before a dedicated song its message fills the TV (`moment()`, `mo`, `DED_MO`) and the song waits; not for playlist songs, resumed songs or a second try.
- Phone between games: a bottom menu, Home, Songs, Scores (`nav()`, `ptab`, `between()` in `play.html`); the song list has its own page with one line per song. During a game `#lead` shows the top 3 and your place on one line, a tap opens everyone (`lbHTML()`); hidden for the drawer and in Snakes and Ladders, and it closes itself when a question starts.
- TV star strip (`stripFit()`/`strip()` in `tv.html`): fixed height; the score sits on the icon as 1.1K (`kNum()`, rounded down), the star's name under it. The real name shows there only when the server sends it (`unmask`). Exact scores stay on phones and the podium.
- TV lobby: the ribbon and sneak peeks show the lined-up games in order (all games if none). `DEMO` in `tv.html` holds each game's sneak peek; keep it in step with how the game is played.

## Deploying
- The live site runs on Fly.io (`fly.toml`), from the GitHub branch `game-night-updates`. Pushing does not deploy. After the tests pass: `git push origin customer-logins:game-night-updates`, then `flyctl deploy -a mehfil-family-night --remote-only --ha=false --yes`. `main` is an older version.
- TVs and phones that are open reload themselves when `public/` changed (`APP_V`, `follow()`); the admin page doesn't. A TV then needs one click again for sound and full screen.
- One machine only: rooms live in its memory and on the `/data` volume. A deploy restarts it (rooms are kept), so avoid deploying during an event.

## Checking the TV page
- Test size *changes* (entering full screen, moving between monitors), not only fixed sizes, with several teams, 30 players and long names. The body column must stay `minmax(0,1fr)`, or the page can end up wider than the screen.
- Some work networks intercept YouTube, so songs hang there. That is the network, not a bug: the owner decided the app should not work around it. Test songs on a normal network.

- Guests play on iPads too: check the player page at 1180x740 and 820x1100 as well as phones (the star picker once worked only on narrow screens).

## Rules to keep
- **Customers:** never give the `/host` login anything outside its own room, the settings, questions, voice key or PIN, and nothing after the expiry. Check on the server, not only on the page.
- **Secret identity:** a star belongs to one player per room. Real names must never reach the TV, admin or other phones until the game ends (or the grand finale, if set). "Most Likely To" lists real names, but never links them to stars.
- Never send the answer to the TV or phones before the reveal.
- Team score per round is the best member's score, so uneven teams are fair.
- "Gharda gada vale" is always last in the kahevat games (`finale:` field).
- Typed answers must accept loose spelling in Roman, Gujarati and Hindi script (`judge()`).
- Update only changed parts of a page (`zone()`), so typing on phones is not interrupted.
- Stars are made-up funny characters (`avatars.txt`, name | emoji), Indian and English groups in turn so everyone finds theirs quickly. Never real people, never anyone from any religion's stories (the owner's wish), and no game named after a TV show ("Quiz Ka Maharaja" keeps the old id `kbc`). Puran Pandit and Who Am I? stay respectful.
- `/legal` (`legal.html`): privacy, credits, YouTube's terms (YouTube requires them). Keep it true when what is stored or sent out changes. The owner's contact email and phone are there and at the end of the paper form (`catalog.html`): change both together.
- **Ask AI:** owner's PIN only, never `/host`. Suggestions are never saved without the owner ticking them. Send Claude only the request and that game's questions, never players or customers. The key never leaves the server. A new game with a content file needs a `GUIDE` entry (the tests check).
- Bilingual lines: `en: question ; right ; wrong ; wrong ; wrong` in `kahevat_mcq.txt` shows English under the Gujarati on the TV and phones. Every Gujarati line there needs one (the tests check).
- Question pictures: `img: flag:xx` in a content line shows `public/flags/xx.svg` (run `fetch_flags.py`). The TV and phones get a coded link, never the file name.
