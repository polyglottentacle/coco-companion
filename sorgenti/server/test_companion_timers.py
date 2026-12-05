"""Exercise the APK's literal SQLite statements, including rollback and reopen."""
import re
import sqlite3
import tempfile
import unittest
from pathlib import Path

SOURCE = next((Path(__file__).resolve().parents[1] / "app").rglob("CompanionJobs.java")).read_text()
SCHEMA = re.findall(r'db.execSQL\("(CREATE TABLE [^"]+)"', SOURCE)
TICK = re.findall(r'db.execSQL\("([^"]+)"', SOURCE.split("void tick")[1].split("static boolean schedule")[0])


class TimerTest(unittest.TestCase):
    def test_crash_reopen_and_coalesce(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "app.db"
            db = sqlite3.connect(path)
            with db:
                for sql in SCHEMA:
                    db.execute(sql)
                db.executemany("INSERT INTO timers(label,due,period) VALUES(?,?,?)",
                               [("one", 10, 0), ("monthly", 15, 30), ("later", 200, 0)])
            for sql in TICK[:-1]:
                db.execute(sql, [95] * sql.count("?"))
            db.close()  # interrupted transaction
            db = sqlite3.connect(path)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM timers").fetchone(), (3,))
            for _ in range(2):
                with db:
                    for sql in TICK:
                        db.execute(sql, [95] * sql.count("?"))
            self.assertEqual(db.execute("SELECT label,due FROM timers ORDER BY due").fetchall(),
                             [("monthly",105), ("later",200)])
            self.assertEqual(db.execute("SELECT label FROM outbox ORDER BY id").fetchall(),
                             [("one",), ("monthly",)])
            db.close()
