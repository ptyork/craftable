"""Multi-line cell sizing and Markdown escaping."""

import random
import re
import unittest

from craftable import ColDef, export_table, get_table, get_table_row
from craftable.styles import ASCIIStyle, BasicScreenStyle, MarkdownStyle


class TestMultilineCells(unittest.TestCase):
    def test_sized_to_longest_line(self):
        table = get_table([["one\ntwo\nthree", "b"]], header_row=["H", "I"])
        self.assertEqual(
            table.splitlines(),
            ["   H   │ I ", "───────┼───", " one   │ b ", " two   │   ", " three │   "],
        )

    def test_multiline_header(self):
        table = get_table([[1]], header_row=["First\nName"])
        self.assertEqual(table.splitlines()[:2], [" First ", "  Name "])

    def test_each_line_is_aligned(self):
        self.assertEqual(get_table([["a\nbbb"]], col_defs=[">"]), "   a \n bbb ")

    def test_truncates_each_line(self):
        self.assertEqual(get_table([["abc\nde"]], col_defs=["T"]), " abc \n de  ")
        self.assertEqual(get_table([["abcdef\nde"]], col_defs=["4T"]), " abc… \n de   ")

    def test_trailing_line_break_and_wide_whitespace_stay_aligned(self):
        for value in ("a\n", " " * 30, "abc" + " " * 30, "\n"):
            with self.subTest(value=value):
                table = get_table(
                    [[value, "b"]], col_defs=["5", ""], style=ASCIIStyle()
                )
                self.assertEqual({len(line) for line in table.splitlines()}, {13})

    def test_coldef_format_single_line_unchanged(self):
        self.assertEqual(ColDef(width=5).format("ab"), "ab   ")
        self.assertEqual(ColDef(width=2).format(""), "  ")


class TestMarkdown(unittest.TestCase):
    def test_pipes_and_line_breaks_are_escaped(self):
        table = get_table(
            [["a|b", "x\ny"]], header_row=["H|1", "I\n2"], style=MarkdownStyle()
        )
        self.assertEqual(
            table.splitlines(),
            [
                "| H\\|1 | I<br>2 |",
                "| ---- | ------ |",
                "| a\\|b | x<br>y |",
            ],
        )

    def test_already_escaped_pipe_is_kept(self):
        self.assertIn("| a\\|b |", get_table([["a\\|b"]], style=MarkdownStyle()))

    def test_prefix_is_escaped_and_postprocessor_is_not(self):
        table = get_table(
            [[5]],
            col_defs=["|(d)"],
            postprocessors=[lambda value, text, row, i: f"<b>{text}</b>"],
            style=MarkdownStyle(),
        )
        self.assertIn("<b>\\|5</b>", table)

    def test_cells_never_wrap(self):
        text = "some words that do not fit"
        for kwargs in ({"col_defs": ["5"]}, {"table_width": 10}, {"col_defs": ["A"]}):
            with self.subTest(kwargs=kwargs):
                table = get_table(
                    [[text]], header_row=["H"], style=MarkdownStyle(), **kwargs
                )
                self.assertEqual(len(table.splitlines()), 3)
                self.assertIn(text, table)

    def test_truncation_never_splits_an_escape(self):
        table = get_table([["abc|def"]], col_defs=["5T"], style=MarkdownStyle())
        self.assertIn("| abc…  |", table)
        table = get_table([["ab\ncdefgh"]], col_defs=["5T"], style=MarkdownStyle())
        self.assertIn("| ab…   |", table)

    def test_row_and_export(self):
        self.assertEqual(
            get_table_row(["a|b"], style=MarkdownStyle(), lazy_end=False), "| a\\|b |"
        )
        self.assertIn("| a\\|b |", export_table([["a|b"]], style=MarkdownStyle()))

    def test_other_styles_do_not_escape(self):
        self.assertIn("a|b", get_table([["a|b"]], style=BasicScreenStyle()))

    def test_random_tables_have_one_line_per_row_and_the_right_columns(self):
        rng = random.Random(0)
        values = [None, "", "a|b", "||", "x\ny|z", "word " * 9, 3.5, "\n", "a\r\n|"]
        for _ in range(1500):
            cols, rows = rng.randint(1, 6), rng.randint(1, 4)
            table = get_table(
                [[rng.choice(values) for _ in range(cols)] for _ in range(rows)],
                header_row=[rng.choice(["H|H", "Long header", "A\nB"])] * cols,
                col_defs=[rng.choice(["", "A", "5", "3T", "T", ">8.2f", "AT"])] * cols,
                style=MarkdownStyle(),
                table_width=rng.choice([0, 10, 40, 120]),
            )
            lines = table.splitlines()
            self.assertEqual(len(lines), rows + 2, table)
            for line in lines:
                self.assertEqual(len(re.findall(r"(?<!\\)\|", line)), cols + 1, table)
            self.assertEqual(len({len(line) for line in lines}), 1, table)


if __name__ == "__main__":
    unittest.main()
