"""Run with: python -m unittest (from the Source folder). Uses temporary databases only."""
import json
import os
import sqlite3
import tempfile
import unittest
from unittest import mock

import hltb
import stats
import steam
from database import Database
from tracker import Timers
from tray import windows_keys


class CoreTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.db = Database(os.path.join(self.folder, "test.db"))
        self.addCleanup(lambda: self.db.close())

    def test_clock_round_trip(self):
        self.assertEqual(stats.format_clock(3661.29), "01:01:01.29")
        self.assertEqual(stats.parse_seconds("01:01:01.29"), 3661.29)
        self.assertEqual(stats.format_clock(360000), "100:00:00.00")
        for bad in ("", None, "1:2", "abc", "--:--:--"):
            self.assertIsNone(stats.parse_seconds(bad))

    def test_story_and_dlc_timers(self):
        timers = Timers(self.db)
        timers.start("G", "story", steam_appid=7)
        story = timers.current
        story._since -= 60
        timers.start("G", "dlc")
        dlc = timers.current
        self.assertEqual((story.running, dlc.running, dlc.steam_appid), (False, True, 7))
        dlc._since -= 5
        timers.resume(story)
        self.assertEqual(timers.running, [story])

        timers.set_one_at_a_time(False)
        timers.resume(dlc)
        self.assertEqual(timers.running, [story, dlc])
        timers.set_one_at_a_time(True)
        self.assertEqual(timers.running, [dlc])

        timers.save([dlc])
        self.assertIs(timers.current, story)
        self.assertEqual(timers.save(timers.items), 1)
        self.assertIsNone(timers.current)
        rows = [(row[2], int(stats.parse_seconds(row[5]))) for row in self.db.history()]
        self.assertEqual(rows, [("story", 60), ("dlc", 5)])

    def test_starting_from_steam_or_a_command(self):
        timers = Timers(self.db)
        timers.start_game("G", "story")
        timers.start_game("G", "dlc")
        self.assertEqual(len(timers.items), 2)  # another part of the same game
        timers.start_game("G", "dlc")
        self.assertEqual((len(timers.items), len(self.db.history())), (2, 1))
        timers.start_game("Other")
        self.assertEqual((len(timers.items), len(self.db.history())), (1, 3))
        timers.discard(timers.current)
        self.assertEqual(timers.save(timers.items), 0)

    def test_crash_recovery(self):
        timers = Timers(self.db)
        timers.start("G", "story", steam_appid=7)
        timers.current._since -= 60
        timers.start("G", "dlc")
        timers.store()  # and then the app dies

        recovered = Timers(self.db)
        self.assertEqual(recovered.recover(), 2)
        story, dlc = recovered.items
        self.assertEqual((story.tags, story.steam_appid, int(story.elapsed)), ("story", 7, 60))
        self.assertEqual((recovered.running, recovered.current, bool(dlc.ended)), ([], dlc, True))
        recovered.switch()
        self.assertEqual(recovered.running, [story])
        recovered.save(recovered.items)
        self.assertEqual(Timers(self.db).recover(), 0)

        recovered.start("G")
        recovered.clear()
        self.assertEqual(self.db.open_timers(), [])

    def test_backlog(self):
        self.db.add_entry("Played", "", "02/01/2026 10:00:00", "", "01:00:00.00")
        self.db.set_status("Planned", "Backlog")
        self.assertEqual(self.db.all_games(), ["Planned", "Played"])
        self.db.set_hours("Planned", 10, None, 20.5)
        timers = Timers(self.db)
        timers.start("Planned")
        self.assertEqual(self.db.game_info("Planned"), ("Playing", 10, None, 20.5))
        self.db.set_status("Planned", "")
        self.assertEqual(self.db.all_games(), ["Played"])

    def test_hours(self):
        for text, hours in (("12½", 12.5), ("12,5 h", 12.5), ("60 Hours", 60), ("½", 0.5), (" ", None)):
            self.assertEqual(stats.parse_hours(text), hours)
        for bad in ("-1", "abc", "1.2.3", "nan"):
            with self.assertRaises(ValueError):
                stats.parse_hours(bad)

    def test_hotkeys(self):
        self.assertEqual(windows_keys("Ctrl+Shift+F9"), (6, 0x78))
        self.assertEqual(windows_keys("Alt+S"), (1, 0x53))
        for bad in ("S", "Shift+S", "", "Ctrl+Left"):  # plain letters would stop working in every program
            self.assertIsNone(windows_keys(bad))

    def test_swap_dlcs(self):
        for name in ("one", "two", "three"):
            self.db.add_dlc("G", name)
        self.db.swap_dlcs("G", "three", "two")
        self.assertEqual(self.db.dlcs("G"), ["one", "three", "two"])
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.rename_dlc("G", "one", "two")

    def test_report_and_missing_tags(self):
        self.db.add_entry("G", "Base game - any%", "02/01/2026 10:00:00", "", "01:00:00.00")
        self.db.add_entry("G", "DLC 2 - 100%", "03/01/2026 10:00:00", "", "02:00:00.00")
        self.db.add_entry("G", None, "04/01/2026 10:00:00", "", "05:00:00.00")
        report = stats.build_report("G", self.db.history(), ["First"])
        self.assertIn("DLC 1 (First):", report)
        self.assertIn("DLC 2 (DLC 2 - name missing):", report)
        self.assertTrue(report.endswith("Total time:\nany%: 01:00:00.00\n100%: 02:00:00.00\n"))

    def test_hours_from_hltb(self):
        self.assertEqual(hltb.game_id("https://howlongtobeat.com/game/62941?x=1"), "62941")
        self.assertIsNone(hltb.game_id("https://howlongtobeat.com/?q=Hades"))
        game = {"game_name": "Hades", "comp_main": 85040, "comp_plus": 0, "comp_100": 342913}
        data = json.dumps({"props": {"pageProps": {"game": {"data": {"game": [game]}}}}})
        page = f'<script id="__NEXT_DATA__" type="application/json">{data}</script>'
        self.assertEqual(hltb.parse_page(page), ("Hades", [23.5, None, 95]))
        with mock.patch("urllib.request.urlopen") as opened:
            for body in (b"<html>new site</html>", page.replace("comp_main", "x").encode()):
                opened.return_value.__enter__.return_value.read.return_value = body
                self.assertIn("has changed", hltb.fetch("1"))

    def test_dlcs_from_steam(self):
        self.db.save_steam_name(7, "ELDEN RING")
        self.assertEqual(self.db.steam_appid("Elden Ring"), 7)
        self.assertIsNone(self.db.steam_appid("Other"))
        dlc = [{"name": "Later", "release_date": {"steam": None}}, {"name": "Second", "release_date": {"steam": "20"}},
               {"name": "First ", "release_date": {"steam": "10"}}, {"name": "Second", "release_date": {"steam": "30"}}]
        for answer, expected in (({"status": 1, "dlc": dlc}, ["First", "Second", "Later"]), ({"status": 1}, []),
                                 ({"status": 2}, None), ([], None)):
            with mock.patch("steam._store", return_value=answer):
                self.assertEqual(steam.store_dlcs(7), expected)

    def test_backup_rotation_and_restore(self):
        backups = os.path.join(self.folder, "backups")
        os.mkdir(backups)
        self.db.set_setting("backup_path", backups)
        self.db.set_setting("backup_interval", "daily")
        self.db.set_setting("max_backups", "2")
        for day in ("01", "02", "03"):
            open(os.path.join(backups, f"GameTime_Backup_202001{day}_000000.db"), "w").close()
        self.db.add_entry("G", "", "02/01/2026 10:00:00", "", "01:00:00.00")
        self.assertTrue(self.db.backup_due())
        self.db.backup()
        self.assertFalse(self.db.backup_due())
        names = sorted(os.listdir(backups))
        self.assertEqual(len(names), 2)
        self.assertIn("GameTime_Backup_20200103_000000.db", names)

        self.db.delete_entry(self.db.history()[0][0])
        self.db.restore(os.path.join(backups, names[-1]))
        self.assertEqual(len(self.db.history()), 1)

        not_a_backup = os.path.join(self.folder, "other.db")
        with open(not_a_backup, "w") as file:
            file.write("not a database at all, but long enough to be read as one" * 10)
        with self.assertRaises(ValueError):
            self.db.restore(not_a_backup)
        self.assertEqual(len(self.db.history()), 1)


if __name__ == "__main__":
    unittest.main()
