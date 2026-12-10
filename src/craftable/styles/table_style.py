"""Base table style class."""

from abc import ABC
from collections.abc import Callable

from .box_chars import BoxChars


class TableStyle(ABC):
    """Abstract base class for table styles.

    Defines all the visual attributes that control how a table is rendered,
    including borders, delimiters, padding, and special characters.
    """

    def __init__(self) -> None:
        self.top_border = True
        self.bottom_border = True
        self.terminal_style = True
        self.string_output = True  # False for binary formats (DOCX/XLSX/ODF/RTF)
        self.allow_lazy_header = True
        self.force_header = False
        self.align_char: str | None = None

        # Formats where a table row must stay on one line (e.g. Markdown) turn off
        # wrapping and can supply a function that escapes a cell's text.
        self.wrap_cells = True
        self.escape_text: Callable[[str], str] | None = None

        self.cell_padding = 1
        self.min_width = 1

        self.no_header_top_line: str | BoxChars = BoxChars.SINGLE_HORIZONTAL
        self.no_header_top_delimiter: str | BoxChars = (
            BoxChars.SINGLE_DOWN_AND_HORIZONTAL
        )
        self.no_header_top_left: str | BoxChars = BoxChars.SINGLE_DOWN_AND_RIGHT
        self.no_header_top_right: str | BoxChars = BoxChars.SINGLE_DOWN_AND_LEFT

        self.header_top_line: str | BoxChars = BoxChars.SINGLE_HORIZONTAL
        self.header_top_delimiter: str | BoxChars = BoxChars.SINGLE_DOWN_AND_HORIZONTAL
        self.header_top_left: str | BoxChars = BoxChars.SINGLE_DOWN_AND_RIGHT
        self.header_top_right: str | BoxChars = BoxChars.SINGLE_DOWN_AND_LEFT

        self.header_delimiter: str | BoxChars = BoxChars.SINGLE_VERTICAL
        self.header_left: str | BoxChars = BoxChars.SINGLE_VERTICAL
        self.header_right: str | BoxChars = BoxChars.SINGLE_VERTICAL

        self.header_bottom_line: str | BoxChars = BoxChars.SINGLE_HORIZONTAL
        self.header_bottom_delimiter: str | BoxChars = (
            BoxChars.SINGLE_VERTICAL_AND_HORIZONTAL
        )
        self.header_bottom_left: str | BoxChars = BoxChars.SINGLE_VERTICAL_AND_RIGHT
        self.header_bottom_right: str | BoxChars = BoxChars.SINGLE_VERTICAL_AND_LEFT

        self.values_delimiter: str | BoxChars = BoxChars.SINGLE_VERTICAL
        self.values_left: str | BoxChars = BoxChars.SINGLE_VERTICAL
        self.values_right: str | BoxChars = BoxChars.SINGLE_VERTICAL

        self.values_bottom_line: str | BoxChars = BoxChars.SINGLE_HORIZONTAL
        self.values_bottom_delimiter: str | BoxChars = BoxChars.SINGLE_UP_AND_HORIZONTAL
        self.values_bottom_left: str | BoxChars = BoxChars.SINGLE_UP_AND_RIGHT
        self.values_bottom_right: str | BoxChars = BoxChars.SINGLE_UP_AND_LEFT

        self.row_separator_line: str | BoxChars = "◦"
        self.row_separator_delimiter: str | BoxChars = BoxChars.SINGLE_VERTICAL
        self.row_separator_left: str | BoxChars = BoxChars.SINGLE_VERTICAL
        self.row_separator_right: str | BoxChars = BoxChars.SINGLE_VERTICAL
