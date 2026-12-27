"""Storage and domain logic for MyAnime."""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any, Optional

DATA_FILENAME = "myanime_data.json"
EXPORT_FILENAME = "MyAnime_Data_Export.json"
TEMP_VIEW_FILENAME = "tmp_data_myanime.json"
TERMUX_HOME = Path("/data/data/com.termux/files/home")
DATA_VERSION = 1
MAX_WATCHING = 10

TYPE_MOVIE = "Movie"
TYPE_SERIES = "Web Series"

CODE_RE = re.compile(r"^[FW]\d{4}$")
FUTURE_CODE_RE = re.compile(r"^F\d{4}$")


class MyAnimeError(Exception):
    """Domain or storage error with a user-facing message."""


def get_data_path() -> Path:
    """Return the path to myanime_data.json in the user's home directory."""
    return Path.home() / DATA_FILENAME


def get_temp_view_path() -> Path:
    """Return the path to the temporary data view file."""
    return Path.home() / TEMP_VIEW_FILENAME


def is_termux() -> bool:
    """Return True when running inside Termux on Android."""
    prefix = os.environ.get("PREFIX", "")
    return "com.termux" in prefix or TERMUX_HOME.is_dir()


def get_export_path() -> Path:
    """Return the export file path for the current platform."""
    if is_termux():
        downloads_dir = TERMUX_HOME / "storage" / "downloads"
        if not downloads_dir.is_dir():
            raise MyAnimeError(
                'Please Set The Termux Storage Up by "termux-setup-storage"'
            )
        return downloads_dir / EXPORT_FILENAME
    return Path.home() / "Downloads" / EXPORT_FILENAME


def default_data() -> dict[str, Any]:
    return {
        "version": DATA_VERSION,
        "next_future_id": 1,
        "next_watched_id": 1,
        "next_character_id": 1,
        "future": [],
        "watching": [],
        "watched": [],
        "characters": [],
    }


def _normalize_seasons(seasons: Any) -> list[int]:
    if not isinstance(seasons, list):
        return []
    cleaned = sorted({int(s) for s in seasons if isinstance(s, int) and s >= 1})
    return cleaned


def _next_unused_id(items: list[dict[str, Any]], key: str, prefix: str, start: int) -> int:
    used = set()
    for item in items:
        code = str(item.get(key, ""))
        if code.startswith(prefix) and code[len(prefix) :].isdigit():
            used.add(int(code[len(prefix) :]))
    candidate = max(1, int(start))
    while candidate in used:
        candidate += 1
    return candidate


def _future_sort_key(item: dict[str, Any]) -> tuple[int, str]:
    code = str(item.get("code", ""))
    if code.startswith("F") and code[1:].isdigit():
        return (int(code[1:]), code)
    return (10**9, code)


def _reindex_future(data: dict[str, Any]) -> bool:
    """Keep Future List codes compact and sequential (F0001, F0002, ...)."""
    items = [item for item in data.get("future", []) if isinstance(item, dict)]
    items.sort(key=_future_sort_key)
    changed = len(items) != len(data.get("future", []))
    for idx, item in enumerate(items, start=1):
        new_code = f"F{idx:04d}"
        if item.get("code") != new_code:
            item["code"] = new_code
            changed = True
    data["future"] = items
    expected_next = len(items) + 1
    if data.get("next_future_id") != expected_next:
        data["next_future_id"] = expected_next
        changed = True
    return changed


def _ensure_schema(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise MyAnimeError("Data file format is invalid (expected a JSON object).")

    data = default_data()
    data["version"] = raw.get("version", DATA_VERSION)

    for section in ("future", "watching", "watched", "characters"):
        value = raw.get(section, [])
        if not isinstance(value, list):
            raise MyAnimeError(f"Data file section '{section}' is invalid.")
        data[section] = value

    for section in ("future", "watching", "watched"):
        for item in data[section]:
            if isinstance(item, dict):
                item["seasons"] = _normalize_seasons(item.get("seasons", []))

    _reindex_future(data)
    data["next_watched_id"] = _next_unused_id(
        data["watched"], "code", "W", raw.get("next_watched_id", 1)
    )
    data["next_character_id"] = _next_unused_id(
        data["characters"], "code", "", raw.get("next_character_id", 1)
    )
    return data


def load_data(path: Optional[Path] = None) -> dict[str, Any]:
    target = path or get_data_path()
    if not target.exists():
        return default_data()
    try:
        content = target.read_text(encoding="utf-8")
        raw = json.loads(content)
    except json.JSONDecodeError as exc:
        raise MyAnimeError(
            f"Could not read {target}: invalid JSON ({exc.msg}). "
            "Please fix or back up the file before continuing."
        ) from exc
    except OSError as exc:
        raise MyAnimeError(f"Could not read {target}: {exc}") from exc

    return _ensure_schema(raw)


def save_data(data: dict[str, Any], path: Optional[Path] = None) -> Path:
    _reindex_future(data)
    target = path or get_data_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, indent=2, ensure_ascii=False) + "\n"

    fd, tmp_name = tempfile.mkstemp(
        prefix=".myanime_", suffix=".tmp", dir=str(target.parent)
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, target)
    except Exception as exc:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise MyAnimeError(f"Could not save {target}: {exc}") from exc
    return target


def normalize_anime_type(raw_type: str) -> str:
    value = raw_type.strip().lower()
    if value in ("m", "-m", "movie", "movies"):
        return TYPE_MOVIE
    if value in ("w", "-w", "web", "web-series", "web series", "series"):
        return TYPE_SERIES
    raise MyAnimeError("Invalid anime type. Use M for Movie or W for Web Series.")


def normalize_code(raw_code: str) -> str:
    return raw_code.strip().upper()


def format_seasons(seasons: list[int]) -> str:
    cleaned = _normalize_seasons(seasons)
    if not cleaned:
        return ""

    ranges: list[tuple[int, int]] = []
    start = end = cleaned[0]
    for season in cleaned[1:]:
        if season == end + 1:
            end = season
        else:
            ranges.append((start, end))
            start = end = season
    ranges.append((start, end))

    parts = [
        f"S{s:02d}" if s == e else f"S{s:02d}-S{e:02d}"
        for s, e in ranges
    ]
    return "[" + ", ".join(parts) + "]"


def format_anime_line(entry: dict[str, Any], prefix: str = "") -> str:
    name = entry["name"]
    anime_type = entry["type"]
    seasons_tag = format_seasons(entry.get("seasons", []))
    base = f"{prefix}{name} [{anime_type}]"
    if anime_type == TYPE_SERIES and seasons_tag:
        return f"{base} {seasons_tag}"
    return base


def _find_by_name_and_type(
    items: list[dict[str, Any]], name: str, anime_type: str
) -> Optional[dict[str, Any]]:
    target_name = name.strip().casefold()
    for item in items:
        if (
            str(item.get("name", "")).strip().casefold() == target_name
            and item.get("type") == anime_type
        ):
            return item
    return None


def _allocate_future_code(data: dict[str, Any], preferred: Optional[str] = None) -> str:
    used = {item.get("code") for item in data["future"]}
    if preferred and FUTURE_CODE_RE.match(preferred) and preferred not in used:
        return preferred
    num = _next_unused_id(data["future"], "code", "F", data["next_future_id"])
    data["next_future_id"] = num + 1
    return f"F{num:04d}"


def _allocate_watched_code(data: dict[str, Any]) -> str:
    num = _next_unused_id(data["watched"], "code", "W", data["next_watched_id"])
    data["next_watched_id"] = num + 1
    return f"W{num:04d}"


def _allocate_character_code(data: dict[str, Any]) -> str:
    num = _next_unused_id(data["characters"], "code", "", data["next_character_id"])
    data["next_character_id"] = num + 1
    return f"{num:04d}"


def _merge_into_watched(data: dict[str, Any], name: str, anime_type: str, seasons: list[int]) -> tuple[dict[str, Any], bool]:
    existing = _find_by_name_and_type(data["watched"], name, anime_type)
    if existing is not None:
        if anime_type == TYPE_SERIES:
            existing["seasons"] = _normalize_seasons(existing.get("seasons", []) + seasons)
        return existing, True

    entry = {
        "code": _allocate_watched_code(data),
        "name": name,
        "type": anime_type,
        "seasons": _normalize_seasons(seasons) if anime_type == TYPE_SERIES else [],
    }
    data["watched"].append(entry)
    return entry, False


def _merge_into_future(
    data: dict[str, Any],
    name: str,
    anime_type: str,
    seasons: list[int],
    preferred_code: Optional[str] = None,
) -> tuple[dict[str, Any], bool]:
    existing = _find_by_name_and_type(data["future"], name, anime_type)
    if existing is not None:
        if anime_type == TYPE_SERIES:
            existing["seasons"] = _normalize_seasons(existing.get("seasons", []) + seasons)
        return existing, True

    entry = {
        "code": _allocate_future_code(data, preferred=preferred_code),
        "name": name,
        "type": anime_type,
        "seasons": _normalize_seasons(seasons) if anime_type == TYPE_SERIES else [],
    }
    data["future"].append(entry)
    data["future"].sort(key=lambda item: str(item.get("code", "")))
    return entry, False


def add_future_anime(
    name: str,
    raw_type: str,
    total_seasons: Optional[int] = None,
    path: Optional[Path] = None,
) -> dict[str, Any]:
    clean_name = " ".join(name.strip().split())
    if not clean_name:
        raise MyAnimeError("Anime name cannot be empty.")

    anime_type = normalize_anime_type(raw_type)
    if anime_type == TYPE_SERIES:
        if total_seasons is None:
            raise MyAnimeError("Total seasons is required for Web Series.")
        if total_seasons < 1:
            raise MyAnimeError("Total seasons must be a positive number.")
        seasons = list(range(1, total_seasons + 1))
    else:
        seasons = []

    data = load_data(path)
    existing = _find_by_name_and_type(data["future"], clean_name, anime_type)
    if existing is not None:
        code = existing["code"]
        if anime_type == TYPE_SERIES:
            raise MyAnimeError(
                f"'{existing['name']}' is already in your Future List as {code}. "
                f"To add a new season, use: myanime --add -ex {code} <season>"
            )
        raise MyAnimeError(
            f"'{existing['name']}' is already in your Future List as {code}."
        )

    entry = {
        "code": _allocate_future_code(data),
        "name": clean_name,
        "type": anime_type,
        "seasons": seasons,
    }
    data["future"].append(entry)
    save_data(data, path)
    return entry


def add_watched_anime(
    name: str,
    raw_type: str,
    total_seasons: Optional[int] = None,
    path: Optional[Path] = None,
) -> dict[str, Any]:
    clean_name = " ".join(name.strip().split())
    if not clean_name:
        raise MyAnimeError("Anime name cannot be empty.")

    anime_type = normalize_anime_type(raw_type)
    if anime_type == TYPE_SERIES:
        if total_seasons is None:
            raise MyAnimeError("Total seasons is required for Web Series.")
        if total_seasons < 1:
            raise MyAnimeError("Total seasons must be a positive number.")
        seasons = list(range(1, total_seasons + 1))
    else:
        seasons = []

    data = load_data(path)
    existing = _find_by_name_and_type(data["watched"], clean_name, anime_type)
    if existing is not None:
        code = existing["code"]
        raise MyAnimeError(
            f"'{existing['name']}' is already in your Watched List as {code}."
        )

    entry = {
        "code": _allocate_watched_code(data),
        "name": clean_name,
        "type": anime_type,
        "seasons": seasons,
    }
    data["watched"].append(entry)
    save_data(data, path)
    return entry


def add_existing_season(
    raw_code: str,
    season_number: int,
    path: Optional[Path] = None,
) -> tuple[dict[str, Any], str]:
    code = normalize_code(raw_code)
    if not CODE_RE.match(code):
        raise MyAnimeError("Please choose a valid code..!")
    if season_number < 1:
        raise MyAnimeError("Season number must be a positive number.")

    data = load_data(path)
    if code.startswith("F"):
        target = next((item for item in data["future"] if item.get("code") == code), None)
        if target is None:
            raise MyAnimeError(f"Code {code} was not found in your Future List.")
        if target["type"] != TYPE_SERIES:
            raise MyAnimeError(f"{code} ({target['name']}) is a Movie and does not have seasons.")
        if season_number in target["seasons"]:
            raise MyAnimeError(
                f"Season {season_number:02d} is already in {code} ({target['name']})."
            )
        target["seasons"] = _normalize_seasons(target["seasons"] + [season_number])
        save_data(data, path)
        return target, "updated_future"

    # Starts with 'W': copy anime metadata from Watched List and queue new season in Future List.
    source = next((item for item in data["watched"] if item.get("code") == code), None)
    if source is None:
        raise MyAnimeError(f"Code {code} was not found in your Watched List.")
    if source["type"] != TYPE_SERIES:
        raise MyAnimeError(f"{code} ({source['name']}) is a Movie and does not have seasons.")

    existing_future = _find_by_name_and_type(data["future"], source["name"], source["type"])
    if existing_future is not None:
        if season_number in existing_future["seasons"]:
            raise MyAnimeError(
                f"Season {season_number:02d} of {source['name']} is already in your "
                f"Future List as {existing_future['code']}."
            )
        existing_future["seasons"] = _normalize_seasons(existing_future["seasons"] + [season_number])
        save_data(data, path)
        return existing_future, "updated_future_from_watched"

    entry = {
        "code": _allocate_future_code(data),
        "name": source["name"],
        "type": source["type"],
        "seasons": [season_number],
    }
    data["future"].append(entry)
    save_data(data, path)
    return entry, "added_future_from_watched"


def start_watching(raw_code: str, path: Optional[Path] = None) -> dict[str, Any]:
    data = load_data(path)
    if len(data["watching"]) >= MAX_WATCHING:
        raise MyAnimeError("Broo... First Finish the currently watching Animes..!")

    code = normalize_code(raw_code)
    if not FUTURE_CODE_RE.match(code):
        raise MyAnimeError("Please choose a valid code..!")

    idx = next((i for i, item in enumerate(data["future"]) if item.get("code") == code), None)
    if idx is None:
        raise MyAnimeError(f"Code {code} was not found in your Future List.")

    future_entry = data["future"].pop(idx)
    _reindex_future(data)
    watching_entry = {
        "name": future_entry["name"],
        "type": future_entry["type"],
        "seasons": _normalize_seasons(future_entry.get("seasons", [])),
        "source_code": future_entry["code"],
    }
    data["watching"].append(watching_entry)
    save_data(data, path)
    return watching_entry


def parse_characters(raw_input: str) -> list[str]:
    stripped = raw_input.strip()
    if not stripped or stripped.lower() == "n":
        return []
    seen = set()
    names: list[str] = []
    for part in stripped.split(","):
        char_name = " ".join(part.strip().split())
        if char_name and char_name.casefold() not in seen:
            seen.add(char_name.casefold())
            names.append(char_name)
    return names


def finish_watching(
    index: int,
    raw_characters: str = "",
    path: Optional[Path] = None,
) -> tuple[dict[str, Any], list[dict[str, Any]], bool]:
    data = load_data(path)
    if not (0 <= index < len(data["watching"])):
        raise MyAnimeError("Invalid anime number.")

    entry = data["watching"].pop(index)
    watched_entry, merged = _merge_into_watched(
        data, entry["name"], entry["type"], entry.get("seasons", [])
    )

    added_chars: list[dict[str, Any]] = []
    for char_name in parse_characters(raw_characters):
        char_entry = {
            "code": _allocate_character_code(data),
            "name": char_name,
            "anime": entry["name"],
        }
        data["characters"].append(char_entry)
        added_chars.append(char_entry)

    save_data(data, path)
    return watched_entry, added_chars, merged


def stop_watching_series(
    index: int,
    season_reached: int,
    path: Optional[Path] = None,
) -> tuple[dict[str, Any], Optional[dict[str, Any]], bool]:
    data = load_data(path)
    if not (0 <= index < len(data["watching"])):
        raise MyAnimeError("Invalid anime number.")

    entry = data["watching"][index]
    if entry["type"] != TYPE_SERIES:
        raise MyAnimeError("Movies do not have seasons.")

    seasons = _normalize_seasons(entry.get("seasons", []))
    if season_reached < 1:
        raise MyAnimeError("Season number must be a positive number.")

    if not seasons:
        watched_seasons = list(range(1, season_reached + 1))
        remaining_seasons: list[int] = []
    else:
        watched_seasons = [s for s in seasons if s <= season_reached]
        remaining_seasons = [s for s in seasons if s > season_reached]
        if not watched_seasons:
            min_s = min(seasons)
            raise MyAnimeError(
                f"This anime starts at season {min_s:02d}. "
                f"Enter a season number >= {min_s}."
            )

    data["watching"].pop(index)
    watched_entry, merged = _merge_into_watched(
        data, entry["name"], TYPE_SERIES, watched_seasons
    )

    remaining_entry: Optional[dict[str, Any]] = None
    if remaining_seasons:
        remaining_entry, _ = _merge_into_future(
            data,
            entry["name"],
            TYPE_SERIES,
            remaining_seasons,
            preferred_code=entry.get("source_code"),
        )

    save_data(data, path)
    return watched_entry, remaining_entry, merged


def stop_watching_movie(
    index: int,
    mark_watched: bool,
    path: Optional[Path] = None,
) -> dict[str, Any]:
    data = load_data(path)
    if not (0 <= index < len(data["watching"])):
        raise MyAnimeError("Invalid anime number.")

    entry = data["watching"].pop(index)
    if mark_watched:
        result, _ = _merge_into_watched(data, entry["name"], TYPE_MOVIE, [])
    else:
        result, _ = _merge_into_future(
            data, entry["name"], TYPE_MOVIE, [], preferred_code=entry.get("source_code")
        )
    save_data(data, path)
    return result


def resolve_user_path(raw_path: str) -> Path:
    cleaned = raw_path.strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in ('"', "'"):
        cleaned = cleaned[1:-1].strip()
    return Path(cleaned).expanduser()


def load_valid_external_data(raw_path: str) -> dict[str, Any]:
    if not raw_path.strip():
        raise MyAnimeError("Plz Select An Valid Data File")
    src = resolve_user_path(raw_path)
    if not src.is_file() or src.suffix.lower() != ".json":
        raise MyAnimeError("Plz Select An Valid Data File")
    try:
        raw = json.loads(src.read_text(encoding="utf-8"))
        return _ensure_schema(raw)
    except (OSError, json.JSONDecodeError, MyAnimeError) as exc:
        raise MyAnimeError("Plz Select An Valid Data File") from exc


def export_data(
    dest_path: Optional[Path] = None, source_path: Optional[Path] = None
) -> Path:
    target = dest_path or get_export_path()
    data = load_data(source_path)
    return save_data(data, target)


def import_data(
    imported_data: dict[str, Any], target_path: Optional[Path] = None
) -> Path:
    return save_data(imported_data, target_path)


def create_temp_view_file(
    imported_data: dict[str, Any], temp_path: Optional[Path] = None
) -> Path:
    target = temp_path or get_temp_view_path()
    return save_data(imported_data, target)


def _reindex_watched(data: dict[str, Any]) -> None:
    """Keep Watched List codes compact and sequential (W0001, W0002, ...)."""
    items = [item for item in data.get("watched", []) if isinstance(item, dict)]
    for idx, item in enumerate(items, start=1):
        item["code"] = f"W{idx:04d}"
    data["watched"] = items
    data["next_watched_id"] = len(items) + 1


def _reindex_characters(data: dict[str, Any]) -> None:
    """Keep Favorite Characters codes compact and sequential (0001, 0002, ...)."""
    items = [item for item in data.get("characters", []) if isinstance(item, dict)]
    for idx, item in enumerate(items, start=1):
        item["code"] = f"{idx:04d}"
    data["characters"] = items
    data["next_character_id"] = len(items) + 1


def delete_all_data(path: Optional[Path] = None) -> bool:
    target = path or get_data_path()
    if target.exists():
        target.unlink()
        return True
    return False


def remove_by_code(
    raw_code: str, path: Optional[Path] = None
) -> tuple[str, dict[str, Any]]:
    """Remove an entry by code from Future (Fxxxx), Watched (Wxxxx), or Characters (0001)."""
    code = normalize_code(raw_code)
    if not code:
        raise MyAnimeError("Please choose a valid code..!")

    data = load_data(path)

    if FUTURE_CODE_RE.match(code):
        idx = next((i for i, item in enumerate(data["future"]) if item.get("code") == code), None)
        if idx is None:
            raise MyAnimeError(f"Code {code} was not found in your Future List.")
        removed = data["future"].pop(idx)
        _reindex_future(data)
        save_data(data, path)
        return "future", removed

    if re.match(r"^W\d{4}$", code):
        idx = next((i for i, item in enumerate(data["watched"]) if item.get("code") == code), None)
        if idx is None:
            raise MyAnimeError(f"Code {code} was not found in your Watched List.")
        removed = data["watched"].pop(idx)
        _reindex_watched(data)
        save_data(data, path)
        return "watched", removed

    if code.isdigit():
        char_code = f"{int(code):04d}"
        idx = next(
            (i for i, item in enumerate(data["characters"]) if str(item.get("code", "")).zfill(4) == char_code),
            None,
        )
        if idx is None:
            raise MyAnimeError(f"Code {char_code} was not found in your Favorite Characters List.")
        removed = data["characters"].pop(idx)
        _reindex_characters(data)
        save_data(data, path)
        return "characters", removed

    raise MyAnimeError("Please choose a valid code..!")
