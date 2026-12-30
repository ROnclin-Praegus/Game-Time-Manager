"""Run with: python -m unittest (from the Source folder). Uses temporary databases only."""
import os
import sqlite3
import tempfile
import unittest

import stats
from database import Database
from tracker import Tracker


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

    def test_starting_a_new_session_saves_the_open_one(self):
        tracker = Tracker(self.db)
        tracker.start("A", "x")
        tracker.stop()
        tracker.resume()
        self.assertTrue(tracker.running)
        tracker.start("B")
        self.assertEqual([row[1:3] for row in self.db.history()], [("A", "x")])
        tracker.reset()
        self.assertFalse(tracker.save())
        self.assertEqual(len(self.db.history()), 1)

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
