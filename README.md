# Mehfil: family game night

## Set up a new PC
1. Install [Python 3.9 or newer](https://www.python.org/downloads/) and tick **Add python.exe to PATH**.
2. Get the files: `git clone https://github.com/dharmesp/GAME.git`, or **Code > Download ZIP** on GitHub.
3. Double-click `setup.bat`. It makes a private Python environment in `.venv` and checks everything.

## Play
1. Double-click `start.bat`. The admin page opens by itself.
2. Create a room, click **Open TV** (or type the TV link into the TV's browser), then click **Turn on sound**.
3. Everyone scans the QR code, types their name and picks a secret star.
4. The admin starts games or builds a line-up. On the admin computer, Space also moves the game on.

Phones and the TV must be on the same Wi-Fi as the computer. If Windows asks about the firewall, allow **Private networks**.

## Make it yours
Everything in `content/` is plain text: open it, add lines, save. New questions appear at the next game, no restart needed.
- `kahevat_mcq.txt` kahevat with funny options, `kbc.txt` quiz ladder, `muhavara.txt`, `songs.txt`, `emoji.txt`, ...
- Lines starting with `#` begin a new pack.
- Real song intros: put mp3s named `Song - Film.mp3` in `songs/`. They show up as the "My songs folder" pack.
- Stars: edit `avatars.txt`; add a photo as `public/avatars/first-last.jpg`. Photo credits: `public/avatars/CREDITS.txt`.

## Good to know
- Built-in songs are 30-second previews from Apple's public search, so they need internet and often start mid-song.
- Rooms and scores are saved in `data/`, so a restart does not lose the game.
- Admin PIN: shown in the server window, stored in `data/admin_pin.txt`.
- Online hosting: `docker build -t mehfil .` then `docker run -p 8000:8000 -v mehfil:/data -e ADMIN_PIN=choose-one -e PUBLIC_URL=https://your-address mehfil`. Any host that runs `python server.py` also works.
- Tests: `python tests/test_games.py`
