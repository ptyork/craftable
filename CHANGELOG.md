# Changelog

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
