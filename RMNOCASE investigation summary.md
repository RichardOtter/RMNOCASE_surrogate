# RMNOCASE investigation summary

## Goal and limitations

RootsMagic uses a private SQLite collation named `RMNOCASE` for name fields.
This project implements an evidence-based approximation; it is not the
RootsMagic implementation and is not proven identical for every string,
RootsMagic version, or platform.

The test inputs are synthetic comparisons, not names extracted from a
genealogy database. They cover casing, accents, punctuation, normalization,
multiple scripts, Unicode boundaries, and varied mixed strings.

## Combined RootsMagic experiment

The retained [plan](./create-rmnocase_unicode.h/experiments/rmnocase-all-at-once-plan.json)
and [observations](./create-rmnocase_unicode.h/experiments/rmnocase-all-at-once-observations.json)
are the authoritative corpus. They record 183,596 distinct directional
comparisons, tested in one disposable RootsMagic database. Each comparison
uses four rows in A, B, B, A order with a unique prefix; a deliberately
reversed control verifies that RootsMagic rebuilt its index.

After RootsMagic rebuilt the combined database's indexes, the control passed.
All 183,596 observed comparisons agreed with the current Python approximation.
These results establish agreement for the recorded comparisons only, not for
all possible strings.

The individual historical round plans and observations have been retired.
The combined plan preserves the comparison inputs, and the combined
observations preserve the resulting comparison outcomes. The disposable
database is Git-ignored and can be recreated from the saved plan.

## Current approximation

[insert_test_data.py](./create-rmnocase_unicode.h/insert_test_data.py) compares
Unicode strings by:

1. Applying Unicode case folding, except for observed identity mappings.
2. Applying NFD normalization, except for observed identity mappings and
   retained-mark boundaries.
3. Removing nonspacing marks except for observed retained marks, and removing
   one observed spacing mark (`U+1171E`).
4. Comparing the resulting strings.

For example, `cafe` and `café` compare equal. Punctuation is not universally
removed, and special letters are not all converted to ASCII. The exceptions
are evidence-driven and are defined in `insert_test_data.py`.

## DLL and validation

The generated [rmnocase_unicode.h](./rmnocase_unicode.h) contains Unicode 17.0
case-folding, normalization, and mark tables. Generate it with Python using
Unicode 17.0.0:

```powershell
python create-rmnocase_unicode.h\generate_unicode_tables.py
```

The native extension build consumes that checked-in header; it does not
regenerate it. The extension requires SQLite 3.6.23 or later with extension
loading enabled and does not require Python at runtime. See the [README](./README.md)
for the Windows, Linux/WSL, and macOS build commands and the complete
observations-to-DLL workflow.

The regression suite compares both the Python approximation and the
platform-built extension against the combined observations. Run it from the
repository root after building the extension:

```powershell
python -m unittest discover -s create-rmnocase_unicode.h -p 'test_*.py'
```
