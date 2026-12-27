# Changelog

## 1.5.1 - 2026-12-27

- Renamed main menu option **8** to **Favorite Characters List**.
- Added **1. Remove Something From List** inside **9. More** (delete by code: `Fxxxx` for Future List, `Wxxxx` for Watched List, or numeric code like `0002` for Favorite Characters List; remaining codes stay sequentially compacted).
- Added **4. View Favorite Characters** inside Temp View Mode (`5. Exit Temp View Mode` to exit).

## 1.5.0 - 2026-12-27

- Rearranged main menu (`1-9`) with new **7. Add an Anime to Watched List** (same Movie / Web Series flow as adding to Future List).
- Replaced placeholder **More** menu (`9`) with data management tools:
  - **1. Export your DATA** — saves `MyAnime_Data_Export.json` to `~/Downloads/` (or `/data/data/com.termux/files/home/storage/downloads/` on Termux after checking `termux-setup-storage`).
  - **2. Import your DATA** — validates `.json` file and prompts before replacing existing `myanime_data.json`.
  - **3. View Data file** — loads any valid `.json` into `~/tmp_data_myanime.json` for read-only browsing (Future / Watching / Watched) and automatically deletes the temp file on exit.
  - **4. Delete All DATA..!** — double-confirmation flow (`Y/N` then `yes/n`) before deleting `myanime_data.json`.

## 1.0.1 - 2026-12-27

- **Bug Fixes:** Automatically reindex Future Anime List codes (`F0001`, `F0002`, ...) when slots become empty — e.g. after `F0001` and `F0002` move out of the Future List, `F0003` shifts to `F0001` and `F0004` shifts to `F0002`.
- Existing data files with gaps in `Fxxxx` codes are automatically compacted on load and save.

## 1.0.0 - 2026-12-27

- Initial release of **MyAnime** (`myanime`).
- Pure Python stdlib CLI with zero external dependencies (Termux, Linux, macOS, Windows).
- Interactive menu with terminal clear, classic top-left `MYANIME` logo, and tagline `"Never Forget Your Favorite Anime..!"`.
- CLI flags: `-l` / `--list`, `--watched`, `--watching`, `--add`, `--add -ex`, `-H` / `--help`, `-v` / `--version`.
- Future (`F0001`), Watched (`W0001`), Watching (`0-9`, max 10), and Favorite Characters (`0001`) tracking.
- Mid-series stop support: saves watched seasons to Watched List and keeps remaining seasons in Future List.
- Atomic JSON storage at `~/myanime_data.json`.
- Universal `installer.sh` (Termux / Linux / macOS, no Homebrew required) and `installer.ps1` (Windows) with XAUUSD branding, animated spinner, and progress bars.
