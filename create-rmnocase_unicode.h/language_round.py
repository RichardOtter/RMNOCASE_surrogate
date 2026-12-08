"""Prepare and read a disposable RootsMagic collation experiment."""

import argparse
import json
import shutil
import sqlite3
import unicodedata
from collections import Counter
from contextlib import closing
from pathlib import Path

from insert_test_data import rmnocase
from query_sorted_data import INDEX_QUERY


FOLDER = Path(__file__).resolve().parent
SOURCE = FOLDER / "RM_12.0.0-win64 New-empty.rmtree"
EXPERIMENTS = FOLDER / "experiments"
DATABASE = EXPERIMENTS / "rmnocase-all-at-once-tests.rmtree"
PLAN = EXPERIMENTS / "rmnocase-all-at-once-plan.json"
OBSERVATIONS = EXPERIMENTS / "rmnocase-all-at-once-observations.json"
CONTROL = ("zzrmnocase-control/a", "zzrmnocase-control/b")
UNICODE_VERSION = "17.0.0"


def all_at_once_cases():
    with PLAN.open(encoding="utf-8") as file:
        plan = json.load(file)
    if plan["unicode_version"] != UNICODE_VERSION:
        raise RuntimeError(f"Saved plan must use Unicode {UNICODE_VERSION}")
    return plan["cases"]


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
    if cases is None:
        cases = all_at_once_cases()
    saved_plan = None
    if plan_path.exists():
        with plan_path.open(encoding="utf-8") as file:
            saved_plan = json.load(file)
        if saved_plan.get("cases") != cases:
            raise RuntimeError(f"Saved plan does not match the requested cases: {plan_path}")
    for path in (database, observations_path):
        if path.exists():
            raise FileExistsError(f"Will not overwrite {path}")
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
    if saved_plan is not None:
        for key in ("unicode_version", "first_id", "control_ids", "cases"):
            if saved_plan.get(key) != plan[key]:
                raise RuntimeError(f"Saved plan does not match the prepared database: {plan_path}")
    else:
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
    args = parser.parse_args()
    if unicodedata.unidata_version != UNICODE_VERSION:
        parser.error(f"Python must use Unicode {UNICODE_VERSION}")
    if args.action == "prepare":
        prepare(selection="Saved combined RootsMagic comparison corpus.")
    else:
        analyze()
