import contextlib
import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import language_round


class LanguageRoundTests(unittest.TestCase):
    def test_all_at_once_replays_the_saved_plan_without_duplicate_pairs(self):
        with language_round.PLAN.open(encoding="utf-8") as file:
            plan = json.load(file)
        cases = language_round.all_at_once_cases()
        self.assertEqual(len(cases), 183596)
        self.assertEqual(cases, plan["cases"])
        self.assertEqual(len({(a, b) for _, _, a, b in cases}), len(cases))

    def test_prepare_reuses_saved_plan_without_overwriting_it(self):
        cases = [["LATIN", "example", "Müller", "muller"]]
        with tempfile.TemporaryDirectory(dir=language_round.FOLDER) as directory:
            folder = Path(directory)
            source = folder / "source.rmtree"
            plan = folder / "plan.json"
            with contextlib.closing(sqlite3.connect(source)) as conn:
                conn.create_collation("RMNOCASE", language_round.rmnocase)
                conn.execute(
                    "CREATE TABLE PlaceTable (PlaceID INTEGER PRIMARY KEY, "
                    "PlaceType INTEGER, Name TEXT COLLATE RMNOCASE, Abbrev TEXT, "
                    "Normalized TEXT, Latitude INTEGER, Longitude INTEGER, "
                    "LatLongExact INTEGER, MasterID INTEGER, Note TEXT, "
                    "Reverse TEXT COLLATE RMNOCASE, fsID INTEGER, anID INTEGER, "
                    "UTCModDate FLOAT)"
                )
                conn.execute("CREATE INDEX idxPlaceName ON PlaceTable(Name)")
            with contextlib.redirect_stdout(io.StringIO()):
                language_round.prepare(
                    cases, source=source, database=folder / "first.rmtree",
                    plan_path=plan, observations_path=folder / "first.json",
                )
                saved_plan = plan.read_bytes()
                language_round.prepare(
                    cases, source=source, database=folder / "second.rmtree",
                    plan_path=plan, observations_path=folder / "second.json",
                )
                self.assertEqual(plan.read_bytes(), saved_plan)

    def test_round_requires_rebuild_and_preserves_source(self):
        cases = [
            ["LATIN", "example", "Müller", "muller"],
            ["LATIN", "example", "a", "b"],
            ["JAPANESE", "example", "カ", "か"],
            ["CONTROL", "example", "x\0y", "x\0z"],
        ]
        with tempfile.TemporaryDirectory(dir=language_round.FOLDER) as directory:
            folder = Path(directory)
            source = folder / "source.rmtree"
            database = folder / "work.rmtree"
            plan = folder / "plan.json"
            observations = folder / "observations.json"
            with contextlib.closing(sqlite3.connect(source)) as conn:
                conn.create_collation("RMNOCASE", language_round.rmnocase)
                conn.execute(
                    "CREATE TABLE PlaceTable (PlaceID INTEGER PRIMARY KEY, "
                    "PlaceType INTEGER, Name TEXT COLLATE RMNOCASE, Abbrev TEXT, "
                    "Normalized TEXT, Latitude INTEGER, Longitude INTEGER, "
                    "LatLongExact INTEGER, MasterID INTEGER, Note TEXT, "
                    "Reverse TEXT COLLATE RMNOCASE, fsID INTEGER, anID INTEGER, "
                    "UTCModDate FLOAT)"
                )
                conn.execute("CREATE INDEX idxPlaceName ON PlaceTable(Name)")
                conn.commit()
            original = source.read_bytes()
            paths = {"database": database, "plan_path": plan, "observations_path": observations}
            with (
                patch.multiple(language_round, SOURCE=source, DATABASE=database,
                               PLAN=plan, OBSERVATIONS=observations),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                language_round.prepare(cases)
                with self.assertRaisesRegex(RuntimeError, "rebuild indexes"):
                    language_round.analyze()
                with contextlib.closing(sqlite3.connect(database)) as conn:
                    conn.create_collation("RMNOCASE", language_round.rmnocase)
                    conn.execute("REINDEX RMNOCASE")
                    conn.commit()
                    conn.execute("UPDATE PlaceTable SET Name = ? WHERE PlaceID = ?",
                                 ("changed", 1))
                    conn.commit()
                    with self.assertRaisesRegex(RuntimeError, "no longer matches the plan"):
                        language_round.analyze()
                    self.assertFalse(observations.exists())
                    conn.execute("UPDATE PlaceTable SET Name = ? WHERE PlaceID = ?",
                                 ("case000000/Müller", 1))
                    conn.commit()
                language_round.analyze()
                with observations.open(encoding="utf-8") as file:
                    pairs = json.load(file)["pairs"]
                self.assertEqual([pair[-1] for pair in pairs], [0, -1, 1, -1])
                with self.assertRaises(FileExistsError):
                    language_round.prepare(cases, source=source, **paths)
            self.assertEqual(source.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
