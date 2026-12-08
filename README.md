# RMNOCASE surrogate

This project provides a SQLite extension that registers a collation named
`RMNOCASE`. It approximates the private collation used by RootsMagic in 
RootsMagic v12.1.3 x64 Windows for name fields; it is **not** the
RootsMagic implementation.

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
also provides a macOS `RMNOCASE_surrogate.dylib` target. A universal macOS
11.0+ library was cross-compiled using LLVM under WSL for Intel and Apple
silicon; it has **not** been tested on macOS.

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

Across the combined corpus, all **159,866 assigned Unicode 17 characters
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
`out/macos/RMNOCASE_surrogate.dylib` on macOS.
It uses the bundled SQLite headers and the existing generated Unicode header.
`make clean` removes those outputs and any obsolete lowercase-named macOS
library.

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
    -install_name @rpath/RMNOCASE_surrogate.dylib \
    -o "out/macos/$arch.dylib" "out/macos/$arch.o"
done

llvm-lipo-18 -create out/macos/x86_64.dylib out/macos/arm64.dylib \
  -output out/macos/RMNOCASE_surrogate.dylib
```

The result is `out\macos\RMNOCASE_surrogate.dylib`. It still needs testing
on a Mac. `make` in WSL builds the Linux version, not the Mac version.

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

The [experiments](./create-rmnocase_unicode.h/experiments/) directory contains
the combined plan and observations. The plan specifies comparison inputs and
database row IDs; observations record the outcomes read from a
RootsMagic-rebuilt index. Disposable `.rmtree` databases are Git-ignored and
are not included in a checkout. Keep the saved plan and observations even if
a database is recreated: a recreated database is not necessarily a
byte-for-byte copy.
The initial database used to hold the plan data and reindex using RMNOCASE was
an empty file created RM v12.1.3 and RM v12.1.3 was used to do the reindexing.

#### Run the saved corpus in one pass

The saved plan contains 183,596 distinct directional comparisons (734,384
test rows plus four control rows) in one disposable database. This is a
replay of the recorded corpus, not a claim that every possible string has
been tested. Python with Unicode 17.0.0 and the empty RootsMagic database
above are required.

From the repository root, prepare the combined experiment:

```powershell
python create-rmnocase_unicode.h\language_round.py prepare
```

Open `create-rmnocase_unicode.h\experiments\rmnocase-all-at-once-tests.rmtree`
in RootsMagic and run **Tools > Rebuild indexes** once. Close RootsMagic, then
read the rebuilt index and record the results:

```powershell
python create-rmnocase_unicode.h\language_round.py analyze
```

The combined plan and observations are saved beside the database as
`rmnocase-all-at-once-plan.json` and
`rmnocase-all-at-once-observations.json`. Preparation reuses the saved plan
without changing it and refuses to overwrite an existing database or
observations file. The manual RootsMagic rebuild is essential: it is the
source of the observed ordering.
The current combined replay passed its rebuild control; all 183,596 observed
comparisons agree with the current Python approximation, with zero
mismatches.

#### From observations to a DLL

The DLL build is a separate, explicit pipeline; the RootsMagic observation
files are evidence and regression inputs, not generated-code inputs:

1. Review mismatches printed by `analyze`. If evidence supports a change,
   encode the behavior in the exception sets and comparator in
   [insert_test_data.py](./create-rmnocase_unicode.h/insert_test_data.py).
   This is a human-reviewed step; observations are not automatically
   translated into collation rules.
2. With Python using Unicode 17.0.0, regenerate the checked-in
   [rmnocase_unicode.h](./rmnocase_unicode.h):

   ```powershell
   python create-rmnocase_unicode.h\generate_unicode_tables.py
   ```

3. Compile [rmnocase.c](./rmnocase.c), the generated header, bundled SQLite
   headers, and [rmnocase.rc](./rmnocase.rc) into the Windows DLL:

   ```cmd
   msbuild RMNOCASE_surrogate.vcxproj /t:Rebuild /p:Configuration=Release /p:Platform=x64
   ```

   The DLL is written to
   `out\windows\x64\Release\RMNOCASE_surrogate.dll`. This build consumes the
   existing generated header; it does not regenerate it.
4. Verify the built DLL and Python comparator against the recorded
   observations:

   ```powershell
   python -m unittest discover -s create-rmnocase_unicode.h -p 'test_*.py'
   ```

If no collation rules changed, skip header generation; rebuild and test the
existing source as needed. Only the compiled C extension and its generated
header are needed at runtime; Python and the experiment files are not.

#### Comparison method

For each comparison, the experiment inserts A, B, B, A with a common prefix
and ascending row IDs. Equal values remain in row-ID order; otherwise A and B
form separate groups. A deliberately reversed control confirms that
RootsMagic rebuilt the index. The analysis verifies the index scan and test
row contents before recording results.

The initial prediction is the **Python approximation**, not RootsMagic.
RootsMagic's results come from rebuilding the disposable database's index
and reading its order. Mismatches are reviewed and any supported corrections
are encoded manually in the approximation; the saved observations are
regression inputs, not automatic collation rules.

The project is distributed under the [MIT license](./LICENSE.txt).

## How `rmnocase_unicode.h` was created

1. **Maintain the approximation.** [insert_test_data.py](./create-rmnocase_unicode.h/insert_test_data.py)
   defines case-fold, normalization, and mark exceptions based on the
   combined RootsMagic observations.
2. **Generate the header.** With Python using Unicode 17.0.0, run:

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
3. **Build and verify.** Rebuild the extension and run the regression tests
   described above. [rmnocase.c](./rmnocase.c) includes the generated tables
   in the DLL, so neither Python nor the observation files are needed at
   runtime.
