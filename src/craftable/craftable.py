import re
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, replace
from os import get_terminal_size
from pathlib import Path
from typing import IO, TYPE_CHECKING, Any, SupportsIndex, TypeAlias, cast, overload

if TYPE_CHECKING:  # typing_extensions is not a runtime dependency
    from typing_extensions import Self

from .styles.no_border_screen_style import NoBorderScreenStyle
from .styles.table_style import TableStyle
from .text_width import cut_text, text_width, wrap_text

# Styles are never modified while drawing a table, so one default is shared.
_DEFAULT_STYLE = NoBorderScreenStyle()


class InvalidTableError(ValueError): ...


class InvalidColDefError(ValueError): ...


# fn(value, row, col_idx)
PreprocessorCallback: TypeAlias = Callable[[Any, list[Any], int], Any]
PreprocessorCallbackList: TypeAlias = Iterable[PreprocessorCallback | None]

# fn(original, text, row, col_idx)
PostprocessorCallback: TypeAlias = Callable[[Any, str, list[Any], int], str]
PostprocessorCallbackList: TypeAlias = Iterable[PostprocessorCallback | None]

###############################################################################
# get_term_width
###############################################################################

MAX_REASONABLE_WIDTH = 120


def get_term_width(max_term_width: int = MAX_REASONABLE_WIDTH) -> int:
    try:
        term_width = get_terminal_size().columns
    except (OSError, ValueError):  # Not attached to a terminal
        return max_term_width
    if max_term_width == 0:
        max_term_width = 9999
    return min(max_term_width, term_width)


###############################################################################
# FormatSpec
###############################################################################

_FORMAT_SPEC_PATTERN = re.compile(
    r"((?P<prefix_align>[<>])?(?P<prefix>[^<>]+)?\()?"
    r"((?P<fill>.)?(?P<align>[<>=^]))?"
    r"(?P<sign>[+\- ])?"
    r"(?P<alternate>[z#])?"
    r"(?P<zero>0)?"
    r"(?P<width>\d+)?"
    r"(?P<grouping_option>[_,])?"
    r"(?P<precision>\.\d+)?"
    r"(?P<type>[bcdeEfFgGnosxX%])?"
    r"(?P<table_config>[ATS]+)?"
    r"(\)(?P<suffix_align>[<>])?(?P<suffix>.+)?)?"
)


@dataclass
class FormatSpec:
    fill: str = ""
    align: str = ""
    sign: str = ""
    alternate: str = ""
    zero: str = ""
    width: int = 0
    grouping: str = ""
    precision: str = ""
    type: str = ""

    def __str__(self) -> str:
        width_str = str(self.width) if self.width > 0 else ""
        return (
            f"{self.fill}{self.align}{self.sign}{self.alternate}"
            f"{self.zero}{width_str}{self.grouping}"
            f"{self.precision}{self.type}"
        )


###############################################################################
# ColDef
###############################################################################


@dataclass
class ColDef:
    width: int = 0
    align: str = "<"
    prefix: str = ""
    prefix_align: str = ">"
    suffix: str = ""
    suffix_align: str = "<"
    auto_fill: bool = False
    truncate: bool = False
    strict: bool = False
    format_spec: FormatSpec | None = None
    preprocessor: PreprocessorCallback | None = None
    postprocessor: PostprocessorCallback | None = None
    none_text: str = ""
    escape_text: Callable[[str], str] | None = None

    def copy(self) -> "ColDef":
        """Return an independent copy, including the format spec."""
        return replace(
            self, format_spec=replace(self.format_spec) if self.format_spec else None
        )

    def set_width(self, value: int) -> None:
        self.width = value
        spec = self.format_spec
        if spec:
            room = max(0, value - text_width(self.prefix) - text_width(self.suffix))
            if (
                self.prefix_align == "<"
                or self.suffix_align == ">"
                or spec.fill
                or spec.align == "="
            ):
                # The format spec pads the value to the full width of the cell
                spec.width = room
            else:
                # Zero padding goes no further than the width that was asked for
                spec.width = min(spec.width, room)

    def _apply_spec(self, value: Any) -> str:
        """Format a value with the format spec, like format(value, spec)."""
        spec = self.format_spec
        if not spec:
            return f"{value}"
        if spec.width and isinstance(value, str) and not value.isprintable():
            lines = value.splitlines()
            if len(lines) > 1:
                return "\n".join(self._apply_spec(line) for line in lines)
        text = f"{value:{spec}}"
        if spec.width and (extra := text_width(text) - len(text)):
            # format() pads by character count, so adjust for wide characters
            text = f"{value:{replace(spec, width=max(0, spec.width - extra))}}"
        elif spec.zero and spec.grouping and len(text) == spec.width + 1:
            # Python adds a zero rather than start with a separator: f"{42:04,}"
            text = f"{value:{replace(spec, width=max(0, spec.width - 1))}}"
        return text

    def format_value(self, value: Any) -> str:
        """Format a value including prefix and suffix, without fitting it to a cell."""
        if value is None:
            return self.none_text
        try:
            text = self._apply_spec(value)
        except Exception:
            # On failure, fall back to string unless strict mode
            if self.strict:
                raise
            text = str(value)
        return f"{self.prefix}{text}{self.suffix}"

    def format(self, value: Any) -> str:
        text = self.format_value(value)
        if "\t" in text:
            text = text.expandtabs()
        if self.escape_text:
            text = self._escape(text, self.escape_text)
        if text.isprintable():  # No line breaks
            return self.format_text(text)
        return "\n".join(self.format_text(line) for line in text.splitlines() or [""])

    def _escape(self, text: str, escape: Callable[[str], str]) -> str:
        """Escape text. If truncating, do it here to avoid cutting an escape in half."""
        escaped = escape(text)
        if self.truncate and 0 < self.width < text_width(escaped):
            end = self.width - 1
            while end > 0 and text_width(escape(cut_text(text, end))) >= self.width:
                end -= 1
            escaped = escape(cut_text(text, end)) + "…"
        return escaped

    # ------------------------------------------------------------------
    # Processor helpers
    # ------------------------------------------------------------------
    def preprocess(self, value: Any, row: list[Any], col_idx: int) -> Any:
        """Apply the column's preprocessor callback if present.

        On failure, returns the original value, or raises if the column is
        strict and the cell is not empty (None).
        """
        if self.preprocessor and callable(self.preprocessor):
            try:
                return self.preprocessor(value, row, col_idx)
            except Exception:
                if self.strict and value is not None:
                    raise
                return value
        return value

    def postprocess(
        self, original_value: Any, text: str, row: list[Any], col_idx: int
    ) -> str:
        """Apply the column's postprocessor callback if present.

        Runs after width sizing, wrapping and alignment. Should not
        alter the displayed width. On failure, returns the original text, or
        raises if the column is strict and the cell is not empty (None).
        """
        if self.postprocessor and callable(self.postprocessor):
            try:
                result = self.postprocessor(original_value, text, row, col_idx)
                return text if result is None else str(result)
            except Exception:
                if self.strict and original_value is not None:
                    raise
                return text
        return text

    def format_text(self, text: str) -> str:
        if self.truncate and 0 < self.width < text_width(text):
            text = cut_text(text, self.width - 1) + "…"

        width = self.width
        if not text.isascii():
            # Padding goes by character count, so adjust for wide characters
            width -= text_width(text) - len(text)
        if self.align == "^":
            text = text.center(width)
        elif self.align == ">":
            text = text.rjust(width)
        else:
            text = text.ljust(width)

        return text

    @staticmethod
    def parse(text: str) -> "ColDef":
        match = _FORMAT_SPEC_PATTERN.fullmatch(text)
        if not match:
            raise InvalidColDefError(f"Invalid format specifier for column: {text!r}")
        spec = match.groupdict()
        # Use .get() with default instead of ternary expressions
        prefix = spec.get("prefix") or ""
        prefix_align = spec.get("prefix_align") or ""
        fill = spec.get("fill") or ""
        align = spec.get("align") or ""
        sign = spec.get("sign") or ""
        alternate = spec.get("alternate") or ""
        width = int(spec["width"]) if spec.get("width") else 0
        # Without a width there is nothing to pad, as in "0.2f"
        zero = (spec.get("zero") or "") if width else ""
        grouping = spec.get("grouping_option") or ""
        precision = spec.get("precision") or ""
        type_ = spec.get("type") or ""
        suffix_align = spec.get("suffix_align") or ""
        suffix = spec.get("suffix") or ""

        auto_size = False
        truncate = False
        strict = False

        table_config = spec["table_config"]
        if table_config:
            if "A" in table_config:
                auto_size = True
            if "T" in table_config:
                truncate = True
            if "S" in table_config:
                strict = True

        format_spec = FormatSpec(
            fill=fill,
            align=align,
            sign=sign,
            alternate=alternate,
            zero=zero,
            grouping=grouping,
            precision=precision,
            type=type_,
        )

        # The cell takes care of alignment, unless padding goes inside of the prefix
        # or suffix, or isn't done with spaces
        if prefix_align == "<" or suffix_align == ">" or fill or zero or align == "=":
            if width:
                format_spec.width = max(
                    0, width - text_width(prefix) - text_width(suffix)
                )
        else:
            format_spec.align = ""

        if align == "=":
            align = ""  # Only has a meaning in the format spec

        return ColDef(
            prefix=prefix,
            prefix_align=prefix_align,
            suffix=suffix,
            suffix_align=suffix_align,
            width=width,
            align=align,
            auto_fill=auto_size,
            truncate=truncate,
            strict=strict,
            # A format spec that is just a width is dropped, to avoid
            # inadvertently right-aligned numbers.
            format_spec=None
            if replace(format_spec, width=0) == FormatSpec()
            else format_spec,
        )


###############################################################################
# ColDefList
###############################################################################


def _shrink(cols: list[ColDef], space: int, floor: int) -> None:
    """Narrow the widest columns first until they fit in space, never below floor."""
    if sum(c.width for c in cols) <= space:
        return
    # No column can end up wider than space, so don't count down from a huge cell
    cap = max(floor, min(space, max((c.width for c in cols), default=0)))
    while cap > floor and sum(min(c.width, cap) for c in cols) > space:
        cap -= 1
    spare = space - sum(min(c.width, cap) for c in cols)
    for col in cols:
        if col.width > cap:
            col.set_width(cap + (spare > 0))
            spare -= 1


class ColDefList(list[ColDef]):
    """
    A list of ColDef objects.
    """

    def __init__(self, iterable: Iterable[str | ColDef] | None = None) -> None:
        super().__init__()
        if iterable is not None:
            for val in iterable:
                self.append(val)
        self._adjusted = False

    @overload
    def __setitem__(self, key: SupportsIndex, value: str | ColDef, /) -> None: ...

    @overload
    def __setitem__(self, key: slice, value: Iterable[str | ColDef], /) -> None: ...

    def __setitem__(
        self, key: SupportsIndex | slice, value: str | ColDef | Iterable[str | ColDef]
    ) -> None:
        if isinstance(key, SupportsIndex):
            if isinstance(value, str):
                super().__setitem__(key, ColDef.parse(value))
            elif isinstance(value, ColDef):
                super().__setitem__(key, value)
            else:
                raise TypeError("Column definition contain an invalid value")
        elif isinstance(key, slice) and isinstance(value, Iterable):
            values = ColDefList(value)
            super().__setitem__(key, values)
        else:
            raise TypeError("Column definitions contain an invalid value")

    @overload
    def __getitem__(self, i: SupportsIndex) -> ColDef: ...

    @overload
    def __getitem__(self, i: slice) -> "ColDefList": ...

    def __getitem__(self, i: SupportsIndex | slice) -> "ColDef | ColDefList":
        if isinstance(i, slice):
            return ColDefList(super().__getitem__(i))
        return super().__getitem__(i)

    def __iter__(self) -> Iterator[ColDef]:
        return super().__iter__()

    def append(self, object: str | ColDef) -> None:
        super().append(self._to_col_def(object))

    def insert(self, index: SupportsIndex, object: str | ColDef) -> None:
        super().insert(index, self._to_col_def(object))

    def extend(self, iterable: Iterable[str | ColDef]) -> None:
        super().extend([self._to_col_def(val) for val in iterable])

    # Accepts format strings as well as ColDefs, which list.__add__ doesn't.
    def __iadd__(self, iterable: Iterable[str | ColDef]) -> "Self":  # type: ignore[override, misc]
        self.extend(iterable)
        return self

    @staticmethod
    def _to_col_def(object: str | ColDef) -> ColDef:
        if isinstance(object, str):
            return ColDef.parse(object)
        elif isinstance(object, ColDef):
            return object
        else:
            raise TypeError("Column definitions contain an invalid value")

    def as_list(self) -> list[ColDef]:
        """
        Convert to a native list, to avoid repeated __getitem__ overhead.
        """
        return list(self)

    @staticmethod
    def parse(specs: Iterable[str]) -> "ColDefList":
        """Parse a list of format spec strings into a ColDefList.

        This is a convenience for building per-column definitions from
        plain strings. Each spec is parsed via ColDef.parse().

        Example:
            specs = ["A", ">8.2f", "^10"]
            col_defs = ColDefList.parse(specs)

        Args:
            specs: Iterable of column definition strings.

        Returns:
            ColDefList: A list-like collection of ColDef objects.
        """
        col_defs = ColDefList()
        for s in specs:
            col_defs.append(ColDef.parse(s))
        return col_defs

    def adjust_to_table(
        self,
        table_data: list[list[Any]],
        table_width: int,
        style: TableStyle,
        has_header: bool = False,
        clear_cache: bool = False,
    ) -> None:
        max_cols = max((len(row) for row in table_data), default=0)

        # Skip if already adjusted, unless there are columns without a width because
        # this row is longer or definitions were changed
        if (
            self._adjusted
            and not clear_cache
            and len(self) >= max_cols
            and all(col_def.width for col_def in self.as_list()[:max_cols])
        ):
            return
        self._adjusted = True

        # ADD MISSING COL DEFS
        diff = max_cols - len(self)
        if diff:
            for _ in range(diff):
                self.append(ColDef())

        explicit = {i for i, c in enumerate(self) if c.width}

        # ADJUST WIDTHS OF FIELDS TO MATCH REALITY
        content_widths = []
        for col_idx in range(max_cols):
            col_def = self[col_idx]
            col_def.escape_text = style.escape_text
            if not col_def.width or not style.wrap_cells:
                max_width = 0
                is_header = has_header
                for row in table_data:
                    if is_header:
                        is_header = False
                        cell = str(row[col_idx]).expandtabs()
                        if style.escape_text:
                            cell = style.escape_text(cell)
                    else:
                        value = col_def.preprocess(row[col_idx], row, col_idx)
                        cell = col_def.format(value)
                        if col_def.truncate and col_def.width:
                            continue
                    lines = [cell] if cell.isprintable() else cell.splitlines()
                    for line in lines:
                        max_width = max(max_width, text_width(line))

                content_widths.append(max_width)
                if not col_def.width:
                    col_def.set_width(max_width)

            if col_def.width < style.min_width:
                col_def.set_width(style.min_width)

        if table_width:
            # There can be more definitions than columns
            cols = self.as_list()[:max_cols]
            self._fit_to_width(cols, table_width, style, explicit)

        # CELLS THAT CAN'T WRAP NEED ROOM FOR ALL OF THEIR CONTENT
        if not style.wrap_cells:
            for col_def, content_width in zip(self, content_widths):
                if col_def.width < content_width:
                    col_def.set_width(content_width)

    @staticmethod
    def _fit_to_width(
        cols: list[ColDef], table_width: int, style: TableStyle, explicit: set[int]
    ) -> None:
        """Grow auto-fill columns, or shrink columns, to match table_width."""
        padding_len = style.cell_padding * 2 * len(cols)
        border_len = len(str(style.values_left)) + len(str(style.values_right))
        delims_len = len(str(style.values_delimiter)) * (len(cols) - 1)
        non_text_len = padding_len + border_len + delims_len
        total_len = non_text_len + sum([c.width for c in cols])

        floor = max(1, style.min_width)
        space = table_width - non_text_len
        fill_cols = [c for c in cols if c.auto_fill]
        sized = [c for i, c in enumerate(cols) if not c.auto_fill and i not in explicit]
        fixed = [c for i, c in enumerate(cols) if not c.auto_fill and i in explicit]

        # Shrink content-sized columns first, explicit widths only as a last
        # resort. If even the floor does not fit, the table overflows.
        room = space - floor * len(fill_cols)
        if total_len - non_text_len - sum(c.width for c in fill_cols) > room:
            _shrink(sized, room - sum(c.width for c in fixed), floor)
            _shrink(fixed, room - sum(c.width for c in sized), floor)

        if fill_cols:
            remaining = space - sum(c.width for c in sized + fixed)
            share, extra = divmod(
                max(remaining, floor * len(fill_cols)), len(fill_cols)
            )
            for i, col in enumerate(fill_cols):
                col.set_width(share + (i < extra))

    @staticmethod
    def assert_valid_table(table: Any) -> None:
        if not isinstance(table, list):
            raise TypeError("Table data must be a list of rows")
        for row in table:
            if not isinstance(row, list):
                raise TypeError("Each row in a table must be a list of cells")

    @staticmethod
    def for_table(table: list[list[Any]]) -> "ColDefList":
        ColDefList.assert_valid_table(table)
        max_cols = max((len(row) for row in table), default=0)
        col_defs = ColDefList([ColDef() for _ in range(max_cols)])
        return col_defs


###############################################################################
# col_def helpers
###############################################################################


def _copy_col_defs(col_defs: Iterable[str] | Iterable[ColDef]) -> ColDefList:
    """Build a new ColDefList so that sizing never alters the caller's ColDefs."""
    return ColDefList(c.copy() if isinstance(c, ColDef) else c for c in col_defs)


def _copy_and_normalize(
    value_rows: Iterable[Iterable[Any]],
    header_row: Iterable[Any] | None,
    col_defs: Iterable[str] | Iterable[ColDef] | ColDefList | None = None,
    header_defs: Iterable[str] | Iterable[ColDef] | ColDefList | None = None,
) -> tuple[
    list[list[Any]], list[Any] | None, ColDefList | None, ColDefList | None, int
]:
    _value_rows: list[list[Any]] = [list(row) for row in value_rows]
    max_cols = max((len(row) for row in _value_rows), default=0)

    for row in _value_rows:
        row.extend([None] * (max_cols - len(row)))
        del row[max_cols:]

    _header_row: list[Any] | None = None
    header_cols = [] if header_row is None else [str(col) for col in header_row]
    if header_cols:
        _header_row = header_cols
        _header_row.extend([""] * (max_cols - len(_header_row)))
        del _header_row[max_cols:]

    _col_defs: ColDefList | None = None
    if col_defs:
        _col_defs = _copy_col_defs(col_defs)
        for _ in range(max_cols - len(_col_defs)):
            _col_defs.append(ColDef())
        del _col_defs[max_cols:]

    _header_defs: ColDefList | None = None
    if header_defs:
        _header_defs = ColDefList(header_defs)
        del _header_defs[max_cols:]

    return _value_rows, _header_row, _col_defs, _header_defs, max_cols


def _get_adjusted_col_defs(
    all_rows: list[list[Any]],
    style: TableStyle,
    col_defs: Iterable[str] | Iterable[ColDef] | ColDefList | None = None,
    table_width: int = 0,
    preprocessors: PreprocessorCallbackList | None = None,
    postprocessors: PostprocessorCallbackList | None = None,
    none_text: str = "",
    has_header: bool = False,
) -> ColDefList:
    # Normalize col_defs
    if not col_defs:
        _col_defs = ColDefList.for_table(all_rows)
    elif isinstance(col_defs, ColDefList):
        _col_defs = col_defs
    else:
        _col_defs = _copy_col_defs(col_defs)

    # Attach callbacks before width adjustment so preprocessors influence sizing
    if preprocessors:
        _pre_list = list(preprocessors)
        for i, col_def in enumerate(_col_defs):
            if i < len(_pre_list) and _pre_list[i] is not None:
                col_def.preprocessor = _pre_list[i]
    if postprocessors:
        _post_list = list(postprocessors)
        for i, col_def in enumerate(_col_defs):
            if i < len(_post_list) and _post_list[i] is not None:
                col_def.postprocessor = _post_list[i]

    # Apply None display setting across columns
    for col_def in _col_defs:
        if not col_def.none_text:
            col_def.none_text = none_text

    # Adjust column definitions to match table data
    _col_defs.adjust_to_table(all_rows, table_width, style, has_header=has_header)

    return _col_defs


def _generate_header_defs(
    header_row: Iterable[Any] | None,
    header_defs: Iterable[str] | Iterable[ColDef] | ColDefList | None,
    col_defs: ColDefList,
) -> ColDefList | None:
    # generate viable header definitions
    _header_defs = None
    if header_row:
        # generate default header defs if not supplied
        _header_defs = ColDefList()
        for col_def in col_defs:
            _header_defs.append(ColDef(width=col_def.width, align="^"))

        # if the defs are supplied, we only support alignment so just extract that
        if header_defs:
            for header_def, supplied in zip(_header_defs, ColDefList(header_defs)):
                if supplied.align:
                    header_def.align = supplied.align

    return _header_defs


###############################################################################
# get_table_row
###############################################################################


def _get_table_row(
    values: list[Any],
    col_defs: ColDefList,
    style: TableStyle = _DEFAULT_STYLE,
    table_width: int = 0,
    lazy_end: bool = False,
    is_header: bool = False,
) -> str:
    if not table_width and style.terminal_style:
        table_width = get_term_width()

    # Cache _col_defs to a native list. Even though ColDefList is a subclass of
    # list, it has method call overhead on each access. Using the "bare" list is
    # slightly faster, which adds up for large tables.
    _cached_col_defs = col_defs.as_list()

    col_count = len(values)

    formatted_values = []
    for col_idx in range(col_count):
        col_def = _cached_col_defs[col_idx]
        col_val = col_def.preprocess(values[col_idx], values, col_idx)
        text = col_def.format(col_val)
        formatted_values.append(text)

    all_col_lines = []
    for col_idx in range(col_count):
        col_lines = []
        col_def = _cached_col_defs[col_idx]
        text = formatted_values[col_idx]
        if len(text) == col_def.width and text.isascii() and text.isprintable():
            # Most cells: a single line that fits
            all_col_lines.append([text])
            continue
        split = text.splitlines()
        if not split:
            split = [""]
        for line in split:
            # Skip wrapping for cells that already fit (most of them)
            if text_width(line) > col_def.width:
                wrapped = wrap_text(line, col_def.width)
                if wrapped:
                    col_lines.extend(wrapped)
                else:
                    # Nothing but whitespace
                    col_lines.append("")
            else:
                # Line fits within width, no wrapping needed
                col_lines.append(line)
        # Append the collected lines for this column once
        all_col_lines.append(col_lines)

    max_rows = max((len(col) for col in all_col_lines), default=1)

    if max_rows == 1:
        # Single line per column; build a single row of cells
        row_cells = []
        for col_idx, (cell,) in enumerate(all_col_lines):
            col_def = _cached_col_defs[col_idx]
            if text_width(cell) != col_def.width:
                # Wrapping trimmed trailing whitespace
                cell = col_def.format_text(cell)
            cell = col_def.postprocess(values[col_idx], cell, values, col_idx)
            row_cells.append(cell)
        wrapped_rows = [row_cells]
    else:
        wrapped_rows = []
        for row_idx in range(max_rows):
            row = []
            for col_idx in range(col_count):
                col = all_col_lines[col_idx]
                col_def = _cached_col_defs[col_idx]
                if row_idx < len(col):
                    text = col[row_idx]
                else:
                    text = ""
                text = col_def.format_text(text)
                text = col_def.postprocess(values[col_idx], text, values, col_idx)
                row.append(text)
            wrapped_rows.append(row)

    padding = " " * style.cell_padding
    if is_header:
        delim = padding + str(style.header_delimiter) + padding
        left = str(style.header_left) + padding
        right = "" if lazy_end else padding + str(style.header_right)
    else:
        delim = padding + str(style.values_delimiter) + padding
        left = str(style.values_left) + padding
        right = "" if lazy_end else padding + str(style.values_right)

    final_rows = []
    for row in wrapped_rows:
        row_text = left + delim.join(row) + right
        if lazy_end:
            row_text = row_text.rstrip()
        final_rows.append(row_text)

    return "\n".join(final_rows)


def get_table_row(
    values: list[Any],
    style: TableStyle = _DEFAULT_STYLE,
    col_defs: list[str] | list[ColDef] | ColDefList | None = None,
    table_width: int = 0,
    lazy_end: bool = True,
    preprocessors: PreprocessorCallbackList | None = None,
    postprocessors: PostprocessorCallbackList | None = None,
    none_text: str = "",
) -> str:
    """
    Generate a string for a single table row.

    Parameters:
        values:
            A list of values.
        style:
            (optional) A TableStyle object defining the table's appearance.
            Defaults to NoBorderScreenStyle.
        col_defs:
            (optional) Column definitions to control width, alignment, etc. If
            not provided, generates default left-aligned columns based on values.
        table_width:
            (optional) Desired total width of the table. If 0, uses terminal
            width when style.terminal_style is True. Defaults to 0.
        lazy_end:
            (optional) If True, omits the right border of the table. Defaults
            to True.
        preprocessors:
            (optional) List of per-column callbacks applied before formatting
            and sizing. Each entry should be a callable of the form
            ``fn(value, row, col_idx) -> value``. Defaults to None.
        postprocessors:
            (optional) List of per-column callbacks applied after formatting,
            sizing, and wrapping. Each entry should be a callable of the form
            ``fn(original_value, text, row, col_idx) -> str``. Defaults to None.
        none_text:
            (optional) Text to display for None values. Defaults to empty
            string.

    Behavior:
        - If col_defs is not provided, generates default left-aligned column
          definitions based on the values.
        - Applies preprocessors to transform values before formatting.
        - Formats each value according to its column definition.
        - Applies postprocessors to transform formatted text.
        - Renders the row using the specified table style.

    Returns:
        A formatted string representing a single table row, including borders
        and cell padding as defined by the style.
    """

    values = list(values)
    if not table_width and style.terminal_style:
        table_width = get_term_width()

    _col_defs = _get_adjusted_col_defs(
        all_rows=[values],
        style=style,
        col_defs=col_defs,
        table_width=table_width,
        preprocessors=preprocessors,
        postprocessors=postprocessors,
        none_text=none_text,
    )
    return _get_table_row(
        values=values,
        style=style,
        col_defs=_col_defs,
        table_width=table_width,
        lazy_end=lazy_end,
        is_header=False,
    )


###############################################################################
# get_table_header
###############################################################################


def get_table_header(
    header_cols: list[str],
    style: TableStyle = _DEFAULT_STYLE,
    header_defs: Iterable[str] | Iterable[ColDef] | ColDefList | None = None,
    col_defs: Iterable[str] | Iterable[ColDef] | ColDefList | None = None,
    table_width: int = 0,
    lazy_end: bool = True,
) -> str:
    """
    Generate a string for the header of a table.

    Parameters:
        header_cols:
            A list of header column names.
        style:
            (optional) A TableStyle object defining the table's appearance.
            Defaults to NoBorderScreenStyle.
        header_defs:
            (optional) Column definitions for the header row. If not provided,
            defaults to column definitions generated from header_cols.
        col_defs:
            (optional) Column definitions for the rest of the table rows. Only
            required for styles that have an alignment character (e.g.,
            Markdown). If not provided, uses the same as header_defs.
        table_width:
            (optional) Desired total width of the table. Will be automatically
            calculated if not provided. Defaults to 0.
        lazy_end:
            (optional) If True, omits the right border of the table. Defaults
            to True.

    Behavior:
        - If header_defs is not provided, generates default column definitions from header_cols.
        - If col_defs is not provided, uses a copy of header_defs.
        - Adjusts column definitions to fit the specified or calculated table width.
        - Renders the top border if the style includes one.
        - Renders the header row with the specified header definitions.
        - Renders the bottom border (separator between header and data rows).
        - For styles with alignment characters (e.g., Markdown), uses col_defs to determine
          column alignment indicators in the separator line.

    Returns:
        A formatted string representing the table header, including top border,
        header row, and header separator line as defined by the style.
    """
    if not table_width and style.terminal_style:
        table_width = get_term_width()

    header_cols = list(header_cols)
    _header_defs = _get_adjusted_col_defs(
        all_rows=[header_cols],
        style=style,
        col_defs=header_defs,
        table_width=table_width,
        has_header=True,
    )

    if not col_defs:
        _col_defs = _header_defs.copy()
    elif isinstance(col_defs, ColDefList):
        _col_defs = col_defs
    else:
        _col_defs = ColDefList(col_defs)

    lazy_end = lazy_end and style.allow_lazy_header
    padding_width = 2 * style.cell_padding

    lines = []
    if style.top_border:
        line = str(style.header_top_line)
        delim = str(style.header_top_delimiter)
        left = str(style.header_top_left)
        right = line if lazy_end else str(style.header_top_right)
        border_lines = [
            line * (col.width + padding_width)
            for col in _header_defs.as_list()[: len(header_cols)]
        ]
        border = delim.join(border_lines)
        border = left + border + right
        lines.append(border)

    headers = _get_table_row(
        values=header_cols,
        style=style,
        col_defs=_header_defs,
        table_width=table_width,
        lazy_end=lazy_end,
        is_header=True,
    )
    lines.append(headers)

    line = str(style.header_bottom_line)
    delim = str(style.header_bottom_delimiter)
    left = str(style.header_bottom_left)
    right = line if lazy_end else str(style.header_bottom_right)
    border_lines = []
    for col_idx, _ in enumerate(header_cols):
        header_def = _header_defs[col_idx]
        if not style.align_char:
            h_line = line * (header_def.width + padding_width)
        else:
            col_def = None
            if col_idx < len(_col_defs):
                col_def = _col_defs[col_idx]
            h_line = line * header_def.width
            if col_def and col_def.align == "^":
                h_line = str(style.align_char) + h_line + str(style.align_char)
            elif col_def and col_def.align == ">":
                h_line = " " + h_line + str(style.align_char)
            else:
                h_line = " " + h_line + " "
        border_lines.append(h_line)
    border = delim.join(border_lines)
    border = left + border + right
    lines.append(border)

    return "\n".join(lines)


###############################################################################
# get_table
###############################################################################


def get_table(
    value_rows: Iterable[Iterable[Any]],
    header_row: Iterable[Any] | None = None,
    style: TableStyle = _DEFAULT_STYLE,
    col_defs: Iterable[str] | Iterable[ColDef] | ColDefList | None = None,
    header_defs: Iterable[str] | Iterable[ColDef] | ColDefList | None = None,
    table_width: int = 0,
    lazy_end: bool = False,
    separate_rows: bool = False,
    preprocessors: PreprocessorCallbackList | None = None,
    postprocessors: PostprocessorCallbackList | None = None,
    none_text: str = "",
) -> str:
    """
    Primary function called to generate a table string.

    Parameters:
        value_rows:
            A collection of rows, where each row is a collection of values. This
            is required. However, a default message of "No data to display" will
            be shown if the collection is empty or None.
        header_row:
            (optional) A collection of header column names. Defaults to None.
        style:
            (optional) A TableStyle object defining the table's appearance.
            Defaults to NoBorderScreenStyle.
        col_defs:
            (optional) A collection of column definitions to control width,
            alignment, etc. for data rows. Defaults to left aligned, auto-sized
            columns.
        header_defs:
            (optional) A collection of column definitions for the header row. If
            not provided, defaults to center-aligned columns with the same
            widths as col_defs.
        table_width:
            (optional) Desired total width of the table. Will be automatically
            calculated if not specified. Defaults to 0.
        lazy_end:
            (optional) If True, omits the right border of the table. Defaults to
            False.
        separate_rows:
            (optional) If True, adds a separator line between each row. Defaults
            to False.
        preprocessors:
            (optional) List of per-column callbacks applied before formatting
            and sizing. Each entry should be a callable of the form
            ``fn(value, row, col_idx) -> value``. Defaults to None.
        postprocessors:
            (optional) List of per-column callbacks applied after formatting,
            sizing, and wrapping. Each entry should be a callable of the form
            ``fn(original_value, text, row, col_idx) -> str``. Defaults to None.
        none_text:
            (optional) Text to display for None values. Defaults to empty
            string.

    Behavior:
        - Validates that the style supports string output (raises ValueError if
          not).
        - If value_rows is empty, returns a table with "No data to display"
          message.
        - Converts value_rows to a list of lists for consistent processing.
        - Calculates column widths based on content and table_width constraints.
        - Generates column definitions (col_defs) from content if not provided.
        - Generates header definitions (header_defs) from col_defs if not
          provided, defaulting to center-aligned headers.
        - Renders the table header if header_row is provided or
          style.force_header is True.
        - Renders each data row, optionally adding separator lines between rows
          if separate_rows is True.
        - Renders the bottom border if the style includes one.
        - Applies preprocessors before formatting and postprocessors after
          formatting.

    Returns:
        A formatted string representing the complete table, including all
        borders, header, data rows, and separators as defined by the style.
    """
    # Validate that style supports string output for get_table
    if not getattr(style, "string_output", True):
        raise ValueError(
            f"{style.__class__.__name__} does not support string output. "
            "Use export_table() instead."
        )

    # Materialize first: generators are always truthy and arrays have no truth value
    value_rows = [] if value_rows is None else list(value_rows)
    if not value_rows:
        return get_table(
            [["No data to display"]],
            style=style,
            table_width=table_width,
            lazy_end=lazy_end,
        )

    if not table_width and style.terminal_style:
        table_width = get_term_width()

    padding_width = 2 * style.cell_padding

    _value_rows, _header_row, _col_defs, _header_defs, max_cols = _copy_and_normalize(
        value_rows,
        header_row,
        col_defs,
        header_defs,
    )

    # createa a second (shallow) copy to help with calculating column widths
    all_rows = _value_rows.copy()
    if _header_row:
        all_rows.insert(0, _header_row)

    _col_defs = _get_adjusted_col_defs(
        all_rows=all_rows,
        style=style,
        col_defs=_col_defs,
        table_width=table_width,
        preprocessors=preprocessors,
        postprocessors=postprocessors,
        none_text=none_text,
        has_header=bool(_header_row),
    )

    if not _header_row and style.force_header:
        _header_row = [""] * max_cols

    _header_defs = _generate_header_defs(_header_row, _header_defs, _col_defs)

    # Delegate to a custom renderer when the style provides one (e.g., HTML/LaTeX)
    renderer = getattr(style, "render_table", None)
    if callable(renderer):
        return str(renderer(_value_rows, _header_row, _col_defs, _header_defs))

    # Generate header and rows
    output_rows = []
    if _header_row:
        row = get_table_header(
            header_cols=_header_row,
            style=style,
            header_defs=_header_defs,
            col_defs=_col_defs,
            # Columns that can't wrap may exceed table_width; don't shrink the header
            table_width=table_width if style.wrap_cells else 0,
            lazy_end=lazy_end,
        )
        output_rows.append(row)
    else:
        if style.top_border:
            line = str(style.no_header_top_line)
            delim = str(style.no_header_top_delimiter)
            left = str(style.no_header_top_left)
            right = line if lazy_end else str(style.no_header_top_right)
            border_lines = [line * (col.width + padding_width) for col in _col_defs]
            border = delim.join(border_lines)
            border = left + border + right
            output_rows.append(border)

    # Add Value Rows
    for rowcount, values in enumerate(_value_rows, start=1):
        lastrow = rowcount == len(_value_rows)
        row = _get_table_row(
            values=values,
            style=style,
            col_defs=_col_defs,
            table_width=table_width,
            lazy_end=lazy_end,
        )
        output_rows.append(row)

        # Optionally add Separators Between Rows
        if not lastrow and separate_rows and style.row_separator_line:
            line = str(style.row_separator_line)
            left = str(style.row_separator_left)
            right = line if lazy_end else str(style.row_separator_right)
            delim = str(style.row_separator_delimiter)
            sep_lines = [line * (col.width + padding_width) for col in _col_defs]
            separator = delim.join(sep_lines)
            separator = left + separator + right
            output_rows.append(separator)

    # Add Bottom Border
    if style.bottom_border:
        line = str(style.values_bottom_line)
        delim = str(style.values_bottom_delimiter)
        left = str(style.values_bottom_left)
        right = line if lazy_end else str(style.values_bottom_right)
        border_lines = [line * (col.width + padding_width) for col in _col_defs]
        border = delim.join(border_lines)
        border = left + border + right
        output_rows.append(border)

    return "\n".join(output_rows)


###############################################################################
# export_table
###############################################################################


def _write_text(
    content: str, file: str | Path | IO[str] | IO[bytes], encoding: str
) -> Path | None:
    if isinstance(file, (str, Path)):
        with open(file, "w", encoding=encoding) as f:
            f.write(content)
        return Path(file)
    try:
        cast(IO[str], file).write(content)
    except TypeError:
        # Opened in binary mode
        cast(IO[bytes], file).write(content.encode(encoding))
    return None


def export_table(
    value_rows: Iterable[Iterable[Any]],
    header_row: Iterable[Any] | None = None,
    style: TableStyle = _DEFAULT_STYLE,
    col_defs: Iterable[str] | Iterable[ColDef] | ColDefList | None = None,
    header_defs: Iterable[str] | Iterable[ColDef] | ColDefList | None = None,
    preprocessors: PreprocessorCallbackList | None = None,
    postprocessors: PostprocessorCallbackList | None = None,
    none_text: str = "",
    file: str | Path | IO[str] | IO[bytes] | None = None,
    encoding: str = "utf-8",
) -> str | Path | None:
    """
    Render the table and optionally write it to a file.

    Parameters:
        value_rows:
            A collection of rows, where each row is a collection of values.
        header_row:
            (optional) A collection of header column names. Defaults to None.
        style:
            (optional) A TableStyle object defining the table's appearance and
            export format. Defaults to NoBorderScreenStyle.
        col_defs:
            (optional) A collection of column definitions to control width,
            alignment, formatting, etc. for data rows. Defaults to left aligned,
            auto-sized columns.
        header_defs:
            (optional) A collection of column definitions for the header row. If
            not provided, defaults to center-aligned columns with the same
            widths as col_defs. Used to control header alignment in exported
            files.
        preprocessors:
            (optional) List of per-column callbacks applied before formatting
            and sizing. Each entry should be a callable of the form
            ``fn(value, row, col_idx) -> value``. Defaults to None.
        postprocessors:
            (optional) List of per-column callbacks applied after formatting,
            sizing, and wrapping. Each entry should be a callable of the form
            ``fn(original_value, text, row, col_idx) -> str``. Defaults to None.
        none_text:
            (optional) Text to display for None values. Defaults to empty
            string.
        file:
            (optional) File path (str or Path) or file-like object (IO) to write
            the output. If None, returns the rendered content as a string.
            Defaults to None.
        encoding:
            (optional) Character encoding for text output. Only used when
            writing text content to a file path. Defaults to "utf-8".

    Behavior:
        - If the style provides a write_table(..., file) method and a file is given,
          delegate writing to the style and return the provided file path/handle.
        - Else, if the style provides render_table(...), render to a string (or bytes).
          If a file is provided, write it; otherwise return the rendered content.
        - Else, fall back to craftable's text renderer via get_table().

    Returns:
        - If file is provided as a path (str or Path), returns the file path for convenience.
        - If file is a file-like object, returns None after writing.
        - Otherwise, returns the rendered content as a string.
    """

    writer = getattr(style, "write_table", None)
    if file is None and not style.string_output:
        raise ValueError(f"{style.__class__.__name__} needs a file to write to.")

    if value_rows is None:
        value_rows = []

    _value_rows, _header_row, unsized_defs, _header_defs, max_cols = (
        _copy_and_normalize(
            value_rows,
            header_row,
            col_defs,
            header_defs,
        )
    )

    all_rows = _value_rows.copy()
    if _header_row:
        all_rows.insert(0, _header_row)

    _col_defs = _get_adjusted_col_defs(
        all_rows=all_rows,
        style=style,
        col_defs=_copy_col_defs(unsized_defs) if unsized_defs else None,
        preprocessors=preprocessors,
        postprocessors=postprocessors,
        none_text=none_text,
        has_header=bool(_header_row),
    )

    max_cols = max((len(row) for row in all_rows), default=0)

    if not _header_row and style.force_header:
        _header_row = [""] * max_cols

    _header_defs = _generate_header_defs(_header_row, _header_defs, _col_defs)

    # Prefer explicit writer when available
    if callable(writer) and file is not None:
        writer(_value_rows, _header_row, _col_defs, _header_defs, file)
        return Path(file) if isinstance(file, (str, Path)) else None

    # Otherwise render content and optionally write
    renderer = getattr(style, "render_table", None)
    if callable(renderer):
        content = renderer(_value_rows, _header_row, _col_defs, _header_defs)
        if file is None:
            return str(content)
        # Decide binary vs text write
        if isinstance(content, (bytes, bytearray)):
            if isinstance(file, (str, Path)):
                with open(file, "wb") as f:
                    f.write(content)
                return Path(file)
            else:
                # Assume binary-capable IO
                cast(IO[bytes], file).write(content)
                return None
        else:
            # Text content
            return _write_text(str(content), file, encoding)

    # Fallback to core text renderer
    content = get_table(
        _value_rows,
        header_row=_header_row,
        style=style,
        col_defs=unsized_defs,
        header_defs=_header_defs,
        preprocessors=preprocessors,
        postprocessors=postprocessors,
        none_text=none_text,
    )
    if file is None:
        return content
    return _write_text(content, file, encoding)
