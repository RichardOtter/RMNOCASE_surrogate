RMNOCASE_surrogate.dll

https://github.com/RichardOtter/RMNOCASE_surrogate/releases/

This project provides a SQLite extension that registers a collation named
`RMNOCASE`. It approximates the private collation used by RootsMagic in 
RootsMagic v12.1.3 x64 Windows for name fields; it is **not** the
RootsMagic implementation.


Created with the help of Copilot AI with 
the goal of matching the SQLite collation of RMNOCASE by RootsMagic Inc.
All assigned Unicode characters have been tested for sorting.
It is not proven identical for all strings, RootsMagic versions, or platforms.


Using RMNOCASE_surrogate.dll however, has not required reindexing after reopening
a RM database in RM after extensive updating of RMNOCASE indexed columns. This is
confirmed by running the Integrity check tool after opening an updated database.

Again, RMNOCASE_surrogate is not proven to be the same as RMNOCASE, but for my
data any differences have not triggered the index mis-match problem.

A conservative approach is to recommend that the RMNOCASE_PATH be set to
RMNOCASE_surrogate.dll and when the changed file is opened in RootsMagic, the
user should run the database tool "Integrity check". If there is anything listed
besides "Integrity check results: ok", then run the Rebuild indexes tool.


MD4                                 size            name
8a9c4734a61ca0b6df1ba3af9a8970a0	446,464 bytes	RMNOCASE_surrogate.dll
65090bd799ccda9c3d67895923977ae4	351,776 bytes	RMNOCASE_surrogate.so
82755e52a431d9c9ce7070a6eb507b2a	707,744 bytes	RMNOCASE_surrogate.dylib

