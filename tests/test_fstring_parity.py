"""Format strings give the same result as Python's own format()."""

import itertools
import unittest

from craftable import ColDef, ColDefList, get_table, get_table_header, get_table_row
from craftable.styles import ASCIIStyle, BasicScreenStyle


class TestFStringParity(unittest.TestCase):
    def test_numbers_match_format(self):
        checked = 0
        for parts in itertools.product(
            ["", "<", ">", "^", "=", "*<", "*>", "*^", "*="],
            ["", "+", " "],
            ["", "#"],
            ["", "0", "0 20", "20"],  # zero flag and width
            ["", ","],
            ["", ".2"],
            ["", "d", "f", "e", "%", "x", "g"],
        ):
            spec = "".join(parts[:3]) + parts[3].replace(" ", "") + "".join(parts[4:])
            for value in (42, -1234.5):
                try:
                    expected = format(value, spec)
                except ValueError:
                    continue
                cell = get_table([[value]], col_defs=[spec], table_width=100)[1:-1]
                if len(expected) > 20:
                    continue  # Doesn't fit in the width
                if not parts[0]:
                    # craftable aligns everything to the left by default
                    cell, expected = cell.strip(), expected.strip()
                self.assertEqual(cell, expected, (spec, value))
                checked += 1
        self.assertGreater(checked, 3000)

    def test_fill_spans_the_column(self):
        table = get_table([["ab"], ["abcd"]], header_row=["Header"], col_defs=[".<"])
        self.assertEqual(table.splitlines()[2:], [" ab.... ", " abcd.. "])
        table = get_table([["ab"]], col_defs=[".<A"], table_width=12)
        self.assertEqual(table, " ab........ ")

    def test_fill_goes_inside_prefix_and_suffix(self):
        self.assertEqual(ColDef.parse("$(*>10.2f)").format(3.14159), "$*****3.14")
        self.assertEqual(ColDef.parse("(*<8d) kg").format(5), "5**** kg")

    def test_zero_without_width_does_not_pad(self):
        table = get_table([[1.5]], header_row=["Long header"], col_defs=["0.2f"])
        self.assertEqual(table.splitlines()[2], " 1.50        ")

    def test_zero_padding_with_separators_fits(self):
        self.assertEqual(len(format(42, "04,")), 5)
        self.assertEqual(ColDef.parse("04,").format(42), "042 ")

    def test_none_text_is_not_formatted(self):
        for spec in (".2", "*>5", "05", "$(.2f)"):
            with self.subTest(spec=spec):
                table = get_table([[None]], col_defs=[spec], none_text="N/A")
                self.assertEqual(table.strip(), "N/A")

    def test_fill_with_multiline_text(self):
        self.assertEqual(ColDef.parse("*>5").format("a\nbb"), "****a\n***bb")

    def test_inner_alignment(self):
        table = get_table([["a"], ["bbb"]], col_defs=["<$(>s)"])
        self.assertEqual(table, " $  a \n $bbb ")

    def test_inner_padding_shrinks_with_the_column(self):
        col_def = ColDef.parse("<USD (>20.2f)")
        col_def.set_width(4)
        self.assertEqual(col_def.format(1.5), "USD 1.50")


class TestTextTables(unittest.TestCase):
    def test_ascii_style_is_ascii(self):
        for header in (None, ["A", "B"]):
            table = get_table(
                [[1, 2], [3, 4]],
                header_row=header,
                style=ASCIIStyle(),
                separate_rows=True,
            )
            self.assertTrue(table.isascii(), table)

    def test_tabs_are_expanded(self):
        self.assertEqual(get_table([["a\tb", "c"]]), " a       b │ c ")

    def test_postprocessor_returning_none(self):
        self.assertEqual(get_table([[1]], postprocessors=[lambda *args: None]), " 1 ")

    def test_get_table_row(self):
        self.assertEqual(get_table_row((1, 2), lazy_end=False), " 1 │ 2 ")
        row = get_table_row(["word " * 50])
        self.assertLessEqual(max(map(len, row.splitlines())), 120)

    def test_col_def_list_reused_for_longer_row(self):
        col_defs = ColDefList(["5"])
        self.assertEqual(get_table_row(["a"], col_defs=col_defs), " a")
        self.assertEqual(get_table_row(["a", "b"], col_defs=col_defs), " a     │ b")
        col_defs[0] = "3"
        self.assertEqual(get_table_row(["a", "b"], col_defs=col_defs), " a   │ b")

    def test_extra_col_defs_do_not_affect_row_width(self):
        row = get_table_row(["a"], col_defs=["A", "20"], table_width=30, lazy_end=False)
        self.assertEqual(len(row), 30)

    def test_header_border_matches_header(self):
        header = get_table_header(
            ("Name", "Age"),
            col_defs=["<", ">"],
            style=BasicScreenStyle(),
            lazy_end=False,
        )
        self.assertEqual({len(line) for line in header.splitlines()}, {14})

    def test_col_def_list_mutators_parse_strings(self):
        col_defs = ColDefList(["1"])
        col_defs.extend(["2"])
        col_defs += ["3"]
        col_defs.insert(0, "4")
        self.assertIsInstance(col_defs, ColDefList)
        self.assertEqual([c.width for c in col_defs], [4, 1, 2, 3])


if __name__ == "__main__":
    unittest.main()
