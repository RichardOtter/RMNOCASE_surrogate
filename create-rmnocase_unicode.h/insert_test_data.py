"""
Insert comprehensive test data into PlaceTable for RMNOCASE collation analysis.
This creates diverse Unicode test cases to understand RM's collation behavior.

The RMNOCASE implementation is an approximation, not the RootsMagic collation.
Close the database in RootsMagic before running this script. Use a disposable
test database and rebuild its indexes in RootsMagic after insertion.
"""

import sqlite3
import unicodedata
from pathlib import Path

# Database path
DB_PATH = str(Path(__file__).with_name("RM_12.0.0-win64 New-empty.rmtree"))

# Comprehensive test data for RMNOCASE collation analysis
TEST_DATA = [
    # Basic ASCII - case variations
    "apple",
    "Apple",
    "APPLE",
    "apples",
    
    # Accented characters - same base letter, different accents
    "café",
    "Café",
    "CAFÉ",
    "cafe",
    "Cafe",
    
    # Various accented characters
    "naïve",
    "Naïve",
    "résumé",
    "Résumé",
    "zoë",
    "Zoë",
    
    # Other languages with diacritics
    "müller",
    "Müller",
    "MÜLLER",
    "muller",
    "Łódź",
    "łódź",
    "Åland",
    "åland",
    "Ångström",
    "ångström",
    "Ørsted",
    "ørsted",
    "Østersund",
    "østersund",
    
    # Special character combinations
    "O'Brien",
    "o'brien",
    "O'BRIEN",
    "obrien",
    "Smith-Jones",
    "smith-jones",
    "SMITH-JONES",
    "smithjones",
    
    # Numbers and ordinals
    "1st",
    "2nd",
    "3rd",
    "10th",
    "21st",
    "100th",
    "1",
    "2",
    "10",
    "21",
    "100",
    
    # Mixed case and accents
    "LjUbLjAnA",
    "LJUBLJANA",
    "ljubljana",
    "Ljubljana",
    
    # German umlauts
    "äöü",
    "ÄÖÜ",
    "aou",
    
    # French accents
    "àâäæéèêëïîôœùûüç",
    "ÀÂÄÆÉÈÊËÏÎÔŒÙÛÜÇ",
    
    # Spanish accents
    "áéíóú",
    "ÁÉÍÓÚ",
    
    # Portuguese
    "ãõ",
    "ÃÕ",
    
    # Scandinavian
    "ø",
    "Ø",
    "æ",
    "Æ",
    "å",
    "Å",
    
    # Polish
    "ł",
    "Ł",
    "ń",
    "Ń",
    "ś",
    "Ś",
    "ź",
    "Ź",
    "ż",
    "Ż",
    "ą",
    "Ą",
    "ę",
    "Ę",
    "ó",
    "Ó",
    
    # Duplicates with different normalization (combining marks vs precomposed)
    "é",  # precomposed U+00E9
    "e\u0301",  # e + combining acute U+0301
    
    # More complex examples
    "Montréal",
    "montreal",
    "MONTRÉAL",
    "Montreal",
    
    "Zürich",
    "zurich",
    "ZÜRICH",
    "Zurich",
    
    "München",
    "munchen",
    "MÜNCHEN",
    "Munchen",
    
    # Edge cases
    "",  # empty string
    " ",  # space
    "  ",  # multiple spaces
    "a",  # single character
    "A",
    
    # Numbers with letters
    "123abc",
    "abc123",
    "123ABC",
    "ABC123",
    
    # Special characters
    "@symbol",
    "#hash",
    "$dollar",
    "%percent",
    "&and",
    "*star",
    
    # Ligatures (if supported)
    "ﬁnale",  # fi ligature
    "finale",  # regular fi
    "ﬂoor",   # fl ligature
    "floor",  # regular fl
]

# RootsMagic left these capital letters unchanged in the recorded probes.
ROOTSMAGIC_CASEFOLD_IDENTITY = frozenset(
    "\u1c89\ua7cb\ua7cc\ua7ce\ua7d2\ua7d4\ua7da\ua7dc"
).union(map(chr, range(0x10D50, 0x10D66)), map(chr, range(0x16EA0, 0x16EB9)))

# RootsMagic retained these marks and did not reorder them with adjacent marks.
ROOTSMAGIC_MARK_BOUNDARIES = frozenset(
    "\u0897\U00010efa\U00010efb\U00010efc"
    "\U000113ce\U000113cf\U000113d0\U000113d2\U000113e1\U000113e2"
    "\U00011b60\U00011b62\U00011b63\U00011b64\U00011b66\U00011f5a"
    "\U0001612d\U0001612e\U0001612f\U0001e5ee\U0001e5ef"
    "\U0001e6e3\U0001e6e6\U0001e6ee\U0001e6ef\U0001e6f5"
).union(
    *(map(chr, range(start, end)) for start, end in (
        (0x1ACF, 0x1ADE), (0x1AE0, 0x1AEC), (0x10D69, 0x10D6E),
        (0x113BB, 0x113C1), (0x1611E, 0x1612A),
    ))
)

# RootsMagic did not decompose these characters in the recorded probes.
ROOTSMAGIC_NFD_IDENTITY = frozenset(
    "\U000105c9\U000105e4\U00011383\U00011385\U0001138e\U00011391"
    "\U000113c5\U000113c7\U000113c8"
).union(map(chr, range(0x16121, 0x16129)), map(chr, range(0x16D68, 0x16D6B)))

# RootsMagic ignored this spacing mark in the recorded probes.
ROOTSMAGIC_EXTRA_NONSPACING = frozenset("\U0001171e")


def rmnocase_key(value):
    """Approximate the observed case- and accent-insensitive ordering."""
    folded = "".join(
        char if char in ROOTSMAGIC_CASEFOLD_IDENTITY else char.casefold()
        for char in value
    )
    segments = []
    start = 0
    for index, char in enumerate(folded):
        if char in ROOTSMAGIC_MARK_BOUNDARIES or char in ROOTSMAGIC_NFD_IDENTITY:
            segments.append(unicodedata.normalize("NFD", folded[start:index]))
            segments.append(char)
            start = index + 1
    segments.append(unicodedata.normalize("NFD", folded[start:]))
    return "".join(
        char for segment in segments for char in segment
        if char in ROOTSMAGIC_MARK_BOUNDARIES or (
            unicodedata.category(char) != "Mn" and char not in ROOTSMAGIC_EXTRA_NONSPACING
        )
    )


def rmnocase(a, b):
    """Compare using an approximation of RootsMagic's RMNOCASE."""
    a, b = rmnocase_key(a), rmnocase_key(b)
    return (a > b) - (a < b)


def insert_test_data():
    """Insert test data into PlaceTable."""
    conn = None
    try:
        # Connect to database
        conn = sqlite3.connect(DB_PATH)
        conn.create_collation("RMNOCASE", rmnocase)
        cursor = conn.cursor()
        
        print(f"Connected to database: {DB_PATH}")
        print("Close this database in RootsMagic before running the insert.")
        print("Using an approximate RMNOCASE; rebuild indexes in RootsMagic after insertion.")
        print(f"Inserting {len(TEST_DATA)} test records...\n")

        cursor.execute("BEGIN IMMEDIATE")
        cursor.execute("REINDEX RMNOCASE")
        
        # Insert each test place
        for idx, place_name in enumerate(TEST_DATA, 1):
            cursor.execute(
                """INSERT INTO PlaceTable
                   (PlaceType, Name, Abbrev, Normalized, Latitude, Longitude,
                    LatLongExact, MasterID, Note, Reverse, fsID, anID, UTCModDate)
                   VALUES (0, ?, '', '', 0, 0, 0, 0, '', ?, 0, 0,
                           julianday('now') - 2415018.5)""",
                (place_name, place_name)
            )
        
        conn.commit()
        print(f"Successfully inserted {len(TEST_DATA)} records.")
        
        # Verify insertion
        cursor.execute("SELECT COUNT(*) FROM PlaceTable")
        total = cursor.fetchone()[0]
        print(f"Total records in PlaceTable: {total}")
        
        # Show first 20 records
        print("\nFirst 20 records as inserted:")
        cursor.execute("SELECT PlaceID, Name FROM PlaceTable LIMIT 20")
        for place_id, name in cursor.fetchall():
            print(f"  {place_id}: {name!r}")
        
        conn.close()
        conn = None
        print("\nDatabase closed.")
        print("\nNext steps:")
        print("1. Open the database in RootsMagic")
        print("2. Have RootsMagic 'Rebuild Indexes' (Tools > Database Tools)")
        print("3. Run query_sorted_data.py to see RM's sort order")
        
    except sqlite3.Error as e:
        print(f"Database error: {e}")
        return False
    finally:
        if conn is not None:
            conn.close()
    
    return True

if __name__ == "__main__":
    if not insert_test_data():
        raise SystemExit(1)
