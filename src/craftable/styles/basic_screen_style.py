"""Basic screen style with standard box drawing characters."""

from .table_style import TableStyle


class BasicScreenStyle(TableStyle):
    """Classic box drawing with Unicode characters (│ ─ ┌ ┐ └ ┘ ├ ┤ ┬ ┴ ┼)."""
