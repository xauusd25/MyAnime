#!/usr/bin/env python3
"""
MyAnime - Never Forget Your Favorite Anime..!
A terminal tool to track anime you want to watch, are watching, have watched,
and your favorite characters.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

from myanime import __version__
from myanime.storage import (
    MAX_WATCHING,
    TYPE_MOVIE,
    TYPE_SERIES,
    MyAnimeError,
    add_existing_season,
    add_future_anime,
    finish_watching,
    format_anime_line,
    format_seasons,
    get_data_path,
    load_data,
    normalize_anime_type,
    stop_watching_movie,
    stop_watching_series,
    start_watching,
)

LOGO = [
    "███╗   ███╗██╗   ██╗ █████╗ ███╗   ██╗██╗███╗   ███╗███████╗",
    "████╗ ████║╚██╗ ██╔╝██╔══██╗████╗  ██║██║████╗ ████║██╔════╝",
    "██╔████╔██║ ╚████╔╝ ███████║██╔██╗ ██║██║██╔████╔██║█████╗  ",
    "██║╚██╔╝██║  ╚██╔╝  ██╔══██║██║╚██╗██║██║██║╚██╔╝██║██╔══╝  ",
    "██║ ╚═╝ ██║   ██║   ██║  ██║██║ ╚████║██║██║ ╚═╝ ██║███████╗",
    "╚═╝     ╚═╝   ╚═╝   ╚═╝  ╚═╝╚═╝  ╚═══╝╚═╝╚═╝     ╚═╝╚══════╝",
]

TAGLINE = "Never Forget Your Favorite Anime..!"


def _enable_ansi() -> bool:
    if os.environ.get("NO_COLOR") or not sys.stdout.isatty():
        return False
    if os.name == "nt":
        try:
            import ctypes

            kernel32 = ctypes.windll.kernel32
            handle = kernel32.GetStdHandle(-11)
            mode = ctypes.c_uint32()
            if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                return False
            return bool(kernel32.SetConsoleMode(handle, mode.value | 0x0004))
        except Exception:
            return False
    return True


def _setup_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


_setup_console()
COLOR = _enable_ansi()
RESET = "\033[0m" if COLOR else ""
BOLD = "\033[1m" if COLOR else ""
DIM = "\033[2m" if COLOR else ""
CYAN = "\033[38;5;81m" if COLOR else ""
GOLD = "\033[38;5;220m" if COLOR else ""
GREEN = "\033[38;5;78m" if COLOR else ""
RED = "\033[38;5;203m" if COLOR else ""
YELLOW = "\033[38;5;222m" if COLOR else ""


def clear_terminal() -> None:
    """Clear previous terminal output and scrollback buffer like GigDownloader."""
    if not sys.stdout.isatty():
        return

    command = "cls" if os.name == "nt" else "clear"
    executable = shutil.which(command)
    if executable:
        result = subprocess.run([executable], stdout=sys.stdout, check=False)
        if result.returncode == 0:
            return
    sys.stdout.write("\033[3J\033[2J\033[H")
    sys.stdout.flush()


def print_banner() -> None:
    """Clear terminal and print the classic MYANIME logo flush top-left."""
    clear_terminal()
    for line in LOGO:
        print(f"{CYAN}{line}{RESET}")
    print(f"{GOLD}{TAGLINE}{RESET}")
    print()


def print_help() -> None:
    help_text = f"""{BOLD}MyAnime v{__version__}{RESET} — {TAGLINE}

{BOLD}Usage:{RESET}
  myanime                                Open interactive menu
  myanime -l, --list                     Show Future Anime List
  myanime --watched                      Show Watched Anime List
  myanime --watching                     Show Currently Watching List
  myanime --add <Name> <-M|-W> [Seasons] Add an anime to Future List
  myanime --add -ex <Code> <Season>      Add a new season for an existing anime
  myanime -H, --help                     Show this help message
  myanime -v, --version                  Show version

{BOLD}Examples:{RESET}
  myanime --add "Jujutsu Kaisen" -W 3
  myanime --add "Jujutsu Kaisen 0" -M
  myanime --add Tower Of God -W 2
  myanime --add -ex F0002 4
  myanime --add -ex W0001 4

{BOLD}Notes:{RESET}
  - Codes starting with F come from Future List (updates that entry).
  - Codes starting with W come from Watched List (queues the new season in Future List).
  - Data is stored in: {get_data_path()}
"""
    print(help_text)


def print_future_list(path: Optional[Path] = None) -> list[dict]:
    data = load_data(path)
    items = data["future"]
    if not items:
        print("Your Future Anime List is empty.")
        return items
    for entry in items:
        print(format_anime_line(entry, prefix=f"{entry['code']}. "))
    return items


def print_watched_list(path: Optional[Path] = None) -> list[dict]:
    data = load_data(path)
    items = data["watched"]
    if not items:
        print("Your Watched Anime List is empty.")
        return items
    for entry in items:
        print(format_anime_line(entry, prefix=f"{entry['code']}. "))
    return items


def print_watching_list(path: Optional[Path] = None) -> list[dict]:
    data = load_data(path)
    items = data["watching"]
    if not items:
        print("Your Watching List is empty.")
        return items
    for idx, entry in enumerate(items):
        print(format_anime_line(entry, prefix=f"{idx}. "))
    return items


def print_characters_list(path: Optional[Path] = None) -> list[dict]:
    data = load_data(path)
    items = data["characters"]
    if not items:
        print("No favorite characters saved yet.")
        return items
    for entry in items:
        print(f"{entry['code']}. {entry['name']} From {entry['anime']}")
    return items


def _prompt(label: str) -> str:
    return input(label).strip()


def _prompt_int(label: str) -> Optional[int]:
    raw = _prompt(label)
    if not raw:
        return None
    try:
        value = int(raw)
    except ValueError:
        print(f"{RED}Please enter a valid number..!{RESET}")
        return None
    if value < 1:
        print(f"{RED}Please enter a positive number..!{RESET}")
        return None
    return value


def _pause() -> None:
    try:
        input(f"\n{DIM}Press Enter to return to menu...{RESET}")
    except (EOFError, KeyboardInterrupt):
        pass


def _handle_add_existing_output(entry: dict, season: int, action: str) -> None:
    line = format_anime_line(entry, prefix=f"{entry['code']}. ")
    if action == "updated_future":
        print(f"{GREEN}Updated Future List:{RESET} {line}")
    elif action == "updated_future_from_watched":
        print(
            f"{GREEN}Season {season:02d} added to existing Future List entry:{RESET} {line}"
        )
    else:
        print(f"{GREEN}New season added to Future List:{RESET} {line}")


def _option_1_add_future() -> None:
    name = _prompt("Anime Name: ")
    if not name:
        print(f"{RED}Anime name cannot be empty.{RESET}")
        return

    raw_type = _prompt("Anime Type[M for Movies & W for Web-Series]: ")
    try:
        anime_type = normalize_anime_type(raw_type)
    except MyAnimeError as exc:
        print(f"{RED}{exc}{RESET}")
        return

    total_seasons: Optional[int] = None
    if anime_type == TYPE_SERIES:
        total_seasons = _prompt_int("Total Seasons: ")
        if total_seasons is None:
            return

    entry = add_future_anime(name, anime_type, total_seasons)
    print(
        f"\n{GREEN}Saved to Future Anime List!{RESET}\n"
        f"  {format_anime_line(entry, prefix=entry['code'] + '. ')}"
    )


def _option_2_add_existing() -> None:
    code = _prompt("Anime Code: ")
    season = _prompt_int("New Season Number: ")
    if season is None:
        return

    entry, action = add_existing_season(code, season)
    print()
    _handle_add_existing_output(entry, season, action)


def _option_3_start_watching() -> None:
    data = load_data()
    if len(data["watching"]) >= MAX_WATCHING:
        print(f"{YELLOW}Broo... First Finish the currently watching Animes..!{RESET}")
        return

    code = _prompt("Anime Code: ")
    entry = start_watching(code)
    seasons_tag = format_seasons(entry.get("seasons", []))
    seasons_part = f" {seasons_tag}" if entry["type"] == TYPE_SERIES and seasons_tag else ""
    print(f"{GREEN}Got it..! {entry['name']}{seasons_part} added to Watching List.{RESET}")


def _option_4_watching_menu() -> None:
    print("Choose Option[1-3]:")
    print("1. View Watching List")
    print("2. Finished Watching an Anime")
    print("3. End Watching in the middle of an Anime")
    choice = _prompt("\nChoice: ")
    print()

    if choice == "1":
        print_watching_list()
        return

    if choice == "2":
        items = print_watching_list()
        if not items:
            return
        print()
        raw_idx = _prompt("Number of the Anime: ")
        try:
            idx = int(raw_idx)
        except ValueError:
            print(f"{RED}Please enter a valid number (0-9).{RESET}")
            return
        if not (0 <= idx < len(items)):
            print(f"{RED}Invalid anime number.{RESET}")
            return

        chars_raw = _prompt("Name of Favorite Characters(type 'n' if don't have): ")
        watched_entry, added_chars, merged = finish_watching(idx, chars_raw)
        action = "Updated" if merged else "Saved"
        print(
            f"\n{GREEN}{action} in Watched Anime List!{RESET}\n"
            f"  {format_anime_line(watched_entry, prefix=watched_entry['code'] + '. ')}"
        )
        if added_chars:
            print(f"{GREEN}Favorite characters saved:{RESET}")
            for char in added_chars:
                print(f"  {char['code']}. {char['name']} From {char['anime']}")
        return

    if choice == "3":
        items = print_watching_list()
        if not items:
            return
        print()
        raw_idx = _prompt("Number of the Anime: ")
        try:
            idx = int(raw_idx)
        except ValueError:
            print(f"{RED}Please enter a valid number (0-9).{RESET}")
            return
        if not (0 <= idx < len(items)):
            print(f"{RED}Invalid anime number.{RESET}")
            return

        selected = items[idx]
        if selected["type"] == TYPE_MOVIE:
            print(f"{YELLOW}'{selected['name']}' is a Movie (no seasons).{RESET}")
            move_choice = _prompt("Save as Watched [1] or return to Future List [2]: ")
            if move_choice == "1":
                saved = stop_watching_movie(idx, mark_watched=True)
                print(
                    f"{GREEN}Saved in Watched Anime List:{RESET} "
                    f"{format_anime_line(saved, prefix=saved['code'] + '. ')}"
                )
            elif move_choice == "2":
                saved = stop_watching_movie(idx, mark_watched=False)
                print(
                    f"{GREEN}Returned to Future Anime List:{RESET} "
                    f"{format_anime_line(saved, prefix=saved['code'] + '. ')}"
                )
            else:
                print(f"{RED}Cancelled.{RESET}")
            return

        season = _prompt_int("How far did you watched?[Season No.]: ")
        if season is None:
            return

        watched_entry, remaining_entry, merged = stop_watching_series(idx, season)
        action = "Updated" if merged else "Saved"
        print(
            f"\n{GREEN}{action} in Watched Anime List!{RESET}\n"
            f"  {format_anime_line(watched_entry, prefix=watched_entry['code'] + '. ')}"
        )
        if remaining_entry is not None:
            print(
                f"{CYAN}Remaining seasons kept in Future List:{RESET}\n"
                f"  {format_anime_line(remaining_entry, prefix=remaining_entry['code'] + '. ')}"
            )
        return

    print(f"{RED}Please choose a valid option [1-3].{RESET}")


def run_interactive() -> int:
    while True:
        print_banner()
        print("1. Add an Anime to Future List")
        print("2. Add an Existing Anime's new Season to Future List")
        print("3. Start watching an Anime")
        print("4. Currently Watching")
        print("5. Future Anime List")
        print("6. Watched Anime List")
        print("7. Show Favorite Characters")
        print("8. More")
        print(f"{DIM}(Type 'q' to exit){RESET}")
        print()

        try:
            choice = _prompt("Select an option[1-8]: ")
        except (EOFError, KeyboardInterrupt):
            print("\nBye!")
            return 0

        if choice.lower() in ("q", "quit", "exit", "0"):
            print("Bye!")
            return 0

        print()
        try:
            if choice == "1":
                _option_1_add_future()
            elif choice == "2":
                _option_2_add_existing()
            elif choice == "3":
                _option_3_start_watching()
            elif choice == "4":
                _option_4_watching_menu()
            elif choice == "5":
                print_future_list()
            elif choice == "6":
                print_watched_list()
            elif choice == "7":
                print_characters_list()
            elif choice == "8":
                print("Coming Soon...")
            else:
                print(f"{RED}Please select a valid option [1-8].{RESET}")
        except MyAnimeError as exc:
            print(f"{RED}{exc}{RESET}")
        except (EOFError, KeyboardInterrupt):
            print("\nCancelled.")

        _pause()


def _parse_add_args(rest: list[str]) -> int:
    if not rest:
        raise MyAnimeError(
            "Missing arguments for --add.\n"
            "Usage:\n"
            '  myanime --add "Anime Name" -W <Total Seasons>\n'
            '  myanime --add "Anime Name" -M\n'
            "  myanime --add -ex <Code> <Season Number>"
        )

    # Mode: --add -ex <code> <season>
    if rest[0].lower() == "-ex":
        if len(rest) != 3:
            raise MyAnimeError("Usage: myanime --add -ex <Code> <Season Number>")
        code = rest[1]
        try:
            season = int(rest[2])
        except ValueError as exc:
            raise MyAnimeError("Season number must be a valid integer.") from exc
        entry, action = add_existing_season(code, season)
        _handle_add_existing_output(entry, season, action)
        return 0

    # Mode: --add <Anime Name...> <-M|-W> [Total Seasons]
    type_idx: Optional[int] = None
    for i, token in enumerate(rest):
        if token.lower() in ("-m", "-w"):
            type_idx = i
            break

    if type_idx is None:
        raise MyAnimeError(
            "Missing anime type (-M for Movie or -W for Web Series).\n"
            'Usage: myanime --add "Anime Name" <-M|-W> [Total Seasons]'
        )

    name = " ".join(rest[:type_idx]).strip()
    type_flag = rest[type_idx]
    trailing = rest[type_idx + 1 :]
    anime_type = normalize_anime_type(type_flag)

    if anime_type == TYPE_MOVIE:
        if len(trailing) > 1:
            raise MyAnimeError('Usage: myanime --add "Movie Name" -M')
        if len(trailing) == 1 and not trailing[0].isdigit():
            raise MyAnimeError("Unexpected argument after -M.")
        entry = add_future_anime(name, TYPE_MOVIE, None)
    else:
        if len(trailing) != 1:
            raise MyAnimeError(
                'Web Series requires a total season count.\n'
                'Usage: myanime --add "Anime Name" -W <Total Seasons>'
            )
        try:
            total_seasons = int(trailing[0])
        except ValueError as exc:
            raise MyAnimeError("Total seasons must be a valid integer.") from exc
        entry = add_future_anime(name, TYPE_SERIES, total_seasons)

    print(
        f"{GREEN}Saved to Future Anime List:{RESET} "
        f"{format_anime_line(entry, prefix=entry['code'] + '. ')}"
    )
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    args = sys.argv[1:] if argv is None else list(argv)

    if not args:
        return run_interactive()

    flag = args[0]
    try:
        if flag in ("--help", "-H", "-h"):
            print_help()
            return 0
        if flag in ("--version", "-v"):
            print(f"MyAnime {__version__}")
            return 0
        if flag in ("--list", "-l"):
            if len(args) != 1:
                raise MyAnimeError("Usage: myanime --list")
            print_future_list()
            return 0
        if flag == "--watched":
            if len(args) != 1:
                raise MyAnimeError("Usage: myanime --watched")
            print_watched_list()
            return 0
        if flag == "--watching":
            if len(args) != 1:
                raise MyAnimeError("Usage: myanime --watching")
            print_watching_list()
            return 0
        if flag == "--add":
            return _parse_add_args(args[1:])

        raise MyAnimeError(
            f"Unknown argument: {flag}\nRun 'myanime --help' to see available commands."
        )
    except MyAnimeError as exc:
        print(f"{RED}{exc}{RESET}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
