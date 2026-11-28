# RMNOCASE investigation summary

## Goal

RootsMagic uses a private SQLite collation named `RMNOCASE` for name fields.
The goal is to develop an approximation by comparing its behavior with indexes
rebuilt by RootsMagic. The approximation is not known to be identical to the
real collation.

## How the test data was selected

The tests use synthetic examples, not names extracted from a genealogy
database. The initial set was hand-picked to exercise names and places,
capitalization, accents, punctuation, numbers, ligatures, and composed versus
decomposed characters. Later rounds added targeted Unicode comparisons and
1,024 varied pairs generated with a fixed random seed.

For the European and Japanese language round, the generator used Python's
Unicode 17.0.0 character data:

- **European:** all characters categorized as letters whose Unicode names
  begin `LATIN`, `CYRILLIC`, or `GREEK`. This is a reproducible broad
  selection, not a list of characters known to occur in real names.
- **Japanese-related:** letter characters in the hiragana and katakana
  ranges, katakana phonetic extensions, CJK Unified Ideographs and Extension
  A, CJK compatibility ideograph ranges, selected half-width kana, and the
  supplementary character `𠮷`. The CJK ranges also include characters used
  by other languages.
- **Examples:** manually chosen comparisons involving punctuation, European
  names and places, kana forms, and Japanese names and places.

Within each character group, consecutive selected characters in Unicode
code-point order were paired. Each character was also paired with its
case-folded, uppercase, NFD-decomposed, and approximation-derived unmarked
forms when different; duplicate ordered pairs were omitted. These are
comparisons designed to expose collation behavior, not a claim that Unicode
code-point order is linguistic order. The exact generated cases and row IDs
are saved in [rmnocase-language-plan.json](./create-rmnocase_unicode.h/experiments/rmnocase-language-plan.json),
and the RootsMagic results are in
[rmnocase-language-observations.json](./create-rmnocase_unicode.h/experiments/rmnocase-language-observations.json).
The unmarked forms in the saved plan were generated using the approximation
as it existed before this round's corrections.

The extended round selected all 74,400 assigned supplementary CJK unified
ideographs in Unicode 17, plus characters whose Unicode names begin `HEBREW`,
`ARABIC`, `ARMENIAN`, or `GEORGIAN` and whose categories are letters or
marks. It used the same neighboring-character and variant selection, plus
2,048 seeded distant CJK pairs, 509 distinct seeded mixed-script pairs, and
seven additional name examples. The earlier hand-picked examples were also
included. The exact cases, including unmarked forms produced by the
approximation at the time, are in
[rmnocase-extended-plan.json](./create-rmnocase_unicode.h/experiments/rmnocase-extended-plan.json).

This selection does not cover every character used in historical names,
every supplementary Japanese ideograph, or every combination of characters.
Each selected character being represented does not mean every pair or every
name containing it was tested.

Across the four saved seeded, language, extended, and Arabic-probe observation
files, 106,952 distinct assigned Unicode 17 characters excluding private-use
characters appear in the compared strings. That is approximately 66.9% of the
159,866 assigned characters in that category. Including private-use characters,
the files contain 106,953 of 297,334 assigned characters, or approximately
36.0%. These counts do not include the common prefixes added to the language,
extended, and Arabic-probe pairs. A character appearing in a comparison does
not mean it was tested against every other character or in every context.

## Current approximation

[insert_test_data.py](./create-rmnocase_unicode.h/insert_test_data.py) compares Unicode strings by:

1. Applying Python's `casefold()`, except for capital letters that RootsMagic
   left unchanged in the recorded probes.
2. Decomposing characters with Unicode NFD, except for observed identity
   mappings, and treating observed retained marks as boundaries.
3. Removing nonspacing marks (Unicode category `Mn`), except for the retained
   marks, and also removing one observed spacing mark (`U+1171E`).
4. Comparing the resulting strings.

For example, the approximation considers `cafe` and `café` equal. It does not
remove every punctuation mark or convert every special letter to ASCII. The
exact exceptions are defined in [insert_test_data.py](./create-rmnocase_unicode.h/insert_test_data.py).

## SQLite extension DLL

An earlier distributed Windows x64 DLL did not include the remaining-character
corrections described below; there is currently no distributed DLL in `dist`.
Rebuild the project and use `out\windows\x64\Release\RMNOCASE_surrogate.dll` for the
current approximation. The extension registers `RMNOCASE`, contains Unicode
17.0.0 tables, and does not
require Python at runtime. It requires an x64 SQLite host with extension loading
enabled and SQLite 3.6.23 or later. Load it separately on each connection
before accessing an index that uses `RMNOCASE`. For example:

```python
import sqlite3
from pathlib import Path

db = sqlite3.connect("disposable.rmtree")
db.enable_load_extension(True)
try:
    db.load_extension(str(Path(r"out\windows\x64\Release\RMNOCASE_surrogate.dll").resolve()))
finally:
    db.enable_load_extension(False)
```

In the SQLite command-line shell, use `.load` followed by the DLL's path in
quotes. This is a SQLite extension, not a RootsMagic plugin; it does not change
RootsMagic's own collation. Only load trusted extensions.

The current DLL build was tested against the Python Unicode 17.0.0 comparator for every
1,112,064 valid Unicode scalar, 1,112,063 adjacent-scalar comparisons, and
50,000 seeded sequence comparisons. Its regression tests also
check the 1,024 original, 34,776 language-round, 79,148 extended-round, and
100 focused-probe RootsMagic observations, as well as the 1,024 seeded replay
observations, 67,227 remaining-character observations, 1,642 follow-up probe
observations, extension loading under a
different filename, and SQLite index order. Agreement with Python over these
tests is not proof of equivalence to RootsMagic over all strings.

Malformed UTF-8 is outside the Python comparator's input domain. The DLL
orders each invalid byte after Unicode scalar values and reports it via
`sqlite3_log` with `SQLITE_MISMATCH`. SQLite only delivers these log messages
if the host has configured a log callback; the SQL statement does not
necessarily fail. Validate input separately when malformed text must be
rejected.

The DLL has a Windows version resource, currently `0.1.0.0`, defined in
[rmnocase.rc](./rmnocase.rc). Update both numeric and string version fields
there when changing the version.

To rebuild from [rmnocase.c](./rmnocase.c), the version resource, the bundled
SQLite headers, and [rmnocase_unicode.h](./rmnocase_unicode.h), use
[RMNOCASE_surrogate.vcxproj](./RMNOCASE_surrogate.vcxproj) with MSBuild, the Visual C++ v145
toolset and a Windows SDK. From this folder, with MSBuild on your PATH:

```cmd
msbuild RMNOCASE_surrogate.vcxproj /t:Rebuild /p:Configuration=Release /p:Platform=x64
```

To remove the Release x64 build outputs, including the DLL, run:

```cmd
msbuild RMNOCASE_surrogate.vcxproj /t:Clean /p:Configuration=Release /p:Platform=x64
```

Run the rebuild command above to create the DLL again.

The default Release x64 build writes the DLL to `out\windows\x64\Release` and
intermediate files to `out\windows\obj\x64\Release`, relative to the project folder.
It does not populate `dist\Windows x64 Release` or update any older DLL in
the project folder. Use the rebuilt DLL from `out\windows\x64\Release` when testing
changes to the source. Linux and macOS build instructions are in
[README.md](./README.md); the macOS build has not yet been verified.
The header can be regenerated with
`python create-rmnocase_unicode.h\generate_unicode_tables.py` using a Python installation with Unicode
17.0.0; the generator rejects other Unicode versions and uses the observed
case-fold, normalization, and mark exceptions defined in `insert_test_data.py`. Run the DLL and Python
regressions with:

```powershell
python -m unittest discover -s create-rmnocase_unicode.h -p 'test_*.py'
```

Run this test command from the repository root with Python using Unicode
17.0.0 and SQLite extension loading available, after building the DLL. The DLL
tests load `out\windows\x64\Release\RMNOCASE_surrogate.dll`, not the distributed copy.

## How RootsMagic's ordering is read

`PlaceTable.Name` uses `RMNOCASE`, and `idxPlaceName` indexes that column.
RootsMagic's **Tools > Rebuild indexes** rebuilds the index using its own
collation. [query_sorted_data.py](./create-rmnocase_unicode.h/query_sorted_data.py) then opens the
database read-only and runs:

```sql
SELECT PlaceID, Name
FROM PlaceTable INDEXED BY idxPlaceName
WHERE PlaceType = 0
ORDER BY Name;
```

`INDEXED BY` forces the named index. The script checks `EXPLAIN QUERY PLAN`
to verify that the index is used and that SQLite does not create a temporary
sorting B-tree. It registers the approximation so SQLite recognizes the
`RMNOCASE` name; the verified index scan reads the existing index order rather
than sorting the rows using that approximation.

This only reflects RootsMagic's ordering if RootsMagic was the last program to
rebuild that index. The query selects all type-0 places, not necessarily only
the test places. The script displays the results and overwrites
[sorted_output.txt](./create-rmnocase_unicode.h/sorted_output.txt); it does not modify the database.

## Testing equality and ordering

An index listing alone can make equal strings look merely adjacent. To test a
pair, insert four records with a common prefix and ascending `PlaceID`s:

```text
ID 1: prefix + A
ID 2: prefix + B
ID 3: prefix + B
ID 4: prefix + A
```

`PlaceID` is the integer primary key and therefore the SQLite rowid. SQLite
uses the rowid to order entries whose indexed values compare equal. After
RootsMagic rebuilds the index, the relative order of these four entries shows:

- `1, 2, 3, 4`: A and B compare equal.
- `1, 4, 2, 3`: A sorts before B.
- `2, 3, 1, 4`: B sorts before A.

These are observations for the tested strings and prefixes, not a proof of
behavior for all possible inputs.

## Results so far

On RootsMagic 12 for Windows, the approximation matched:

- The observed index order of the initial 116 test places.
- A first set of 11 paired comparisons and a further 72 pairs covering
  punctuation, digits, accents, ligatures, and several scripts.
- A batch of 439 pairs emphasizing case-folding, combining marks, and Unicode
  boundary cases.
- A reproducible set of 1,024 varied pairs, using random seed `20261123`,
  including mixed scripts, realistic place-like strings, punctuation, and
  Unicode boundaries. All matched; RootsMagic also corrected a deliberately
  reversed control pair. The exact inputs and observed comparison results are
  saved in [rmnocase-seeded-original-observations.json](./create-rmnocase_unicode.h/experiments/rmnocase-seeded-original-observations.json).

As a control, one pair's order was deliberately reversed in a disposable
database's index. RootsMagic's rebuild changed it back to the observed order.
The broader tests do not establish equivalence for all Unicode strings or for
other RootsMagic versions and operating systems.

### Predictions and discrepancies by round

The predicted ordering came from the Python approximation, not from
RootsMagic. It uses Python case folding and Unicode normalization, plus
exceptions learned from earlier RootsMagic observations. The approximation
therefore changed between rounds; the counts below compare each round with
the approximation used before its corrections, not with a single unchanged
Python implementation. RootsMagic's results came from its rebuilt index.

The recent rounds used Python 3.15.2 on this machine, with Unicode character
data version 17.0.0. Python's version and its Unicode data version are
different numbers. The earlier saved plans record Unicode 17.0.0, but not
the exact Python interpreter version; the original seeded observations do not
record either version.

| Round | Comparisons | Initial discrepancies | After corrections |
| --- | ---: | ---: | --- |
| Original seeded | 1,024 | 0 | 0 |
| European and Japanese language | 34,776 | 18 | 0 |
| Extended characters | 79,148 | 10 | 0 |
| Arabic mark probe | 100 | 44 | 0 |
| Seeded replay | 1,024 | 0 | 0 |
| Remaining assigned characters | 67,227 | 268 | 0 |
| Remaining-character follow-up probe | 1,642 | 1,219 | 0 |

The Arabic probe's initial count was reconstructed from the saved observations
using the pre-Arabic-correction comparator from Git and Python 3.15.2, rather
than taken from a saved historical analysis log. Probe comparisons overlap
with their parent rounds and should not be treated as independent character
coverage. Zero discrepancies means agreement on those recorded comparisons,
not on every possible string.

### Seeded round replay

The original seeded round did not retain a plan or database. The saved
observations do contain all 1,024 input pairs, in order, including duplicates.
The new [seeded replay plan](./create-rmnocase_unicode.h/experiments/rmnocase-seeded-plan.json)
uses those recorded inputs; it is not the original plan and does not recreate
the original selection process. The replay adds a common per-pair prefix, as
the later rounds do, so its eventual observations are a new experiment rather
than a replacement for the original unprefixed results.

The replay database is `create-rmnocase_unicode.h\experiments\rmnocase-seeded-tests.rmtree`.
It was prepared with:

```powershell
python create-rmnocase_unicode.h\language_round.py prepare --seeded-replay
```

Open the disposable database in RootsMagic and rebuild its indexes. After
closing it in RootsMagic, run:

```powershell
python create-rmnocase_unicode.h\language_round.py analyze --seeded-replay
```

This checks the rebuild control and saves new observations separately as
`create-rmnocase_unicode.h\experiments\rmnocase-seeded-observations.json`; it does not overwrite
the original seeded observations. Until RootsMagic rebuilds the replay
database, its index reflects the approximation, not RootsMagic's collation.
The script refuses to overwrite a replay database, plan, or observations.

After RootsMagic rebuilt the replay database, the control was restored and
all 1,024 recorded replay comparisons matched both the approximation and the
original seeded outcomes. The new results are saved in
[rmnocase-seeded-observations.json](./create-rmnocase_unicode.h/experiments/rmnocase-seeded-observations.json)
and are included in the Python and DLL regression tests.

### Remaining assigned Unicode 17 characters

The remaining-character round selects all 52,914 assigned Unicode 17
characters that did not appear in the five previous saved observation files.
It excludes private-use characters, surrogates, noncharacters, and unassigned
code points. It includes control and format characters, including U+0000.
The [plan](./create-rmnocase_unicode.h/experiments/rmnocase-remaining-plan.json) records 67,227
comparisons: adjacent selected characters and distinct case-folded, uppercase,
NFD-decomposed, and approximation-derived unmarked variants. Each selected
character appears in at least one pair. This is not a test of every possible
pair or string.

The disposable database `create-rmnocase_unicode.h\experiments\rmnocase-remaining-tests.rmtree` was
prepared with `python create-rmnocase_unicode.h\language_round.py prepare --remaining`. After rebuilding
its indexes in RootsMagic and closing it, the results were collected with:

```powershell
python create-rmnocase_unicode.h\language_round.py analyze --remaining
```

The analyzer checks the rebuild control and verifies every test row's text
against the plan, so truncation or modification of control characters is
reported rather than mistaken for a collation result. The rebuilt index passed
both checks. The [observations](./create-rmnocase_unicode.h/experiments/rmnocase-remaining-observations.json)
record 67,227 comparisons; the previous approximation differed on 268. The
differences included combining marks, case mappings, and decompositions.
The updated approximation matches all 67,227 recorded comparisons.
Across this and the previous recorded rounds, all 159,866 assigned Unicode 17
characters excluding private use appear in at least one tested string. This is
character representation, not proof of equivalence for all comparisons.

A [focused probe plan](./create-rmnocase_unicode.h/experiments/rmnocase-remaining-probe-plan.json) and
`create-rmnocase_unicode.h\experiments\rmnocase-remaining-probe-tests.rmtree` were prepared from the
268 mismatches. The 1,642 probe comparisons repeat those pairs with bases and
suffixes and exercise affected marks around other combining characters.
The saved plan is authoritative: recreating the probe from the observations
after changing the approximation can select different mismatches. After
rebuilding the probe database in RootsMagic and closing it, results were
collected with:

```powershell
python create-rmnocase_unicode.h\language_round.py analyze --remaining-probe
```

The control and test strings passed verification. The
[probe observations](./create-rmnocase_unicode.h/experiments/rmnocase-remaining-probe-observations.json)
initially differed from the approximation on 1,219 pairs. The updated
approximation matches all 1,642 probe comparisons as well as the earlier
recorded rounds. These observations informed the new exceptions; they do not
establish RootsMagic's internal Unicode version or behavior in all contexts.
Existing database, plan, and observation files are not overwritten.

### European and Japanese language round

A second disposable database was copied from the read-only empty RootsMagic 12
database, and its deliberately reversed control pair was verified after
RootsMagic rebuilt its indexes. It contained 34,776 distinct comparison
pairs, recorded in
[rmnocase-language-observations.json](./create-rmnocase_unicode.h/experiments/rmnocase-language-observations.json):

| Group | Selected characters | Comparison pairs |
| --- | ---: | ---: |
| Latin | 1,223 | 2,820 |
| Cyrillic | 410 | 766 |
| Greek | 344 | 1,204 |
| Japanese-related | 28,854 | 29,971 |
| Additional name examples | — | 15 |

The character sets are defined in [language_round.py](./create-rmnocase_unicode.h/language_round.py).
The Japanese-related set includes kana, all assigned letters in CJK Unified
Ideographs and Extension A, compatibility ideographs, selected half-width
kana, and one supplementary ideograph (`𠮷`). Many of those CJK characters
also occur in other languages. It does not cover every Japanese name character,
every supplementary CJK extension, or all possible combinations. The cases
compare neighboring selected characters, case and normalization variants,
and example names; they do not compare every character against every other.

The original approximation differed on 18 pairs. Eight capital-letter
case-fold mappings accounted for all 18; the updated implementation keeps
those characters unchanged instead of applying Python's newer mappings.
All 34,776 recorded comparisons now match, as do the earlier observations.
This suggests a Unicode-data-version difference, but does not establish
RootsMagic's exact Unicode version or behavior for untested characters.

[language_round.py](./create-rmnocase_unicode.h/language_round.py) can prepare the working database
and analyze its index after a RootsMagic rebuild. It refuses to overwrite the
existing working database, plan, or observations. The saved plan maps the
case IDs to the database rows; keep it if the experiment needs to be audited
or resumed.

### Extended characters and Arabic mark probe

After RootsMagic 12.1.3.0 for Windows rebuilt another disposable database,
the reversed control was restored and 79,148 comparisons were recorded in
[rmnocase-extended-observations.json](./create-rmnocase_unicode.h/experiments/rmnocase-extended-observations.json):
74,399 supplementary CJK adjacent pairs, 246 Hebrew, 1,407 Arabic, 172
Armenian, 343 Georgian, 17 earlier examples, and 2,564 additional pairs.
The earlier approximation differed on ten pairs involving four Arabic marks.

A separate 100-pair probe compared those marks alone, after Latin and Arabic
bases, and with other combining marks. Its restored control and results are
recorded in [rmnocase-arabic-probe-plan.json](./create-rmnocase_unicode.h/experiments/rmnocase-arabic-probe-plan.json)
and [rmnocase-arabic-probe-observations.json](./create-rmnocase_unicode.h/experiments/rmnocase-arabic-probe-observations.json).
Treating the four marks as retained, combining-class-zero boundaries matches
all the probe observations as well as all extended and previous recorded pairs.
That is an evidence-based approximation, not proof of RootsMagic's internal
Unicode version or of its behavior in every surrounding sequence.

Use `python create-rmnocase_unicode.h\language_round.py prepare --extended` or `--arabic-probe` to
prepare a round, then rebuild its indexes in RootsMagic and run the matching
`analyze` command with the same option. The script refuses to overwrite an
existing database, plan, or observations. Round databases, plans, and
observations are stored in `create-rmnocase_unicode.h\experiments`; the
original empty database is in `create-rmnocase_unicode.h`.

[test_insert_test_data.py](./create-rmnocase_unicode.h/test_insert_test_data.py) retains the original
order, selected pairwise observations, and all 1,024 seeded observations as
regression tests. From the repository root, run them with:

```powershell
python -m unittest discover -s create-rmnocase_unicode.h -p 'test_insert_test_data.py'
```

The approximation matches the recorded comparisons but is not known to be
equivalent to RootsMagic. Rerun comparisons against
RootsMagic after changing RootsMagic, Python, Unicode data, or platform, and
add regression tests for any corrections.

## Safe workflow

Use a disposable test database. Close it in RootsMagic before running the
insert utility. Because its approximation may differ from the collation used
to build existing indexes, the insert utility first runs `REINDEX RMNOCASE`
using its own approximation, then inserts the data in the same transaction.
Afterward, open the database in RootsMagic and rebuild indexes before reading
RootsMagic's order or using the file there.

Changing the collation used with an existing index without rebuilding it can
produce incorrect results or index errors. Do not treat this approximation as
safe for a real genealogy database. Python's Unicode data and RootsMagic's
behavior may also vary between versions or platforms.
