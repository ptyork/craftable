"""Tables that don't fit table_width shrink or overflow; they never raise."""

import random
import unittest

from craftable import ColDef, export_table, get_table, get_table_row
from craftable.styles import (
    ASCIIStyle,
    BasicScreenStyle,
    MarkdownStyle,
    NoBorderScreenStyle,
    RoundedBorderScreenStyle,
)


def widths(table: str) -> set[int]:
    return {len(line) for line in table.splitlines()}


class TestTableWidthFit(unittest.TestCase):
    def test_many_content_sized_columns_shrink_to_fit(self):
        table = get_table([["x" * 18] * 6], header_row=["H"] * 6, table_width=80)
        self.assertEqual(widths(table), {80})
        self.assertEqual(table.count("x"), 18 * 6)

    def test_widest_columns_shrink_first(self):
        table = get_table([["id", "word " * 20, "word " * 19]], table_width=60)
        cells = table.splitlines()[0].split("│")
        self.assertEqual(len(cells[0]), 4)
        self.assertLessEqual(abs(len(cells[1]) - len(cells[2])), 1)

    def test_explicit_widths_outlast_content_sized(self):
        table = get_table([["a", "x" * 40]], col_defs=["20", ""], table_width=35)
        self.assertEqual(len(table.splitlines()[0].split("│")[0]), 22)
        self.assertEqual(widths(table), {35})

    def test_explicit_widths_shrink_as_last_resort(self):
        table = get_table([["a", "b", "c"]], col_defs=["20", "20", "A"], table_width=40)
        self.assertEqual(widths(table), {40})

    def test_overflows_when_minimum_widths_do_not_fit(self):
        # 30 one-character columns: 30 + 2 * 30 padding + 29 delimiters
        table = get_table([list(range(30))], header_row=range(30), table_width=80)
        self.assertEqual(widths(table), {119})

    def test_get_table_row_does_not_raise(self):
        self.assertIn("x", get_table_row(["x" * 18] * 6, table_width=20))

    def test_auto_fill_not_set_on_callers_col_def(self):
        col_def = ColDef()
        get_table([["x" * 50]], col_defs=[col_def], table_width=20)
        self.assertFalse(col_def.auto_fill)

    def test_empty_inputs(self):
        self.assertIn("No data to display", get_table(iter([])))
        self.assertIn("No data to display", export_table([], style=MarkdownStyle()))
        get_table([[], []], header_row=["A"], table_width=1)

    def test_array_like_inputs_without_truth_value(self):
        class Array(list):
            def __bool__(self):
                raise ValueError("truth value is ambiguous")

        table = get_table(Array([Array([1, 2])]), header_row=Array(["A", "B"]))
        self.assertIn("A", table)
        export_table(
            Array([Array([1, 2])]), header_row=Array(["A", "B"]), style=MarkdownStyle()
        )

    def test_random_tables_never_raise_and_stay_aligned(self):
        rng = random.Random(0)
        styles = [
            ASCIIStyle,
            BasicScreenStyle,
            MarkdownStyle,
            NoBorderScreenStyle,
            RoundedBorderScreenStyle,
        ]
        specs = ["", "A", "10", "<20", "^AT", "5T", "T", "3A", "40", "1"]
        values = [None, "", "a", "word " * 8 + "end", "x" * 40, 3, 3.14159, True]
        for _ in range(1500):
            cols = rng.randint(1, 14)
            table = get_table(
                [[rng.choice(values) for _ in range(cols)] for _ in range(3)],
                header_row=["Header"] * cols if rng.random() < 0.5 else None,
                col_defs=[rng.choice(specs) for _ in range(rng.randint(0, 15))],
                style=rng.choice(styles)(),
                table_width=rng.choice([-3, 0, 1, 5, 20, 40, 80, 120]),
            )
            self.assertEqual(len(widths(table)), 1, table)


if __name__ == "__main__":
    unittest.main()
