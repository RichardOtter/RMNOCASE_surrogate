import json
import shutil
import sqlite3
import sys
import tempfile
import unittest
import unicodedata
from contextlib import closing
from functools import cmp_to_key
from pathlib import Path

import insert_test_data


FOLDER = Path(__file__).resolve().parent
ROOT = FOLDER.parent
EXPERIMENTS = FOLDER / "experiments"
if sys.platform == "win32":
    EXTENSION = ROOT / "out" / "windows" / "x64" / "Release" / "RMNOCASE_surrogate.dll"
elif sys.platform == "linux":
    EXTENSION = ROOT / "out" / "linux" / "RMNOCASE_surrogate.so"
elif sys.platform == "darwin":
    EXTENSION = ROOT / "out" / "macos" / "rmnocase.dylib"
else:
    raise RuntimeError(f"Unsupported test platform: {sys.platform}")


class RMNOCASEExtensionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = sqlite3.connect(":memory:")
        cls.db.enable_load_extension(True)
        try:
            cls.db.load_extension(str(EXTENSION))
        finally:
            cls.db.enable_load_extension(False)

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def compare(self, a, b):
        return self.db.execute(
            "SELECT (? COLLATE RMNOCASE > ?) - (? COLLATE RMNOCASE < ?)",
            (a, b, a, b),
        ).fetchone()[0]

    def test_recorded_rootsmagic_comparisons(self):
        with (EXPERIMENTS / "rmnocase-seeded-original-observations.json").open(encoding="utf-8") as file:
            pairs = json.load(file)["pairs"]
        self.assertEqual(len(pairs), 1024)
        for a, b, expected in pairs:
            with self.subTest(a=a, b=b):
                self.assertEqual(self.compare(a, b), expected)
                self.assertEqual(self.compare(b, a), -expected)

    def test_recorded_language_comparisons(self):
        with (EXPERIMENTS / "rmnocase-language-observations.json").open(encoding="utf-8") as file:
            pairs = json.load(file)["pairs"]
        self.assertEqual(len(pairs), 34776)
        for index, (group, kind, a, b, expected) in enumerate(pairs):
            prefix = f"case{index:06d}/"
            with self.subTest(group=group, kind=kind, a=a, b=b):
                self.assertEqual(self.compare(prefix + a, prefix + b), expected)
                self.assertEqual(self.compare(prefix + b, prefix + a), -expected)

    def test_recorded_extended_and_arabic_probe_comparisons(self):
        for filename, count in (
            ("rmnocase-extended-observations.json", 79148),
            ("rmnocase-arabic-probe-observations.json", 100),
            ("rmnocase-seeded-observations.json", 1024),
            ("rmnocase-remaining-observations.json", 67227),
            ("rmnocase-remaining-probe-observations.json", 1642),
        ):
            with (EXPERIMENTS / filename).open(encoding="utf-8") as file:
                pairs = json.load(file)["pairs"]
            self.assertEqual(len(pairs), count)
            for index, (group, kind, a, b, expected) in enumerate(pairs):
                prefix = f"case{index:06d}/"
                with self.subTest(group=group, kind=kind, a=a, b=b):
                    self.assertEqual(self.compare(prefix + a, prefix + b), expected)
                    self.assertEqual(self.compare(prefix + b, prefix + a), -expected)

    @unittest.skipUnless(unicodedata.unidata_version == "17.0.0",
                         "Python comparator requires Unicode 17.0.0")
    def test_normalization_and_utf8_boundaries(self):
        strings = [
            "", "a", "A", "café", "CAFE", "e\u0301", "é",
            "x\u302e\u1715", "x\u1715\u302e",
            "x\u302e\u034f\u1715", "x\u1715\u034f\u302e",
            "x\u0301\u1715\u302e", "x\u302e\u0301\u1715",
            "x\u302e\u0897\u1715", "x\u1715\u0897\u302e",
            "x\u302e\U00010efa\u1715", "x\u1715\U00010efa\u302e",
            "x\u302e\U00010efb\u1715", "x\u1715\U00010efb\u302e",
            "x\u302e\U00010efc\u1715", "x\u1715\U00010efc\u302e",
            "\u1100\u1161", "가", "😀", "\ue000", "\U0010ffff",
            "a\0b", "a\0c", "a\0", "a",
        ]
        for a in strings:
            for b in strings:
                with self.subTest(a=a, b=b):
                    self.assertEqual(self.compare(a, b), insert_test_data.rmnocase(a, b))

    def test_sqlite_index_with_unicode(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.enable_load_extension(True)
            try:
                db.load_extension(str(EXTENSION))
            finally:
                db.enable_load_extension(False)
            db.execute("CREATE TABLE names (name TEXT COLLATE RMNOCASE)")
            db.execute("CREATE INDEX names_order ON names(name)")
            values = ("é", "F", "a", "A", "b", "e", "\0", "😀")
            db.executemany("INSERT INTO names VALUES (?)", [(value,) for value in values])
            actual = db.execute(
                "SELECT name FROM names INDEXED BY names_order ORDER BY name"
            ).fetchall()
            self.assertEqual(
                [row[0] for row in actual], ["\0", "a", "A", "b", "é", "e", "F", "😀"]
            )
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchall(), [("ok",)])

    @unittest.skipUnless(unicodedata.unidata_version == "17.0.0",
                         "Python comparator requires Unicode 17.0.0")
    def test_sqlite_index_uses_extension_order(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.enable_load_extension(True)
            try:
                db.load_extension(str(EXTENSION))
            finally:
                db.enable_load_extension(False)
            db.execute("CREATE TABLE places (id INTEGER PRIMARY KEY, name TEXT COLLATE RMNOCASE)")
            db.execute("CREATE INDEX place_name ON places(name)")
            db.executemany("INSERT INTO places(name) VALUES (?)", [(x,) for x in insert_test_data.TEST_DATA])
            actual = db.execute("SELECT name FROM places INDEXED BY place_name ORDER BY name").fetchall()
            expected = sorted(insert_test_data.TEST_DATA, key=cmp_to_key(insert_test_data.rmnocase))
            self.assertEqual([row[0] for row in actual], expected)
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchall(), [("ok",)])

    def test_invalid_utf8_has_deterministic_index_order(self):
        self.db.execute("CREATE TABLE invalid_test (name TEXT COLLATE RMNOCASE)")
        self.db.execute("CREATE INDEX invalid_test_name ON invalid_test(name)")
        self.db.execute("INSERT INTO invalid_test VALUES ('b'), ('a')")
        for encoded in ("FF", "61FF", "61FE", "C0AF", "EDA080", "F4908080", "C3"):
            self.db.execute(f"INSERT INTO invalid_test VALUES (CAST(X'{encoded}' AS TEXT))")
        actual = self.db.execute(
            "SELECT hex(name) FROM invalid_test INDEXED BY invalid_test_name ORDER BY name"
        ).fetchall()
        self.assertEqual(
            actual,
            [(value,) for value in ("61", "61FE", "61FF", "62", "C0AF", "C3",
                                    "EDA080", "F4908080", "FF")],
        )
        self.assertEqual(self.db.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
        self.assertEqual(self.compare("a", "b"), -1)

    def test_extension_can_be_loaded_under_another_filename(self):
        with tempfile.TemporaryDirectory(dir=FOLDER) as directory:
            copy = Path(directory) / ("renamed" + EXTENSION.suffix)
            shutil.copyfile(EXTENSION, copy)
            with closing(sqlite3.connect(":memory:")) as db:
                try:
                    db.enable_load_extension(True)
                    db.load_extension(str(copy))
                finally:
                    db.enable_load_extension(False)
                self.assertEqual(
                    db.execute("SELECT 'café' = 'CAFE' COLLATE RMNOCASE").fetchone()[0],
                    1,
                )


if __name__ == "__main__":
    unittest.main()
