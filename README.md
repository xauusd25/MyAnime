# MyAnime

```text
███╗   ███╗██╗   ██╗ █████╗ ███╗   ██╗██╗███╗   ███╗███████╗
████╗ ████║╚██╗ ██╔╝██╔══██╗████╗  ██║██║████╗ ████║██╔════╝
██╔████╔██║ ╚████╔╝ ███████║██╔██╗ ██║██║██╔████╔██║█████╗
██║╚██╔╝██║  ╚██╔╝  ██╔══██║██║╚██╗██║██║██║╚██╔╝██║██╔══╝
██║ ╚═╝ ██║   ██║   ██║  ██║██║ ╚████║██║██║ ╚═╝ ██║███████╗
╚═╝     ╚═╝   ╚═╝   ╚═╝  ╚═╝╚═╝  ╚═══╝╚═╝╚═╝     ╚═╝╚══════╝
Never Forget Your Favorite Anime..!
```

A lightweight, zero-dependency terminal tool to save and track anime you are currently watching, have watched, want to watch, and your favorite characters.

Works on **Termux (Android)**, **Linux**, **macOS** (no Homebrew required), and **Windows**.

---

## Install

### Termux • Linux • macOS

```bash
curl -fsSL https://raw.githubusercontent.com/xauusd25/MyAnime/main/installer.sh | bash
```

Uninstall (keeps your saved `myanime_data.json`):

```bash
curl -fsSL https://raw.githubusercontent.com/xauusd25/MyAnime/main/installer.sh | bash -s -- --uninstall
```

### Windows (PowerShell)

```powershell
irm https://raw.githubusercontent.com/xauusd25/MyAnime/main/installer.ps1 | iex
```

Uninstall (keeps your saved `myanime_data.json`):

```powershell
$env:MYANIME_ACTION = 'uninstall'; irm https://raw.githubusercontent.com/xauusd25/MyAnime/main/installer.ps1 | iex
```

> Powered by **SarkVibez / XAUUSD**.

---

## Usage

### Interactive Mode

Just run:

```bash
myanime
```

The screen clears, displays the classic `MYANIME` logo with `Never Forget Your Favorite Anime..!`, and opens the main menu:

```text
1. Start watching an Anime
2. Future Anime List
3. Add an Anime to Future List
4. Add an Existing Anime's new Season to Future List
5. Currently Watching
6. Watched Anime List
7. Add an Anime to Watched List
8. Favorite Characters List
9. More
```

### CLI Commands

| Command | Description |
| --- | --- |
| `myanime` | Open the interactive menu |
| `myanime -l` / `myanime --list` | Show Future Anime List |
| `myanime --watched` | Show Watched Anime List |
| `myanime --watching` | Show Currently Watching List |
| `myanime --add <Name> <-M\|-W> [Seasons]` | Add a Movie (`-M`) or Web Series (`-W`) to Future List |
| `myanime --add -ex <Code> <Season>` | Add a new season for an existing anime (`Fxxxx` or `Wxxxx`) |
| `myanime -H` / `myanime --help` | Show help and examples |
| `myanime -v` / `myanime --version` | Show version |

### Examples

```bash
# Add a movie to Future List
myanime --add "Jujutsu Kaisen 0" -M

# Add a Web Series with 3 seasons to Future List
myanime --add "Jujutsu Kaisen" -W 3

# Add Season 4 to an existing anime in your Future List
myanime --add -ex F0002 4

# Add Season 4 of an anime you already watched (queues it in Future List)
myanime --add -ex W0001 4

# View lists
myanime --list
myanime --watching
myanime --watched
```

### Sample List Formats

Future List (`myanime --list`):

```text
F0001. Jujutsu Kaisen 0 [Movie]
F0002. Jujutsu Kaisen [Web Series] [S01-S03]
F0003. Tower Of God [Web Series] [S02]
```

Watching List (`myanime --watching`, max 10 active slots `0-9`):

```text
0. Jujutsu Kaisen [Web Series] [S01-S04]
1. Jujutsu Kaisen 0 [Movie]
```

Watched List (`myanime --watched`):

```text
W0001. Classroom Of The Elite [Web Series] [S01-S03]
W0002. Sonic 3 [Movie]
W0003. Tower Of God [Web Series] [S01]
```

Favorite Characters (menu option `8`):

```text
0001. Satoru Gojo From Jujutsu Kaisen
0002. Kiyotaka Ayanokoji From Classroom Of The Elite
```

---

## How Option 5 Works (Currently Watching)

- **1. View Watching List** — shows active anime numbered `0-9`.
- **2. Finished Watching an Anime** — moves the anime to Watched List and prompts for favorite characters (comma-separated, or `n` to skip).
- **3. End Watching in the middle of an Anime** — asks how far you watched (`How far did you watched?[Season No.]:`), saves the watched seasons to Watched List, and keeps any remaining seasons in your Future List.

## How Option 9 Works (More)

- **1. Remove Something From List** — enter a code to remove it: `Fxxxx` (Future List), `Wxxxx` (Watched List), or a numeric code like `0002` (Favorite Characters List). Remaining codes stay sequentially compacted.
- **2. Export your DATA** — saves `MyAnime_Data_Export.json` to `~/Downloads/` (on Termux, checks `termux-setup-storage` and saves to `/data/data/com.termux/files/home/storage/downloads/MyAnime_Data_Export.json`).
- **3. Import your DATA** — imports any valid `.json` file (asks before replacing an existing `myanime_data.json`).
- **4. View Data file** — opens any valid `.json` file in temporary view mode (`~/tmp_data_myanime.json`) with Future, Watching, Watched, and Favorite Characters views, and deletes the temporary file automatically when you exit.
- **5. Delete All DATA..!** — double-confirmation flow (`Y/N`, then `yes/n`) to wipe all saved data.

---

## Data Storage

All lists and favorite characters are saved atomically in JSON at:

- **Linux:** `/home/$USER/myanime_data.json`
- **Termux:** `~/myanime_data.json`
- **macOS:** `/Users/$USER/myanime_data.json`
- **Windows:** `C:\Users\%USERNAME%\myanime_data.json`

---

## Development & Tests

```bash
git clone https://github.com/xauusd25/MyAnime.git
cd MyAnime
python3 -m unittest discover -s tests -v
```

---

## License

MIT © [xauusd25](https://github.com/xauusd25)
