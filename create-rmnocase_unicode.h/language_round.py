"""Prepare and read a disposable RootsMagic collation experiment."""

import argparse
import json
import random
import shutil
import sqlite3
import unicodedata
from collections import Counter
from contextlib import closing
from pathlib import Path

from insert_test_data import rmnocase, rmnocase_key
from query_sorted_data import INDEX_QUERY


FOLDER = Path(__file__).resolve().parent
SOURCE = FOLDER / "RM_12.0.0-win64 New-empty.rmtree"
EXPERIMENTS = FOLDER / "experiments"
DATABASE = EXPERIMENTS / "rmnocase-language-tests.rmtree"
PLAN = EXPERIMENTS / "rmnocase-language-plan.json"
OBSERVATIONS = EXPERIMENTS / "rmnocase-language-observations.json"
CONTROL = ("zzrmnocase-control/a", "zzrmnocase-control/b")
UNICODE_VERSION = "17.0.0"
EXTENDED_DATABASE = EXPERIMENTS / "rmnocase-extended-tests.rmtree"
EXTENDED_PLAN = EXPERIMENTS / "rmnocase-extended-plan.json"
EXTENDED_OBSERVATIONS = EXPERIMENTS / "rmnocase-extended-observations.json"
ARABIC_PROBE_DATABASE = EXPERIMENTS / "rmnocase-arabic-probe.rmtree"
ARABIC_PROBE_PLAN = EXPERIMENTS / "rmnocase-arabic-probe-plan.json"
ARABIC_PROBE_OBSERVATIONS = EXPERIMENTS / "rmnocase-arabic-probe-observations.json"
SEEDED_INPUTS = EXPERIMENTS / "rmnocase-seeded-original-observations.json"
SEEDED_DATABASE = EXPERIMENTS / "rmnocase-seeded-tests.rmtree"
SEEDED_PLAN = EXPERIMENTS / "rmnocase-seeded-plan.json"
SEEDED_OBSERVATIONS = EXPERIMENTS / "rmnocase-seeded-observations.json"
REMAINING_DATABASE = EXPERIMENTS / "rmnocase-remaining-tests.rmtree"
REMAINING_PLAN = EXPERIMENTS / "rmnocase-remaining-plan.json"
REMAINING_OBSERVATIONS = EXPERIMENTS / "rmnocase-remaining-observations.json"
REMAINING_PROBE_DATABASE = EXPERIMENTS / "rmnocase-remaining-probe-tests.rmtree"
REMAINING_PROBE_PLAN = EXPERIMENTS / "rmnocase-remaining-probe-plan.json"
REMAINING_PROBE_OBSERVATIONS = EXPERIMENTS / "rmnocase-remaining-probe-observations.json"
PREVIOUS_OBSERVATIONS = (
    (SEEDED_INPUTS, 0),
    (OBSERVATIONS, 2),
    (EXTENDED_OBSERVATIONS, 2),
    (ARABIC_PROBE_OBSERVATIONS, 2),
    (SEEDED_OBSERVATIONS, 2),
)


def character_groups():
    if unicodedata.unidata_version != UNICODE_VERSION:
        raise RuntimeError(f"Python must use Unicode {UNICODE_VERSION}")
    groups = {name: [] for name in ("LATIN", "CYRILLIC", "GREEK", "JAPANESE")}
    for codepoint in range(0x110000):
        char = chr(codepoint)
        if not unicodedata.category(char).startswith("L"):
            continue
        name = unicodedata.name(char, "")
        for script in ("LATIN", "CYRILLIC", "GREEK"):
            if name.startswith(script + " "):
                groups[script].append(char)
                break
        if (
            0x3040 <= codepoint <= 0x30FF
            or 0x31F0 <= codepoint <= 0x31FF
            or 0x3400 <= codepoint <= 0x9FFF
            or 0xF900 <= codepoint <= 0xFAFF
            or 0xFF66 <= codepoint <= 0xFF9D
            or 0x2F800 <= codepoint <= 0x2FA1F
            or codepoint == 0x20BB7
        ):
            groups["JAPANESE"].append(char)
    return groups


def make_cases(groups, *, include_examples=True):
    cases = []
    seen = set()

    def add(group, kind, a, b):
        if a != b and (a, b) not in seen:
            seen.add((a, b))
            cases.append([group, kind, a, b])

    for group, chars in groups.items():
        for previous, char in zip(chars, chars[1:]):
            add(group, "adjacent", previous, char)
        for char in chars:
            for kind, other in (
                ("casefold", char.casefold()),
                ("uppercase", char.upper()),
                ("decomposed", unicodedata.normalize("NFD", char)),
                ("unmarked", rmnocase_key(char)),
            ):
                add(group, kind, char, other)

    if not include_examples:
        return cases
    for a, b in (
        ("O'Brien", "O’Brien"), ("Smith-Jones", "Smith Jones"),
        ("Łódź", "Lodz"), ("Müller", "Mueller"), ("Москва", "МОСКВА"),
        ("Αθήνα", "ΑΘΗΝΑ"), ("か", "が"), ("は", "ぱ"),
        ("か", "カ"), ("カ", "ｶ"), ("ｶﾞ", "ガ"),
        ("高", "髙"), ("吉", "𠮷"), ("東京", "とうきょう"),
        ("大阪", "おおさか"), ("斉藤", "齋藤"), ("山田", "山﨑"),
    ):
        add("NAMES", "example", a, b)
    return cases


def extended_cases():
    if unicodedata.unidata_version != UNICODE_VERSION:
        raise RuntimeError(f"Python must use Unicode {UNICODE_VERSION}")
    groups = {name: [] for name in ("CJK_SUPPLEMENTARY", "HEBREW", "ARABIC", "ARMENIAN", "GEORGIAN")}
    for codepoint in range(0x110000):
        char = chr(codepoint)
        name = unicodedata.name(char, "")
        category = unicodedata.category(char)
        if codepoint >= 0x20000 and name.startswith("CJK UNIFIED IDEOGRAPH-") and category.startswith("L"):
            groups["CJK_SUPPLEMENTARY"].append(char)
        if category[0] in "LM":
            for group in ("HEBREW", "ARABIC", "ARMENIAN", "GEORGIAN"):
                if name.startswith(group + " "):
                    groups[group].append(char)
                    break

    cases = make_cases(groups)
    seen = {(a, b) for _, _, a, b in cases}

    def add(kind, a, b):
        if a != b and (a, b) not in seen:
            seen.add((a, b))
            cases.append(["EXTENDED", kind, a, b])

    rng = random.Random(20261123)
    for _ in range(2048):
        add("seeded_cjk", rng.choice(groups["CJK_SUPPLEMENTARY"]),
            rng.choice(groups["CJK_SUPPLEMENTARY"]))
    for _ in range(512):
        a = rng.choice(rng.choice(list(groups.values())))
        b = rng.choice(rng.choice(list(groups.values())))
        add("seeded_mixed", a, b)
    for a, b in (
        ("𠮷田", "吉田"), ("𠮷野", "吉野"), ("高橋", "髙橋"),
        ("ירושלים", "יְרוּשָׁלַיִם"), ("محمد", "مُحَمَّد"),
        ("Հայաստան", "ՀԱՅԱՍՏԱՆ"), ("თბილისი", "თბილიში"),
    ):
        add("name", a, b)
    return cases


def arabic_probe_cases():
    marks = ("\u0897", "\U00010efa", "\U00010efb", "\U00010efc")
    cases = []
    seen = set()

    def add(kind, a, b):
        if a != b and (a, b) not in seen:
            seen.add((a, b))
            cases.append(["ARABIC_PROBE", kind, a, b])

    for mark in marks:
        add("standalone", mark, "")
        for base in ("a", "\u0628"):
            add("after_base", base + mark, base)
            for other in ("\u0301", "\u302e", *marks):
                add("reorder", base + mark + other, base + other + mark)
                add("boundary", base + "\u0301" + mark + other, base + mark + other)
    return cases


def seeded_replay_cases():
    with SEEDED_INPUTS.open(encoding="utf-8") as file:
        pairs = json.load(file)["pairs"]
    return [["SEEDED_REPLAY", "recorded_pair", a, b] for a, b, _ in pairs]


def remaining_characters():
    if unicodedata.unidata_version != UNICODE_VERSION:
        raise RuntimeError(f"Python must use Unicode {UNICODE_VERSION}")
    observed = set()
    for path, first_string in PREVIOUS_OBSERVATIONS:
        with path.open(encoding="utf-8") as file:
            pairs = json.load(file)["pairs"]
        for pair in pairs:
            observed.update(pair[first_string])
            observed.update(pair[first_string + 1])
    return [
        char for codepoint in range(0x110000)
        if (char := chr(codepoint)) not in observed
        and unicodedata.category(char) not in ("Cn", "Cs", "Co")
    ]


def remaining_cases():
    chars = remaining_characters()
    return make_cases({"REMAINING": chars}, include_examples=False)


def remaining_probe_cases():
    with REMAINING_OBSERVATIONS.open(encoding="utf-8") as file:
        pairs = json.load(file)["pairs"]
    cases = []
    seen = set()
    marks = set()

    def add(kind, a, b):
        if a != b and (a, b) not in seen:
            seen.add((a, b))
            cases.append(["REMAINING_PROBE", kind, a, b])

    for index, (_, _, a, b, observed) in enumerate(pairs):
        prefix = f"case{index:06d}/"
        if rmnocase(prefix + a, prefix + b) == observed:
            continue
        for kind, left, right in (
            ("original", a, b),
            ("base", "a" + a, "a" + b),
            ("suffix", a + "z", b + "z"),
            ("base_suffix", "a" + a + "z", "a" + b + "z"),
        ):
            add(kind, left, right)
        marks.update(char for char in a + b if unicodedata.category(char).startswith("M"))

    for mark in sorted(marks):
        add("mark_alone", mark, "")
        add("mark_after_base", "a" + mark, "a")
        for other in ("\u0301", "\u1715", "\u302e"):
            add("mark_reorder", "a" + mark + other, "a" + other + mark)
            add("mark_boundary", "a\u0301" + mark + other, "a" + mark + other)
    return cases


def index_rows(conn):
    details = [row[3].upper() for row in conn.execute("EXPLAIN QUERY PLAN " + INDEX_QUERY)]
    if not any("IDXPLACENAME" in detail for detail in details) or any(
        "TEMP B-TREE" in detail for detail in details
    ):
        raise RuntimeError(f"Index-order query is unsafe: {details}")
    return list(conn.execute(INDEX_QUERY))


def index_order(conn):
    return [row[0] for row in index_rows(conn)]


def decode_order(ids, positions):
    try:
        order = tuple(sorted(range(4), key=lambda index: positions[ids[index]]))
    except KeyError as exc:
        raise RuntimeError(f"Missing test row {exc.args[0]}") from exc
    outcomes = {(0, 1, 2, 3): 0, (0, 3, 1, 2): -1, (1, 2, 0, 3): 1}
    if order not in outcomes:
        raise RuntimeError(f"Unexpected pair order for IDs {ids}: {order}")
    return outcomes[order]


def prepare(cases=None, *, source=None, database=None, plan_path=None, observations_path=None,
            selection=None):
    source = SOURCE if source is None else source
    database = DATABASE if database is None else database
    plan_path = PLAN if plan_path is None else plan_path
    observations_path = OBSERVATIONS if observations_path is None else observations_path
    for path in (database, plan_path, observations_path):
        if path.exists():
            raise FileExistsError(f"Will not overwrite {path}")
    if cases is None:
        cases = make_cases(character_groups())
    shutil.copyfile(source, database)
    with closing(sqlite3.connect(database)) as conn:
        conn.create_collation("RMNOCASE", rmnocase)
        if conn.execute("SELECT COUNT(*) FROM PlaceTable WHERE PlaceType=0").fetchone()[0]:
            raise RuntimeError("The supplied database is not empty of ordinary places")
        for (name, reverse) in conn.execute("SELECT Name, Reverse FROM PlaceTable"):
            if any(value and value.casefold().startswith("zzrmnocase-control/") for value in (name, reverse)):
                raise RuntimeError("Control prefix already occurs in the source database")
        conn.execute("PRAGMA temp_store=MEMORY")
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("REINDEX RMNOCASE")
        next_id = conn.execute("SELECT COALESCE(MAX(PlaceID), 0) + 1 FROM PlaceTable").fetchone()[0]
        first_id = next_id
        rows = []
        for index, (_, _, a, b) in enumerate(cases):
            prefix = f"case{index:06d}/"
            for value in (a, b, b, a):
                rows.append((next_id, prefix + value, prefix + value))
                next_id += 1
        control_ids = list(range(next_id, next_id + 4))
        for value in (CONTROL[0], CONTROL[1], CONTROL[1], CONTROL[0]):
            rows.append((next_id, value, value))
            next_id += 1
        conn.executemany(
            """INSERT INTO PlaceTable
               (PlaceID, PlaceType, Name, Abbrev, Normalized, Latitude, Longitude,
                LatLongExact, MasterID, Note, Reverse, fsID, anID, UTCModDate)
               VALUES (?, 0, ?, '', '', 0, 0, 0, 0, '', ?, 0, 0,
                       julianday('now') - 2415018.5)""",
            rows,
        )
        conn.commit()

        def reverse_control(a, b):
            if a in CONTROL and b in CONTROL:
                return -rmnocase(a, b)
            return rmnocase(a, b)

        conn.create_collation("RMNOCASE", reverse_control)
        conn.execute("REINDEX RMNOCASE")
        conn.commit()
        positions = {place_id: index for index, place_id in enumerate(index_order(conn))}
        if decode_order(control_ids, positions) != 1:
            raise RuntimeError("The deliberately reversed control was not installed")
    plan = {
        "unicode_version": UNICODE_VERSION,
        "first_id": first_id,
        "control_ids": control_ids,
        "cases": cases,
    }
    if selection is not None:
        plan["selection"] = selection
    with plan_path.open("x", encoding="utf-8", newline="\n") as file:
        json.dump(plan, file, ensure_ascii=True, separators=(",", ":"))
        file.write("\n")
    print(f"Prepared {len(cases):,} pairs and {len(rows):,} rows in {database}.")
    print("The control is reversed; rebuild indexes in RootsMagic before analysis.")


def analyze(*, database=None, plan_path=None, observations_path=None):
    database = DATABASE if database is None else database
    plan_path = PLAN if plan_path is None else plan_path
    observations_path = OBSERVATIONS if observations_path is None else observations_path
    if observations_path.exists():
        raise FileExistsError(f"Will not overwrite {observations_path}")
    with plan_path.open(encoding="utf-8") as file:
        plan = json.load(file)
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as conn:
        conn.create_collation("RMNOCASE", rmnocase)
        rows = index_rows(conn)
    positions = {place_id: index for index, (place_id, _) in enumerate(rows)}
    names = dict(rows)
    if decode_order(plan["control_ids"], positions) != -1:
        raise RuntimeError("RootsMagic did not restore the reversed control; rebuild indexes first")
    for place_id, expected in zip(plan["control_ids"], (CONTROL[0], CONTROL[1], CONTROL[1], CONTROL[0])):
        if names.get(place_id) != expected:
            raise RuntimeError(f"Control row {place_id} no longer matches the plan")
    observations = []
    mismatches = []
    groups = Counter()
    for index, (group, kind, a, b) in enumerate(plan["cases"]):
        first = plan["first_id"] + 4 * index
        prefix = f"case{index:06d}/"
        for place_id, value in zip(range(first, first + 4), (a, b, b, a)):
            if names.get(place_id) != prefix + value:
                raise RuntimeError(f"Test row {place_id} no longer matches the plan")
        observed = decode_order(range(first, first + 4), positions)
        predicted = rmnocase(prefix + a, prefix + b)
        observations.append([group, kind, a, b, observed])
        groups[group] += 1
        if observed != predicted:
            mismatches.append((group, kind, a, b, observed, predicted))
    with observations_path.open("x", encoding="utf-8", newline="\n") as file:
        json.dump(
            {"unicode_version": plan["unicode_version"], "pairs": observations},
            file, ensure_ascii=True, separators=(",", ":"),
        )
        file.write("\n")
    print(f"Verified the rebuild control and recorded {len(observations):,} pairs.")
    print("Pairs by group:", dict(groups))
    print(f"Mismatches: {len(mismatches):,}")
    for mismatch in mismatches[:30]:
        print(repr(mismatch))
    if mismatches:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "analyze"))
    rounds = parser.add_mutually_exclusive_group()
    rounds.add_argument("--extended", action="store_true", help="use the supplementary CJK and name-script round")
    rounds.add_argument("--arabic-probe", action="store_true", help="probe Arabic mark normalization boundaries")
    rounds.add_argument("--seeded-replay", action="store_true", help="replay the recorded seeded input pairs")
    rounds.add_argument("--remaining", action="store_true", help="test remaining assigned Unicode characters")
    rounds.add_argument("--remaining-probe", action="store_true", help="probe remaining-round mismatches")
    args = parser.parse_args()
    if args.extended or args.arabic_probe or args.seeded_replay or args.remaining or args.remaining_probe:
        database, plan, observations, make_round = (
            (EXTENDED_DATABASE, EXTENDED_PLAN, EXTENDED_OBSERVATIONS, extended_cases)
            if args.extended else
            (ARABIC_PROBE_DATABASE, ARABIC_PROBE_PLAN, ARABIC_PROBE_OBSERVATIONS, arabic_probe_cases)
            if args.arabic_probe else
            (SEEDED_DATABASE, SEEDED_PLAN, SEEDED_OBSERVATIONS, seeded_replay_cases)
            if args.seeded_replay else
            (REMAINING_DATABASE, REMAINING_PLAN, REMAINING_OBSERVATIONS, remaining_cases)
            if args.remaining else
            (REMAINING_PROBE_DATABASE, REMAINING_PROBE_PLAN,
             REMAINING_PROBE_OBSERVATIONS, remaining_probe_cases)
        )
        paths = {
            "database": database,
            "plan_path": plan,
            "observations_path": observations,
        }
        if args.action == "prepare":
            selection = (
                "Input pairs replayed in order from rmnocase-seeded-original-observations.json; "
                "the original selection process and plan were not preserved."
                if args.seeded_replay else
                "Assigned Unicode 17 characters absent from "
                + ", ".join(path.name for path, _ in PREVIOUS_OBSERVATIONS)
                + ", "
                "excluding private use; adjacent characters and distinct case, decomposition "
                "and unmarked variants."
                if args.remaining else
                "Cases derived from discrepancies between rmnocase-remaining-observations.json "
                "and the approximation when this plan was prepared; includes surrounding "
                "base, suffix, and combining-mark contexts."
                if args.remaining_probe else None
            )
            prepare(make_round(), selection=selection, **paths)
        else:
            analyze(**paths)
    else:
        {"prepare": prepare, "analyze": analyze}[args.action]()
