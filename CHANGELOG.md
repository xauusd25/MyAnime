# Changelog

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
