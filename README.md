# RMNOCASE surrogate

This project provides a SQLite extension that registers a collation named
`RMNOCASE`. It approximates the private collation used by RootsMagic for name
fields; it is **not** the RootsMagic implementation.

The surrogate has been compared with indexes rebuilt by RootsMagic for many
Unicode characters and strings. It is not proven identical for all strings,
RootsMagic versions, or platforms. The detailed history is in the
[investigation summary](./RMNOCASE%20investigation%20summary.md).

## For users of the compiled extension

### Which extension file?

- A build from the current source is written to
  `out\windows\x64\Release\RMNOCASE_surrogate.dll` and includes those corrections. See
  [Building from source](#building-from-source).

On Linux, build `RMNOCASE_surrogate.so` from the current source with `make`; the
resulting library has been tested on x86-64 Ubuntu under WSL. The Makefile
also provides a macOS `rmnocase.dylib` target. A universal macOS 11.0+ library
was cross-compiled using LLVM under WSL for Intel and Apple silicon; it has
**not** been tested on macOS.

The host must support SQLite extension loading, use SQLite 3.6.23 or later,
and match the library's operating system and CPU architecture. The extension
does not require Python at runtime. The Windows project statically links the
C runtime; native Linux and macOS builds use their platform toolchains.

### Load and test the extension

Load the extension on **each SQLite connection** before accessing an index
that uses `RMNOCASE`. The following Windows Python example tests a DLL using
an in-memory database; replace the example path with the actual DLL path:

```python
import sqlite3
from contextlib import closing
from pathlib import Path

dll = Path(r"C:\path\to\RMNOCASE_surrogate.dll")
with closing(sqlite3.connect(":memory:")) as db:
    db.enable_load_extension(True)
    try:
        db.load_extension(str(dll))
    finally:
        db.enable_load_extension(False)

    result = db.execute(
        "SELECT 'café' = 'CAFE' COLLATE RMNOCASE"
    ).fetchone()[0]
    print(result)  # 1: the strings compare equal
```

In the SQLite command-line shell, start with an in-memory database and use:

```text
.load "C:\path\to\RMNOCASE_surrogate.dll"
SELECT 'café' = 'CAFE' COLLATE RMNOCASE;
```

For Linux or macOS, use the actual path to the `.so` or `.dylib` in place of
the Windows DLL path. The Python interpreter and SQLite host must themselves
support extension loading.

Malformed UTF-8 is ordered deterministically, treating each invalid byte as a
token after valid Unicode scalars. It is reported through `sqlite3_log` as
`SQLITE_MISMATCH`. A host must configure a log callback to receive the message;
the SQL statement does not necessarily fail. Validate input separately if
malformed text must be rejected.

### What has been tested?

Across the recorded rounds, all **159,866 assigned Unicode 17 characters
excluding private-use characters** appeared in at least one compared string.
This does not mean every pair or every combination was tested. Private-use
characters were not included in that coverage target.

The current source matches the recorded RootsMagic comparisons after
corrections. The DLL has also been checked against the Python approximation
for every valid Unicode scalar, adjacent scalars, and 50,000 seeded sequences.
The Python checks establish agreement with the approximation, not independent
agreement with RootsMagic.

## For builders and investigators

### Building from source

#### Windows

Requirements:

- Windows x64, MSBuild, Visual C++ **v145** tools, and a Windows SDK.
- The source, bundled SQLite headers, version resource, and generated
  [rmnocase_unicode.h](./rmnocase_unicode.h).
- Python with Unicode **17.0.0** data for table generation and regression
  tests. Python 3.15.2 on the investigation machine used Unicode 17.0.0;
  the generator checks the Unicode data version rather than the Python
  version number.

From the repository root, with MSBuild on your PATH:

```cmd
msbuild RMNOCASE_surrogate.vcxproj /t:Rebuild /p:Configuration=Release /p:Platform=x64
```

The output is `out\windows\x64\Release\RMNOCASE_surrogate.dll`; intermediates
are written under `out\windows\obj\x64\Release`. To clean that build:

```cmd
msbuild RMNOCASE_surrogate.vcxproj /t:Clean /p:Configuration=Release /p:Platform=x64
```

The build consumes the existing header; it **does not regenerate it**. If
the Unicode data or exceptions change, regenerate the header as described in
the final section before rebuilding. The version resource is defined in
[rmnocase.rc](./rmnocase.rc).

#### Linux and macOS

Use a C11 compiler and `make`. On the target Linux or macOS machine, run from
the repository root:

```sh
make
```

The Makefile builds `out/linux/RMNOCASE_surrogate.so` on Linux or
`out/macos/rmnocase.dylib` on macOS.
It uses the bundled SQLite headers and the existing generated Unicode header.
`make clean` removes those two named build outputs.

On Windows, the Linux build can also be run in WSL from the repository root:

```powershell
wsl --exec make
```

The WSL build and its recorded-comparison tests were verified on Ubuntu
x86-64. 

On Windows, to build the untested MacOS dynalib:

From the repository folder in PowerShell, enter WSL:

```powershell
wsl
```

In Ubuntu, install the tools once:

```sh
sudo apt install clang-18 lld-18 llvm-18
```

Then build both Mac architectures:

```sh
mkdir -p out/macos

for arch in x86_64 arm64; do
  clang-18 -target "$arch-apple-macos11" -ffreestanding \
    -std=c11 -O2 -Wall -Wextra -Werror -fPIC \
    -c rmnocase.c -o "out/macos/$arch.o"

  ld64.lld-18 -dylib -arch "$arch" \
    -platform_version macos 11.0 11.0 \
    -install_name @rpath/rmnocase.dylib \
    -o "out/macos/$arch.dylib" "out/macos/$arch.o"
done

llvm-lipo-18 -create out/macos/x86_64.dylib out/macos/arm64.dylib \
  -output out/macos/rmnocase.dylib
```

The result is `out\macos\rmnocase.dylib`. It still needs testing on a Mac. `make` in WSL builds the Linux version, not the Mac version.

The macOS Makefile target has not been validated on macOS; building
and testing it there is still required.

#### Regression tests

After building the extension for the current platform, run from the
repository root:

```powershell
python -m unittest discover -s create-rmnocase_unicode.h -p 'test_*.py'
```

The full suite requires Python with Unicode 17.0.0 data and SQLite extension
loading. Extension tests load the current platform's build, not an older
distributed DLL. To run the extension tests under WSL:

```powershell
wsl --exec python3 -m unittest discover -s create-rmnocase_unicode.h -p test_rmnocase_dll.py -v
```

The recorded RootsMagic comparison tests run independently of Python's
Unicode version. If WSL's Python has older Unicode data, the two extension
tests that compare against the Python approximation are explicitly skipped;
use Unicode 17.0.0 to run the full suite.

The generator, experiment scripts, and tests are in
[create-rmnocase_unicode.h](./create-rmnocase_unicode.h/). The generated
header and extension sources remain in the repository root.

### How the investigation works

The files in [experiments](./create-rmnocase_unicode.h/experiments/) contain saved plans and
observations. Plans specify comparison inputs and database row IDs;
observations record the outcomes read from a RootsMagic-rebuilt index.
Disposable `.rmtree` databases are Git-ignored and are not be present in a
checkout. Keep the saved plans and observations even if a database is
recreated: a recreated database is not necessarily a byte-for-byte copy.
The initial database used to hold the plan data and reindex using RMNOCASE was
an empty file created RM v12.1.3 and RM v12.1.3 was used to do the reindexing.

The rounds have separate records, but they overlap: the seeded round tests
varied mixed strings, the language round focuses on European and
Japanese-related characters, the extended round adds supplementary CJK and
other scripts, and the Arabic and remaining-character probes investigate
discrepancies. The original seeded observations have no original plan; the
seeded plan is a later replay of those recorded inputs.

For each comparison, the experiment inserts A, B, B, A with a common prefix
and ascending row IDs. Equal values remain in row-ID order; otherwise A and B
form separate groups. A deliberately reversed control confirms that
RootsMagic rebuilt the index. The analysis verifies the index scan and test
row contents before recording results.

The initial prediction was the **Python approximation**, not RootsMagic.
RootsMagic's results were obtained by rebuilding the disposable database's
index and reading that index. The approximation was refined between rounds:

| Round | Comparisons | Differences before corrections | After corrections |
| --- | ---: | ---: | ---: |
| Original seeded | 1,024 | 0 | 0 |
| European and Japanese language | 34,776 | 18 | 0 |
| Extended characters | 79,148 | 10 | 0 |
| Arabic mark probe | 100 | 44 | 0 |
| Seeded replay | 1,024 | 0 | 0 |
| Remaining assigned characters | 67,227 | 268 | 0 |
| Remaining-character follow-up probe | 1,642 | 1,219 | 0 |

The Arabic probe's initial count was reconstructed using the historical
pre-correction comparator and Python 3.15.2.
Probe comparisons overlap their parent rounds. Agreement on these cases
does not establish equivalence for all strings.

[language_round.py](./create-rmnocase_unicode.h/language_round.py) prepares and analyzes experiments.
For example, `python create-rmnocase_unicode.h\language_round.py prepare --remaining` prepares the
remaining-character round, and `python create-rmnocase_unicode.h\language_round.py analyze --remaining`
reads it after RootsMagic rebuilds the indexes. Preparation requires the
valid empty RootsMagic database named `RM_12.0.0-win64 New-empty.rmtree` in
`create-rmnocase_unicode.h`. The script refuses to overwrite an existing
database, plan, or observations. Saved plans are authoritative: regenerating
a selection after changing the approximation can produce different cases.

The project is distributed under the [MIT license](./LICENSE.txt).

## How `rmnocase_unicode.h` was created

1. **Start with a Python prediction.** [insert_test_data.py](./create-rmnocase_unicode.h/insert_test_data.py)
   approximates ordering using Unicode case folding, NFD decomposition,
   nonspacing-mark removal, and exceptions learned in earlier rounds. Python
   3.15.2 with Unicode 17.0.0 data was used for the recent experiments.
2. **Prepare test inputs.** Experiment scripts create a plan and a disposable
   RootsMagic database containing the selected comparison pairs. The plan
   records the inputs and their row IDs.
3. **Observe RootsMagic.** RootsMagic rebuilds the disposable database's
   indexes. The analysis script verifies the control and reads the existing
   index order to save the observations.
4. **Compare and investigate.** The observed outcomes are compared with the
   Python approximation's predictions for the plan's inputs. Follow-up probes
   test differences in context. Supported corrections are manually encoded in
   [insert_test_data.py](./create-rmnocase_unicode.h/insert_test_data.py); they are shared across
   rounds. The observations are regression-test inputs, **not** direct inputs
   to the header generator or DLL build.
5. **Generate the header.** With Python using Unicode 17.0.0, run:

   ```powershell
   python create-rmnocase_unicode.h\generate_unicode_tables.py
   ```

   On Linux or macOS, enter the `create-rmnocase_unicode.h` directory and run
   `python3 generate_unicode_tables.py` instead.

   [generate_unicode_tables.py](./create-rmnocase_unicode.h/generate_unicode_tables.py) visits all
   valid Unicode scalars, applies case folding and NFD with the recorded
   exceptions, and records the mappings and mark properties needed by the C
   implementation. It writes [rmnocase_unicode.h](./rmnocase_unicode.h);
   do not edit the generated header by hand.
6. **Build and verify.** Rebuild the extension and run the regression tests
   described above. [rmnocase.c](./rmnocase.c) includes the generated tables
   in the DLL, so neither Python nor the observation files are needed at
   runtime.
