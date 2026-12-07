# sdn-flatfile-check

Catch the column, width, null-token, remark-overflow and alias traps in SDN-style flat files before a parser trips on them.

[![Checks](https://github.com/bde-labs/sdn-flatfile-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/sdn-flatfile-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies):

```sh
# Run without installing
uvx --from git+https://github.com/bde-labs/sdn-flatfile-check sdn-flatfile-check path/to/bad

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/sdn-flatfile-check
sdn-flatfile-check path/to/bad

# Or clone the repository and run the module on the bundled synthetic samples
git clone https://github.com/bde-labs/sdn-flatfile-check.git && cd sdn-flatfile-check
python3 -B -m sdn_flatfile_check samples/bad
python3 -B -m sdn_flatfile_check --join --ascii samples/clean
bash check
```

Output of `python3 -B -m sdn_flatfile_check samples/bad` (exit code 1) (findings trimmed; the full run prints info lines as well):

```text
sdn.csv:1 shape error: the first row looks like a header (its first cell is not an integer); the format has no header row
sdn.csv:4 shape error: ent_num is a duplicate
sdn.csv:5 shape error: row has 4 columns, expected 12
add.csv:2 links error: ent_num is not an id in sdn.csv
alt.csv:1 links error: alt_type is not one of aka, fka, nka
sdn.xml:- aliases error: the uids differ from the sdn.csv ids (1 only in the XML, 1 only in the CSV)
files: 4, findings: 8 errors, 3 warnings, 3 infos
```

A file-format checker for made-up sets of files in the layout of the legacy flat-file downloads of a public sanctions list (OFAC's `SDN.CSV`, `ADD.CSV`, `ALT.CSV`, `SDN_COMMENTS.CSV` and an optional XML twin). It lists the ways a set breaks the published format or trips a common parser. It only reads files. It does not match names, does not screen anyone, and is not legal, compliance or financial advice: nothing here decides whether a person or company is sanctioned, and the real files and OFAC's own documentation govern. It is an engineering demo on invented records; no real list entry, name or file is in this folder. Python 3.9 or later, standard library only.

## Use

Run from this folder:

    python3 -B -m sdn_flatfile_check samples/clean
    python3 -B -m sdn_flatfile_check --join --ascii --json samples/bad
    bash check

`DIR` holds `sdn.csv`, `add.csv` and `alt.csv`, and optionally `sdn_comments.csv` and `sdn.xml` (names matched without regard to case). Output: one line per finding, `FILE:ROW CHECK-ID SEVERITY: message` (`-` for a whole-file finding), then `files: N, findings: E errors, W warnings, I infos`; `--json` gives one document. `--join` prints the joined text of each long remark; `--ascii` makes bytes above 0x7F an error. Exit 1 if any finding is an `error`, else 0; 2 for bad usage, a missing or unreadable required file, or a file over 64,000,000 bytes. Messages show counts, lengths and row numbers, never a cell value (except the joined remark under `--join`).

## Format facts (OFAC data specification dated 2023-09-25)

No header row; text values quoted with `"`; the null token is `-0-` (the real files write it with a trailing space; both spellings are accepted and the one used is reported). SDN has 12 columns (text widths 350, 12, 200, 200, 8, 25, 14, 8, 40, 150 and 1000 for `Remarks`), ADD 6 (`Address` 750, city 116, `Country` 250, `Add_remarks` 200), ALT 5 (`alt_type` 8, `alt_name` 350, `alt_remarks` 200), SDN_COMMENTS 2. A `Remarks` value cut at 1000 characters continues in SDN_COMMENTS.

## Checks

- `shape`: wrong column count; a header-looking first row; a non-integer or duplicate id; a value over its width; a final `0x1A` after the last line break is an `info` (strip it before parsing), a `0x1A` anywhere else an error; null spelling reported, a warning when both occur in one file.
- `links`: an ADD, ALT or SDN_COMMENTS id that is not in SDN is an error; an SDN id with no ADD row a warning; `alt_type` outside `aka`, `fka`, `nka` an error; a null `SDN_Type` is a warning when the XML twin says `Entity` (null means entity) and an error when it says anything else.
- `spillover`: a remark of exactly 1000 characters needs exactly one overflow row; an overflow row for a shorter remark, or a remark over 1000, is an error; with `--join` a warning when the cut falls inside a word.
- `aliases` (needs the XML twin): the XML uids must equal the SDN ids; the ALT row count must equal the strong aliases in the XML; the weak alias count is an `info`; a warning when `alt.csv` holds a weak alias by name (the XML alias name is its `lastName`, or `lastName, firstName`, compared without regard to case).

## Facts not checked

- The Advanced XML format, the fixed-width `.ff` files, delta files and the Consolidated list are out of scope; nothing is downloaded.
- Whether OFAC intends the trailing space in `-0- `; the real publication date of any file set; counts in the real files (observed Nov 27 and Dec 1, 2026, for reading only, never used by a test).

## Contributing

Bug reports, new synthetic samples and rule corrections with a cited source are welcome.
Open an issue at https://github.com/bde-labs/sdn-flatfile-check/issues or start a thread at https://github.com/bde-labs/sdn-flatfile-check/discussions.
Run `bash check` before you send a pull request; it must exit 0.
