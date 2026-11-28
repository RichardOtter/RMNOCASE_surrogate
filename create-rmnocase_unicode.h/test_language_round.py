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
    def test_remaining_cases_cover_every_selected_character(self):
        chars = language_round.remaining_characters()
        self.assertEqual(len(chars), 52914)
        cases = language_round.make_cases({"REMAINING": chars}, include_examples=False)
        represented = {char for _, _, a, b in cases for char in a + b}
        self.assertTrue(set(chars) <= represented)
        self.assertIn("\0", chars)
        self.assertNotIn("\ue000", chars)
        self.assertNotIn("a", chars)
        self.assertTrue(all(group == "REMAINING" for group, _, _, _ in cases))

    def test_remaining_probe_preserves_mismatches_and_tests_context(self):
        pairs = [
            ["REMAINING", "unmarked", "\u1acf", "", 0],
            ["REMAINING", "adjacent", "a", "b", -1],
        ]
        with tempfile.TemporaryDirectory(dir=language_round.FOLDER) as directory:
            fixture = Path(directory) / "observations.json"
            fixture.write_text(json.dumps({"pairs": pairs}), encoding="utf-8")
            with patch.object(language_round, "REMAINING_OBSERVATIONS", fixture):
                cases = language_round.remaining_probe_cases()
        self.assertIn(["REMAINING_PROBE", "original", "\u1acf", ""], cases)
        self.assertIn(["REMAINING_PROBE", "base", "a\u1acf", "a"], cases)
        self.assertIn(["REMAINING_PROBE", "mark_reorder", "a\u1acf\u1715",
                       "a\u1715\u1acf"], cases)
        self.assertNotIn(["REMAINING_PROBE", "original", "a", "b"], cases)

    def test_seeded_replay_preserves_all_recorded_inputs(self):
        with language_round.SEEDED_INPUTS.open(encoding="utf-8") as file:
            pairs = json.load(file)["pairs"]
        cases = language_round.seeded_replay_cases()
        self.assertEqual(len(cases), 1024)
        self.assertEqual([(a, b) for _, _, a, b in cases],
                         [(a, b) for a, b, _ in pairs])

    def test_extended_cases_cover_supplementary_cjk_and_script_marks(self):
        cases = language_round.extended_cases()
        ideographs = {
            char
            for group, _, a, b in cases if group == "CJK_SUPPLEMENTARY"
            for char in (a, b)
        }
        self.assertEqual(len(ideographs), 74400)
        self.assertIn(["HEBREW", "unmarked", "\u05b0", ""], cases)
        self.assertIn(["ARABIC", "unmarked", "\u064e", ""], cases)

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
