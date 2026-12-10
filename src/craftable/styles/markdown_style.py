"""Markdown table style for GitHub-flavored markdown."""

import re

from .table_style import TableStyle


def escape_markdown_cell(text: str) -> str:
    """Keep text in one table cell: escape pipes and use <br> for line breaks."""
    return re.sub(r"(?<!\\)\|", r"\\|", "<br>".join(text.splitlines()))


class MarkdownStyle(TableStyle):
    """GitHub-flavored Markdown tables for documentation.

    Markdown has no multi-line cells, so cells never wrap: columns grow to fit
    their content, even past an explicit width or table_width.
    """

    def __init__(self) -> None:
        super().__init__()
        self.top_border = False
        self.bottom_border = False
        self.terminal_style = False
        self.allow_lazy_header = False
        self.force_header = True
        self.align_char = ":"
        self.wrap_cells = False
        self.escape_text = escape_markdown_cell

        self.min_width = 3

        self.header_delimiter = "|"
        self.header_left = "|"
        self.header_right = "|"

        self.header_bottom_line = "-"
        self.header_bottom_delimiter = "|"
        self.header_bottom_left = "|"
        self.header_bottom_right = "|"

        self.values_delimiter = "|"
        self.values_left = "|"
        self.values_right = "|"

        self.row_separator_line = ""
        self.row_separator_delimiter = ""
        self.row_separator_left = ""
        self.row_separator_right = ""
