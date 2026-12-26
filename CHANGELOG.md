# Changelog

## 0.1.8 (2026-12-27)

- In a semicolon file with decimal commas, a column with a period, as in `1.234`, stays text,
  and so does `1,234` when nothing else in the file shows a decimal comma.
- Codes such as `1D5` and `0x1A` stay text.
- `apply` with `types` keeps the storage type of a variable whose values would change, and names the variable.
- Labels and characteristics keep Windows line breaks.
- `replace` finds `files()` and `include()` inside the deposit through links and in other letter
  case, and binary data stops the command before the earlier deposit is cleared.
- In Stata, `to()`, `files()`, `folder()`, and `include()` accept a path that begins with `~`, and
  a path with a dollar sign followed by a letter is rejected.
- Standard deviations of very large and very small numbers are written.

## 0.1.7 (2026-12-27)

- `replace` leaves in place the files that you added to a deposit folder, and stops
  before it deletes anything when the new deposit would write a file of the same name, in all three languages.
- `include()` accepts file names that contain spaces.
- A one-column csv keeps the rows with a missing value in R and Python too.
- Datasets whose names differ only in upper and lower case get distinct names in R and
  Python too, and `deposit_apply()` checks each `new_name`.

## 0.1.6 (2026-12-27)

These changes are in the Stata command.

- `datadeposit` keeps the file name and the changed-data flag of the data in memory, so a
  later `save, replace` writes to your own file.
- `replace` checks `files()`, `folder()`, and `include()` before it clears the earlier deposit,
  and stops when one of those files is inside it.
- Datasets whose names differ only in upper and lower case get distinct names.
- `datadeposit apply` can exchange the names of two variables, and it leaves the data
  unchanged when a table entry cannot be applied.
- Doubles from 1e19 up to 1e20 are written with 17 digits, and a one-column csv keeps the rows
  with a missing number.

## 0.1.5 (2026-12-26)

- SPSS `.sav` files can be deposited from Stata, by name or in folder mode.
- `datadeposit verify` in Stata returns `r(ok)`, `r(files_bad)`, and `r(roundtrip_ok)` when it
  finds a problem as well as when every check passes.
- On Windows, the Stata command runs its check for R through `cmd`.

## 0.1.4 (2026-12-25)

- In text files, a column of whole numbers beyond 2^53, such as 19-digit IDs, stays text
  with every digit, in all three languages. A note names the column.
- Folder mode skips `.rds`, Parquet, and compressed files that the language cannot read,
  and prints the reason, in all three languages.
- The receipt and the returned `formats` list only the formats written for every dataset,
  in all three languages.

## 0.1.3 (2026-12-11)

- The Stata receipt and `r(formats)` list only the formats written for every dataset. The
  Python receipt adds a note for `rds`.

## 0.1.2 (2026-11-14)

- Files with the same name stem are allowed in one deposit: `cars.dta` and `cars.csv` become
  `cars` and `cars_2`.

## 0.1.1 (2026-11-12)

- A deposit with no `to()` goes to the working directory in all three languages. A new
  version of a loaded deposit goes beside its parent.
- The Stata setup script reads files with more than 2,500 columns, and says what to do when
  a file has more variables than `maxvar` allows.
- `MANIFEST.json` has sha256 hashes on every supported Stata version.
- The Python setup script restores exact values with every version of pandas.

## 0.1.0 (2026-11-09)

First release of the Stata, R, and Python packages and of deposit specification 1.0.

- `datadeposit` (create), `use`, `verify`, `codebook`, and `apply` in all three languages,
  writing the same folder: csv, dta, and rds copies (xlsx and sav optional), metadata
  tables, Markdown, Excel, and DDI 2.5 codebooks, a Frictionless datapackage.json, a
  README, and a MANIFEST.json with sha256 hashes.
- Setup scripts that rebuild the labelled data from the csv in base Stata 16, base R, and
  Python with pandas.
- Characteristics, notes, label languages, shared value label sets, labelled extended
  missing codes, and variable labels of any length carried between languages. Extended
  missing codes are stored inside the missing value in R and Python, so they stay with
  their rows.
- Exact round trips for doubles and floats, including a correction for base R's csv reader.
- Source files recognized by content: delimited text with any common delimiter or
  encoding, gzipped text, Stata, Excel, and SPSS files, whatever the extension. Folder
  mode deposits every table that matches `pattern()` (`*.dta` by default) and lists what
  it skipped and why.
- A size check (5 GB by default) with the `lean`, `nodata`, `allowlarge`, and
  `onlarge(lean)` choices.
- Version lineage: a deposit made from `datadeposit use` data records its parent.
- Messages that give the fix when R, pandas, openpyxl, writexl, or a recent Stata is
  missing, and recovery from a deposit that was interrupted.
