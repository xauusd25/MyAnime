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
    add_watched_anime,
    create_temp_view_file,
    delete_all_data,
    export_data,
    finish_watching,
    format_anime_line,
    format_seasons,
    get_data_path,
    get_temp_view_path,
    import_data,
    load_data,
    load_valid_external_data,
    normalize_anime_type,
    remove_by_code,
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


def _detect_banner_color() -> str:
    """Deep black for white/light terminals, white for dark terminals,
    or default terminal foreground when polarity isn't advertised."""
    if not COLOR:
        return ""
    override = os.environ.get("MYANIME_THEME", "").strip().lower()
    if override == "light":
        return "\033[38;5;16m"
    if override == "dark":
        return "\033[97m"
    colorfgbg = os.environ.get("COLORFGBG", "")
    if colorfgbg:
        bg = colorfgbg.split(";")[-1].strip()
        if bg.isdigit():
            return "\033[38;5;16m" if int(bg) in (7, 15) else "\033[97m"
    return "\033[39m"


def print_banner() -> None:
    """Clear terminal and print the classic MYANIME logo flush top-left."""
    clear_terminal()
    bw = _detect_banner_color()
    for line in LOGO:
        print(f"{bw}{line}{RESET}")
    print(f"{BOLD}{bw}{TAGLINE}{RESET}" if COLOR else TAGLINE)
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


def _prompt_anime_details() -> Optional[tuple[str, str, Optional[int]]]:
    name = _prompt("Anime Name: ")
    if not name:
        print(f"{RED}Anime name cannot be empty.{RESET}")
        return None

    raw_type = _prompt("Anime Type[M for Movies & W for Web-Series]: ")
    try:
        anime_type = normalize_anime_type(raw_type)
    except MyAnimeError as exc:
        print(f"{RED}{exc}{RESET}")
        return None

    total_seasons: Optional[int] = None
    if anime_type == TYPE_SERIES:
        total_seasons = _prompt_int("Total Seasons: ")
        if total_seasons is None:
            return None

    return name, anime_type, total_seasons


def _option_add_future() -> None:
    details = _prompt_anime_details()
    if details is None:
        return
    name, anime_type, total_seasons = details
    entry = add_future_anime(name, anime_type, total_seasons)
    print(
        f"\n{GREEN}Saved to Future Anime List!{RESET}\n"
        f"  {format_anime_line(entry, prefix=entry['code'] + '. ')}"
    )


def _option_add_watched() -> None:
    details = _prompt_anime_details()
    if details is None:
        return
    name, anime_type, total_seasons = details
    entry = add_watched_anime(name, anime_type, total_seasons)
    print(
        f"\n{GREEN}Saved to Watched Anime List!{RESET}\n"
        f"  {format_anime_line(entry, prefix=entry['code'] + '. ')}"
    )


def _option_add_existing() -> None:
    code = _prompt("Anime Code: ")
    season = _prompt_int("New Season Number: ")
    if season is None:
        return

    entry, action = add_existing_season(code, season)
    print()
    _handle_add_existing_output(entry, season, action)


def _option_start_watching() -> None:
    data = load_data()
    if len(data["watching"]) >= MAX_WATCHING:
        print(f"{YELLOW}Broo... First Finish the currently watching Animes..!{RESET}")
        return

    code = _prompt("Anime Code: ")
    entry = start_watching(code)
    seasons_tag = format_seasons(entry.get("seasons", []))
    seasons_part = f" {seasons_tag}" if entry["type"] == TYPE_SERIES and seasons_tag else ""
    print(f"{GREEN}Got it..! {entry['name']}{seasons_part} added to Watching List.{RESET}")


def _option_watching_menu() -> None:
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


def _more_remove_by_code() -> None:
    raw_code = _prompt("Code: ")
    section, removed = remove_by_code(raw_code)
    if section == "future":
        print(
            f"{GREEN}Removed from Future Anime List:{RESET}\n"
            f"  {format_anime_line(removed, prefix=removed['code'] + '. ')}"
        )
    elif section == "watched":
        print(
            f"{GREEN}Removed from Watched Anime List:{RESET}\n"
            f"  {format_anime_line(removed, prefix=removed['code'] + '. ')}"
        )
    else:
        print(
            f"{GREEN}Removed from Favorite Characters List:{RESET}\n"
            f"  {removed['code']}. {removed['name']} From {removed['anime']}"
        )


def _more_export_data() -> None:
    exported_path = export_data()
    print(f"{GREEN}Data exported successfully!{RESET}\n  {exported_path}")


def _more_import_data() -> None:
    raw_path = _prompt("Paste the file Location: ")
    imported = load_valid_external_data(raw_path)

    target = get_data_path()
    if target.exists():
        answer = _prompt("Existing Data Found! Do you Wanna Replace?(Y/N): ")
        if answer.lower() == "y":
            import_data(imported, target)
            print(f"{GREEN}Data imported successfully!{RESET}\n  {target}")
        else:
            print("Cancelled. Returning to main menu.")
        return

    import_data(imported, target)
    print(f"{GREEN}Data imported successfully!{RESET}\n  {target}")


def _more_view_data_file() -> None:
    raw_path = _prompt("Path To File You Wanna View: ")
    imported = load_valid_external_data(raw_path)
    tmp_path = create_temp_view_file(imported, get_temp_view_path())
    print(f"\n{YELLOW}Temporary Data Imported. Exit to get Original Data..!{RESET}")

    try:
        while True:
            print("\n1. View Future Anime List")
            print("2. View Currently Watching")
            print("3. View Watched Anime List")
            print("4. View Favorite Characters")
            print("5. Exit Temp View Mode")
            sub_choice = _prompt("\nChoose Option[1-5]: ")
            print()

            if sub_choice == "1":
                print_future_list(path=tmp_path)
            elif sub_choice == "2":
                print_watching_list(path=tmp_path)
            elif sub_choice == "3":
                print_watched_list(path=tmp_path)
            elif sub_choice == "4":
                print_characters_list(path=tmp_path)
            elif sub_choice == "5":
                print("Exited Temp View Mode. Original data restored.")
                return
            else:
                print(f"{RED}Please choose a valid option [1-5].{RESET}")
    except (EOFError, KeyboardInterrupt):
        print("\nExited Temp View Mode. Original data restored.")
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def _more_delete_all_data() -> None:
    first = _prompt("Are You Sure..!?(Y/N): ")
    if first.lower() == "n":
        print("Cancelled.")
        return
    if first.lower() != "y":
        print("Cancelled.")
        return

    second = _prompt("Are You Seriously Sure..!?(yes/n): ")
    if second.lower() == "yes":
        deleted = delete_all_data()
        if deleted:
            print(f"{GREEN}All MyAnime data has been deleted.{RESET}")
        else:
            print("No saved data found to delete.")
        return

    print("Cancelled.")


def _option_more_menu() -> None:
    print("1. Remove Something From List")
    print("2. Export your DATA")
    print("3. Import your DATA")
    print("4. View Data file")
    print("5. Delete All DATA..!")
    choice = _prompt("\nChoose Option[1-5]: ")
    print()

    if choice == "1":
        _more_remove_by_code()
    elif choice == "2":
        _more_export_data()
    elif choice == "3":
        _more_import_data()
    elif choice == "4":
        _more_view_data_file()
    elif choice == "5":
        _more_delete_all_data()
    else:
        print(f"{RED}Please choose a valid option [1-5].{RESET}")


def run_interactive() -> int:
    while True:
        print_banner()
        print("1. Start watching an Anime")
        print("2. Future Anime List")
        print("3. Add an Anime to Future List")
        print("4. Add an Existing Anime's new Season to Future List")
        print("5. Currently Watching")
        print("6. Watched Anime List")
        print("7. Add an Anime to Watched List")
        print("8. Favorite Characters List")
        print("9. More")
        print(f"{DIM}(Type 'q' to exit){RESET}")
        print()

        try:
            choice = _prompt("Select an option[1-9]: ")
        except (EOFError, KeyboardInterrupt):
            print("\nBye!")
            return 0

        if choice.lower() in ("q", "quit", "exit", "0"):
            print("Bye!")
            return 0

        print()
        try:
            if choice == "1":
                _option_start_watching()
            elif choice == "2":
                print_future_list()
            elif choice == "3":
                _option_add_future()
            elif choice == "4":
                _option_add_existing()
            elif choice == "5":
                _option_watching_menu()
            elif choice == "6":
                print_watched_list()
            elif choice == "7":
                _option_add_watched()
            elif choice == "8":
                print_characters_list()
            elif choice == "9":
                _option_more_menu()
            else:
                print(f"{RED}Please select a valid option [1-9].{RESET}")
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
