# Changelog

## 0.2.4 (unreleased)

### Added

- Type hints are complete and checked with `mypy --strict`, and the package
  ships `py.typed`, so type checkers use them. Border attributes on
  `TableStyle` accept a `BoxChars` member or a plain string, as the custom
  style examples always did.
- Tests run in CI on Linux for Python 3.10 to 3.14, and on Windows and macOS
  for 3.10 and 3.14, with the adapter and export dependencies installed.
- A logo and icon. The README is now the documentation's home page, and the
  changelog is part of the documentation.

### Changed

- `ColDefList` raises `TypeError` instead of `ValueError` when given something
  other than a format string or `ColDef`, as does a table that isn't a list of
  lists. These signal a mistake in the calling code; `InvalidColDefError` for a
  bad format string is still a `ValueError`.
- `DocxStyle` ignores only a missing or non-table `table_style_name`, instead of
  any error while setting it.
- The code passes ruff's current default rules.

## 0.2.3 (2026-12-08)

### Fixed

- Markdown cells containing `|` or line breaks no longer break the table. Pipes are
  escaped and line breaks become `<br>`.
- Markdown cells no longer wrap, since each wrapped line became a separate table
  row. Columns grow to fit their content, even past an explicit width or
  `table_width`. Use the `T` flag to truncate instead.
- Columns containing multi-line cells are sized to the longest line instead of the
  combined length of all lines. The `T` flag truncates each line separately.
- Cells with a trailing line break, or with whitespace wider than the column, no
  longer misalign the row.
- Emoji, East Asian characters and combining accents no longer misalign tables.
  Widths are measured in terminal columns instead of characters. A two-column
  character still overflows a column that is only one wide.
- Invalid format strings raise `InvalidColDefError`, as documented and as f-strings
  do. Previously the part that wasn't understood was ignored, so a typo could
  silently print wrong values. Check existing format strings when upgrading.
- The documentation no longer shows format strings that never worked, or outdated
  output.

Formatting:

- Fill characters (`*>10.2f`), zero padding (`08.2f`) and `=` alignment work. They
  were ignored, and a fill character also disabled the rest of the format.
- `none_text` is shown as is, without applying the column's format to it.
- Tabs are expanded to spaces, so they no longer misalign tables.
- A value with an inner-aligned prefix or suffix keeps its own alignment when the
  column has no width, and no longer wraps when its column is narrowed.
- A postprocessor that returns `None` leaves the text unchanged instead of raising.

Text tables:

- `ASCIIStyle` no longer uses Unicode borders for tables without a header or with
  separated rows.
- `get_table_row` fits rows to the terminal width, as documented. It and
  `get_table_header` accept any sequence, and a `ColDefList` can be reused for rows
  of different lengths.
- The top border from `get_table_header` matches the header if `col_defs` is given.
- `ColDefList.extend`, `insert` and `+=` accept format strings.

Exports:

- Excel: text such as `01234`, `1_000`, `1,2` or a 16-digit number is no longer
  converted to a different number, and text starting with `=` is no longer turned
  into a formula. `none_text` is used, NumPy and `Decimal` numbers are stored as
  numbers, and zero padding is kept. The `f` format without a precision shows six
  decimals.
- Excel: control characters, NaN, infinity, dates with a time zone and very wide
  columns no longer raise or produce a damaged file.
- OpenDocument: booleans are stored in the attribute that the format requires.
  Line breaks and repeated spaces are kept.
- RTF: accented characters, emoji and other non-ASCII text are written correctly, and
  line breaks are kept.
- Word and OpenDocument: control characters no longer raise or damage the file.
- Prefixes and suffixes are no longer added to empty cells, and the `S` flag applies
  to all exports.
- `export_table` can write text formats to binary files, and passes the same
  arguments to a style's `render_table` as `get_table` does.

Adapters:

- `from_dataframe` no longer converts integers to floats when a Pandas DataFrame has
  both. Missing Pandas values become `None`. `include_index` works for Polars.
- `from_models` supports attrs classes with slots, which is the attrs default.
- `from_sql` and `from_numpy` return columns in the order given by `columns`.

### Added

- The MIT license text is included in the repository and the package.

## 0.2.2 (2026-12-08)

Bug fixes. A few of them change how existing tables look or behave; see
"Behavior changes" below.

### Fixed

- Tables too wide for `table_width` or the terminal no longer raise `ValueError`.
  Columns shrink to fit: auto-fill (`A`) columns first, then content-sized columns
  (widest first), then columns with an explicit width. If the table can't fit even
  at the minimum column width, it is rendered wider than requested.
- Rows of different lengths, and headers longer than the rows, no longer raise
  `IndexError`. Short rows are padded with empty cells and extra headers are
  dropped.
- Empty generators, rows without cells, and `export_table([])` no longer raise.
- NumPy arrays can be passed directly as `value_rows` and `header_row`.
- Without a header row, the first row is sized by its formatted value, so it no
  longer wraps unexpectedly. The same applies to `get_table_row`.
- Headers line up with their columns when `header_defs` is used.
- Markdown tables without a header row get the blank header that Markdown requires.
- The `S` (strict) flag works in format strings. It was previously ignored.
- `get_table` and `export_table` no longer modify the `ColDef` objects passed to
  them, so these can be reused for other tables.
- `export_table` accepts a generator for `col_defs`.
- The documented preprocessor and postprocessor signatures are correct.

### Behavior changes

- Code that caught `ValueError` to detect a table that doesn't fit needs another
  check, since it is no longer raised.
- When a table is too wide, the widest columns now share the shrinking. Previously
  a single column took all of it.
- Columns with the `S` flag now raise on values that can't be formatted, and on
  errors in their preprocessor or postprocessor. Empty (`None`) cells never raise.
- Only alignment in `header_defs` has any effect, as documented. Headers without an
  alignment are centered instead of left-aligned.

## 0.2.1 (2025-11-16)

- Spaces are no longer stripped automatically, as this broke formatting rules.
- Documentation updates.

## 0.2.0 (2025-11-16)

- Data adapters for easy data transformation (experimental).
- Document styles for export to spreadsheets and word processors (experimental).
- Expanded documentation and tests.

## 0.1.0 (2025-11-14)

- Initial release.
