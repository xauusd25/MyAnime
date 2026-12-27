"""Comprehensive unit and CLI tests for MyAnime."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from myanime import cli, storage


class MyAnimeStorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.data_path = Path(self._tmp.name) / "myanime_data.json"
        self._home_patch = mock.patch("myanime.storage.Path.home", return_value=Path(self._tmp.name))
        self._home_patch.start()

    def tearDown(self) -> None:
        self._home_patch.stop()
        self._tmp.cleanup()

    def test_format_seasons(self) -> None:
        self.assertEqual(storage.format_seasons([]), "")
        self.assertEqual(storage.format_seasons([2]), "[S02]")
        self.assertEqual(storage.format_seasons([1, 2, 3]), "[S01-S03]")
        self.assertEqual(storage.format_seasons([1, 2, 4]), "[S01-S02, S04]")
        self.assertEqual(storage.format_seasons([3, 1, 2, 2]), "[S01-S03]")

    def test_add_movie_and_series_formats(self) -> None:
        m = storage.add_future_anime("Jujutsu Kaisen 0", "M")
        s = storage.add_future_anime("Jujutsu Kaisen", "W", 3)
        self.assertEqual(storage.format_anime_line(m, prefix=f"{m['code']}. "), "F0001. Jujutsu Kaisen 0 [Movie]")
        self.assertEqual(
            storage.format_anime_line(s, prefix=f"{s['code']}. "),
            "F0002. Jujutsu Kaisen [Web Series] [S01-S03]",
        )
        self.assertTrue(self.data_path.exists())

    def test_add_duplicate_future_raises(self) -> None:
        storage.add_future_anime("Jujutsu Kaisen", "W", 3)
        with self.assertRaises(storage.MyAnimeError) as ctx:
            storage.add_future_anime("jujutsu kaisen", "W", 2)
        self.assertIn("F0001", str(ctx.exception))

    def test_add_existing_season_from_future(self) -> None:
        storage.add_future_anime("Jujutsu Kaisen", "W", 3)
        entry, action = storage.add_existing_season("f0001", 4)
        self.assertEqual(action, "updated_future")
        self.assertEqual(entry["seasons"], [1, 2, 3, 4])
        self.assertEqual(
            storage.format_anime_line(entry, prefix=f"{entry['code']}. "),
            "F0001. Jujutsu Kaisen [Web Series] [S01-S04]",
        )

    def test_add_existing_season_from_watched_creates_future_entry(self) -> None:
        storage.add_future_anime("Classroom Of The Elite", "W", 3)
        storage.start_watching("F0001")
        storage.finish_watching(0, "Kiyotaka Ayanokoji")

        entry, action = storage.add_existing_season("W0001", 4)
        self.assertEqual(action, "added_future_from_watched")
        self.assertEqual(entry["code"], "F0001")
        self.assertEqual(entry["seasons"], [4])
        self.assertEqual(
            storage.format_anime_line(entry, prefix=f"{entry['code']}. "),
            "F0001. Classroom Of The Elite [Web Series] [S04]",
        )

    def test_add_existing_invalid_code(self) -> None:
        with self.assertRaises(storage.MyAnimeError) as ctx:
            storage.add_existing_season("X0001", 2)
        self.assertEqual(str(ctx.exception), "Please choose a valid code..!")

    def test_start_watching_validation_and_limit(self) -> None:
        # Must start with F
        with self.assertRaises(storage.MyAnimeError) as ctx:
            storage.start_watching("W0001")
        self.assertEqual(str(ctx.exception), "Please choose a valid code..!")

        # Add 11 anime, watch 10 (indices 0-9), 11th must hit limit message
        # As F0001 is removed, remaining entries shift down into F0001.
        for i in range(1, 12):
            storage.add_future_anime(f"Anime {i}", "M")
        for _ in range(10):
            storage.start_watching("F0001")

        with self.assertRaises(storage.MyAnimeError) as ctx:
            storage.start_watching("F0001")
        self.assertEqual(
            str(ctx.exception), "Broo... First Finish the currently watching Animes..!"
        )

    def test_future_codes_reindex_when_slots_open(self) -> None:
        storage.add_future_anime("Anime One", "M")
        storage.add_future_anime("Anime Two", "M")
        storage.add_future_anime("Anime Three", "W", 2)
        storage.add_future_anime("Anime Four", "W", 4)

        # Move F0001 and F0002 out (into watching -> watched)
        storage.start_watching("F0001")
        storage.finish_watching(0, "n")
        storage.start_watching("F0001")
        storage.finish_watching(0, "n")

        data = storage.load_data()
        self.assertEqual(
            [(item["code"], item["name"]) for item in data["future"]],
            [("F0001", "Anime Three"), ("F0002", "Anime Four")],
        )
        self.assertEqual(data["next_future_id"], 3)

        # Adding a new anime fills F0003 instead of F0005
        added = storage.add_future_anime("Anime Five", "M")
        self.assertEqual(added["code"], "F0003")

        # Existing file with a gap (F0003 only) auto-compacts to F0001
        self.data_path.write_text(
            json.dumps({
                "version": 1,
                "next_future_id": 4,
                "next_watched_id": 1,
                "next_character_id": 1,
                "future": [{"code": "F0003", "name": "ClassRoom Of The Elite", "type": "Web Series", "seasons": [1, 2, 3, 4]}],
                "watching": [],
                "watched": [],
                "characters": [],
            }),
            encoding="utf-8",
        )
        compacted = storage.load_data()
        self.assertEqual(compacted["future"][0]["code"], "F0001")
        self.assertEqual(compacted["next_future_id"], 2)

    def test_finish_watching_saves_characters_and_merges_seasons(self) -> None:
        storage.add_future_anime("Tower Of God", "W", 1)
        storage.start_watching("F0001")
        watched, chars, merged = storage.finish_watching(0, "Bam, Khun, Bam")
        self.assertFalse(merged)
        self.assertEqual(watched["code"], "W0001")
        self.assertEqual(len(chars), 2)
        self.assertEqual(chars[0]["code"], "0001")
        self.assertEqual(chars[1]["code"], "0002")

        # Queue season 2 from watched, watch it, finish with 'n'
        storage.add_existing_season("W0001", 2)
        storage.start_watching("F0001")
        watched2, chars2, merged2 = storage.finish_watching(0, "n")
        self.assertTrue(merged2)
        self.assertEqual(watched2["code"], "W0001")
        self.assertEqual(watched2["seasons"], [1, 2])
        self.assertEqual(chars2, [])

    def test_stop_watching_mid_series(self) -> None:
        storage.add_future_anime("Attack On Titan", "W", 4)
        storage.start_watching("F0001")
        watched, remaining, merged = storage.stop_watching_series(0, 2)
        self.assertFalse(merged)
        self.assertEqual(watched["seasons"], [1, 2])
        self.assertEqual(
            storage.format_anime_line(watched, prefix=f"{watched['code']}. "),
            "W0001. Attack On Titan [Web Series] [S01-S02]",
        )
        self.assertIsNotNone(remaining)
        assert remaining is not None
        self.assertEqual(remaining["seasons"], [3, 4])
        self.assertEqual(
            storage.format_anime_line(remaining, prefix=f"{remaining['code']}. "),
            "F0001. Attack On Titan [Web Series] [S03-S04]",
        )

    def test_corrupted_json_raises_friendly_error(self) -> None:
        self.data_path.write_text("{broken json", encoding="utf-8")
        with self.assertRaises(storage.MyAnimeError) as ctx:
            storage.load_data()
        self.assertIn("invalid JSON", str(ctx.exception))

    def test_add_watched_anime_and_duplicate_check(self) -> None:
        m = storage.add_watched_anime("Sonic 3", "M")
        s = storage.add_watched_anime("One Piece", "W", 2)
        self.assertEqual(storage.format_anime_line(m, prefix=f"{m['code']}. "), "W0001. Sonic 3 [Movie]")
        self.assertEqual(
            storage.format_anime_line(s, prefix=f"{s['code']}. "),
            "W0002. One Piece [Web Series] [S01-S02]",
        )
        with self.assertRaises(storage.MyAnimeError) as ctx:
            storage.add_watched_anime("sonic 3", "M")
        self.assertIn("W0001", str(ctx.exception))

    def test_export_desktop_and_termux_paths(self) -> None:
        storage.add_future_anime("Bleach", "W", 3)

        # Desktop export
        with mock.patch("myanime.storage.is_termux", return_value=False):
            exported = storage.export_data()
        self.assertEqual(exported, Path(self._tmp.name) / "Downloads" / "MyAnime_Data_Export.json")
        self.assertTrue(exported.exists())

        # Termux without storage setup
        fake_termux = Path(self._tmp.name) / "termux_home"
        fake_termux.mkdir()
        with mock.patch("myanime.storage.is_termux", return_value=True), mock.patch(
            "myanime.storage.TERMUX_HOME", fake_termux
        ):
            with self.assertRaises(storage.MyAnimeError) as ctx:
                storage.get_export_path()
            self.assertEqual(
                str(ctx.exception),
                'Please Set The Termux Storage Up by "termux-setup-storage"',
            )

            # Termux with storage setup
            dl = fake_termux / "storage" / "downloads"
            dl.mkdir(parents=True)
            exported_t = storage.export_data()
            self.assertEqual(exported_t, dl / "MyAnime_Data_Export.json")
            self.assertTrue(exported_t.exists())

    def test_validate_external_data(self) -> None:
        bad_ext = Path(self._tmp.name) / "notes.txt"
        bad_ext.write_text("{}", encoding="utf-8")
        with self.assertRaises(storage.MyAnimeError) as ctx:
            storage.load_valid_external_data(str(bad_ext))
        self.assertEqual(str(ctx.exception), "Plz Select An Valid Data File")

        bad_json = Path(self._tmp.name) / "bad.json"
        bad_json.write_text("{nope", encoding="utf-8")
        with self.assertRaises(storage.MyAnimeError) as ctx:
            storage.load_valid_external_data(str(bad_json))
        self.assertEqual(str(ctx.exception), "Plz Select An Valid Data File")

        good_json = Path(self._tmp.name) / "good.json"
        good_json.write_text(
            json.dumps({"future": [{"code": "F0005", "name": "Naruto", "type": "Web Series", "seasons": [1]}]}),
            encoding="utf-8",
        )
        parsed = storage.load_valid_external_data(f'"{good_json}"')
        self.assertEqual(parsed["future"][0]["code"], "F0001")

    def test_remove_by_code_future_watched_and_character(self) -> None:
        storage.add_future_anime("Anime A", "M")
        storage.add_future_anime("Anime B", "M")
        storage.add_watched_anime("Watched A", "M")
        storage.add_watched_anime("Watched B", "M")
        storage.start_watching("F0001")
        storage.finish_watching(0, "Gojo, Levi, Naruto")

        # Remove Future entry (reindexes remaining F0002 -> F0001? Only F0001 left now)
        storage.add_future_anime("Anime C", "M")
        sec, removed_f = storage.remove_by_code("F0001")
        self.assertEqual(sec, "future")
        self.assertEqual(removed_f["name"], "Anime B")
        self.assertEqual(storage.load_data()["future"][0]["code"], "F0001")

        # Remove Watched entry (reindexes Wxxxx)
        sec, removed_w = storage.remove_by_code("w0002")
        self.assertEqual(sec, "watched")
        self.assertEqual(removed_w["name"], "Watched B")
        self.assertEqual(
            [item["code"] for item in storage.load_data()["watched"]],
            ["W0001", "W0002"],
        )

        # Remove Character entry by numeric code (reindexes 0001, 0002)
        sec, removed_c = storage.remove_by_code("0002")
        self.assertEqual(sec, "characters")
        self.assertEqual(removed_c["name"], "Levi")
        self.assertEqual(
            [(c["code"], c["name"]) for c in storage.load_data()["characters"]],
            [("0001", "Gojo"), ("0002", "Naruto")],
        )

        # Invalid code rejected
        with self.assertRaises(storage.MyAnimeError) as ctx:
            storage.remove_by_code("X0001")
        self.assertEqual(str(ctx.exception), "Please choose a valid code..!")


class MyAnimeCLITests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self._home_patch = mock.patch("myanime.storage.Path.home", return_value=Path(self._tmp.name))
        self._home_patch.start()
        self._color_patch = mock.patch.multiple(
            cli, RESET="", BOLD="", DIM="", CYAN="", GOLD="", GREEN="", RED="", YELLOW=""
        )
        self._color_patch.start()

    def tearDown(self) -> None:
        self._color_patch.stop()
        self._home_patch.stop()
        self._tmp.cleanup()

    def _run_cli(self, *argv: str) -> tuple[int, str, str]:
        out = io.StringIO()
        err = io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_cli_add_list_ex_and_help(self) -> None:
        rc, out, _ = self._run_cli("--help")
        self.assertEqual(rc, 0)
        self.assertIn("myanime --add", out)

        rc, out, _ = self._run_cli("-H")
        self.assertEqual(rc, 0)
        self.assertIn("Never Forget Your Favorite Anime..!", out)

        rc, out, _ = self._run_cli("--add", "Jujutsu Kaisen 0", "-M")
        self.assertEqual(rc, 0)
        self.assertIn("F0001. Jujutsu Kaisen 0 [Movie]", out)

        # Unquoted multi-word title
        rc, out, _ = self._run_cli("--add", "Jujutsu", "Kaisen", "-W", "3")
        self.assertEqual(rc, 0)
        self.assertIn("F0002. Jujutsu Kaisen [Web Series] [S01-S03]", out)

        rc, out, _ = self._run_cli("--add", "-ex", "F0002", "4")
        self.assertEqual(rc, 0)
        self.assertIn("F0002. Jujutsu Kaisen [Web Series] [S01-S04]", out)

        rc, out, _ = self._run_cli("-l")
        self.assertEqual(rc, 0)
        self.assertIn("F0001. Jujutsu Kaisen 0 [Movie]", out)
        self.assertIn("F0002. Jujutsu Kaisen [Web Series] [S01-S04]", out)

        rc, out, _ = self._run_cli("--watching")
        self.assertEqual(rc, 0)
        self.assertIn("empty", out)

        rc, out, _ = self._run_cli("--watched")
        self.assertEqual(rc, 0)
        self.assertIn("empty", out)

    def test_cli_errors(self) -> None:
        rc, _, err = self._run_cli("--add", "Bad Anime", "-W")
        self.assertEqual(rc, 1)
        self.assertIn("total season count", err)

        rc, _, err = self._run_cli("--unknown")
        self.assertEqual(rc, 1)
        self.assertIn("Unknown argument", err)

    def test_banner_color_adapts_bw(self) -> None:
        with mock.patch.object(cli, "COLOR", False):
            self.assertEqual(cli._detect_banner_color(), "")

        with mock.patch.object(cli, "COLOR", True):
            with mock.patch.dict("os.environ", {"COLORFGBG": "0;15"}, clear=True):
                self.assertEqual(cli._detect_banner_color(), "\033[38;5;16m")
            with mock.patch.dict("os.environ", {"COLORFGBG": "15;0"}, clear=True):
                self.assertEqual(cli._detect_banner_color(), "\033[97m")
            with mock.patch.dict("os.environ", {}, clear=True):
                self.assertEqual(cli._detect_banner_color(), "\033[39m")
            with mock.patch.dict("os.environ", {"MYANIME_THEME": "light"}, clear=True):
                self.assertEqual(cli._detect_banner_color(), "\033[38;5;16m")
            with mock.patch.dict("os.environ", {"MYANIME_THEME": "dark"}, clear=True):
                self.assertEqual(cli._detect_banner_color(), "\033[97m")

    def test_interactive_flow_end_to_end(self) -> None:
        inputs = iter([
            "3", "Sonic 3", "M", "",                      # 3: Add movie to Future
            "3", "Classroom Of The Elite", "W", "3", "",  # 3: Add series to Future
            "1", "F0002", "",                             # 1: Start watching COTE
            "5", "1", "",                                 # 5 -> 1: View watching list
            "5", "2", "0", "Kiyotaka, Suzune", "",        # 5 -> 2: Finish watching + chars
            "4", "W0001", "4", "",                        # 4: Add S04 from watched
            "7", "Your Name", "M", "",                    # 7: Add anime directly to Watched
            "2", "",                                      # 2: Show future list
            "6", "",                                      # 6: Show watched list
            "8", "",                                      # 8: Show favorite chars
            "q",                                          # Exit
        ])
        out = io.StringIO()
        with mock.patch("builtins.input", side_effect=lambda _="": next(inputs)), redirect_stdout(out):
            rc = cli.run_interactive()
        self.assertEqual(rc, 0)
        text = out.getvalue()
        self.assertIn("Never Forget Your Favorite Anime..!", text)
        self.assertIn("Got it..! Classroom Of The Elite [S01-S03] added to Watching List.", text)
        self.assertIn("W0001. Classroom Of The Elite [Web Series] [S01-S03]", text)
        self.assertIn("W0002. Your Name [Movie]", text)
        self.assertIn("F0002. Classroom Of The Elite [Web Series] [S04]", text)
        self.assertIn("0001. Kiyotaka From Classroom Of The Elite", text)
        self.assertIn("0002. Suzune From Classroom Of The Elite", text)

        saved = json.loads((Path(self._tmp.name) / "myanime_data.json").read_text(encoding="utf-8"))
        self.assertEqual(len(saved["characters"]), 2)
        self.assertEqual(len(saved["watched"]), 2)
        self.assertEqual(len(saved["future"]), 2)

    def test_more_menu_export_import_temp_view_delete(self) -> None:
        # Prepare an external backup JSON file
        external = Path(self._tmp.name) / "backup.json"
        external.write_text(
            json.dumps({
                "version": 1,
                "future": [{"code": "F0001", "name": "Demon Slayer", "type": "Web Series", "seasons": [1, 2]}],
                "watching": [{"name": "Frieren", "type": "Web Series", "seasons": [1]}],
                "watched": [{"code": "W0001", "name": "Spirited Away", "type": "Movie", "seasons": []}],
                "characters": [{"code": "0001", "name": "Tanjiro", "anime": "Demon Slayer"}],
            }),
            encoding="utf-8",
        )
        # Seed original data
        storage.add_future_anime("Original Anime", "M")
        storage.add_future_anime("Second Anime", "M")

        inputs = iter([
            "9", "1", "F0002", "",                               # Remove F0002 from Future
            "9", "2", "",                                        # Export
            "9", "4", str(external), "1", "2", "3", "4", "5", "",  # Temp view mode + chars + exit
            "9", "3", str(external), "n", "",                    # Import -> decline replace
            "9", "3", str(external), "y", "",                    # Import -> confirm replace
            "9", "5", "n", "",                                   # Delete -> cancel on 1st prompt
            "9", "5", "y", "n", "",                              # Delete -> cancel on 2nd prompt
            "9", "5", "y", "yes", "",                            # Delete -> confirm both
            "q",
        ])
        prompts: list[str] = []

        def fake_input(prompt: str = "") -> str:
            prompts.append(prompt)
            return next(inputs)

        out = io.StringIO()
        with mock.patch("myanime.storage.is_termux", return_value=False), mock.patch(
            "builtins.input", side_effect=fake_input
        ), redirect_stdout(out):
            rc = cli.run_interactive()
        self.assertEqual(rc, 0)
        text = out.getvalue()
        joined_prompts = "\n".join(prompts)
        self.assertIn("8. Favorite Characters List", text)
        self.assertIn("Removed from Future Anime List:", text)
        self.assertIn("F0002. Second Anime [Movie]", text)
        self.assertIn("Data exported successfully!", text)
        self.assertIn("Temporary Data Imported. Exit to get Original Data..!", text)
        self.assertIn("F0001. Demon Slayer [Web Series] [S01-S02]", text)
        self.assertIn("0. Frieren [Web Series] [S01]", text)
        self.assertIn("W0001. Spirited Away [Movie]", text)
        self.assertIn("0001. Tanjiro From Demon Slayer", text)
        self.assertIn("Code:", joined_prompts)
        self.assertIn("Existing Data Found! Do you Wanna Replace?(Y/N):", joined_prompts)
        self.assertIn("Are You Sure..!?(Y/N):", joined_prompts)
        self.assertIn("Are You Seriously Sure..!?(yes/n):", joined_prompts)
        self.assertIn("All MyAnime data has been deleted.", text)

        # Temp file removed and main data file deleted
        self.assertFalse((Path(self._tmp.name) / "tmp_data_myanime.json").exists())
        self.assertFalse((Path(self._tmp.name) / "myanime_data.json").exists())
        self.assertTrue((Path(self._tmp.name) / "Downloads" / "MyAnime_Data_Export.json").exists())


if __name__ == "__main__":
    unittest.main()
