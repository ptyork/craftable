"""Styles subpackage for craftable.

All table styles are available in this subpackage.
Import them like: from craftable.styles import DocxStyle, XlsxStyle, etc.
"""

from .ascii_style import ASCIIStyle
from .basic_screen_style import BasicScreenStyle
from .box_chars import BoxChars
from .docx_style import DocxStyle
from .markdown_style import MarkdownStyle
from .no_border_screen_style import NoBorderScreenStyle
from .ods_style import OdsStyle
from .odt_style import OdtStyle
from .rounded_border_screen_style import RoundedBorderScreenStyle
from .rtf_style import RtfStyle
from .table_style import TableStyle
from .xlsx_style import XlsxStyle

__all__ = [
    "ASCIIStyle",
    "BasicScreenStyle",
    "BoxChars",
    "DocxStyle",
    "MarkdownStyle",
    "NoBorderScreenStyle",
    "OdsStyle",
    "OdtStyle",
    "RoundedBorderScreenStyle",
    "RtfStyle",
    "TableStyle",
    "XlsxStyle",
]
